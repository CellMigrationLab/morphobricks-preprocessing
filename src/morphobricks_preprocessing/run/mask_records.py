"""Keep each image's mask counts in the output folder, so a mask step resumes (issue #164).

As soon as the mask step has read one image's masks, it writes their counts
(:class:`..mask_image_sums.ImageSums`) as one small JSON record in :data:`RECORDS_FOLDER`.
The next mask step, after an interruption or after masks were added, reads only the images
without a record it can use. A record is used only when everything the counts depend on is what
it names: the image's masks (type, file, axes, size, fingerprint, and content SHA-256 under
``verify_content``), the thresholds, and the versions of this code and of its record. Any other
record is ignored and the image is read again.

The records are never read as results: ``mask_relationships.json`` is written whole, once every
image is counted, from the same sums whether read now or kept. They stay after it (a later step
with a few new masks reads only those), and a run, which removes ``.staging``, leaves them.

What the report page finds each mask to follow is kept beside them in the same way, for the next
page. Only where content is checked: nothing else finds a file changed with its size and time kept.
They are kept, and used, only while no change time of the image and its masks moved since before
they were hashed (:meth:`MaskRecords._moved`): the numbers are then of the content they are kept
under. Where a file has none (on Windows, or OME-Zarr folders) every page reads the images.
Some USB, network and FUSE drives keep no true change time, which cannot be told here: the limit
that :mod:`..content_memo` states.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, astuple
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

from .. import content_memo
from .._io import write_text_atomic
from ..mask_follow import ImageFollow, Separation
from ..mask_image_sums import SUMS_VERSION, ImageSums
from ..mask_scan import DEFAULT_THRESHOLDS
from ..masks import MaskInventory
from ..report_page_model import Shot
from ..versions import package_versions, row_versions, versions_known

if TYPE_CHECKING:
    from ..report_page_pictures import _Reader

logger = logging.getLogger(__name__)

RECORDS_FOLDER = ".mask_scan"
"""The folder of the records in the output folder, one per image."""
FOLLOWS = "follows"
"""What the report page's records hold, and the end of their names."""
_FOLLOW_VERSION = 1
"""Raised by any change of how the report page compares masks and channels (held by a test)."""

T = TypeVar("T")


