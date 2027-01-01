"""How far the picture of a film moves from its first time point, from the small copies of a run.

Each time point is the ``GRID`` x ``GRID`` tile means of its plane (:mod:`.illumination`; of
a Z-stack: of the sum of its slices), so no pixel is read again. Two are laid on each other where
their correlation is highest, by up to half a side each way. All are compared with the first one;
where it no longer looks alike (:data:`ALIKE`), with the last one that did. A stage that drifts, a
sample that slides and cells that all go one way look the same here. Pure.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

import numpy as np
from scipy import ndimage

from .illumination import GRID

ALIKE = 0.5
"""Two time points under this correlation do not show the same things well enough to compare."""
SMOOTH = GRID / 8
"""The slow part of a picture, taken off it: uneven light stays where it is when a sample moves."""
_WINDOW = np.outer(*(np.hanning(GRID + 2)[1:-1],) * 2)


def _prepared(tiles: np.ndarray | None) -> np.ndarray | None:
    """Return the spectrum of a time point, of length 1; None where it shows nothing."""
    if tiles is None:
        return None
    grid = tiles.astype(float)
    grid = np.sqrt(np.maximum(grid - np.percentile(grid, 1), 0))
    grid -= ndimage.gaussian_filter(grid, SMOOTH, mode="nearest")
    grid = (grid - grid.mean()) * _WINDOW
    size = math.sqrt(float((grid**2).sum()))
    return np.fft.rfft2(grid / size, (2 * GRID, 2 * GRID)) if size > 0 else None


def _peak(values: np.ndarray, at: int) -> float:
    """Return the place of the top near ``at``, between the points, by a parabola through three."""
    if not 0 < at < len(values) - 1:
        return float(at)
    before, top, after = values[at - 1 : at + 2]
    bend = before - 2 * top + after
    return at + (0.5 * float((before - after) / bend) if bend else 0.0)


def _shift(first: np.ndarray, second: np.ndarray) -> tuple[np.ndarray, float]:
    """Return the shift from ``first`` to ``second`` in tiles, and their correlation there."""
    found = np.fft.fftshift(np.fft.irfft2(np.conj(first) * second, (2 * GRID, 2 * GRID)))
    half = GRID // 2
    near = found[GRID - half : GRID + half + 1, GRID - half : GRID + half + 1]
    y, x = np.unravel_index(int(near.argmax()), near.shape)
    place = _peak(near[:, x], y) - half, _peak(near[y], x) - half
    return np.array(place), float(near[y, x])


def moves(copies: Iterable[np.ndarray | None]) -> tuple[float | None, ...]:
    """Return how far each time point lies from the first one, as a share of the image's side.

    None for a time point that is empty or too unlike the others.
    """
    found: list[float | None] = []
    start = last = None  # each a spectrum and its place
    for tiles in copies:
        now = _prepared(tiles)
        if now is None:
            found.append(None)
            continue
        if start is None:
            start = last = now, np.zeros(2)
        shift, alike = _shift(start[0], now)
        if alike < ALIKE and last is not start:
            start = last
            shift, alike = _shift(start[0], now)
        if alike < ALIKE:
            found.append(None)
            continue
        last = now, start[1] + shift
        found.append(round(float(np.hypot(*last[1])) / GRID, 4))
    return tuple(found)


def farthest(found: Iterable[float | None]) -> float | None:
    """Return the largest distance of a film; None when most of its time points have none."""
    every = list(found)
    known = [value for value in every if value is not None]
    return max(known) if len(known) > 1 and 2 * len(known) >= len(every) else None


__all__ = ["ALIKE", "farthest", "moves"]
