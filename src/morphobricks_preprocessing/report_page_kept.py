"""What a report page read from the images, kept for the next page of the same output folder.

The run writes its page and the mask step, the next one, writes it again: both would read the same
images for the same pictures. :class:`KeptReads` keeps the numbers of :mod:`.report_page_pictures`
in one small JSON file, :data:`KEPT_FILENAME`: what each mask follows in each image, and what is
said of each picture. The pictures themselves are in the page being replaced, found by their
SHA-256, so none is stored twice. Everything is found by a key that names all it depends on
(:func:`_key`); anything missing, damaged or of another version is read again. Never a result:
the file may be deleted at any time, and the page has the same bytes with it or without.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, astuple
from pathlib import Path
from typing import Protocol

from ._io import write_text_atomic
from .content_memo import ContentMemo
from .discovery_report import REPORT_HTML_FILENAME
from .manifest_files import FileEntry
from .mask_follow import ImageFollow, Separation
from .report_page_model import LEFT_OUT, Picture, Shot
from .report_page_volume_pictures import page_pngs
from .versions import package_versions, versions_known

logger = logging.getLogger(__name__)

KEPT_FILENAME = ".report_reads.json"
"""The file of the kept numbers in the output folder."""
_VERSION = 1
"""Raised by any change of the numbers, the pictures or the form of the file."""


class Reader(Protocol):
    """What reads the images of a page (:class:`.report_page_pictures._Reader`)."""

    root: Path
    memory_limit: int
    entries: Mapping[str, FileEntry]
    recorded_folder: str | None
    recorded_masks: Mapping[tuple[str, str], tuple[object, Mapping]]

    def unchanged(self, shot: Shot) -> None:
        """Refuse a shot whose image or a mask is not the one the run recorded."""


def _digest(*parts: object) -> str:
    """Return the SHA-256 of JSON data, with the version of its form."""
    data = json.dumps([_VERSION, *parts], sort_keys=True)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _unchanged(reader: Reader, shots: Sequence[Shot]) -> bool:
    """Return True when every image and mask of the shots is still the one the run recorded."""
    try:
        for shot in shots:
            reader.unchanged(shot)
    except Exception:  # noqa: BLE001 (the reader refuses it again, and says why)
        return False
    return True


def _key(reader: Reader, shots: Sequence[Shot], own: Mapping[str, str | None]) -> str | None:
    """Return the digest of all that is read depends on, None when a file is not the run's.

    The images and masks as the run recorded them, where they are, what is read of them (in the
    channels of ``own``), the memory limit and the versions of the packages.
    """
    if not _unchanged(reader, shots):
        return None
    masks = [reader.recorded_masks[s.path, m.path][1] for s in shots for m in s.masks]
    images = [asdict(reader.entries[path]) for path in sorted({s.path for s in shots})]
    where = [str(reader.root), reader.recorded_folder, reader.memory_limit]
    return _digest(package_versions(), where, [asdict(s) for s in shots], images, masks, own)


class KeptReads:
    """The numbers one output folder keeps, and those the page being written adds.

    Without an ``output`` folder nothing is kept: everything is read.
    """

    def __init__(self, output: Path | None = None) -> None:
        self._output = output
        self._before = self._read()
        self._now: dict[str, dict] = {"follows": {}, "pictures": {}}
        self.memo = ContentMemo()  # the content digests of one page, for all it reads

    def _read(self) -> dict[str, dict]:
        """Return the file's numbers, none when it is missing or not as it was written."""
        none: dict[str, dict] = {"follows": {}, "pictures": {}}
        if self._output is None:
            return none
        path = self._output / KEPT_FILENAME
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["sha256"] == _digest(data["kept"]):
                return data["kept"]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError):
            logger.warning("Cannot use %s; the images are read", path, exc_info=True)
        return none

    def follows(
        self,
        reader: Reader,
        shot: Shot,
        own: Mapping[str, str | None],
        read: Callable[[Shot], list[ImageFollow]],
    ) -> list[ImageFollow]:
        """Return what the masks of one image follow: kept, or ``read`` now and kept.

        Nothing is kept of an image whose masks could not be compared.
        """
        key = None if self._output is None else _key(reader, [shot], own)
        kept = None if key is None else self._before["follows"].get(key)
        if kept is None:
            found = read(shot)
            if found and key is not None and _unchanged(reader, [shot]):
                self._now["follows"][key] = [
                    [f.mask_id, f.covered, [[c, *astuple(s)] for c, s in f.channels.items()]]
                    for f in found
                ]
            return found
        self._now["follows"][key] = kept
        return [
            ImageFollow(mask, shot.path, {c: Separation(*of) for c, *of in channels}, covered)
            for mask, covered, channels in kept
        ]

    def pictures(
        self,
        reader: Reader,
        shots: Sequence[Shot],
        told: Callable[[int, int, str], None],
        read: Callable[[], dict[str, Picture]],
    ) -> dict[str, Picture]:
        """Return the pictures of a whole plan: taken from the page, or ``read`` now and kept.

        They are taken only when the page still holds every one, and nothing is kept of a plan
        with a picture that could not be read. ``told`` is called for each, as when it is read.
        """
        key = None if self._output is None else _key(reader, shots, {})
        kept = self._before["pictures"].get(key) if shots else None
        if kept is not None:
            try:
                page = (self._output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
                pngs = {None: None, **page_pngs(page)}
                found = [
                    Picture(shot, pngs[png], *said)
                    for shot, (png, *said) in zip(shots, kept, strict=True)
                ]
            except (OSError, ValueError, KeyError):  # no page, or left out of it for its size
                kept = None
        if kept is None:
            found = list(read().values())
            if key is None or not all(p.png or p.reason == LEFT_OUT for p in found):
                return {p.shot.key: p for p in found}
            kept = [[p.png and hashlib.sha256(p.png).hexdigest(), *astuple(p)[2:]] for p in found]
            if not _unchanged(reader, shots):
                return {p.shot.key: p for p in found}
        else:
            for done, path in enumerate([*(s.path for s in shots), ""]):
                told(done, len(shots), path)
        self._now["pictures"][key] = kept
        return {p.shot.key: p for p in found}

    def write(self, all_images: bool) -> None:
        """Write the numbers of this page; those of images it did not compare stay.

        With ``all_images`` compared, the others are of files that changed, and go.
        """
        kept = dict(self._now)
        if not all_images:
            kept["follows"] = self._before["follows"] | kept["follows"]
        if self._output is None or kept == self._before or not versions_known():
            return
        path = self._output / KEPT_FILENAME
        try:
            text = json.dumps({"sha256": _digest(kept), "kept": kept}) + "\n"
            write_text_atomic(path, text)
        except (OSError, TypeError):  # the page is complete without it
            logger.warning("Cannot write %s", path, exc_info=True)


__all__ = ["KEPT_FILENAME", "KeptReads"]
