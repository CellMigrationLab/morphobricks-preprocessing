"""Image QC metrics of one channel of one plane, measured in the histogram pass (contract §19).

The metrics describe how a plane looks, not how bright it is: the share of the plane above
its Otsu threshold, the histogram's entropy, focus (normalized variance, Tenengrad,
Laplacian variance, local focus on a grid of tiles), the correlation of each pixel with its
neighbours 1, 4 and 16 pixels away, and how much the tile means vary. Every ratio metric is
divided by the plane's mean or its square, so it does not change when the intensities are
multiplied by a constant (an 8-bit, 16-bit or float copy of one image gives the same value);
the raw intensities stay in the histogram table. Nothing is normalised before measuring.

Scale-free only under pure multiplication: a pedestal or background offset ``I -> a*I + b``
changes the mean, so it changes every metric divided by it (``normalized_variance``,
``tenengrad``, ``laplacian_variance``, ``local_focus_*``, ``tile_mean_cv``); the correlations,
the Otsu shares and the entropy are unchanged by it. ``tenengrad`` is, up to the plane's edge
pixels, ``normalized_variance * (1 - rho_2)`` with ``rho_2`` the lag-2 Pearson correlation, so
it adds no independent evidence of focus. ``otsu_separation`` of unimodal noise is ``2/pi``,
so it does not tell an empty field from dense content; ``correlation_1`` (about 0 on camera
noise, high with structure) does. ``local_focus_p10`` is content coverage in a sparse field,
not focus. ``tenengrad`` uses central differences (not the Sobel operator) and the correlations
are Pearson correlations of pixel pairs (not CellProfiler's Haralick correlation). Contract §19.

:class:`PlaneQc` takes the plane's blocks as the histogram reads them (no extra read) and
:meth:`PlaneQc.finish` adds the histogram metrics once the histogram is known. Every metric
is built from sums over the plane: each block adds its own (:mod:`.image_qc_sums`) and the
neighbour pairs and Laplacian centres across its edges (:mod:`.image_qc_seams`), so a plane read
in blocks gives the whole plane's values, whatever the blocks and so the memory limit (owner
decision Q4 of 16 December 2026): the same bytes for a pixel type of at most 16 bits, whose sums
are exact. A plane held whole is one block. The metrics are flags for review, never a reason to
exclude an image.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, fields

import numpy as np
from morphobricks_normalization.histogram import PlaneHistogram

from .image_qc_moments import CoMoments, Moments
from .image_qc_seams import Seams
from .image_qc_sums import (
    BAND_ROWS,
    BlockSums,
    Window,
    bin_dot,
    exact_dtype,
    sum_of,
    valid_window,
)

QC_VERSION = "2"
"""Version of the metric definitions; a change recomputes every row (contract §19)."""
LAGS = (1, 4, 16)
"""Neighbour distances (pixels) of the ``correlation_<lag>`` metrics."""
TILE_GRID = 8
"""The tiles of the local focus and tile mean metrics: an 8 x 8 grid over the plane."""
ENTROPY_BINS = 64
"""Equal bins over the plane's own range for the entropy."""
OFFSETS = (
    *((0, lag) for lag in sorted({1, 2, *LAGS})),
    *((lag, 0) for lag in sorted({1, 2, *LAGS})),
    (1, 1),
    (1, -1),
)
"""Every neighbour offset ``(dy, dx)`` a pair sum is taken at (correlations, gradients and
the Laplacian)."""
PAIR_KEYS = tuple(key for key in OFFSETS if 0 in key)
"""The offsets along one axis whose pair sums the plane keeps (correlations and gradients)."""
REACH = max(dy + (dx > 0) for dy, dx in OFFSETS)
"""Rows below a band of the sweep that the offsets reach (:mod:`.image_qc_sums`)."""
MEASURED, NON_FINITE, NO_FINITE = "measured", "non_finite_pixels", "no_finite_pixels"
"""The values of ``qc_status``."""
CONSTANT, NO_PAIRS, NO_VARIANCE = "constant_plane", "no_pairs", "no_variance"
NON_POSITIVE_MEAN, TOO_SMALL = "non_positive_mean", "plane_too_small"
REASONS = frozenset(
    {NO_FINITE, NON_FINITE, CONSTANT, NO_PAIRS, NO_VARIANCE, NON_POSITIVE_MEAN, TOO_SMALL}
)
"""Why a metric is blank (``blank_reasons``): the status's two blanking causes, a plane of one
value (no Otsu split), no pixel pair at the lag, a constant side of the pairs, a mean that is
not positive (the ratio metrics) and a plane too small for the metric (a side under 3 pixels
for the gradient and the Laplacian, under 16 for the tile metrics)."""


