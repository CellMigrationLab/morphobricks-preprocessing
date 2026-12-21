"""What a stopped or killed Cellpose run left in a mask type's folder: reported, never deleted.

Split from :mod:`.segmentation_handoff` (#760):

- :func:`stray_temporaries`: the hidden ``.<name>.tif.<random>.tmp`` files of a killed write
  (a time-lapse is staged plane by plane, for up to an hour);
- :func:`left_over_lines`: the messages the notebook shows after a batch, for those and for
  :func:`.segmentation_handoff.stray_backups` (copies of earlier masks).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .planes import format_bytes
from .segmentation_handoff import stray_backups
from .segmentation_record import check_mask_type

_TEMPORARY = re.compile(r"\..+\.tiff?\..+\.tmp", re.IGNORECASE)
"""A hidden mask being written: ``.<name>.tif.<random>.tmp`` (:func:`.segmentation_handoff.
write_mask`)."""


def stray_temporaries(masks_root: str | os.PathLike, mask_type: str) -> tuple[Path, ...]:
    """Return the hidden ``.<name>.tif.<random>.tmp`` files left in the type's folder (#760).

    A process killed while a mask was being written leaves its unfinished file; the masks step
    skips dot-files and the image is segmented again, but the file stays. They are only
    reported, never deleted: a writer that is still running has one too.
    """
    check_mask_type(mask_type)
    folder = Path(masks_root, mask_type)
    if not folder.is_dir():
        return ()
    return tuple(sorted(p for p in folder.rglob(".*.tmp") if _TEMPORARY.fullmatch(p.name)))


def left_over(masks_root: str | os.PathLike, mask_type: str) -> tuple[Path, ...]:
    """Return the copies of earlier masks, then the unfinished masks, in the type's folder."""
    return (*stray_backups(masks_root, mask_type), *stray_temporaries(masks_root, mask_type))


def left_over_lines(masks_root: str | os.PathLike, mask_type: str) -> tuple[str, ...]:
    """Return one warning per kind of left-over file found, naming each (unfinished: its size)."""
    lines = []
    if backups := stray_backups(masks_root, mask_type):
        names = ", ".join(p.name for p in backups)
        lines.append(f"Copies of earlier masks left by a stopped run: {names}")
    if temporaries := stray_temporaries(masks_root, mask_type):
        names = ", ".join(f"{p.name} ({_size(p)})" for p in temporaries)
        lines.append(
            "Unfinished masks left by a stopped run (delete them once no run is writing): " + names
        )
    return tuple(lines)


def _size(path: Path) -> str:
    """Return the size of ``path`` for a message, or ``"gone"`` (its writer finished meanwhile)."""
    try:
        return format_bytes(path.stat().st_size)
    except OSError:
        return "gone"


__all__ = ["left_over", "left_over_lines", "stray_temporaries"]
