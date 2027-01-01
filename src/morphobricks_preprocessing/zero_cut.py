"""Find images whose weak signal is cut off at 0, from their recorded histograms.

Detectors and programs that write no value below 0 turn every weaker pixel into exactly 0. Many
pixels are then at 0, and many just above it. Zeros that a program filled in (outside a mask,
around a stitched or turned image) are told apart by the empty step above them: the background of
the image lies higher (:data:`.image_check_limits.ZERO_FILLED`).

For the report page only: nothing is recorded, no warning code or exit code depends on it. A
Z-stack kept whole has no histogram, and in decimal numbers or a histogram with several values per
bin the pixels at 0 cannot be counted: these are not judged. Pure: histogram rows in, hits out.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from morphobricks_normalization.histogram import PlaneHistogram
from morphobricks_normalization.records import PlaneRecord

from .image_check_limits import ZERO_FILLED, ZERO_SHARE


@dataclass(frozen=True)
class ZeroCut:
    """One channel of one image with the ``share`` of its pixels at exactly 0.

    ``filled``: a program filled them in, as far as the histogram tells.
    """

    path: str
    channel: str
    share: float
    filled: bool


def zeros(histogram: PlaneHistogram) -> tuple[int, bool]:
    """Return the pixels of a plane at exactly 0, its lowest value, and whether filled in."""
    if histogram.pixel_min != 0 or not histogram.is_exact:
        return 0, False
    return lowest_pixels(histogram.counts)  # is_exact: one value in each bin


def lowest_pixels(counts: np.ndarray) -> tuple[int, bool]:
    """Return the pixels at the lowest value counted, and whether nearly none is just above it."""
    held = np.flatnonzero(counts)
    here = int(counts[held[0]])
    above = int(counts[held[1]]) if held.size > 1 else 0
    return here, above < ZERO_FILLED * here


class ZeroCuts:
    """The pixels at 0 of the planes read so far, by image and channel."""

    def __init__(self) -> None:
        self._counts: dict[tuple[str, str], list[int]] = {}

    def add(self, record: PlaneRecord) -> None:
        """Add one plane."""
        for channel, histogram in zip(record.channels, record.histograms, strict=True):
            count = self._counts.setdefault((record.source_relative_path, channel), [0, 0, 0])
            here, filled = zeros(histogram)
            count[filled] += here
            count[2] += histogram.valid_pixel_count

    def found(self) -> tuple[ZeroCut, ...]:
        """Return the image channels with many pixels at 0, by path and channel."""
        cuts = []
        for key, (cut, filled, every) in sorted(self._counts.items()):
            if cut and cut >= ZERO_SHARE * every:
                cuts.append(ZeroCut(*key, cut / every, False))
            elif filled and filled >= ZERO_SHARE * every:
                cuts.append(ZeroCut(*key, filled / every, True))
        return tuple(cuts)


__all__ = ["ZeroCut", "ZeroCuts", "lowest_pixels", "zeros"]
