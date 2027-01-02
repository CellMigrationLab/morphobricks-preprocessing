"""Moments and co-moments of the image QC metrics (contract §19).

A count, means and centred sums of squares and products, made from the plane's sums about an
offset (:meth:`Moments.of_sums`, :meth:`CoMoments.of_sums`). :mod:`.image_qc` adds the sums of a
plane's blocks first and makes the moments once, so they do not depend on the blocks.
:func:`robust_spread` is the spread of the metrics of several images (:mod:`.image_unlike`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from morphobricks_normalization.normalization import NORMAL_CONSISTENCY


@dataclass(frozen=True)
class Moments:
    """Count, mean and centred sum of squares (``M2``) of a set of values."""

    n: int = 0
    mean: float = 0.0
    m2: float = 0.0

    @classmethod
    def of_sums(cls, n: int, offset: float, total: float, total_sq: float) -> Moments:
        """Return the moments of ``n`` values given the sums of ``value - offset`` and squares."""
        if n == 0:
            return cls()
        shift = total / n
        return cls(n, offset + shift, max(0.0, total_sq - total * shift))

    @property
    def variance(self) -> float | None:
        """Population variance, or None for no values."""
        return None if self.n == 0 else self.m2 / self.n


@dataclass(frozen=True)
class CoMoments:
    """Count, means and centred sums of squares and products of paired values ``(a, b)``."""

    n: int = 0
    mean_a: float = 0.0
    mean_b: float = 0.0
    caa: float = 0.0
    cbb: float = 0.0
    cab: float = 0.0

    @classmethod
    def of_sums(
        cls, n: int, offset: float, sums: tuple[float, float, float, float, float]
    ) -> CoMoments:
        """Return the co-moments from the sums of ``a``, ``b``, ``a²``, ``b²`` and ``ab``.

        The values are offset by ``offset`` (the same constant for ``a`` and ``b``).
        """
        if n == 0:
            return cls()
        sa, sb, saa, sbb, sab = sums
        return cls(
            n,
            offset + sa / n,
            offset + sb / n,
            max(0.0, saa - sa * sa / n),
            max(0.0, sbb - sb * sb / n),
            sab - sa * sb / n,
        )

    @property
    def correlation(self) -> float | None:
        """Pearson correlation of ``a`` and ``b``; None without pairs or when either is constant."""
        if self.n == 0 or self.caa <= 0.0 or self.cbb <= 0.0:
            return None
        return max(-1.0, min(1.0, self.cab / math.sqrt(self.caa * self.cbb)))


def robust_spread(values: np.ndarray) -> np.ndarray:
    """Return the median absolute deviation of each column, as a normal curve's SD; NaN left out."""
    return NORMAL_CONSISTENCY * np.nanmedian(np.abs(values - np.nanmedian(values, 0)), axis=0)
