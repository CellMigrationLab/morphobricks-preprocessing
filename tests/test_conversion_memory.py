"""A named-axis copy is written within its plan: planes only read (``measure=False``).

The peak of writing the copy, with :mod:`tracemalloc`, against ``PlaneLayout.memory_estimate``
or, in blocks, ``block_memory_estimate``: for one strip and for large tiles, two planes each, so
that a plane still held while the next is read would show. An OME-Zarr copy also holds the chunks
that wait for their pixels. Projections keep their own check.
"""

import gc
import tracemalloc

import numpy as np
import pytest

from morphobricks_preprocessing import plane_layout, prefill_mapping
from morphobricks_preprocessing.copy_axes import copy_layout
from morphobricks_preprocessing.metadata import inspect_image
from morphobricks_preprocessing.ome_tiff_copy import write_named_copy
from morphobricks_preprocessing.ome_zarr_copy import can_write, write_named_zarr
from morphobricks_preprocessing.zarr_chunks import CHUNK_SIDE
from tiff_tree import write_data

SIDE = 1536
GIB = 2**30
HOW = {
    "zlib, one strip": {"compression": "zlib", "rowsperstrip": SIDE},
    "LZW, one strip": {"compression": "lzw", "rowsperstrip": SIDE},
    "zstd, one strip": {"compression": "zstd", "rowsperstrip": SIDE},
    "zlib, large tiles": {"compression": "zlib", "tile": (768, 768)},
    "zstd, large tiles": {"compression": "zstd", "tile": (768, 768)},
    "uncompressed, large tiles": {"tile": (768, 768)},
}
WRITE = {"ome-tiff": write_named_copy}
if can_write():  # with zarr 3
    WRITE["ome-zarr"] = write_named_zarr
# An OME-Zarr chunk is compressed once its pixels have arrived: at most one row of chunks waits,
# beside two chunks as one is compressed. Nothing waits for an OME-TIFF.
WAITING = {"ome-zarr": SIDE * CHUNK_SIDE + 2 * CHUNK_SIDE**2, "ome-tiff": 0}


def peak(write, path, target, mapping, limit):
    meta = inspect_image(path)
    layout, dtype = copy_layout(meta, mapping), np.dtype(meta.dtype)
    gc.collect()
    tracemalloc.start()
    try:
        write(path, target, layout, mapping, dtype=dtype, memory_limit=limit)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


@pytest.mark.parametrize("dtype", ["uint8", "uint16", "uint32", "float32"])
@pytest.mark.parametrize("how", list(HOW))
def test_a_copy_is_written_within_its_plan(how, dtype, tmp_path):
    data = np.random.default_rng(0).integers(0, 250, (2, SIDE, SIDE)).astype(dtype)
    path = write_data(tmp_path / "a.tif", data, axes="ZYX", photometric="minisblack", **HOW[how])
    small = write_data(tmp_path / "s.tif", data[:, :64, :64], axes="ZYX")
    mapping = prefill_mapping("ZYX")
    whole = plane_layout(path, mapping, memory_limit=GIB, measure=False)
    tightest = plane_layout(path, mapping, memory_limit=1, measure=False).min_memory_estimate
    assert whole.memory_estimate < plane_layout(path, mapping).memory_estimate
    for store, write in WRITE.items():
        peak(write, small, tmp_path / f"warm-{store}", mapping, GIB)  # imports, first-use state
        for limit in {whole.memory_estimate, tightest}:
            layout = plane_layout(path, mapping, memory_limit=limit, measure=False)
            plan = layout.block_memory_estimate if layout.in_blocks else layout.memory_estimate
            used = peak(write, path, tmp_path / f"{store}-{limit}", mapping, limit)
            assert used <= plan + WAITING[store] * data.itemsize, (store, layout)
            assert plan <= limit


def test_a_jpeg_2000_plane_counts_its_decoder(tmp_path):
    # OpenJPEG's 32-bit samples are native memory, which tracemalloc does not see.
    data = np.random.default_rng(0).integers(0, 250, (256, 256), dtype=np.uint8)
    plans = [
        plane_layout(
            write_data(tmp_path / f"{name}.tif", data, axes="YX", compression=name),
            prefill_mapping("YX"),
            measure=False,
        )
        for name in ("jpeg2000", "zstd")
    ]
    stored = max(plan.encoded_nbytes for plan in plans)
    assert plans[0].memory_estimate - plans[1].memory_estimate >= 4 * data.size - stored
