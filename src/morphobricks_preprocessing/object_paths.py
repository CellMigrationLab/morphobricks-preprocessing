"""Shortest paths inside the objects of a mask: one implementation for every brick (contract §16).

:func:`path_lengths` searches every object of an instance mask in one call. A path steps from a
pixel to one of its eight neighbours of the same label, so it never crosses into another object,
even one that touches. A step costs the pixel height, the pixel width or the diagonal of the two,
and a length is the sum of its steps added in path order. Two lengths are compared strictly
(``<``), with no tolerance.

The search is a repeated relaxation from the starting pixels, in NumPy: each round offers a length
to the neighbours of the pixels that the round before made nearer. The number of rounds follows
the longest path, so a long object one pixel wide is the slow case: a corridor winding through
401 x 401 pixels took 2 to 10 seconds in two measurements, and through 1,001 x 1,001 up to a
minute.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from numbers import Real

import numpy as np
from numpy.typing import ArrayLike

from .border_rule import checked_labels

_NEIGHBOURS = tuple((row, col) for row in (-1, 0, 1) for col in (-1, 0, 1) if row or col)


def checked_spacing(spacing: Sequence[float]) -> tuple[float, float]:
    """Return ``(dy, dx)``, the height and the width of a pixel, as floats.

    Raises
    ------
    ValueError
        If ``spacing`` is not two finite numbers above 0.
    """
    values = tuple(spacing) if isinstance(spacing, (Sequence, np.ndarray)) else ()
    numbers = [v for v in values if isinstance(v, Real) and not isinstance(v, (bool, np.bool_))]
    if len(values) != 2 or len(numbers) != 2:
        raise ValueError(
            f"spacing must be two numbers, (pixel height, pixel width); got {spacing!r}."
        )
    height, width = (float(value) for value in numbers)
    if not (math.isfinite(height) and math.isfinite(width) and min(height, width) > 0):
        raise ValueError(f"spacing must be two finite pixel sizes above 0; got {spacing!r}.")
    return height, width


def _checked_starts(starts: ArrayLike, mask: np.ndarray) -> np.ndarray:
    """Return ``starts`` as an array: true/false, of the mask's shape, all inside an object."""
    begin = np.asarray(starts)
    if begin.dtype != bool:
        raise ValueError(f"starts must hold true/false values; got pixel type {begin.dtype}.")
    if begin.shape != mask.shape:
        raise ValueError(f"starts has shape {begin.shape} and the mask has shape {mask.shape}.")
    outside = int(np.count_nonzero(begin & (mask == 0)))
    if outside:
        raise ValueError(
            f"{outside} starting pixel(s) lie outside every object; leave them out first "
            "(starts & (objects > 0)) if that is what you mean."
        )
    return begin


def path_lengths(
    objects: ArrayLike, starts: ArrayLike, spacing: Sequence[float] = (1.0, 1.0)
) -> np.ndarray:
    """Return the length of the shortest path inside its object from the starts to every pixel.

    Parameters
    ----------
    objects
        The instance mask ``(Y, X)``: whole-number labels, 0 the background, or true/false for
        one region. Pixels of one label form one object, in one piece or several.
    starts
        True at the starting pixels: any number per object, each inside an object.
    spacing
        ``(dy, dx)``, the height and the width of a pixel; the lengths are in their unit.
        Default: lengths in pixels.

    Returns
    -------
    numpy.ndarray
        float64, of the mask's shape: 0 at the starts, and infinite where no path leads (the
        background, an object without a start, a piece that holds none). For NaN there instead:
        ``lengths[np.isinf(lengths)] = np.nan``.

    Raises
    ------
    ValueError
        If the mask fails :func:`.border_rule.checked_labels`, ``starts`` is not true/false, has
        another shape or lies partly outside the objects, or ``spacing`` is not two finite
        numbers above 0.
    """
    mask = checked_labels(objects, "objects")
    begin = np.pad(_checked_starts(starts, mask), 1).reshape(-1)
    height, width = checked_spacing(spacing)
    stride = mask.shape[1] + 2
    # Products, not powers: a square beyond the float range is infinite, and never a step taken.
    steps = [
        (row * stride + col, math.sqrt(row * height * (row * height) + col * width * (col * width)))
        for row, col in _NEIGHBOURS
    ]
    image = np.pad(mask, 1).reshape(-1)  # eight neighbours are read without checking the edges
    lengths = np.full(image.size, np.inf)
    front = np.flatnonzero(begin)
    lengths[front] = 0.0
    # A path from an inner start leaves the starts through one with a neighbour that is not one.
    inner = np.ones(front.size, dtype=bool)
    for offset, _ in steps:
        inner &= begin[front + offset]
    _relax(image, lengths, front[~inner], steps)
    return lengths.reshape(-1, stride)[1:-1, 1:-1]


def _relax(
    image: np.ndarray, lengths: np.ndarray, front: np.ndarray, steps: list[tuple[int, float]]
) -> None:
    """Lower ``lengths`` in place, from the pixels ``front``, until no step shortens a path."""
    small = image.size <= np.iinfo(np.int32).max
    last = np.zeros(image.size, dtype=np.int32 if small else np.int64)
    while front.size:
        label = image[front]
        moved = []
        for offset, step in steps:
            target = front + offset
            inside = image[target] == label
            source, target = front[inside], target[inside]
            offered = lengths[source] + step
            shorter = offered < lengths[target]
            target = target[shorter]
            lengths[target] = offered[shorter]
            moved.append(target)
        front = np.concatenate(moved)
        places = np.arange(front.size, dtype=last.dtype)
        last[front] = places  # a pixel reached twice keeps one place: faster than np.unique
        front = front[last[front] == places]
