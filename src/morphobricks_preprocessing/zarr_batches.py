"""Read a large OME-Zarr plane a few chunks at a time, so that it needs the memory a TIFF does.

zarr decodes every chunk of a read before it returns. A plane of many chunks is therefore read in
boxes of whole chunks, copied one after the other into the result: the values are the same.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np

from .window_memory import zarr_batch

if TYPE_CHECKING:
    import zarr

Slices = tuple[slice, slice]


def read_in_batches(read: Callable, array: zarr.Array, selection: tuple) -> np.ndarray:
    """Return ``read(array, selection)``, a large plane read a few chunks at a time."""
    axes = [d for d, chosen in enumerate(selection) if isinstance(chosen, slice)]
    boxes = _boxes(array, selection, axes)
    if len(boxes) < 2:
        return np.asarray(read(array, selection))
    out = None
    for where, box in boxes:
        part = list(selection)
        part[axes[0]], part[axes[1]] = box
        pixels = np.asarray(read(array, tuple(part)))
        if out is None:
            shape = [side.stop for side in boxes[-1][0]]
            out = np.empty(shape, pixels.dtype.newbyteorder("="))
        out[where] = pixels
    return out


def _boxes(array: zarr.Array, selection: tuple, axes: list[int]) -> list[tuple[Slices, Slices]]:
    """Split a plane into boxes of whole chunks: where each goes, and its rows and columns.

    A box holds at most :func:`.window_memory.zarr_batch` chunks: rows of chunks across the
    plane, or part of one row. None for a small plane, or anything but two slices of step 1.
    """
    if len(axes) != 2 or any(selection[d].step not in (None, 1) for d in axes):
        return []
    (y0, y1), (x0, x1) = (selection[d].indices(array.shape[d])[:2] for d in axes)
    rows, cols = (array.chunks[d] for d in axes)
    down, across = -(-y1 // rows) - y0 // rows, -(-x1 // cols) - x0 // cols
    held = zarr_batch(down * across, math.prod(array.chunks) * np.dtype(array.dtype).itemsize)
    if held >= down * across:
        return []
    return [
        ((slice(a - y0, b - y0), slice(c - x0, d - x0)), (slice(a, b), slice(c, d)))
        for a, b in _cuts(y0, y1, max(1, held // across) * rows, rows)
        for c, d in _cuts(x0, x1, min(held, across) * cols, cols)
    ]


def _cuts(start: int, stop: int, size: int, chunk: int) -> list[tuple[int, int]]:
    """Cut ``start .. stop`` every ``size`` pixels, counted from the first chunk's own start."""
    edges = range(start // chunk * chunk, stop, size)
    return [(max(edge, start), min(edge + size, stop)) for edge in edges]
