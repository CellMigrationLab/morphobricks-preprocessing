"""Find images cut off at the highest value of a camera with fewer bits than their files.

A 10-, 12- or 14-bit camera writes no value above 1,023, 4,095 or 16,383 into a 16-bit file, so
its saturated pixels are not at the highest value the file can hold. They show in the histogram:
the highest value of the plane is exactly one of these, and many pixels are at it, a pile, where a
stain that just ends there has as few as at the values below. The same holds for such values
multiplied to fill 16 bits (:data:`CAMERA_LIMITS`).

Provisional limits (owner decision of 24 December 2026). For the report page only: nothing is
recorded, no warning code or exit code depends on it. A Z-stack kept whole has no histogram and is
not looked at. Pure: histogram rows in, hits out, the same from all rows or one at a time.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from morphobricks_normalization.histogram import PlaneHistogram
from morphobricks_normalization.records import PlaneRecord

CAMERA_LIMITS = {1023: 1, 4095: 1, 16383: 1, 65472: 64, 65520: 16, 65532: 4}
"""The highest values of a 10-, a 12- and a 14-bit camera, and the step between two values.

The last three are the same cameras' values stretched to 16 bits: every value is then a multiple
of 64, 16 or 4."""
LEAST_PIXELS = 5
"""Pixels at the limit in one plane, at least."""
PILE = 3
"""And more than this many times the mean number at each of the :data:`BELOW` values below it."""
BELOW = 16
"""Values below the limit it is compared with."""


@dataclass(frozen=True)
class CameraLimit:
    """One channel of one image cut off at ``limit``, with the ``pixels`` that are at it."""

    path: str
    channel: str
    limit: int
    pixels: int


@dataclass(frozen=True)
class Highest:
    """The highest value of one channel of the run: where it is, and how many pixels are at it.

    ``pixels`` is None when the histogram's bins hold several values (decimal numbers).
    """

    channel: str
    value: float
    path: str
    pixels: int | None


def pile(histogram: PlaneHistogram) -> int:
    """Return the pixels of a plane piled up at a camera's limit, its highest value; else 0."""
    top = histogram.pixel_max
    if top not in CAMERA_LIMITS or not histogram.is_exact:
        return 0
    step, held = CAMERA_LIMITS[top], np.flatnonzero(histogram.counts)
    values, counts = histogram.representatives[held], histogram.counts[held]
    if (values % step).any():
        return 0
    here = int(counts[values == top].sum())  # is_exact: one value in each bin
    below = int(counts[(values >= top - BELOW * step) & (values < top)].sum())
    return here if here >= LEAST_PIXELS and here * BELOW > PILE * below else 0


class CameraLimits:
    """What the planes read so far are cut off at, and their highest value, by image and channel."""

    def __init__(self) -> None:
        self._top: dict[tuple[str, str], float] = {}
        self._pixels: dict[tuple[str, str], dict[int, int]] = {}
        self._at: dict[tuple[str, str], int | None] = {}

    def add(self, record: PlaneRecord) -> None:
        """Add one plane."""
        for channel, histogram in zip(record.channels, record.histograms, strict=True):
            if histogram.pixel_max is None:
                continue
            key, top = (record.source_relative_path, channel), histogram.pixel_max
            if top >= self._top.get(key, top):
                here = histogram.counts[histogram.representatives == top].sum()
                before = self._at.get(key, 0) if self._top.get(key) == top else 0
                known = histogram.is_exact and before is not None
                self._top[key], self._at[key] = top, before + int(here) if known else None
            if pixels := pile(histogram):
                found = self._pixels.setdefault(key, {})
                found[int(top)] = found.get(int(top), 0) + pixels

    def found(self) -> tuple[CameraLimit, ...]:
        """Return the images cut off, by path and channel: no plane of them has a higher value."""
        return tuple(
            CameraLimit(*key, limit, pixels)
            for key, by_limit in sorted(self._pixels.items())
            for limit, pixels in by_limit.items()
            if limit == self._top[key]
        )

    def highest(self) -> tuple[Highest, ...]:
        """Return the highest value of each channel, in the first image by path that has it."""
        found: dict[str, Highest] = {}
        for (path, channel), value in sorted(self._top.items()):
            if channel not in found or value > found[channel].value:
                found[channel] = Highest(channel, value, path, self._at[path, channel])
        return tuple(found[channel] for channel in sorted(found))


def camera_limits(records: Iterable[PlaneRecord]) -> tuple[CameraLimit, ...]:
    """Return the images of ``records`` cut off at a camera's limit."""
    limits = CameraLimits()
    for record in records:
        limits.add(record)
    return limits.found()


__all__ = ["CAMERA_LIMITS", "CameraLimit", "CameraLimits", "Highest", "camera_limits", "pile"]