OVERHEAD = 16 * 2**10
"""Python objects of one block's sums (dictionaries, windows, moments), whatever its size."""


def qc_memory(rows: int, cols: int, floating: bool) -> int:
    """Return an upper bound of the working memory the QC sums of one block hold, in bytes.

    Besides the block itself (counted with the pixels): a fixed ``OVERHEAD`` of Python objects,
    the sweep's float64 band buffer of ``min(BAND_ROWS, rows) + REACH`` rows, the column sums of
    each band and their temporaries, the float64 copies of the thin strips and wrapped columns of
    the window and pair sums (two operands, at most ``REACH`` rows or columns wide), NumPy's
    casting buffers (two operands of up to 8192 float64: ``numpy.getbufsize``, never more than the
    block) and, for a float block, the boolean mask of the finite scan (one byte per pixel). The
    terms are added, though some are freed
    before others are made (measured with ``tracemalloc``, ``tests/test_image_qc_memory.py``).

    Parameters
    ----------
    rows, cols
        The block's (Y, X) shape.
    floating
        Whether its pixel type is a float type (the finite scan runs).
    """
    band = (min(BAND_ROWS, rows) + REACH) * cols * 8
    columns = 4 * cols * 8
    strips = 2 * 8 * REACH * (rows + cols)
    casting = 2 * 8 * min(np.getbufsize(), rows * cols)
    return OVERHEAD + band + columns + strips + casting + (rows * cols if floating else 0)


def qc_settings() -> dict:
    """Return the fixed settings of the metrics, as the manifest records them."""
    return {
        "qc_version": QC_VERSION,
        "correlation_lags": list(LAGS),
        "tile_grid": [TILE_GRID, TILE_GRID],
        "entropy_bins": ENTROPY_BINS,
    }


@dataclass(frozen=True)
class ImageQc:
    """The QC metrics of one channel of one plane; None where a metric is undefined.

    Attributes
    ----------
    status
        ``measured``; ``non_finite_pixels`` (a float plane with NaN or infinite pixels: the
        pixel metrics are left blank, the histogram metrics use the finite pixels); or
        ``no_finite_pixels`` (every metric blank).
    reasons
        ``(metric, reason)`` for every blank metric, in table order; the reasons are those
        of :data:`REASONS`.
    """

    status: str
    reasons: tuple[tuple[str, str], ...] = ()
    otsu_threshold: float | None = None
    otsu_separation: float | None = None
    foreground_fraction: float | None = None
    entropy: float | None = None
    normalized_variance: float | None = None
    tenengrad: float | None = None
    laplacian_variance: float | None = None
    correlation_1: float | None = None
    correlation_4: float | None = None
    correlation_16: float | None = None
    local_focus_median: float | None = None
    local_focus_p10: float | None = None
    tile_mean_cv: float | None = None


METRICS = tuple(f.name for f in fields(ImageQc) if f.name not in ("status", "reasons"))
"""The metric columns, in table order."""
HISTOGRAM_METRICS = ("otsu_threshold", "otsu_separation", "foreground_fraction", "entropy")
"""The metrics of the histogram; the others are measured from the pixels."""
PIXEL_METRICS = tuple(name for name in METRICS if name not in HISTOGRAM_METRICS)
RATIO_METRICS = tuple(name for name in PIXEL_METRICS if not name.startswith("correlation"))
"""The pixel metrics divided by the mean or its square: blank when the mean is not positive."""


