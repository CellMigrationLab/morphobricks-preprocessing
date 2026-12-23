"""An OME-Zarr plane's read plan bounds the read's traced peak: whole, and a reduced preview (#569).

``planes.read_plane`` admits an OME-Zarr plane whole when its estimate fits the memory limit,
else (``preview=True``) reads it in blocks into a reduced preview. On real stores both reads
went over the limit (#569, measured in #529): the estimate counted every chunk once, but zarr
holds a chunk's compressed and decoded buffers too, a sharded array fills an output buffer per
shard before copying it into the result, and zarr 3.4 fetched the stored bytes between the
chunks of a shard it decodes (the read now turns that off); under 1 MiB, what any zarr read
holds whatever its size went over a tight plan too. The layouts below reproduce those
stores in small: a plane in one chunk inside one shard of the whole array (SSBD ``71df7f94``),
the same unsharded, an RGB plane in four chunks in one shard (SSBD ``0620364b``) and small
chunks in larger shards (EBI S-BIAD1083). The peak is measured with ``tracemalloc`` in a fresh
process (``zarr_plane_peaks``) and must never be over the plan, nor the plan over the limit. The
values stay zarr's: a whole plane equals the array's plane, a preview its ``[::step, ::step]``.

A run's layout (with a histogram) is left as it was, but for the rows and columns the image QC
keeps around a block (contract §19); its block shapes no longer change the QC values.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from morphobricks_preprocessing import iter_planes, plane_layout, prefill_mapping
from window_peaks import _peak
from zarr_tree import write_ngff, write_sharded_ngff

PEAKS = Path(__file__).resolve().parent / "zarr_plane_peaks.py"
MIB = 2**20


def _data(shape, dtype, top):
    rng = np.random.default_rng(569)
    y = np.linspace(0, 1, shape[-2])[:, None]
    x = np.linspace(0, 1, shape[-1])[None, :]
    smooth = (np.sin(9 * y) * np.cos(7 * x) + 1) / 2 * top
    return (smooth + rng.integers(0, top // 50, shape)).astype(dtype)


STORES = {
    # name: (shape, dtype, axes, chunks, shards)
    "one chunk per plane in one shard": (
        (2, 2, 512, 512),
        "uint16",
        "czyx",
        (1, 1, 512, 512),
        (2, 2, 512, 512),
    ),
    "one chunk per plane": ((2, 2, 512, 512), "uint16", "czyx", (1, 1, 512, 512), None),
    "rgb in four chunks in one shard": (
        (3, 1024, 1536),
        "uint8",
        "cyx",
        (1, 512, 768),
        (3, 1024, 1536),
    ),
    "small chunks in shards": ((2048, 2048), "uint16", "yx", (128, 128), (1024, 1024)),
}
READS = [  # store, limit, preview: whole reads, then reduced previews read in blocks
    ("one chunk per plane in one shard", 8 * MIB, False),
    ("one chunk per plane", 8 * MIB, False),
    ("rgb in four chunks in one shard", 32 * MIB, False),
    ("small chunks in shards", 48 * MIB, False),
    ("rgb in four chunks in one shard", 4 * MIB, True),
    ("small chunks in shards", 4 * MIB, True),
    ("small chunks in shards", 8 * MIB, True),
    ("small chunks in shards", 1152 * 2**10, True),  # tight: zarr's own state counts
]


def _store(tmp_path, name):
    shape, dtype, axes, chunks, shards = STORES[name]
    data = _data(shape, dtype, 250 if dtype == "uint8" else 4000)
    path = tmp_path / "a.zarr"
    if shards is None:
        write_ngff(path, data, axes, chunks=chunks)
    else:
        write_sharded_ngff(path, data, axes, chunks=chunks, shards=shards)
    return path, axes.upper(), data


def _measured(path, axes, limit, preview):
    request = {"path": str(path), "axes": axes, "limit": limit, "preview": preview}
    done = subprocess.run(
        [sys.executable, str(PEAKS), json.dumps(request)],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.parametrize(("name", "limit", "preview"), READS)
def test_the_plan_bounds_the_peak_of_an_ome_zarr_plane_read(tmp_path, name, limit, preview):
    path, axes, data = _store(tmp_path, name)
    measured = _measured(path, axes, limit, preview)
    assert not measured["pytest"]
    assert measured["peak"] <= measured["plan"] <= limit, (name, measured)
    assert (measured["step"] > 1) == preview, measured  # the read asked for is the one measured
    step = measured["step"]
    plane = data[(0,) * (data.ndim - 2)]
    expected = np.ascontiguousarray(plane[::step, ::step])
    assert measured["sha256"] == hashlib.sha256(expected.tobytes()).hexdigest()


@pytest.mark.parametrize(
    ("name", "whole", "block_shape", "block"),
    [
        ("one chunk per plane", 13_336_576, (4, 512), 4_175_616),
        ("small chunks in shards", 156_188_672, (128, 128), 3_735_808),
    ],
)
def test_a_runs_plan_of_an_ome_zarr_plane_is_unchanged(tmp_path, name, whole, block_shape, block):
    # Only reads without a histogram count zarr's copies (#569). A run's estimate (the figures
    # of main before #569) stays the plane, every chunk once and the binning's arrays, with the
    # rows the image QC keeps around a block (contract §19; before: 9 rows and 4,178,176 bytes,
    # and 3,543,040 bytes): the blocks no longer change the QC values.
    path, axes, _ = _store(tmp_path, name)
    mapping = prefill_mapping(axes)
    found = plane_layout(path, mapping, memory_limit=2**30)
    assert (found.in_blocks, found.memory_estimate) == (False, whole)
    found = plane_layout(path, mapping, memory_limit=4 * MIB)
    assert (found.block_shape, found.block_memory_estimate) == (block_shape, block)


@pytest.mark.parametrize("sharded", [True, False])
@pytest.mark.parametrize(
    ("limit", "block_shape"),
    [
        (2 * MIB, None),  # one chunk stored and decoded already pass it: 1.22 times the plan before
        (3 * MIB, (25, 1024)),  # enough: the block of before
        (4 * MIB, (49, 1024)),  # before: 6 rows of two chunks, 1.10 times the plan
    ],
)
def test_a_runs_block_counts_its_chunks_stored_and_decoded(tmp_path, sharded, limit, block_shape):
    """Noise does not compress: the read of a block holds each 1 MiB chunk twice (#721)."""
    noise = np.random.default_rng(0).integers(0, 250, (2048, 2048), dtype=np.uint8)
    path, mapping = tmp_path / "a.zarr", prefill_mapping("YX")
    if sharded:
        write_sharded_ngff(path, noise, "yx", chunks=(1024, 1024), shards=(2048, 2048))
    else:
        write_ngff(path, noise, "yx", chunks=(1024, 1024))
    layout = plane_layout(path, mapping, memory_limit=limit)
    assert layout.block_shape == block_shape
    if block_shape is None:
        assert not layout.fits and layout.block_memory_estimate > 2 * MIB
        return

    def read():
        for plane in iter_planes(path, mapping, memory_limit=limit):
            for _ in plane.blocks():
                pass

    read()  # first-use state
    assert _peak(read) <= layout.block_memory_estimate <= limit
