"""What a masks folder shows of a mask type when it is declared: its folder and its first mask.

``declare-masks`` and :func:`.dataset_masks.register_masks` look here before the run does, so that
a misspelt type or a wrong representation is said at once. At most the first mask of a type is
opened, so nothing found does not say that the masks are valid: the run and the mask step check
every mask.
"""

from __future__ import annotations

import os
import zlib
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import tifffile

from .mask_rules import SHOWN_VALUES, binary_dtype, binary_values_broken
from .masks.header import first_series, open_tiff, reading_header
from .planes import DEFAULT_MEMORY_LIMIT


def first_mask(folder: Path, mask_type: str) -> Path | None:
    """Return the first TIFF of ``folder/mask_type``, else the first one ending with the type."""
    for start, ending in ((folder / mask_type, ""), (folder, f"_{mask_type}")):
        for parent, folders, files in os.walk(start):
            folders.sort()
            for name in sorted(files):
                path = Path(parent, name)
                tiff = path.suffix.lower() in (".tif", ".tiff") and not name.startswith(".")
                if tiff and path.stem.endswith(ending):
                    return path
    return None


def missing_type_text(masks_folder: str | os.PathLike, mask_type: str) -> str | None:
    """Return that the masks folder holds no such mask type, naming its folders; None if it does.

    Only names are read. A mask type is a folder of the masks folder or the ending of a mask's
    name (:func:`first_mask`).
    """
    folder = Path(masks_folder)
    if not folder.is_dir():
        return f"The masks folder {folder} does not exist or is not a folder."
    if (folder / mask_type).is_dir() or first_mask(folder, mask_type) is not None:
        return None
    names = sorted(p.name for p in folder.iterdir() if p.is_dir() and not p.name.startswith("."))
    there = f"The folders there are: {', '.join(names)}." if names else "It holds no folder."
    return f"There is no folder {mask_type!r} in the masks folder {folder}. {there}"


def not_whole_numbers(
    masks_folder: str | os.PathLike, types: Iterable[str]
) -> tuple[tuple[str, str], ...]:
    """Return ``(file, pixel type)`` of each type whose first TIFF mask is not whole numbers (#863).

    A run refuses such masks (``mask_pixel_type``). Only the header of the first mask of each type
    is read, so nothing returned does not say that the masks are valid; a mask that cannot be read
    is left to the run, which names its fault.
    """
    found = _first_masks(masks_folder, types, _not_whole)
    return tuple((shown, dtype) for _, shown, dtype in found)


def _not_whole(mask: tifffile.TiffFile, shown: str) -> str | None:
    dtype = first_series(mask, shown).dtype
    return None if dtype is None or dtype.kind in "uib" else str(dtype)


def _first_masks(
    masks_folder: str | os.PathLike,
    types: Iterable[str],
    fault: Callable[[tifffile.TiffFile, str], str | None],
) -> tuple[tuple[str, str, str], ...]:
    """Return ``(type, file, fault)`` of each type whose first TIFF mask has that fault.

    A type without a TIFF mask, or whose first mask cannot be read, is left out.
    """
    folder = Path(masks_folder)
    found = []
    for name in types:
        first = first_mask(folder, name)
        if first is None:
            continue
        shown = first.relative_to(folder).as_posix()
        try:
            with reading_header(shown), open_tiff(first, shown) as tif:
                text = fault(tif, shown)
        except (OSError, ValueError, zlib.error):
            continue
        if text is not None:
            found.append((name, shown, text))
    return tuple(found)


def not_binary(
    masks_folder: str | os.PathLike, types: Iterable[str]
) -> tuple[tuple[str, str, str], ...]:
    """Return ``(type, file, values)`` of each type whose first TIFF mask cannot be ``binary``.

    The rule is the mask step's (:func:`.mask_rules.binary_values_broken`), on the first plane of
    the first mask only. A plane larger than the default memory limit, or one that cannot be read,
    is left to the mask step, which reads every mask.
    """
    return _first_masks(masks_folder, types, _several_values)


def _several_values(mask: tifffile.TiffFile, shown: str) -> str | None:
    page = first_series(mask, shown).keyframe
    if page.nbytes > DEFAULT_MEMORY_LIMIT or not binary_dtype(page.dtype):
        return None
    values = [int(v) for v in np.unique(page.asarray()) if v != 0]
    if not binary_values_broken(values):
        return None
    more = ", ..." if len(values) > SHOWN_VALUES else ""
    return ", ".join(map(str, values[:SHOWN_VALUES])) + more


__all__ = ["first_mask", "missing_type_text", "not_binary", "not_whole_numbers"]