class MaskRecords:
    """The records of one output folder, for one inventory and its thresholds."""

    def __init__(
        self, output: Path, root: Path, masks: MaskInventory | None, thresholds: Mapping[str, float]
    ) -> None:
        self._folder, self._root = output / RECORDS_FOLDER, root
        self._masks, self._thresholds = masks, dict(thresholds)
        self._used: set[str] = set()
        self.contents: dict[tuple[str, str], str | None] = {}
        """The SHA-256 of each mask as just read, by image and path (:meth:`find` adds them)."""
        self._times = {i: self._time(i) for i in masks.images} if masks else {}
        self._follows: list[tuple[str, list, list]] = []
        self.reused = 0  # the images whose kept sums were used

    def find(self, image: str, masks: Mapping[str, tuple]) -> ImageSums | None:
        """Return the image's kept sums when its record is of these ``masks``, else None."""
        path = _path(self._folder, image)
        self._used |= {path.name, _path(self._folder, image, FOLLOWS).name}
        self.contents |= {(image, mask): content for mask, (_, content) in masks.items()}
        sums = _read(path, self._key(image, masks), "sums", partial(ImageSums.from_dict, image))
        self.reused += sums is not None
        return sums

    def keep(self, image: str, masks: Mapping[str, tuple], sums: ImageSums) -> None:
        """Write the record of an image just read; the scan goes on when it cannot be written."""
        _write(_path(self._folder, image), self._key(image, masks), "sums", sums.to_dict())

    def remove_others(self) -> None:
        """Remove the records of images this scan did not have, once its report is written."""
        for path in self._folder.glob("*.json"):
            if path.name not in self._used:
                path.unlink(missing_ok=True)

    def follow_key(self, reader: _Reader, shot: Shot, own: Mapping[str, str]) -> list | None:
        """Return all that a page's numbers of one image depend on; None to read it anew."""
        entry, places = reader.entries[shot.path], [(shot.path, m.path) for m in shot.masks]
        contents = [self.contents.get(place) for place in places]
        if None in (entry.content_sha256, *contents) or self._moved(shot.path):
            return None
        masks = [reader.recorded_masks.get(place, (None, None))[1] for place in places]
        read = [str(reader.root), reader.recorded_folder, reader.memory_limit, own, asdict(shot)]
        versions = [_FOLLOW_VERSION, package_versions()]
        return json.loads(json.dumps([versions, read, asdict(entry), masks, contents]))

    def find_follows(self, image: str, key: list) -> list[ImageFollow] | None:
        """Return what the masks of an image follow, as kept under ``key``, else None."""

        def made(kept: list) -> list[ImageFollow]:
            return [
                ImageFollow(mask, image, {c: Separation(*of) for c, *of in channels}, covered)
                for mask, covered, channels in kept
            ]

        return _read(_path(self._folder, image, FOLLOWS), key, FOLLOWS, made)

    def add_follows(self, image: str, key: list, found: Sequence[ImageFollow]) -> None:
        """Keep what the masks of an image just read follow, until :meth:`write_follows`."""
        channels = [[[c, *astuple(s)] for c, s in f.channels.items()] for f in found]
        data = [[f.mask_id, f.covered, c] for f, c in zip(found, channels, strict=True)]
        self._follows.append((image, key, data))

    def write_follows(self) -> None:
        """Write what a page added: that of a run once published, its files checked last."""
        for image, key, data in self._follows:
            if not self._moved(image):
                _write(_path(self._folder, image, FOLLOWS), key, FOLLOWS, data)

    def _time(self, image: str) -> list[content_memo.Identity | None]:
        """Return the identity, with the change time, of an image and its masks as they are now."""
        masks = self._masks.for_image(image).values()
        places = [mask.location(self._masks.folder, self._root) for mask in masks]
        return [content_memo.file_identity(place) for place in (self._root / image, *places)]

    def _moved(self, image: str) -> bool:
        """Return True unless the change times prove an image and its masks unchanged since then."""
        before = self._times.get(image, [None])
        return not content_memo.REUSE or None in before or self._time(image) != before

    def _key(self, image: str, masks: Mapping[str, tuple]) -> dict:
        """Return everything the image's counts depend on, as JSON data."""
        found = [
            {
                "type": name,
                "path": mask.path,
                "source": mask.source,
                "axes": mask.axes,
                "shape": mask.shape,
                "dtype": str(mask.dtype),
                "fingerprint": asdict(masks[mask.path][0]),
                "content_sha256": masks[mask.path][1],
            }
            for name, mask in self._masks.for_image(image).items()
        ]
        folder = self._masks.folder
        data = {
            "image": image,
            "folder": None if folder is None else str(Path(folder).resolve()),
            "masks": found,
            "thresholds": self._thresholds,
            "sums_version": SUMS_VERSION,
            "versions": row_versions(),
        }
        return json.loads(json.dumps(data))


def recorded_sums(output: Path, image: str) -> ImageSums | None:
    """Return an image's counts as the mask step in ``output`` kept them, None without them.

    Only counts that this version makes, with the default thresholds. Whether the masks changed
    since is not looked at: the caller compares images with what was counted of the others.
    """
    path = _path(output / RECORDS_FOLDER, image)
    try:
        key = json.loads(path.read_text(encoding="utf-8"))["key"]
        made = [key[name] for name in ("image", "sums_version", "versions", "thresholds")]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if made != [image, SUMS_VERSION, row_versions(), dict(DEFAULT_THRESHOLDS)]:
        return None
    return _read(path, key, "sums", partial(ImageSums.from_dict, image))


def _path(folder: Path, image: str, part: str = "") -> Path:
    """Return the record of an image, that of its sums without a ``part``."""
    name = hashlib.sha256(image.encode("utf-8")).hexdigest()[:32]
    return folder / f"{name}{part and '.'}{part}.json"


def _read(path: Path, key: Mapping | Sequence, part: str, made: Callable[[Any], T]) -> T | None:
    """Return what ``made`` makes of a whole record of this ``key``, else None."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["sha256"] != _digest(record, part) or record["key"] != key:
            return None
        return made(record[part])
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        logger.warning("Cannot use the mask record %s; its image is read", path, exc_info=True)
        return None


def _write(path: Path, key: Mapping | Sequence, part: str, value: object) -> None:
    """Write one record; the step goes on when it cannot be written."""
    if not versions_known():
        return
    record = {"key": key, part: value}
    record["sha256"] = _digest(record, part)
    try:
        path.parent.mkdir(exist_ok=True)
        write_text_atomic(path, json.dumps(record, sort_keys=True) + "\n")
    except OSError:
        logger.warning("Cannot keep the mask counts or comparison in %s", path, exc_info=True)


def _digest(record: Mapping, part: str) -> str:
    """Return the SHA-256 of a record's key and its ``part``."""
    content = {name: record[name] for name in ("key", part)}
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode("utf-8")).hexdigest()
