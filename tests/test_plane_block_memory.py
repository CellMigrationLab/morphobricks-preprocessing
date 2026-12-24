"""A plane that is only read stays within its plan, whole or in blocks (#798).

The peak of :func:`.planes.iter_planes` with ``measure=False`` is measured with
:mod:`tracemalloc` against the plan of :mod:`.plane_memory` and against the limit, for the ways a
TIFF stores its pieces. A run's plans (with a histogram) choose the blocks its image QC values
depend on, so their figures are pinned.
"""

from __future__ import annotations

import gc
import tracemalloc
import weakref

import numpy as np
import pytest

from morphobricks_preprocessing import (
    iter_planes,
    plane_layout,
    planes,
    prefill_mapping,
    tiff_pieces,
)
from morphobricks_preprocessing.planes import PlaneMemoryError
from morphobricks_preprocessing.volume_check import check_volume
from tiff_tree import write_data

MIB = 2**20
SHAPE = (4, 768, 768)
HOW = {
    "deflate tiles": {"compression": "zlib", "tile": (256, 256)},
    "deflate tiles, predictor, big-endian": {
        "compression": "zlib",
        "predictor": 2,
        "tile": (256, 256),
        "byteorder": ">",
    },
    "deflate strips": {"compression": "zlib", "rowsperstrip": 16},
    "deflate one-row strips": {"compression": "zlib", "rowsperstrip": 1},
    "deflate one strip": {"compression": "zlib", "rowsperstrip": 768},
    "uncompressed tiles": {"tile": (256, 256)},
    "uncompressed strips": {"rowsperstrip": 16},
    "uncompressed run": {},
}


@pytest.fixture(scope="module", params=list(HOW))
def stack(request, tmp_path_factory):
    data = np.random.default_rng(0).integers(0, 4000, SHAPE, dtype=np.uint16)
    path = tmp_path_factory.mktemp("blocks") / "a.tif"
    write_data(path, data, axes="ZYX", photometric="minisblack", **HOW[request.param])
    return path, prefill_mapping("ZYX"), data, HOW[request.param]


def _read(path, mapping, limit, data=None):
    """Read every plane as the read check does: one plane, one block, held at a time."""
    for plane in iter_planes(path, mapping, memory_limit=limit, measure=False):
        for block in plane.blocks():
            if data is not None:
                rows, cols = block.pixels.shape
                expected = data[plane.z, block.y : block.y + rows, block.x : block.x + cols]
                np.testing.assert_array_equal(block.pixels, expected)
        del block, plane


def _peak(path, mapping, limit):
    _read(path, mapping, limit)  # imports and first-use state
    gc.collect()
    tracemalloc.start()
    try:
        _read(path, mapping, limit)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_a_read_in_blocks_or_whole_stays_within_its_plan(stack):
    path, mapping, data, how = stack
    smallest = plane_layout(path, mapping, memory_limit=1, measure=False).min_memory_estimate
    ways = set()
    for limit in (smallest, MIB, 3 * MIB // 2, 2 * MIB, 3 * MIB, 1024 * MIB):
        layout = plane_layout(path, mapping, memory_limit=limit, measure=False)
        if not layout.fits:
            continue
        ways.add(layout.in_blocks)
        plan = layout.block_memory_estimate if layout.in_blocks else layout.memory_estimate
        assert _peak(path, mapping, limit) <= plan <= limit, (limit, layout)
        _read(path, mapping, limit, data)
    # One compressed strip cannot be split: it is read whole or not at all.
    one_strip = "rowsperstrip" in how and how["rowsperstrip"] == SHAPE[1]
    assert ways == ({False} if one_strip else {True, False})


def test_below_the_smallest_block_the_read_is_refused_before_any_pixel(stack):
    path, mapping, *_ = stack
    smallest = plane_layout(path, mapping, memory_limit=1, measure=False).min_memory_estimate
    with pytest.raises(PlaneMemoryError, match="of working memory"):
        next(iter_planes(path, mapping, memory_limit=smallest - 1, measure=False))


def _one_alive(monkeypatch, module, name):
    """Make ``module.name`` check that the array of its call before was let go; count calls."""
    original, given = getattr(module, name), []

    def spy(*args, **kwargs):
        assert not given or given[-1]() is None, "the array before is still held"
        array = original(*args, **kwargs).copy()  # it owns its pixels: any view keeps it alive
        given.append(weakref.ref(array))
        return array

    monkeypatch.setattr(module, name, spy)
    return given


def test_a_decoded_piece_is_let_go_before_the_next_is_decoded(tmp_path, monkeypatch):
    data = np.ones((1, 512, 512), np.uint16)
    path = write_data(tmp_path / "a.tif", data, axes="ZYX", compression="zlib", tile=(64, 64))
    mapping = prefill_mapping("ZYX")
    layout = plane_layout(path, mapping, memory_limit=600_000, measure=False)
    assert layout.in_blocks and layout.block_shape[1] > 64  # several pieces a block
    decoded = _one_alive(monkeypatch, tiff_pieces, "_decode_segment")
    _read(path, mapping, 600_000)
    assert len(decoded) == 64


def test_the_volume_check_lets_a_plane_go_before_it_reads_the_next(tmp_path, monkeypatch):
    path = write_data(tmp_path / "a.tif", np.ones((4, 64, 64), np.uint16), axes="ZYX")
    pages = _one_alive(monkeypatch, planes, "_read_page")
    assert check_volume(path, prefill_mapping("ZYX"), pictures=False).planes_read == 4
    assert len(pages) == 4


def test_a_runs_plan_of_a_tiff_plane_is_kept(tmp_path):
    # A run's blocks set the last bits of its QC (contract §19): these figures change only on
    # purpose, last on 24 December 2026 (the histogram's memory as measured).
    data = np.zeros((1, 1024, 1024), np.uint16)
    path = write_data(tmp_path / "a.tif", data, axes="ZYX", compression="zlib", tile=(256, 256))
    whole = plane_layout(path, prefill_mapping("ZYX"))
    blocks = plane_layout(path, prefill_mapping("ZYX"), memory_limit=16 * MIB)
    found = (whole.memory_estimate, blocks.block_shape, blocks.block_memory_estimate)
    assert found == (22858064, (512, 1024), 13881749)
