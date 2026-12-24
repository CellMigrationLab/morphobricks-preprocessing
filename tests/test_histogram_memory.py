"""The plan of a run's plane bounds what reading and measuring it takes, and is not far above.

A plane counted 32 bytes per pixel for its histogram, about four times what 8- and 16-bit images
use (owner, 24 December 2026: correct it). The peak (``tracemalloc``) of the run's own measure of a
file's planes (:func:`.run.rows._measure`: histogram, range check, image QC, tile means) is
compared with the plan, whole and in blocks, for the ways the planes of an image are stored.
"""

from __future__ import annotations

import gc
import tracemalloc
from types import SimpleNamespace

import numpy as np
import pytest
from morphobricks_normalization.ranges import HistogramSettings

from morphobricks_preprocessing import plane_layout, prefill_mapping
from morphobricks_preprocessing.planes import iter_xyc_planes
from morphobricks_preprocessing.run.rows import _measure
from tiff_tree import write_data
from zarr_tree import write_ngff

SIDE = 1024
DTYPES = ["uint8", "int8", "uint16", "int16", "uint32", "int32", "float32", "float64"]


def _noise(shape, dtype):
    """Noise whose range is the costly one: more values than bins, in few leading digits."""
    drawn = np.random.default_rng(0).random(shape)
    if np.dtype(dtype).kind == "f":
        return (1 + drawn * 1e-3).astype(dtype)
    return (drawn * min(np.iinfo(dtype).max, 70_000)).astype(dtype)


def _peak(path, mapping, limit, run):
    def measure():
        for plane in iter_xyc_planes(
            path, mapping, memory_limit=limit, histogram_settings=run.histogram
        ):
            kept = [_measure(plane.channel(c), run) for c in range(plane.channel_count)]
            del kept

    measure()  # imports and first-use state
    gc.collect()
    tracemalloc.start()
    try:
        measure()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def _check(path, axes, settings=None):
    """Compare the plan with the peak, whole and in blocks; return the whole plane's ratio."""
    run = SimpleNamespace(bin_count=None, histogram=settings or HistogramSettings())
    mapping, ratio = prefill_mapping(axes), None
    whole = plane_layout(path, mapping, histogram_settings=run.histogram)
    for limit in (2**30, whole.memory_estimate // 2):
        layout = plane_layout(path, mapping, memory_limit=limit, histogram_settings=run.histogram)
        if not layout.fits:
            continue
        plan = layout.block_memory_estimate if layout.in_blocks else layout.memory_estimate
        peak = _peak(path, mapping, limit, run)
        assert peak <= plan <= limit, (limit, layout)
        ratio = plan / peak if ratio is None else ratio
    return ratio


@pytest.mark.parametrize("dtype", DTYPES)
@pytest.mark.parametrize("histogram_range", ["minmax", "robust"])
def test_the_plan_bounds_the_measure_of_every_pixel_type(tmp_path, dtype, histogram_range):
    path = write_data(tmp_path / "a.tif", _noise((SIDE, SIDE), dtype), axes="YX")
    settings = HistogramSettings(histogram_range=histogram_range)
    assert _check(path, "YX", settings) < 2.4  # before: 2.6 to 3.6; normalization 6180456 uses less


ONE_STRIP = {"compression": "zlib", "rowsperstrip": SIDE}
STORED = {
    "one compressed strip": ((), ONE_STRIP),
    "compressed tiles": ((), {"compression": "zlib", "tile": (256, 256)}),
    "RGB in one compressed strip": ((3,), {**ONE_STRIP, "photometric": "rgb"}),
    "six channels in one strip": ((6,), {**ONE_STRIP, "photometric": "minisblack"}),
    "six channels in tiles": (
        (6,),
        {"compression": "zlib", "tile": (512, 512), "photometric": "minisblack"},
    ),
}


@pytest.mark.parametrize("stored", STORED)
def test_the_plan_bounds_the_decode_of_a_page_of_many_channels(tmp_path, stored):
    samples, how = STORED[stored]
    if samples:
        how = {**how, "planarconfig": "contig"}
    path = write_data(tmp_path / "a.tif", _noise((SIDE, SIDE, *samples), "uint16"), **how)
    _check(path, "YXS" if samples else "YX")


@pytest.mark.parametrize("chunks", [(1, SIDE, SIDE), (1, 256, 256), (6, 512, 512)])
def test_the_plan_bounds_the_measure_of_an_ome_zarr_plane(tmp_path, chunks):
    pytest.importorskip("zarr")
    path = tmp_path / "a.zarr"
    write_ngff(path, _noise((6, SIDE, SIDE), "uint16"), "cyx", chunks=chunks)
    _check(path, "CYX")
