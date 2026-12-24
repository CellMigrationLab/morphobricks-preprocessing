"""The working memory of the image QC sums is counted in the block and plane estimates.

The band buffer is sized from the block (``min(64, rows) + reach`` rows, not always the full
band), the finite scan of a float block holds a mask, and ``planes.plane_layout`` adds the QC
term to the estimate of a whole plane and of a block (contract §19).
"""

import gc
import tracemalloc

import numpy as np
import pytest
import tifffile
from morphobricks_normalization.histogram import estimate_histogram_memory

from morphobricks_preprocessing import plane_binning, prefill_mapping
from morphobricks_preprocessing.image_qc import PlaneQc, qc_memory
from morphobricks_preprocessing.image_qc_seams import seam_memory
from morphobricks_preprocessing.plane_binning import Binning
from morphobricks_preprocessing.planes import plane_layout

SHAPES = [
    (8, 4096, np.uint16),
    (64, 2048, np.uint16),
    (200, 300, np.float32),
    (16, 1000, np.float64),
    (3000, 20, np.uint16),
    (5, 7, np.uint8),
    (1, 1, np.uint8),
    (300, 2048, np.uint16),
    (17, 33, np.uint16),
    (40, 5, np.float32),
]


def peak_of_add(pixels):
    """Return the peak of extra memory (bytes) while one block is added to the QC sums."""
    qc = PlaneQc(pixels.shape, pixels.dtype)
    gc.collect()
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        tracemalloc.reset_peak()
        qc.add(0, 0, pixels)
        return tracemalloc.get_traced_memory()[1] - before
    finally:
        tracemalloc.stop()


@pytest.mark.parametrize(("rows", "cols", "dtype"), SHAPES)
def test_the_qc_estimate_bounds_the_measured_peak_of_a_block(rows, cols, dtype):
    pixels = (np.random.default_rng(0).random((rows, cols)) * 1000).astype(dtype)
    floating = np.dtype(dtype).kind == "f"
    assert peak_of_add(pixels) <= qc_memory(rows, cols, floating)


def test_a_short_block_does_not_allocate_the_full_band():
    # 8 rows of 4096: the buffer holds 8 + 16 rows, not 64 + 16.
    pixels = np.random.default_rng(1).integers(0, 1000, (8, 4096)).astype(np.uint16)
    assert peak_of_add(pixels) < 80 * 4096 * 8


def test_the_estimate_counts_the_finite_mask_of_float_blocks_only():
    assert qc_memory(512, 512, True) - qc_memory(512, 512, False) == 512 * 512


def test_a_block_over_the_band_height_adds_only_its_strips():
    # The band buffer is full at 64 + 16 rows; taller blocks add the strips, not more band.
    assert qc_memory(10_000, 1000, False) - qc_memory(64, 1000, False) == 2 * 8 * 16 * (10_000 - 64)


def test_binning_adds_the_qc_term_to_the_histogram_memory_unless_the_plane_is_only_read():
    dtype = np.dtype(np.uint16)
    histogram = estimate_histogram_memory(0, dtype, range_check=True) + 12 * 300 * 200
    assert Binning().memory(300, 200, dtype) == histogram + qc_memory(300, 200, False)
    seams = seam_memory(300, 200, 5000, 2)
    assert (
        Binning().memory(300, 200, dtype, plane_cols=5000)
        == histogram + qc_memory(300, 200, False) + seams
    )
    assert Binning(histogram=False).memory(300, 200, dtype) == 0


LIMIT = {np.uint16: 10_000_000, np.float32: 20_000_000}


