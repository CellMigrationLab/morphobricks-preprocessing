"""Where a mask's planes are: its axes as stored, and the index of one plane (contract §15).

Moved from ``masks.py`` (PP-5).
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping

import numpy as np
import tifffile

from .model import _YX, MaskFile


def _tiff_axes(series: tifffile.TiffPageSeries) -> tuple[str, tuple[int, ...]]:
    """Return the axes and shape of a TIFF mask's series, as ``tifffile`` gives them.

    One exception: a series without Y or X stored in one 2D page, for example a 1D array
    written with ``tifffile``'s default metadata (``{"shape": [N]}``, axes ``X``), is that
    page: ``YX`` with the page's shape, one row of N pixels. The page's rows and columns are
    the TIFF's own (as for any plain 2D page, decision D-d), so nothing is guessed; any other
    series without Y or X keeps its axes and is refused.
    """
    axes, shape = str(series.axes), tuple(int(n) for n in series.shape)
    if "Y" in axes and "X" in axes:
        return axes, shape
    page = series.keyframe
    if len(series.pages) == 1 and page.axes == "YX" and math.prod(page.shape) == math.prod(shape):
        return "YX", tuple(int(n) for n in page.shape)
    return axes, shape


def _plane_index(
    axes: str, shape: tuple[int, ...], wanted: Mapping[str, int | None]
) -> tuple[int | slice, ...]:
    """Return the index of the plane at ``wanted`` Z and T: whole Y and X, 0 on other axes.

    Y and X are kept whatever their length, so a mask one pixel high (or wide) stays 2D;
    every other length-1 axis is dropped (index 0). The header check (:func:`_mask_header`,
    :func:`_known_axes`) has already refused any other axis longer than 1.
    """
    index: list[int | slice] = []
    for a, n in zip(axes, shape, strict=True):
        if a in _YX:
            index.append(slice(None))
        elif a in wanted and n > 1:
            index.append(wanted.get(a) or 0)
        else:
            index.append(0 if n == 1 else slice(None))
    return tuple(index)


def _stated_axes(axes: str, shape: tuple[int, ...], roles: str) -> str:
    """Return a TIFF series' axes with the stated ``roles`` in place of the header's letters.

    ``roles`` gives one role per axis kept by the header (length-1 axes other than Y and X
    left out, as :func:`.header._mask_header` keeps them); every other axis becomes ``-``.
    """
    given = iter(roles)
    return "".join(
        next(given) if n != 1 or a in _YX else "-" for a, n in zip(axes, shape, strict=True)
    )


def _yx(axes: str, shape: tuple[int, ...]) -> tuple[int, int]:
    return shape[axes.index("Y")], shape[axes.index("X")]


def _wanted_plane(mask: MaskFile, z: int | None, t: int | None) -> dict[str, int | None]:
    """Return the plane's ``{"Z": z, "T": t}`` after checking it is one of the mask's.

    Each index is required when the mask has that axis (``mask.axes``), and may only be None
    or 0 otherwise: a mask's planes are never guessed (issue #36).

    Raises
    ------
    ValueError
        If the mask's axes are not confirmed (empty ``mask.axes``: its inventory's
        ``mask_not_2d``), or ``z`` or ``t`` is not a whole number (``bool`` and floats
        included, #477), or is missing or outside the mask.
    """
    if not mask.axes:  # an inventory's mask_not_2d: never read as one plane (#478)
        raise ValueError(
            f"the mask {mask.path} (header axes {mask.header_axes or 'unknown'}): its axes are "
            "not confirmed, so its planes are not known; state them for its mask type (for "
            f"example --mask-axes {mask.mask_type or 'Cells'}=TYX)"
        )
    wanted = {"Z": z, "T": t}
    for axis, index in wanted.items():
        if index is not None and (
            isinstance(index, bool | np.bool_) or not isinstance(index, numbers.Integral)
        ):
            raise ValueError(
                f"the mask {mask.path}: {axis.lower()}={index!r} is not a whole number; give "
                "the plane's index as an integer"
            )
        length = mask.planes[axis]
        if index is None and length > 1:
            raise ValueError(
                f"the mask {mask.path} has {length} planes along {axis}; say which one to read"
            )
        if index is not None and not 0 <= index < length:
            raise ValueError(f"the mask {mask.path} has no plane {axis}={index}")
    return wanted


def _stated(mask: MaskFile) -> str | None:
    """Return the stated roles of a plain-stack TIFF mask's axes, or None for its header's own.

    A mask whose axes were stated (a plain stack) is read by those roles, as stored.
    """
    return mask.axes if mask.header_axes and mask.header_axes != mask.axes else None


def check_recorded(mask: MaskFile, axes: str, shape: tuple[int, ...]) -> None:
    """Refuse a mask whose stored axes or shape are no longer those its header gave.

    ``axes`` and ``shape`` are the file's now. A stack that lost its end can open as one 2-D
    image (``tifffile`` falls back to its first page), so without this check its first slice
    would be returned for every slice. Length-1 axes other than Y and X never count.

    Raises
    ------
    ValueError
        Naming the mask, and what it held and holds.
    """
    if not mask.axes:  # its planes are not known: refused by :func:`_wanted_plane`
        return
    now = _long_axes(axes, shape)
    recorded = _long_axes(mask.header_axes or mask.axes, mask.shape)
    if now != recorded:
        raise ValueError(
            f"the mask {mask.path} is damaged or was changed: it now holds {_sized(now)}, not "
            f"the {_sized(recorded)} it held when it was checked, so none of its planes is "
            "read. Copy or save it again, then run preprocessing and the mask step again"
        )


def _long_axes(axes: str, shape: tuple[int, ...]) -> list[tuple[str, int]]:
    """Return the axes and lengths a mask's header keeps: Y, X and every axis longer than 1."""
    return [(a, int(n)) for a, n in zip(axes, shape, strict=True) if n != 1 or a in _YX]


def _sized(axes: list[tuple[str, int]]) -> str:
    return f"{' x '.join(str(n) for _, n in axes)} pixels ({''.join(a for a, _ in axes)})"
