"""What measuring a plane costs in working memory beyond its pixels (audit I2, contract §19).

The histogram's temporary arrays, the finished histograms of the plane's channels and the
image QC sums (:func:`.image_qc.qc_memory`) of the same pass. The layouts of :mod:`.planes` add
it to the memory estimate of a whole plane and of a block, so a plane is read in blocks
exactly when the whole measurement would not fit the memory limit.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from morphobricks_normalization.dtypes import default_bin_count
from morphobricks_normalization.histogram import estimate_histogram_memory
from morphobricks_normalization.ranges import HistogramSettings

from .image_qc import qc_memory
from .image_qc_seams import seam_memory

HISTOGRAM_BYTES = {1: 8, 2: 8, 4: 34, 8: 46}
"""Peak bytes per pixel of :func:`histogram_with_range_check`'s arrays, by the pixel type's size.

Measured with ``tracemalloc`` (normalization 0.12.1, both histogram ranges, values chosen to be
costly; ``tests/test_histogram_memory.py``): at most 8.0 for 8 and 16 bits, 28.1 for 32-bit
integers, 33.1 for float32 and 45.2 for 64 bits, beside the fixed tables. A signed or transposed
plane is also copied, at most twice (:meth:`Binning.memory`). The normalization brick's own
estimate counts 32 to 84."""


@dataclass(frozen=True)
class Binning:
    """What a plane's histogram and QC metrics cost in memory (nothing when only read).

    Attributes
    ----------
    bin_count
        Histogram bins; the pixel type's default if None.
    settings
        The histogram range of the run.
    histogram
        False when the plane is only read (a mask, a preview): no histogram, no QC.
    """

    bin_count: int | None = None
    settings: HistogramSettings | None = None
    histogram: bool = True

    def memory(self, rows: int, cols: int, dtype: np.dtype, plane_cols: int | None = None) -> int:
        """Temporary memory of measuring ``rows`` x ``cols`` pixels (none when only read).

        Parameters
        ----------
        rows, cols
            The part measured, as stored (the QC sums work on it as stored).
        dtype
            Its pixel type.
        plane_cols
            For a block of a plane read in blocks: the plane's stored columns. The QC sums
            then also keep the rows and columns around the block that the pairs and the
            Laplacian across its edges need (:func:`.image_qc_seams.seam_memory`).
        """
        if not self.histogram:
            return 0
        qc = qc_memory(rows, cols, dtype.kind == "f")
        if plane_cols is not None:
            qc += seam_memory(rows, cols, plane_cols, dtype.itemsize)
        # No pixel: only the tables. 8 and 16 bits always fill one of every value (the default).
        bins = self.bin_count if dtype.itemsize > 2 else None
        tables = estimate_histogram_memory(0, dtype, bins, settings=self.settings, range_check=True)
        per_pixel = HISTOGRAM_BYTES[dtype.itemsize] + 2 * dtype.itemsize
        return tables + per_pixel * rows * cols + qc

    def finished(self, dtype: np.dtype, channels: int) -> int:
        """Memory of the finished histograms of an XYC plane's channels.

        Kept until the plane's row is made: for every channel, the bin counts and the three
        arrays per bin the image QC made from them (limits and representatives), and one more
        while they are made (measured).
        """
        if not self.histogram:
            return 0
        bins = default_bin_count(dtype) if self.bin_count is None else self.bin_count
        return channels * 5 * 8 * bins