class PlaneQc:
    """Accumulates the QC sums of one plane, block by block.

    The blocks must come in raster order (bands of rows from the top, each band from the
    left), as the plane readers give them; a plane held whole is one block. The sums of the
    blocks and of the pairs and Laplacian centres across their edges (:mod:`.image_qc_seams`)
    are those of the whole plane, so the metrics do not depend on the blocks: for a pixel type
    of at most 16 bits they are exact, and a plane read whole or in any blocks gives the same
    bytes (contract §19).

    Parameters
    ----------
    shape
        (Y, X) shape of the whole plane.
    dtype
        Its pixel type.
    transposed
        True when the blocks are read along X (the stored rows are the plane's columns): they
        come as bands of columns from the left, each from the top, and are summed turned
        back, in the stored orientation.
    """

    def __init__(self, shape: tuple[int, int], dtype: np.dtype, transposed: bool = False) -> None:
        self.shape = (int(shape[0]), int(shape[1]))
        self.dtype = np.dtype(dtype)
        self.floating = self.dtype.kind == "f"
        self.exact = exact_dtype(self.dtype)
        self.transposed = transposed
        self.work = self.shape[::-1] if transposed else self.shape
        self.non_finite = False
        self.seen = 0
        self.blocks = 0
        self.ref: float | int | None = None
        self.seams: Seams | None = None
        self.pixels: list | None = None  # n, sum, sum of squares, relative to ``ref``
        self.laplacian: list | None = None  # n, sum, sum of squares of the Laplacian
        self.pairs: dict[tuple[int, int], list | None] = dict.fromkeys(PAIR_KEYS)
        # Each tile's count, sum and sum of squares, about ``ref``: whole numbers in int64 when
        # they cannot overflow it (a tile of under 2**30 pixels), else Python integers.
        tile = -(-self.shape[0] // TILE_GRID) * -(-self.shape[1] // TILE_GRID)
        kind = (np.int64 if tile < 2**30 else object) if self.exact else np.float64
        self.tiles = np.zeros((TILE_GRID, TILE_GRID, 3), kind)
        self.edges = tuple(
            tuple((i * side) // TILE_GRID for i in range(TILE_GRID + 1)) for side in self.work
        )
        self.steps = tuple(max(1, side // 16) for side in self.shape)
        self.sample = np.zeros(
            tuple(-(-side // step) for side, step in zip(self.shape, self.steps, strict=True)),
            self.dtype,
        )

    def add(self, y: int, x: int, pixels: np.ndarray) -> None:
        """Add one block whose first pixel is at plane row ``y`` and column ``x``.

        Raises
        ------
        ValueError
            If the block is not the next one in raster order.
        """
        self.seen += pixels.size
        if self.non_finite or pixels.size == 0:
            return
        if self.floating and not np.isfinite(pixels).all():
            self.non_finite = True  # the pixel metrics stay blank (contract §19)
            return
        self._sample(y, x, pixels)
        if self.transposed:
            y, x, pixels = x, y, pixels.T
        self.blocks += 1
        # A constant near the mean keeps the sums small (well conditioned); any value works.
        sample = pixels[:: max(1, pixels.shape[0] // 16), :: max(1, pixels.shape[1] // 16)]
        mean = float(sample.mean())
        # Whole numbers keep the integer sums exact; a float plane is centred on its mean, which
        # a rounded one would miss for data in [0, 1).
        offset = mean if self.floating else round(mean)
        if self.ref is None:
            self.ref = offset
        shift = offset - self.ref
        bands = self._tile_rows(y, pixels.shape[0])
        sums = BlockSums(pixels, offset, OFFSETS, [top for _, top in bands])
        found = (pixels.size, sums.total, sums.total_sq)
        self.pixels = _plus(self.pixels, _shifted(found, shift))
        for key in PAIR_KEYS:
            n, pair = _pair_sums(sums, *key)
            self.pairs[key] = _plus(self.pairs[key], _pair_shifted((n, *pair), shift))
        self.laplacian = _plus(self.laplacian, _laplacian(sums))
        self._add_tiles([i for i, _ in bands], x, sums, shift)
        if pixels.shape != self.work:
            if self.seams is None:
                self.seams = Seams(self.work, self.dtype, self.ref, self.exact, PAIR_KEYS)
            pairs, centres = self.seams.add(y, x, pixels)
            for key, pair in pairs.items():
                self.pairs[key] = _plus(self.pairs[key], pair)
            if centres[0]:
                self.laplacian = _plus(self.laplacian, centres)

    def _sample(self, y: int, x: int, pixels: np.ndarray) -> None:
        """Keep the block's pixels of the plane's sample grid (every ``side // 16``-th pixel)."""
        (sy, sx), first = self.steps, ((-y) % self.steps[0], (-x) % self.steps[1])
        part = pixels[first[0] :: sy, first[1] :: sx]
        if part.size:
            row, col = (y + first[0]) // sy, (x + first[1]) // sx
            self.sample[row : row + part.shape[0], col : col + part.shape[1]] = part

    def _offset(self) -> float | int:
        """Return the constant the plane's sums are taken about: the block's, if held whole."""
        if self.blocks == 1:
            return self.ref
        mean = float(self.sample.mean())
        return mean if self.floating else round(mean)

    def _tile_rows(self, y: int, height: int) -> list[tuple[int, int]]:
        """Return each tile row a block of ``height`` rows at ``y`` meets, with its top in it."""
        rows = self.edges[0]
        return [
            (i, max(rows[i], y) - y)
            for i in range(TILE_GRID)
            if max(rows[i], y) < min(rows[i + 1], y + height)
        ]

    def _add_tiles(self, tile_rows: list[int], x: int, sums: BlockSums, shift: float) -> None:
        """Add the block's part of each tile of the grid, from the column sums of its bands."""
        width, cols = sums.shape[1], self.edges[1]
        for i, (top, bottom, column, column_sq) in zip(tile_rows, sums.bands, strict=True):
            for j in range(TILE_GRID):
                left, right = max(cols[j], x), min(cols[j + 1], x + width)
                if left >= right:
                    continue
                part = slice(left - x, right - x)
                found = (
                    (bottom - top) * (right - left),
                    sum_of(column[part], self.exact),
                    sum_of(column_sq[part], self.exact),
                )
                self.tiles[i, j] += _shifted(found, shift)

    def finish(self, histogram: PlaneHistogram) -> ImageQc:
        """Return the metrics, with those of the plane's ``histogram`` (its finite pixels).

        Parameters
        ----------
        histogram
            The channel plane's histogram from the same pass.

        Returns
        -------
        ImageQc

        Raises
        ------
        ValueError
            If the blocks added do not hold every pixel of the plane once.
        """
        if self.seen != self.shape[0] * self.shape[1]:
            raise ValueError(f"the QC pass saw {self.seen} pixels of a {self.shape} plane")
        if histogram.is_empty:
            return ImageQc(NO_FINITE, reasons=tuple((name, NO_FINITE) for name in METRICS))
        found = histogram_metrics(histogram)
        why = {name: CONSTANT for name in HISTOGRAM_METRICS if found[name] is None}
        if self.non_finite:
            why.update(dict.fromkeys(PIXEL_METRICS, NON_FINITE))
            return ImageQc(NON_FINITE, **found, reasons=_in_order(why))
        pixel, blank = self._pixel_metrics()
        return ImageQc(MEASURED, **found, **pixel, reasons=_in_order({**why, **blank}))

    def _pair(self, dy: int, dx: int, offset: float, move: float) -> CoMoments:
        """Return the co-moments of the plane's pairs at ``(dy, dx)`` (plane orientation)."""
        sums = self.pairs[(dx, dy) if self.transposed else (dy, dx)]
        if sums is None or sums[0] == 0:
            return CoMoments()
        n, *rest = _pair_shifted(sums, move)
        return CoMoments.of_sums(n, offset, tuple(float(value) for value in rest))

    def _gradient(self, dy: int, dx: int, move: float) -> tuple[float, int]:
        """Return the sum of squared differences at ``(dy, dx)`` and their number."""
        sums = self.pairs[(dx, dy) if self.transposed else (dy, dx)]
        if sums is None or sums[0] == 0:
            return 0.0, 0
        n, _, _, saa, sbb, sab = _pair_shifted(sums, move)
        if self.exact:
            return float(saa + sbb - 2 * sab), n
        return 0.0 + (saa + sbb - 2.0 * sab), n

    def _tile(self, i: int, j: int, offset: float, move: float) -> Moments:
        sums = self.tiles[j, i] if self.transposed else self.tiles[i, j]
        if self.exact:
            sums = [int(value) for value in sums]
        n, s1, s2 = _shifted([int(sums[0]), *sums[1:]], move)
        if n == 0:
            return Moments()
        return Moments.of_sums(n, offset, float(s1), float(s2))

    def _pixel_metrics(self) -> tuple[dict[str, float | None], dict[str, str]]:
        """Return the metrics of the pixel pass, and why each undefined one is."""
        offset = self._offset()
        move = self.ref - offset  # from sums about ``ref`` to sums about ``offset``
        n, s1, s2 = _shifted(self.pixels, move)
        moments = Moments.of_sums(n, offset, float(s1), float(s2))
        mean = moments.mean
        found: dict[str, float | None] = {name: None for name in PIXEL_METRICS}
        why: dict[str, str] = {}
        for lag in LAGS:
            pairs = [self._pair(0, lag, offset, move), self._pair(lag, 0, offset, move)]
            name = f"correlation_{lag}"
            found[name] = _mean_of(pairs[0].correlation, pairs[1].correlation)
            if found[name] is None:
                why[name] = NO_PAIRS if min(p.n for p in pairs) == 0 else NO_VARIANCE
        if moments.n == 0 or mean <= 0.0:  # the ratio metrics need a positive mean
            why.update(dict.fromkeys(RATIO_METRICS, NON_POSITIVE_MEAN))
            return found, why
        square = mean * mean
        (sx, nx), (sy, ny) = self._gradient(0, 2, move), self._gradient(2, 0, move)
        found["normalized_variance"] = moments.variance / square
        if nx and ny:
            found["tenengrad"] = (sx / (4.0 * nx) + sy / (4.0 * ny)) / square
        if self.laplacian is not None and self.laplacian[0]:
            count, total, total_sq = self.laplacian
            laplacian = Moments.of_sums(count, 0.0, float(total), float(total_sq))
            found["laplacian_variance"] = laplacian.variance / square
        if min(self.shape) >= 2 * TILE_GRID:
            tiles = [
                self._tile(i, j, offset, move) for i in range(TILE_GRID) for j in range(TILE_GRID)
            ]
            focus = np.array([tile.variance for tile in tiles]) / square
            found["local_focus_median"] = float(np.quantile(focus, 0.5))
            found["local_focus_p10"] = float(np.quantile(focus, 0.1))
            means = np.array([tile.mean for tile in tiles])
            if means.mean() > 0.0:
                found["tile_mean_cv"] = float(means.std() / means.mean())
        small = min(self.shape) < 2 * TILE_GRID
        for name in RATIO_METRICS:
            if found[name] is None:  # only tile_mean_cv has another cause: a tile mean of 0
                why[name] = TOO_SMALL if small or name != "tile_mean_cv" else NON_POSITIVE_MEAN
        return found, why


def _plus(found: list | None, more: Sequence) -> list:
    """Return the sums ``found`` with ``more`` added (``more`` itself for the first)."""
    if found is None:
        return list(more)
    return [a + b for a, b in zip(found, more, strict=True)]


def _shifted(sums: Sequence, shift: float) -> tuple:
    """Return ``n``, the sum and the sum of squares of values ``v`` as those of ``v + shift``."""
    n, s1, s2 = sums
    if shift == 0:
        return tuple(sums)
    return n, s1 + n * shift, s2 + 2 * shift * s1 + n * shift * shift


def _pair_shifted(sums: Sequence, shift: float) -> tuple:
    """Return the pair sums of ``(a, b)`` as those of ``(a + shift, b + shift)``."""
    n, sa, sb, saa, sbb, sab = sums
    if shift == 0:
        return tuple(sums)
    nss = n * shift * shift
    return (
        n,
        sa + n * shift,
        sb + n * shift,
        saa + 2 * shift * sa + nss,
        sbb + 2 * shift * sb + nss,
        sab + shift * (sa + sb) + nss,
    )


def _in_order(why: dict[str, str]) -> tuple[tuple[str, str], ...]:
    """Return the reasons as ``(metric, reason)`` pairs in table order."""
    return tuple((name, why[name]) for name in METRICS if name in why)


def _mean_of(a: float | None, b: float | None) -> float | None:
    """Return the mean of the two directions' values, or None when either is undefined."""
    return None if a is None or b is None else (a + b) / 2.0


def _pair_sums(sums: BlockSums, dy: int, dx: int) -> tuple[int, tuple[float, ...]]:
    """Return the number of pairs at ``(dy, dx)`` and the sums of a, b, a², b² and ab."""
    window = valid_window(sums.shape, dy, dx)
    if window.size == 0:
        return 0, (0 if sums.exact else 0.0,) * 5
    partner = window.shifted(dy, dx)
    return window.size, (
        sums.window_sum(window),
        sums.window_sum(partner),
        sums.window_sum(window, squared=True),
        sums.window_sum(partner, squared=True),
        sums.pair_sum(window, dy, dx),
    )


def _laplacian(sums: BlockSums) -> tuple[int, float | int, float | int]:
    """Return the count, sum and sum of squares of the Laplacian over the block's inner pixels.

    ``L = up + down + left + right - 4 centre``, expanded into window sums and pair sums
    (its coefficients add up to 0, so the block's offset cancels). Whole numbers for an exact
    pixel type.
    """
    height, width = sums.shape
    centre = Window(1, height - 1, 1, width - 1)
    if centre.size == 0:
        return (0, 0, 0) if sums.exact else (0, 0.0, 0.0)
    up, down = centre.shifted(-1, 0), centre.shifted(1, 0)
    left, right = centre.shifted(0, -1), centre.shifted(0, 1)
    side = [up, down, left, right]
    total = sum(sums.window_sum(w) for w in side) - 4 * sums.window_sum(centre)
    square = sum(sums.window_sum(w, squared=True) for w in side)
    square += 16 * sums.window_sum(centre, squared=True)
    neighbours = (
        (up, 2, 0),  # up x down
        (left, 0, 2),  # left x right
        (up, 1, -1),  # up x left
        (up, 1, 1),  # up x right
        (left, 1, 1),  # left x down
        (right, 1, -1),  # right x down
    )
    square += 2 * sum(sums.pair_sum(w, dy, dx) for w, dy, dx in neighbours)
    with_centre = ((up, 1, 0), (centre, 1, 0), (left, 0, 1), (centre, 0, 1))
    square -= 8 * sum(sums.pair_sum(w, dy, dx) for w, dy, dx in with_centre)
    return centre.size, total, square


def histogram_metrics(histogram: PlaneHistogram) -> dict[str, float | None]:
    """Return the Otsu threshold, its separation, the foreground fraction and the entropy.

    From the bins of a histogram with finite pixels: each bin stands for its pixels at its
    representative value, and each tail of a robust-range histogram for its pixels at the
    tail's mean (exact for integer histograms with one bin per value, the default for 8- and
    16-bit images).

    Parameters
    ----------
    histogram
        A plane's histogram with at least one finite pixel.

    Returns
    -------
    dict
        ``otsu_threshold`` (the value of the highest bin of the lower class),
        ``otsu_separation`` (between-class variance over total variance, 0 to 1),
        ``foreground_fraction`` (pixels above the threshold over finite pixels; the three
        are None for a plane of one value) and ``entropy`` (bits, over
        :data:`ENTROPY_BINS` equal bins from the plane's minimum to its maximum).
    """
    values = np.concatenate(
        ([histogram.underflow.mean], histogram.representatives, [histogram.overflow.mean])
    )
    counts = np.concatenate(
        ([histogram.underflow.count], histogram.counts, [histogram.overflow.count])
    ).astype(np.float64)
    keep = counts > 0
    values, counts = values[keep], counts[keep]
    total = counts.sum()
    found = dict.fromkeys(("otsu_threshold", "otsu_separation", "foreground_fraction"))
    found["entropy"] = _entropy(values, counts, histogram)
    if len(values) < 2:
        return found
    centred = values - bin_dot(counts, values) / total
    weight = np.cumsum(counts)[:-1] / total
    moment = np.cumsum(counts * centred)[:-1] / total
    between = moment * moment / (weight * (1.0 - weight))
    best = int(np.argmax(between))
    variance = bin_dot(counts, centred * centred) / total
    found["otsu_threshold"] = float(values[best])
    found["otsu_separation"] = min(1.0, float(between[best]) / variance)
    found["foreground_fraction"] = float(1.0 - weight[best])
    return found


def _entropy(values: np.ndarray, counts: np.ndarray, histogram: PlaneHistogram) -> float:
    """Return the Shannon entropy (bits) of the counts in equal bins over the plane's range."""
    low, high = float(histogram.pixel_min), float(histogram.pixel_max)
    if high <= low:
        return 0.0
    index = np.floor((values - low) / (high - low) * ENTROPY_BINS).astype(np.int64)
    coarse = np.bincount(np.clip(index, 0, ENTROPY_BINS - 1), counts, ENTROPY_BINS)
    share = coarse[coarse > 0] / coarse.sum()
    return float(-np.sum(share * np.log2(share))) + 0.0
