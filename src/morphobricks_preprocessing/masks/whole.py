"""Read a whole mask plane within a memory limit, or refuse it before any pixel (#359, #671).

:func:`.read.read_mask_plane` bounds only what is read *beside* a plane its file keeps with others.
The callers that hold the plane itself (``RunInputs.read_mask`` and ``read_objects``, the mask
conversion, the notebook's mask evidence) count all of it here, from the header, when the user
gave a memory limit. Without one a mask is read whatever its size, as before (owner decision of
23 December 2026); a default limit may come later, when every brick can pass its own.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from ..planes import DEFAULT_MEMORY_LIMIT
from .binary import labelling_bytes
from .labels import check_labels
from .layout import _wanted_plane, _yx
from .model import MaskFile
from .parts import MaskMemoryError
from .read import OpenMask, open_mask

__all__ = [
    "RAISE",
    "conversion_memory",
    "limit_beside",
    "open_within",
    "read_plane_within",
    "refuse_conversion_over",
    "whole_plane_memory",
]

PARTS = "read it in parts with read_mask_window, which holds only the window it is asked for"
"""What else a caller of ``RunInputs`` can do about a refused plane."""

RAISE = "Raise memory_limit"
"""How a refusal here names the limit: its Python argument."""


def _size(n: int, *, up: bool) -> str:
    """Return a size with two decimals, rounded up or down: a need never reads as its limit."""
    if n < 1024:
        return f"{n} bytes"
    power = min(3, (n.bit_length() - 1) // 10)
    hundredths = n * 100 / 1024**power
    shown = math.ceil(hundredths) if up else math.floor(hundredths)
    return f"{shown / 100:.2f} {('KiB', 'MiB', 'GiB')[power - 1]}"


def whole_plane_memory(mask: MaskFile, masks_folder: Path | None, experiment_root: Path) -> int:
    """Return an upper bound of what reading one plane of a mask holds, in bytes.

    From its header only: the plane, the encoded and decoded pieces it is made from, the planes
    its file keeps together with it, and the header itself (:meth:`.read.OpenMask.read_memory`).
    """
    with open_mask(mask, masks_folder, experiment_root) as opened:
        return opened.read_memory()


def conversion_memory(mask: MaskFile, *, objects: bool) -> int:
    """Return an upper bound of what a mask conversion holds beside the reading of a plane.

    From the mask's recorded shape and type: every plane as stored and, for a mask of several,
    the copy that joins them; then, with ``objects``, the ``int32`` labels, the copy re-read to
    check them and one plane's labelling (:func:`.binary.labelling_bytes`); without, the sorted
    copy that finds the classes, or one class mask and its re-read copy.
    """
    stored, shape = np.dtype(mask.dtype), _yx(mask.axes, mask.shape)
    pixels, plane = math.prod(mask.shape), math.prod(shape)
    source = pixels * stored.itemsize
    joining = 2 * source if pixels > plane else 0
    if not objects:
        return source + max(joining, pixels * (stored.itemsize + 3))
    return source + max(joining, 8 * pixels + 4 * plane + labelling_bytes(shape, stored))


def limit_beside(memory_limit: int | None) -> int:
    """Return the limit of what is read beside a plane: the given one, else the default (#71)."""
    return DEFAULT_MEMORY_LIMIT if memory_limit is None else memory_limit


@contextmanager
def open_within(
    mask: MaskFile,
    masks_folder: Path | None,
    experiment_root: Path,
    memory_limit: int | None,
    *,
    held: int = 0,
    beside: int = 0,
    advice: str = PARTS,
) -> Iterator[OpenMask]:
    """Open a mask to read one plane of it whole, or refuse it before any pixel is read.

    Parameters
    ----------
    mask, masks_folder, experiment_root
        As :func:`.read.read_mask`.
    memory_limit
        The most memory the read, or what the caller makes of the plane, may hold, in bytes;
        None (none given) refuses no mask for its size.
    held
        What the caller holds at once after the read, the plane included: the larger of it and
        the read's own memory (:func:`whole_plane_memory`) counts.
    beside
        What the caller holds while it reads and after, besides (a conversion's other planes).
    advice
        What to do other than raising the limit, as the end of a sentence.

    Raises
    ------
    MaskMemoryError
        When that is more than ``memory_limit``.
    """
    with open_mask(mask, masks_folder, experiment_root) as opened:
        need = max(opened.read_memory(), held) + beside
        if memory_limit is not None and need > memory_limit:
            raise MaskMemoryError(
                f"Reading the mask {mask.path} whole needs about {_size(need, up=True)} of "
                f"memory, over the limit of {_size(memory_limit, up=False)}; no pixel was read. "
                f"{RAISE}, or {advice}."
            )
        yield opened


def refuse_conversion_over(
    memory_limit: int | None, mask: MaskFile, folder: Path | None, root: Path, *, objects: bool
) -> None:
    """Refuse a mask conversion that would hold more than a given limit, from the header (#671).

    Raises
    ------
    MaskMemoryError
        When it would; no pixel was read and nothing is written.
    """
    beside = conversion_memory(mask, objects=objects)
    advice = "convert the mask in another program and add the result as a new mask type"
    with open_within(mask, folder, root, memory_limit, beside=beside, advice=advice):
        pass


def read_plane_within(
    mask: MaskFile,
    masks_folder: Path | None,
    experiment_root: Path,
    memory_limit: int | None,
    *,
    z: int | None = None,
    t: int | None = None,
    advice: str = PARTS,
) -> np.ndarray:
    """Read one plane as :func:`.read.read_mask` does, all of it within a given ``memory_limit``.

    With None, only the planes its file keeps together with it are bounded, by the default limit.

    Raises
    ------
    MaskMemoryError
        As :func:`open_within`.
    ValueError
        As :func:`.read.read_mask`.
    """
    wanted = _wanted_plane(mask, z, t)
    with open_within(mask, masks_folder, experiment_root, memory_limit, advice=advice) as opened:
        plane = opened.read(wanted, limit_beside(memory_limit))
    check_labels(plane, f"the mask {mask.path}")
    return plane
