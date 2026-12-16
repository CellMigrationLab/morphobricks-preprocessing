"""zarr's own objects for the chunks of a read are in the plan (#701).

zarr makes tasks, locks and index objects for every chunk of a read before it decodes the first:
up to 2.7 KiB a chunk that no plan counted. On chunks of a few pixels they are most of the
read's memory. Chunks of 3 KiB and more add nothing to the plan, because it counts three
buffers for every chunk and a read of many chunks never holds all three for each
(:func:`.window_memory.zarr_objects`). That argument is about zarr's behaviour, so it is checked
here at its tightest point: chunks just over 3 KiB, five axes, pixels that do not compress.

Reads that follow each other (a preview read in blocks) also leave objects in reference cycles
until Python collects them: the fixed part of the plan (``ZARR_OPEN_BYTES``).
"""

from pathlib import Path

import numpy as np
import pytest

from morphobricks_preprocessing import planes, prefill_mapping
from morphobricks_preprocessing.plane_binning import Binning
from morphobricks_preprocessing.plane_errors import PlaneMemoryError
from morphobricks_preprocessing.window_memory import (
    ZARR_CHUNK_BYTES,
    ZARR_OPEN_BYTES,
    zarr_objects,
    zarr_read_work,
)
from window_peaks import in_child
from zarr_tree import write_labels, write_ngff, write_sharded_ngff

TESTS = Path(__file__).resolve().parent
TIGHTEST = 56
"""The side of the smallest square 8-bit chunk (3,136 bytes) that adds nothing to a plan."""


def _store(path, grid, side, sharded):
    """Write a TCZYX image of ``grid`` x ``grid`` chunks a plane, of pixels that do not compress."""
    shape = (1, 2, 1, grid * side, grid * side)
    data = np.random.default_rng(701).integers(0, 256, shape, dtype=np.uint8)
    chunks = (1, 1, 1, side, side)
    if sharded:
        return write_sharded_ngff(path, data, "tczyx", chunks=chunks, shards=shape)
    return write_ngff(path, data, "tczyx", chunks=chunks)


def _check(path, grid, side):
    """Assert the plan bounds the peak of a plane, a window and every channel of a plane."""
    asked = {"path": str(path), "axes": "TCZYX"}
    plane = in_child(TESTS / "zarr_plane_peaks.py", {**asked, "limit": 2**40})
    assert plane["step"] == 1 and plane["peak"] <= plane["plan"], plane
    whole = [0, grid * side, 0, grid * side]
    for what, peak, plan, _ in in_child(
        TESTS / "zarr_shard_peaks.py", {**asked, "windows": [whole]}
    ):
        assert peak <= plan, (what, peak, plan)
    return plane["plan"]


@pytest.mark.parametrize("sharded", [False, True], ids=["files", "one shard"])
@pytest.mark.parametrize("grid", [4, 16, 64])
def test_the_plan_bounds_the_peak_of_many_tiny_chunks(tmp_path, grid, sharded):
    plan = _check(_store(tmp_path / "a.zarr", grid, 8, sharded), grid, 8)
    if grid == 64:  # 4,096 chunks of 64 pixels: the objects are most of the plan
        assert zarr_objects(grid * grid, 64) > 0.8 * plan


@pytest.mark.parametrize("sharded", [False, True], ids=["files", "one shard"])
@pytest.mark.parametrize("grid", [4, 32])
def test_chunks_of_3_kib_have_room_for_their_objects_in_their_buffers(tmp_path, grid, sharded):
    assert zarr_objects(grid * grid, TIGHTEST**2) == 0 < zarr_objects(1, (TIGHTEST - 1) ** 2)
    _check(_store(tmp_path / "a.zarr", grid, TIGHTEST, sharded), grid, TIGHTEST)


def test_the_plan_bounds_the_peak_of_a_mask_window_of_many_tiny_chunks(tmp_path):
    side = 64 * 8
    data = np.random.default_rng(702).integers(0, 256, (side, side), dtype=np.uint8)
    image = write_ngff(tmp_path / "a.zarr", data[None, :64, :64], "cyx")
    write_labels(image, {"cells": data}, "yx", chunks=(8, 8))
    asked = {"path": str(image), "mask": "cells", "windows": [[0, side, 0, side]]}
    [[what, peak, plan, _]] = in_child(TESTS / "zarr_shard_peaks.py", asked)
    assert peak <= plan, (what, peak, plan)


def test_the_plan_bounds_the_peak_of_a_preview_read_chunk_by_chunk(tmp_path):
    # 1,024 reads of one chunk each, under the smallest limits a preview is read with.
    path = _store(tmp_path / "a.zarr", 32, 16, sharded=True)
    limit = ZARR_OPEN_BYTES + ZARR_CHUNK_BYTES + 8 * 16**2
    while not _previewed(path, limit):  # and the reduced preview the blocks fill
        limit += 4096
    asked = {"path": str(path), "axes": "TCZYX", "limit": limit, "preview": True}
    found = in_child(TESTS / "zarr_plane_peaks.py", asked)
    assert found["step"] > 1 and found["peak"] <= found["plan"] <= limit, found


def _previewed(path, limit):
    """Return True if a reduced preview of the store's plane can be read under ``limit``."""
    image = planes._open_zarr(path)
    mapping = prefill_mapping("TCZYX")
    layout = planes._zarr_layout(image, mapping, path, Binning(histogram=False), limit)
    try:
        planes._whole_or_preview(layout, path, True, planes._zarr_reblock(image, mapping, path))
    except PlaneMemoryError:
        return False
    return True


def test_a_runs_plan_counts_each_chunk_once_and_nothing_else():
    # The block shapes of a run set its image QC values: they must not move (contract §19).
    assert zarr_read_work(100, 7, 64, measured=True) == 7 * 64
    large = zarr_read_work(100, 7, 4096, measured=False)
    assert large == ZARR_OPEN_BYTES + 100 + 3 * 7 * 4096
    tiny = zarr_read_work(100, 7, 64, measured=False)
    assert tiny == ZARR_OPEN_BYTES + 100 + 7 * (3 * 64 + ZARR_CHUNK_BYTES - 64)
