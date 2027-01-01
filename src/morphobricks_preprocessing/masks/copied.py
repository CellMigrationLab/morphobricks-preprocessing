"""A mask of the masks folder and its copy in the image bank are one mask (contract §17).

The copy (:mod:`..image_bank`) records the file it was made from. While that file is unchanged,
or gone, the copy is used. Once the file changed, the file is used: the next run copies it again.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path

from ..fingerprint import Fingerprint
from ..manifest_versions import CONTENT_KEY
from ..source_content import current_content
from .model import FOLDER, OME_ZARR, MaskFile

TRUE_FALSE = "true_false"
"""The key, in the record of a copy, of a mask whose 1 and 0 are true and false."""


def copied_from(label: Path) -> Mapping | None:
    """Return the record of the file a label image was copied from; None for any other."""
    try:
        attributes = json.loads((label / "zarr.json").read_text(encoding="utf-8"))["attributes"]
        return attributes["morphobricks"]["mask"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _made_from(made: Mapping, file: Path) -> bool:
    """Return whether a copy with the record ``made`` is of the file as it is now."""
    now = Fingerprint.of(file)
    if now == Fingerprint.recorded(made):
        return True
    # The same file may have been copied to another disk, with another time.
    return now.size == made["size"] and current_content(file) == made[CONTENT_KEY]


def counted_once(files: Iterable[MaskFile], folder: Path | None, root: Path) -> list[MaskFile]:
    """Return the masks, of a file and its copy in the image bank only the one to use."""
    files = list(files)
    labels = {(f.image, f.mask_type): f for f in files if f.source == OME_ZARR}
    left = set()
    for mask in files:
        label = labels.get((mask.image, mask.mask_type))
        if mask.source == FOLDER and label is not None:
            if (made := copied_from(root / label.path)) is not None:
                left.add(mask if _made_from(made, folder / mask.path) else label)
    return [f for f in files if f not in left]


__all__ = ["TRUE_FALSE", "copied_from", "counted_once"]
