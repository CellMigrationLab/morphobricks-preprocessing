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
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path

from .._io import write_text_atomic
from ..mask_image_sums import SUMS_VERSION, ImageSums
from ..masks import MaskInventory
from ..versions import row_versions, versions_known

logger = logging.getLogger(__name__)

RECORDS_FOLDER = ".mask_scan"
"""The folder of the records in the output folder, one per image."""


class MaskRecords:
    """The records of one output folder, for one inventory and its thresholds."""

    def __init__(self, output: Path, masks: MaskInventory, thresholds: Mapping[str, float]) -> None:
        self._folder = output / RECORDS_FOLDER
        self._masks, self._thresholds = masks, dict(thresholds)
        self._used: set[str] = set()
        self.reused = 0  # the images whose kept sums were used

    def find(self, image: str, masks: Mapping[str, tuple]) -> ImageSums | None:
        """Return the image's kept sums when its record is of these ``masks``, else None."""
        path = self._path(image)
        self._used.add(path.name)
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["sha256"] != _digest(record) or record["key"] != self._key(image, masks):
                return None
            sums = ImageSums.from_dict(image, record["sums"])
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError):
            logger.warning("Cannot use the mask record %s; its image is read", path, exc_info=True)
            return None
        self.reused += 1
        return sums

    def keep(self, image: str, masks: Mapping[str, tuple], sums: ImageSums) -> None:
        """Write the record of an image just read; the scan goes on when it cannot be written."""
        if not versions_known():
            return
        record = {"key": self._key(image, masks), "sums": sums.to_dict()}
        record["sha256"] = _digest(record)
        try:
            self._folder.mkdir(exist_ok=True)
            write_text_atomic(self._path(image), json.dumps(record, sort_keys=True) + "\n")
        except OSError:
            logger.warning("Cannot keep the mask counts of %s", image, exc_info=True)

    def remove_others(self) -> None:
        """Remove the records of images this scan did not have, once its report is written."""
        for path in self._folder.glob("*.json"):
            if path.name not in self._used:
                path.unlink(missing_ok=True)

    def _path(self, image: str) -> Path:
        return self._folder / f"{hashlib.sha256(image.encode('utf-8')).hexdigest()[:32]}.json"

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


def _digest(record: Mapping) -> str:
    """Return the SHA-256 of a record's key and sums."""
    content = {name: record[name] for name in ("key", "sums")}
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode("utf-8")).hexdigest()
