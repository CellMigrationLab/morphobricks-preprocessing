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

A plane in many small chunks counts only the chunks zarr decodes at once (#693): its peak stays
under a plan far below the one that counted every chunk.

A run's layout (with a histogram) is pinned below: its blocks set the last digits of the QC values
of 32-bit images (contract §19).
"""

import hashlib
import json
import subprocess
import sys
from itertools import islice
from pathlib import Path

import numpy as np
import pytest

from morphobricks_preprocessing import iter_planes, plane_layout, prefill_mapping
from morphobricks_preprocessing.plane_errors import PlaneMemoryError
from morphobricks_preprocessing.plane_memory import zarr_flight
from morphobricks_preprocessing.planes import read_plane
from morphobricks_preprocessing.zarr_input import open_ngff
from window_peaks import _peak, in_child
from zarr_tree import Unwritten, write_ngff, write_sharded_ngff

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


SIDE, CHUNK = 2048, 128
"""A plane of 256 chunks of 32 KiB: 8.4 MB of pixels, planned 42.7 MB when every chunk counted
three times and the result twice."""
EVERY_CHUNK = 42_729_472


def _many_chunks(tmp_path, shard=None, channels=1, codec="auto", dtype="uint16"):
    """Write an image of pixels that do not compress, in many small chunks, with ``codec``."""
    zarr = pytest.importorskip("zarr", minversion="3")
    codecs = pytest.importorskip("zarr.codecs")
    data = np.random.default_rng(693).integers(0, 2**16, (channels, SIDE, SIDE)).astype(dtype)
    path = tmp_path / "a.zarr"
    chunks, shards = (1, CHUNK, CHUNK), None if shard is None else (1, shard, shard)
    version = "0.4" if codec == "auto" and shard is None else "0.5"
    write_ngff(path, Unwritten(data.shape, data.dtype), "cyx", version=version, chunks=chunks)
    chosen = {
        "auto": "auto",
        "none": None,
        "zstd": codecs.ZstdCodec(),
        "gzip": codecs.GzipCodec(),
        "blosc": codecs.BloscCodec(cname="lz4"),
    }[codec]
    array = zarr.open_group(str(path), mode="a").create_array(
        "0", data=data, chunks=chunks, shards=shards, compressors=chosen, overwrite=True
    )
    assert array.shards == shards
    return path, data


MANY = [  # shard side, channels, codec, pixel type, zarr's own settings
    (None, 1, "auto", "uint16", {}),
    (None, 3, "auto", "uint16", {}),
    (None, 1, "auto", ">u2", {}),  # copied to native byte order once read
    (None, 1, "none", "uint16", {}),
    (None, 1, "gzip", "uint16", {}),
    (None, 1, "blosc", "uint16", {}),
    (None, 1, "auto", "uint16", {"ZARR_THREADING__MAX_WORKERS": "1"}),
    (None, 1, "auto", "uint16", {"ZARR_ASYNC__CONCURRENCY": "1"}),
    (None, 1, "auto", "uint16", {"ZARR_ASYNC__CONCURRENCY": "64"}),
    (256, 1, "zstd", "uint16", {}),
    (256, 3, "zstd", "uint16", {}),
    (512, 1, "none", "uint16", {}),
    (SIDE, 1, "zstd", "uint16", {}),
    (SIDE, 1, "zstd", "uint16", {"ZARR_THREADING__MAX_WORKERS": "1"}),
]


@pytest.mark.parametrize(("shard", "channels", "codec", "dtype", "settings"), MANY)
def test_a_plane_in_many_small_chunks_counts_only_those_decoded_at_once(
    tmp_path, monkeypatch, shard, channels, codec, dtype, settings
):
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    path, data = _many_chunks(tmp_path, shard, channels, codec, dtype)
    measured = _measured(path, "CYX", 2**30, False)
    assert measured["peak"] <= measured["plan"] < 0.8 * EVERY_CHUNK, measured
    if shard is None and dtype == "uint16" and "ZARR_ASYNC__CONCURRENCY" not in settings:
        assert measured["plan"] < 0.35 * EVERY_CHUNK, measured
    expected = data[0].astype("uint16")
    assert measured["sha256"] == hashlib.sha256(expected.tobytes()).hexdigest()
    # Every channel at once: the same plan of one channel's read, beside the result.
    [[what, peak, plan, _]] = in_child(
        PEAKS.with_name("zarr_shard_peaks.py"), {"path": str(path), "axes": "CYX", "windows": []}
    )
    assert peak <= plan, (what, peak, plan)


def test_the_plan_counts_what_zarr_keeps_for_each_of_thousands_of_chunks(tmp_path):
    data = np.random.default_rng(693).integers(0, 2**16, (4096, 4096), dtype=np.uint16)
    path = write_ngff(tmp_path / "a.zarr", data, "yx", version="0.5", chunks=(64, 64))
    measured = _measured(path, "YX", 2**30, False)
    assert measured["peak"] <= measured["plan"], measured
    assert measured["sha256"] == hashlib.sha256(data.tobytes()).hexdigest()


def test_the_plan_bounds_the_planes_of_a_stack_whose_chunks_lie_apart_in_a_shard(tmp_path):
    """One Z slice decodes chunks that lie apart: none of those between them is fetched."""
    noise = np.random.default_rng(693).integers(0, 2**16, (32, 1024, 1024), dtype=np.uint16)
    path, mapping = tmp_path / "a.zarr", prefill_mapping("ZYX")
    write_sharded_ngff(path, noise, "zyx", chunks=(4, 64, 64), shards=(32, 512, 512))
    plan = plane_layout(path, mapping, measure=False).memory_estimate

    def read():
        planes = iter_planes(path, mapping, measure=False)
        for z, plane in enumerate(islice(planes, 2)):  # every slice is read alike
            assert plane.pixels[0, 0] == noise[z, 0, 0]

    read()  # first-use state
    assert _peak(read) <= plan


def test_a_plane_in_many_small_chunks_that_fits_is_shown_whole(tmp_path):
    path, data = _many_chunks(tmp_path)
    mapping, limit = prefill_mapping("CYX"), 16 * MIB
    assert limit < EVERY_CHUNK  # it was reduced, and refused without a preview
    assert read_plane(path, mapping, memory_limit=limit, preview=True).step == 1
    whole = read_plane(path, mapping, memory_limit=limit)
    np.testing.assert_array_equal(whole.pixels, data[0])


def test_every_chunk_counts_when_zarr_reads_in_another_way(tmp_path):
    path, _ = _many_chunks(tmp_path)
    array = open_ngff(path).array
    config = pytest.importorskip("zarr").config
    assert zarr_flight(array, 1, 2) is not None
    with config.set({"codec_pipeline.path": "another.Pipeline"}):
        assert zarr_flight(array, 1, 2) is None
    with config.set({"async.concurrency": None}):  # no limit: every chunk at once
        assert zarr_flight(array, 1, 2) is None
        with pytest.raises(PlaneMemoryError):
            read_plane(path, prefill_mapping("CYX"), memory_limit=EVERY_CHUNK - 1)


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
    assert not measured["test_run"]
    assert measured["peak"] <= measured["plan"] <= limit, (name, measured)
    assert (measured["step"] > 1) == preview, measured  # the read asked for is the one measured
    step = measured["step"]
    plane = data[(0,) * (data.ndim - 2)]
    expected = np.ascontiguousarray(plane[::step, ::step])
    assert measured["sha256"] == hashlib.sha256(expected.tobytes()).hexdigest()


@pytest.mark.parametrize(
    ("name", "whole", "block_shape", "block"),
    [
        ("one chunk per plane", 12_288_000, (6, 512), 8_378_880),
        ("small chunks in shards", 74_399_744, (128, 896), 8_233_216),
    ],
)
def test_a_runs_plan_of_an_ome_zarr_plane_is_kept(tmp_path, name, whole, block_shape, block):
    # A run's estimate is the plane, the chunks decoded at once and the binning's arrays, or the
    # read when it is larger. A run's blocks set the last digits of the QC of 32-bit images
    # (contract §19), so these figures change only on purpose: last on 24 December 2026, when the
    # histogram's 32 bytes per pixel became the measured ones.
    path, axes, _ = _store(tmp_path, name)
    mapping = prefill_mapping(axes)
    found = plane_layout(path, mapping, memory_limit=2**30)
    assert (found.in_blocks, found.memory_estimate) == (False, whole)
    found = plane_layout(path, mapping, memory_limit=8 * MIB)
    assert (found.block_shape, found.block_memory_estimate) == (block_shape, block)


@pytest.mark.parametrize("sharded", [True, False])
@pytest.mark.parametrize(
    ("limit", "block_shape"),
    [
        (2 * MIB, None),  # one chunk stored and decoded already pass it: 1.22 times the plan before
        (3 * MIB, (53, 1024)),
        (4 * MIB, (129, 1024)),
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
