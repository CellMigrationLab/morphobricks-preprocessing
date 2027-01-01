"""What the read check of a Z-stack keeps of each slice, for the report page only.

:class:`SliceSeries` takes the blocks of each slice while :mod:`.volume_check` has them, so no pixel
is read again:

- the **signal**: the brightest pixels (99.8 %) minus the middle pixel, so without the offset;
- the share of pixels at the **highest value** the file can hold and at **0** (:mod:`.zero_cut`),
  for whole numbers of up to 16 bits;
- for a film, the small copy of the **sum of all slices** at each time point, and from them how far
  the picture moves (:mod:`.image_moves`).

All come from at most :data:`SAMPLES` pixels of a slice, every n-th row and column: under 3 MB
whatever its size. Nothing is judged here. Pure: arrays in, numbers out.
"""

from __future__ import annotations

import math

import numpy as np

from .illumination import TileMeans
from .image_moves import moves
from .image_qc_sums import exact_dtype
from .zero_cut import lowest_pixels

SAMPLES = 125_000
"""Pixels looked at in a slice at most: about 250 of them are the brightest 0.2 %."""
HIGH = 99.8
"""The percentile of the brightest pixels, that of the other checks."""


class SliceSeries:
    """The values of every slice of one Z-stack, by channel, time point and slice.

    ``sizes`` are its T, Z and C lengths; ``bits`` those its files say carry data, if they do.
    """

    def __init__(
        self,
        sizes: tuple[int, int, int],
        shape: tuple[int, int],
        dtype: np.dtype,
        bits: int | None = None,
    ) -> None:
        times, slices, channels = sizes
        self.dtype, self.slices = np.dtype(dtype), slices
        self.step = max(1, math.ceil(math.sqrt(math.prod(shape) / SAMPLES)))
        self.shape = tuple(-(-side // self.step) for side in shape)
        self.counted = exact_dtype(self.dtype) and self.dtype.kind == "u"
        self.top = 2 ** min(bits or 16, 8 * self.dtype.itemsize) - 1 if self.counted else None
        self.values = np.full((3, channels, times, slices), np.nan)
        self._taken: list[np.ndarray] = []
        self._sums: dict[tuple[int, int], tuple[np.ndarray, int]] = {}
        self._copies = [[None] * times for _ in range(channels)] if times > 1 else []

    def add_block(self, y: int, x: int, pixels: np.ndarray, t: int | None, c: int | None) -> None:
        """Add a block of the slice being read, whose first pixel is at row ``y``, column ``x``."""
        rows, columns = (-start % self.step for start in (y, x))
        some = pixels[rows :: self.step, columns :: self.step]
        if self.counted:  # part by part: counting takes 8 bytes a pixel
            counts = np.bincount(some.ravel()).astype(np.uint32)
            self._taken.append(counts)
            if len(self._taken) == 2:
                short, long = sorted(self._taken, key=len)
                long[: short.size] += short
                self._taken = [long]
        else:
            self._taken.append(some.ravel())
        if self._copies:
            key, kind = (t or 0, c or 0), np.uint32 if self.counted else np.float64
            total, _ = self._sums.setdefault(key, (np.zeros(self.shape, kind), 0))
            top, left = (y + rows) // self.step, (x + columns) // self.step
            total[top : top + some.shape[0], left : left + some.shape[1]] += some

    def end_plane(self, t: int | None, z: int | None, c: int | None) -> None:
        """Keep what the slice whose blocks were added says, by its coordinates."""
        key = t or 0, c or 0
        found = self._counted(self._taken[0]) if self.counted else self._measured()
        self._taken = []
        self.values[:, key[1], key[0], z or 0] = found
        if self._copies:
            total, count = self._sums[key]
            self._sums[key] = total, count + 1
            if count + 1 == self.slices:  # the sum over Z is complete
                del self._sums[key]
                tiles = TileMeans(self.shape, total.dtype)
                tiles.add(0, 0, total)
                self._copies[key[1]][key[0]] = tiles.finish()

    def _measured(self) -> tuple[float, float, float]:
        """Return the signal of a slice whose pixels are not counted."""
        pixels = np.concatenate(self._taken)
        finite = pixels[np.isfinite(pixels)]
        if not finite.size:
            return math.nan, math.nan, math.nan
        middle, high = np.percentile(finite, (50, HIGH))
        return float(high) - float(middle), math.nan, math.nan

    def _counted(self, counts: np.ndarray) -> tuple[float, float, float]:
        """Return the signal and the two shares of a slice, from the pixels at each value."""
        below = np.cumsum(counts, dtype=np.uint32)
        pixels = int(below[-1])
        middle, high = np.searchsorted(below, (0.5 * pixels, HIGH / 100 * pixels))
        zeros, filled = lowest_pixels(counts) if counts[0] else (0, False)
        top = float(counts[self.top :].sum() / pixels)
        return float(high - middle), top, 0.0 if filled else zeros / pixels

    def result(self) -> dict:
        """Return everything as JSON data: one text of values for each time point of a channel."""
        found = {
            name: [[_row(row) for row in channel] for channel in values]
            for name, values in zip(("signal", "high", "zero"), self.values, strict=True)
        }
        return {**found, "moved": [list(moves(copies)) for copies in self._copies]}


def _row(values: np.ndarray) -> str:
    """Return the values of the slices of one time point as one short text."""
    return " ".join(f"{value:.4g}" for value in values)


def rows_of(texts: list[str]) -> np.ndarray:
    """Return the values :meth:`SliceSeries.result` wrote, by time point and slice."""
    return np.array([[float(value) for value in text.split()] for text in texts])


__all__ = ["HIGH", "SAMPLES", "SliceSeries", "rows_of"]
