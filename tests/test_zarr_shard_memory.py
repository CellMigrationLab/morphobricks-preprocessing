"""Reads of a sharded OME-Zarr image stay within their plan (#691, #692).

Recent zarr 3 (3.4) merges the stored byte ranges of a shard's chunks that lie close to each
other into one fetch, so a window held the stored bytes of chunks it never decodes: up to 1.65
times its plan, which counts only the chunks it touches. zarr 3.1 does not merge, so there the
peaks of the windows do not show a missing :func:`.zarr_input.without_coalescing`; the test
that every such read asks for unmerged fetches does, with any zarr.

Reading every channel of a plane held the previous channel's array while the next was read: up
to 1.10 times its plan, with any zarr 3. The peaks are measured in a fresh process
(``zarr_shard_peaks``). The values stay the stored pixels.
"""

import hashlib
from pathlib import Path

import numpy as np

from morphobricks_preprocessing import (
    iter_planes,
    iter_xyc_planes,
    plane_channels,
    planes,
    prefill_mapping,
    windows,
    zarr_input,
)
from morphobricks_preprocessing.masks.window import read_mask_window
from morphobricks_preprocessing.plane_channels import read_xyc_plane
from morphobricks_preprocessing.window_reader import WindowReader
from morphobricks_preprocessing.windows import read_window
from test_mask_windows import mask_of
from window_peaks import in_child
from zarr_tree import write_labels, write_ngff, write_sharded_ngff

PEAKS = Path(__file__).resolve().parent / "zarr_shard_peaks.py"
SIDE = 2048
WINDOWS = [(700, 764, 0, SIDE), (0, SIDE, 700, 764), (460, 1612, 460, 1612)]
"""A few rows of the whole width, a few columns of the whole height, and a block inside: the
chunks each decodes lie apart in the shard."""


def _noise(shape, seed=691):
    """Pixels that do not compress: a chunk's stored bytes are as large as its pixels."""
    return np.random.default_rng(seed).integers(0, 256, shape, dtype=np.uint8)


def _measured(**request):
    return in_child(PEAKS, request)


def _digest(pixels):
    return hashlib.sha256(np.ascontiguousarray(pixels).tobytes()).hexdigest()


def _small_chunks(path):
    data = _noise((1, SIDE, SIDE))
    chunks, shards = (1, 128, 128), (1, SIDE, SIDE)
    return write_sharded_ngff(path, data, "cyx", chunks=chunks, shards=shards), data


def test_the_plan_bounds_the_peak_of_windows_of_small_chunks_in_a_shard(tmp_path):
    path, data = _small_chunks(tmp_path / "a.zarr")
    results = _measured(path=str(path), axes="CYX", windows=WINDOWS)
    expected = [data[:, y0:y1, x0:x1] for y0, y1, x0, x1 in WINDOWS] + [data]
    for (what, peak, plan, digest), pixels in zip(results, expected, strict=True):
        assert peak <= plan, (what, pixels.shape, peak, plan)
        assert digest == _digest(pixels)


def test_the_plan_bounds_the_peak_of_mask_windows_of_small_chunks_in_a_shard(tmp_path):
    image = write_ngff(tmp_path / "a.zarr", _noise((1, 64, 64)), "cyx", version="0.5")
    data = _noise((SIDE, SIDE), seed=692)
    write_labels(image, {"cells": data}, "yx", version="0.5")
    write_sharded_ngff(
        image / "labels" / "cells", data, "yx", chunks=(128, 128), shards=(SIDE, SIDE)
    )
    results = _measured(path=str(image), mask="cells", windows=WINDOWS)
    for (what, peak, plan, digest), (y0, y1, x0, x1) in zip(results, WINDOWS, strict=True):
        assert peak <= plan, (what, (y0, y1, x0, x1), peak, plan)
        assert digest == _digest(data[y0:y1, x0:x1])


def test_the_plan_bounds_the_peak_of_every_channel_of_large_chunks_in_a_shard(tmp_path):
    data = _noise((3, SIDE, SIDE))
    path = write_sharded_ngff(
        tmp_path / "a.zarr", data, "cyx", chunks=(1, SIDE, SIDE), shards=data.shape
    )
    [[what, peak, plan, digest]] = _measured(path=str(path), axes="CYX", windows=[])
    assert peak <= plan, (what, peak, plan)
    assert digest == _digest(data)


def test_every_partial_read_fetches_only_the_chunks_it_decodes(tmp_path, monkeypatch):
    # The peaks show a merged fetch only under a zarr that merges; this holds for any zarr.
    data = _noise((2, 64, 64))
    path = write_ngff(tmp_path / "a.zarr", data, "cyx", chunks=(1, 16, 16))
    write_labels(path, {"cells": data[0]}, "yx", chunks=(16, 16))
    asked = []

    def recorded(image):
        asked.append(image.dataset_path)
        return zarr_input.without_coalescing(image)

    for module in (windows, plane_channels, planes):
        monkeypatch.setattr(module, "without_coalescing", recorded)
    mapping, bounds = prefill_mapping("CYX"), (3, 40, 5, 50)
    np.testing.assert_array_equal(
        read_window(path, mapping, bounds=bounds, channels=[1])[0], data[1, 3:40, 5:50]
    )
    assert asked.count("0") == 1
    np.testing.assert_array_equal(read_xyc_plane(path, mapping), data)
    assert asked.count("0") == 2
    for read in (iter_planes, iter_xyc_planes):  # plane by plane (#693)
        asked.clear()
        assert len(list(read(path, mapping))) == (2 if read is iter_planes else 1)
        assert asked == ["0"], read.__name__
    with WindowReader(path, mapping, cache_bytes=2**16) as reader:
        asked.clear()
        reader.read_window(bounds=bounds, channels=[0])
    assert asked == ["0"]
    mask = mask_of(path / "labels" / "cells", tmp_path)
    asked.clear()
    read_mask_window(mask, None, tmp_path, bounds=bounds)
    assert asked == ["labels/cells/0"]


def test_unmerged_fetches_are_asked_of_every_zarr_that_merges(tmp_path):
    path, _ = _small_chunks(tmp_path / "a.zarr")
    image = zarr_input.open_ngff(path)
    after = zarr_input.without_coalescing(image)
    if hasattr(image.array.async_array.config, "sharding_coalesce_max_gap_bytes"):
        assert after.array.async_array.config.sharding_coalesce_max_gap_bytes == 0
    else:  # a zarr that does not merge is left as it is
        assert after is image