@pytest.mark.parametrize("dtype", LIMIT)
def test_the_plane_and_block_estimates_include_the_qc_term(tmp_path, dtype, monkeypatch):
    path = tmp_path / "plane.tif"
    tifffile.imwrite(path, np.zeros((600, 800), dtype), photometric="minisblack")
    mapping = prefill_mapping("YX")
    floating = np.dtype(dtype).kind == "f"
    with_qc = [plane_layout(path, mapping, memory_limit=limit) for limit in (2**30, LIMIT[dtype])]
    monkeypatch.setattr(plane_binning, "qc_memory", lambda rows, cols, floating: 0)
    monkeypatch.setattr(plane_binning, "seam_memory", lambda rows, cols, plane, size: 0)
    without = [plane_layout(path, mapping, memory_limit=limit) for limit in (2**30, LIMIT[dtype])]
    whole, blocks = with_qc
    assert not whole.in_blocks and blocks.in_blocks and blocks.block_shape is not None
    assert whole.memory_estimate - without[0].memory_estimate == qc_memory(600, 800, floating)
    # The QC term takes memory from the block: it is shorter than without the term, and fits.
    assert blocks.block_shape[0] < without[1].block_shape[0]
    assert blocks.block_memory_estimate <= LIMIT[dtype]
    rows, cols = blocks.block_shape
    with_seams = qc_memory(rows, cols, floating) + seam_memory(
        rows, cols, 800, blocks.dtype.itemsize
    )
    assert blocks.block_memory_estimate >= with_seams


@pytest.mark.parametrize(
    ("shape", "block", "dtype"),
    [
        ((200, 3000), (7, 500), np.uint16),
        ((90, 4000), (1, 4000), np.uint8),
        ((300, 300), (40, 3), np.uint16),
        ((120, 2000), (33, 700), np.float32),
        ((64, 64), (16, 16), np.int16),
        ((128, 20000), (64, 100), np.uint16),  # the rows kept: most of the estimate
    ],
)
def test_the_estimate_bounds_the_peak_of_the_blocks_of_a_plane_with_their_seams(
    shape, block, dtype
):
    # Everything the plane's QC holds (the rows and columns kept around the blocks included)
    # and makes while a block is added stays within the block's estimate.
    pixels = (np.random.default_rng(2).random(shape) * 1000).astype(dtype)
    rows, cols = block
    floating = np.dtype(dtype).kind == "f"
    excess = np.zeros(1, np.int64)  # made before tracing: the worst peak over its estimate
    gc.collect()
    tracemalloc.start()
    try:
        base = tracemalloc.get_traced_memory()[0]
        qc = PlaneQc(pixels.shape, pixels.dtype)
        for y in range(0, shape[0], rows):
            for x in range(0, shape[1], cols):
                part = pixels[y : y + rows, x : x + cols]
                tracemalloc.reset_peak()
                qc.add(y, x, part)
                estimate = qc_memory(*part.shape, floating) + seam_memory(
                    *part.shape, shape[1], pixels.itemsize
                )
                excess[0] = max(excess[0], tracemalloc.get_traced_memory()[1] - base - estimate)
    finally:
        tracemalloc.stop()
    assert excess[0] <= 0


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.int32, np.float32])
@pytest.mark.parametrize("block", [(7, 200), (1, 600), (40, 30), (120, 300)])
def test_the_estimate_bounds_the_peak_of_transposed_blocks(block, dtype):
    # A file whose X comes before Y gives blocks that are not contiguous in memory: what is
    # copied to add one stays within the estimate too (issue #393).
    pixels = np.asfortranarray((np.random.default_rng(3).random((120, 600)) * 200).astype(dtype))
    rows, cols = block
    gc.collect()
    tracemalloc.start()
    try:
        base = tracemalloc.get_traced_memory()[0]
        qc, worst = PlaneQc(pixels.shape, pixels.dtype), 0.0
        for y in range(0, 120, rows):
            for x in range(0, 600, cols):
                part = pixels[y : y + rows, x : x + cols]
                tracemalloc.reset_peak()
                qc.add(y, x, part)
                estimate = qc_memory(*part.shape, np.dtype(dtype).kind == "f") + seam_memory(
                    *part.shape, 600, pixels.itemsize
                )
                worst = max(worst, (tracemalloc.get_traced_memory()[1] - base) / estimate)
    finally:
        tracemalloc.stop()
    assert worst <= 1
