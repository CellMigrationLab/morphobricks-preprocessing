"""One plane of a mask that keeps many planes in one page or chunk (issue #71).

The plane is read from the parts of the file it crosses, never by decoding every plane; where the
storage does not allow that, the memory is estimated first and the mask refused over the limit.
"""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest
import tifffile

from described_tree import check_masks, run_described
from morphobricks_preprocessing import (
    MaskFile,
    PlaneMemoryError,
    RunInputs,
    mask_scan,
    planes,
    prefill_mapping,
    preflight,
    read_mask,
    tiff_pieces,
)
from morphobricks_preprocessing.mask_representation import _distinct
from morphobricks_preprocessing.mask_scan_windows import WHOLE_PLANE, plan_file
from morphobricks_preprocessing.masks import FOLDER, OME_ZARR, read_mask_file
from morphobricks_preprocessing.masks import read as read_module
from morphobricks_preprocessing.masks.header import _mask_header
from morphobricks_preprocessing.masks.parts import MaskMemoryError
from morphobricks_preprocessing.testing_spy import decoder_spy
from tiff_tree import write_data
from zarr_tree import write_labels, write_ngff

MiB = 1 << 20
VOLUME = {"volumetric": True}
TILES = {**VOLUME, "tile": (1, 32, 16)}
DEEP = {**VOLUME, "tile": (2, 32, 16)}
ONE_BLOCK = {**VOLUME, "tile": (4, 80, 64)}
SEPARATE = {"planarconfig": "separate", "photometric": "rgb", "extrasamples": [0]}

PARTS = {  # name: (axes, how it is written)
    "volume, uncompressed tiles": ("ZYX", TILES),
    "volume, deflate tiles": ("ZYX", {**TILES, "compression": "zlib"}),
    "volume, tiles of two slices": ("ZYX", {**DEEP, "compression": "lzw"}),
    "volume, uncompressed tiles of two slices": ("ZYX", DEEP),
    "volume, uncompressed strips": ("ZYX", {**VOLUME, "rowsperstrip": 9}),
    "volume, deflate strips": ("ZYX", {**VOLUME, "rowsperstrip": 9, "compression": "zlib"}),
    "volume, predictor": ("ZYX", {**TILES, "compression": "zlib", "predictor": True}),
    "volume, big-endian": ("ZYX", {**TILES, "byteorder": ">"}),
    "time series, deflate tiles": ("TYX", {**TILES, "compression": "lzma"}),
    "time series, samples of one page": ("TYX", {**SEPARATE, "compression": "zlib"}),
    "time series of volumes": ("TZYX", {**DEEP, "compression": "zlib"}),
    "volumes of time series": ("ZTYX", TILES),
    "contiguous stack, one page": ("ZYX", {"truncate": True}),
    "contiguous stack, big-endian": ("TYX", {"truncate": True, "byteorder": ">"}),
    "Fiji hyperstack, one page": ("TZYX", {"truncate": True, "imagej": True}),
}


def _labels(axes, dtype=np.uint16, side=(70, 50)):
    """Labels that differ at every plane, for a mask of 4 planes along Z or T (3 along both)."""
    shape = (4, *side) if len(axes) == 3 else (3, 2, *side)
    return np.random.default_rng(len(axes)).integers(0, 250, shape).astype(dtype)


def _mask(folder, name="m.tif", **stated):
    """The mask as its header gives it, as the folder scan makes it."""
    axes, shape, dtype = _mask_header(MaskFile("", "", name, FOLDER), folder, folder)
    return MaskFile("", "", name, FOLDER, shape, dtype, stated.get("axes", axes), axes)


def _planes(axes, data):
    """Every plane's coordinates and pixels."""
    for index in np.ndindex(*data.shape[:-2]):
        yield dict(zip(axes.lower(), index, strict=False)), data[index]


@pytest.fixture
def no_whole_read(monkeypatch):
    """Fail a read that decodes a page or a series whole, or maps the file."""

    def series(self, *args, **kwargs):
        raise AssertionError("every plane of the mask was read for one")

    def page(self, *args, **kwargs):
        raise AssertionError("a page holding several planes was decoded whole")

    monkeypatch.setattr(tifffile.TiffPageSeries, "asarray", series)
    monkeypatch.setattr(tifffile.TiffPage, "asarray", page)
    monkeypatch.setattr(read_module, "series_array", series)
    monkeypatch.setattr(tiff_pieces, "read_page_pieces", page)


@pytest.mark.parametrize("layout", PARTS)
def test_each_plane_is_read_in_parts_with_the_same_pixels(tmp_path, no_whole_read, layout):
    axes, write = PARTS[layout]
    data = _labels(axes)
    write_data(tmp_path / "m.tif", data, axes, **write)
    mask = _mask(tmp_path)
    assert mask.axes == axes
    for where, expected in _planes(axes, data):
        plane = read_mask(mask, tmp_path, tmp_path, **where)
        np.testing.assert_array_equal(plane, expected)
        assert plane.dtype == np.uint16 and plane.dtype.isnative
        assert plane.base is None and plane.flags.writeable  # the rest is not kept alive


@pytest.mark.parametrize("dtype", [np.bool_, np.uint8, np.int32, np.int64])
def test_the_pixel_type_is_kept(tmp_path, no_whole_read, dtype):
    data = _labels("ZYX", dtype)
    write_data(tmp_path / "m.tif", data, "ZYX", **DEEP, compression="zlib")
    plane = read_mask_file(tmp_path / "m.tif", z=3)
    assert plane.dtype == dtype
    np.testing.assert_array_equal(plane, data[3])


def test_a_plain_stack_is_read_by_its_stated_axes(tmp_path, no_whole_read):
    data = _labels("TYX")
    write_data(tmp_path / "m.tif", data, "QYX", **TILES)
    mask = _mask(tmp_path, axes="TYX")
    np.testing.assert_array_equal(read_mask(mask, tmp_path, tmp_path, t=2), data[2])


def test_one_plane_decodes_only_the_tiles_it_crosses(tmp_path):
    write_data(tmp_path / "m.tif", _labels("ZYX"), "ZYX", **TILES, compression="zlib")
    with decoder_spy() as calls:
        read_mask_file(tmp_path / "m.tif", z=1)
    assert calls.counts == {"tiff_pieces.decode_bytes": 3 * 4}  # 70 x 50 pixels in tiles of 32 x 16


def test_a_mask_of_one_page_per_plane_is_read_by_its_page_whatever_the_limit(tmp_path):
    data = _labels("ZYX")
    write_data(tmp_path / "m.tif", data, "ZYX", compression="zstd")
    write_data(tmp_path / "flat.tif", data[0], "YX", compression="zstd")
    with tifffile.TiffFile(tmp_path / "m.tif") as tif:
        pieces = len(tif.pages[2].dataoffsets)
    with decoder_spy() as calls:
        plane = read_mask(_mask(tmp_path), tmp_path, tmp_path, z=2, memory_limit=1)
    np.testing.assert_array_equal(plane, data[2])
    assert calls.counts == {"tiff_pieces.decode_bytes": pieces}  # the strips of one page
    flat = read_mask(_mask(tmp_path, "flat.tif"), tmp_path, tmp_path, memory_limit=1)
    np.testing.assert_array_equal(flat, data[0])


@pytest.mark.parametrize(
    ("rows", "write"),
    [
        (80, {**ONE_BLOCK, "compression": "zlib"}),
        (96, {**TILES, "compression": "zstd"}),
    ],
)
def test_planes_that_cannot_be_read_apart_are_refused_over_the_limit(tmp_path, rows, write):
    data = _labels("ZYX")
    write_data(tmp_path / "m.tif", data, "ZYX", **write)
    mask = _mask(tmp_path)
    needed = 4 * 2 * 4 * rows * 64  # 4 times the decoded uint16 pixels, padded to whole tiles
    np.testing.assert_array_equal(
        read_mask(mask, tmp_path, tmp_path, z=3, memory_limit=needed), data[3]
    )
    with decoder_spy() as calls, pytest.raises(MaskMemoryError) as refused:
        read_mask(mask, tmp_path, tmp_path, z=3, memory_limit=needed // 2)
    assert calls.total == 0
    assert isinstance(refused.value, ValueError) and isinstance(refused.value, PlaneMemoryError)
    text = str(refused.value)
    size = (tmp_path / "m.tif").stat().st_size / 1024
    for part in ("the mask m.tif", f"a file of {size:.1f} KiB", "27.3 KiB once opened"):
        assert part in text
    assert "4 depth slices" in text and "more than the limit of" in text
    assert "one page per slice or time point" in text and "File > Save As > Tiff" in text
    assert "it does not help when the mask is read afterwards" in text
    assert text.endswith("Then run preprocessing and the mask step again")


def test_a_run_refuses_a_mask_over_the_limit_of_image_planes(tmp_path, monkeypatch):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    data = _labels("TYX")
    write_data(root / "ctrl/a.tif", np.ones(data.shape, np.uint8), "TYX")
    write_data(masks / "Cells/ctrl/a.tif", data, "TYX", **TILES, compression="zstd")
    result = run_described(root, prefill_mapping("TYX"), masks_folder=masks)
    run = RunInputs.open(check_masks(result.output_folder))
    np.testing.assert_array_equal(run.read_mask("ctrl/a.tif", "Cells", t=2), data[2])
    # The same file counted as a mask of several GiB, without writing one.
    monkeypatch.setattr("morphobricks_preprocessing.masks.read.READ_FACTOR", 1 << 16)
    with decoder_spy() as calls, pytest.raises(MaskMemoryError, match="the limit of 1.0 GiB"):
        run.read_mask("ctrl/a.tif", "Cells", t=2)
    assert calls.total == 0


def test_a_damaged_part_is_refused_naming_the_mask(tmp_path):
    path = write_data(tmp_path / "m.tif", _labels("ZYX"), "ZYX", **TILES, compression="zlib")
    with tifffile.TiffFile(path) as tif:
        offset = tif.pages[0].dataoffsets[0]
    content = bytearray(path.read_bytes())
    content[offset : offset + 40] = bytes(40)
    path.write_bytes(content)
    with pytest.raises(ValueError, match=r"the mask .*m\.tif cannot be read"):
        read_mask_file(path, z=0)


def test_reading_a_plane_of_a_volume_holds_a_few_planes_not_the_volume(tmp_path):
    shape = (32, 1024, 1024)
    data = np.zeros(shape, np.uint16)
    data[:, ::7, ::5] = np.arange(1, 33)[:, None, None]
    write_data(tmp_path / "m.tif", data, "ZYX", **VOLUME, tile=(1, 256, 256), compression="zlib")
    write_data(tmp_path / "fiji.tif", data, "ZYX", imagej=True, truncate=True)
    for name in ("m.tif", "fiji.tif"):
        read_mask_file(tmp_path / name, z=0)  # what the first read imports is not counted
        tracemalloc.start()
        try:
            plane = read_mask_file(tmp_path / name, z=20)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        np.testing.assert_array_equal(plane, data[20])
        assert peak < 3 * plane.nbytes < data.nbytes / 10, (name, peak / MiB)


@pytest.mark.parametrize("axes", ["ZYX", "YTX", "TYZX", "ZYXT"])
@pytest.mark.parametrize("byteorder", ["<", ">"])
def test_a_stack_stored_at_any_offset_and_in_any_order_is_read_in_place(
    tmp_path, monkeypatch, axes, byteorder
):
    # One page for the whole stack, its pixels starting at an odd byte: read, never mapped.
    shape = tuple({"Y": 30, "X": 20}.get(a, 3 + i) for i, a in enumerate(axes))
    data = np.random.default_rng(1).integers(0, 250, shape).astype(np.uint16)
    path = tmp_path / "m.tif"
    write_data(path, np.zeros_like(data), axes, truncate=True, byteorder=byteorder)
    content = path.read_bytes()
    content += bytes(1 + len(content) % 2)
    path.write_bytes(content + data.astype(byteorder + "u2").tobytes())
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags["StripOffsets"].overwrite([len(content)])
    with tifffile.TiffFile(path) as tif:
        assert tif.series[0].dataoffset % 2 == 1
    reads = []
    read_array = tifffile.FileHandle.read_array

    def counted(self, *args, **kwargs):
        pixels = read_array(self, *args, **kwargs)
        reads.append(pixels.nbytes)
        return pixels

    monkeypatch.setattr(tifffile.FileHandle, "read_array", counted)
    others = [a for a in axes if a not in "YX"]
    moved = np.moveaxis(data, [axes.index(a) for a in (*others, "Y", "X")], range(len(axes)))
    for index in np.ndindex(*moved.shape[:-2]):
        reads.clear()
        where = {a.lower(): i for a, i in zip(others, index, strict=True)}
        np.testing.assert_array_equal(read_mask_file(path, **where), moved[index])
        assert len(reads) == (1 if axes.endswith("YX") else 30)
        assert sum(reads) == 2 * np.prod(shape[axes.index("Y") :])  # its rows, nothing else


# OME-Zarr label images ---------------------------------------------------------------------


def _label_image(tmp_path, data, chunks):
    image = write_ngff(tmp_path / "a.ome.zarr", np.zeros(data.shape, np.uint8), "zyx")
    write_labels(image, {"cells": data}, "zyx", chunks=chunks)
    path = "a.ome.zarr/labels/cells"
    return MaskFile("a.ome.zarr", "cells", path, OME_ZARR, data.shape, data.dtype, "ZYX")


@pytest.fixture
def chunk_reads(monkeypatch):
    """The selections read through the block reader, one per call."""
    seen = []
    read = planes.read_selection
    monkeypatch.setattr(planes, "read_selection", lambda a, s: seen.append(s) or read(a, s))
    return seen


def test_chunks_of_many_slices_are_read_one_at_a_time_over_the_limit(
    tmp_path, chunk_reads, monkeypatch
):
    data = _labels("ZYX", side=(500, 500))
    mask = _label_image(tmp_path, data, (4, 128, 128))
    limit = 4 * 2 * 4 * (512 * 512) - 1  # one byte under 4 times every chunk the plane crosses
    for z in range(4):
        chunk_reads.clear()
        with decoder_spy() as calls:
            plane = read_mask(mask, None, tmp_path, z=z, memory_limit=limit)
        np.testing.assert_array_equal(plane, data[z])
        assert plane.dtype == data.dtype
        # One read per chunk, never all at once (the spy sees these reads only with zarr 2).
        assert len(chunk_reads) == 4 * 4 and calls.total in (0, 4 * 4)
        assert all(
            (row.stop - row.start) <= 128 >= (col.stop - col.start) for _, row, col in chunk_reads
        )
    chunk_reads.clear()
    whole = []
    stored = read_module.read_stored
    monkeypatch.setattr(read_module, "read_stored", lambda a, s: whole.append(s) or stored(a, s))
    with decoder_spy() as calls:
        plane = read_mask(mask, None, tmp_path, z=1, memory_limit=limit + 1)
    np.testing.assert_array_equal(plane, data[1])
    # One read of the whole plane, as before (the spy sees it only with zarr 2, see above).
    assert not chunk_reads and len(whole) == 1 and calls.total in (0, 1)


def test_one_chunk_of_every_slice_is_refused_over_the_limit(tmp_path, chunk_reads):
    data = _labels("ZYX", side=(256, 256))
    mask = _label_image(tmp_path, data, data.shape)
    with decoder_spy() as calls, pytest.raises(MaskMemoryError) as refused:
        read_mask(mask, None, tmp_path, z=1, memory_limit=MiB)
    assert calls.total == 0 and not chunk_reads
    assert "chunks of 4 x 256 x 256" in str(refused.value)
    assert "chunks that each hold one slice" in str(refused.value)
    flat = _label_image(tmp_path / "flat", data, (1, 256, 256))  # a slice per chunk: no limit
    np.testing.assert_array_equal(
        read_mask(flat, None, tmp_path / "flat", z=1, memory_limit=1), data[1]
    )


# The mask step ------------------------------------------------------------------------------


def _stack(tmp_path, **write):
    """An experiment of one Z stack and its ``Cells`` mask, bound for the mask step."""
    data = _labels("ZYX", np.uint8, (256, 256))
    write_data(tmp_path / "exp/a.tif", np.zeros_like(data), "ZYX")
    write_data(tmp_path / "masks/Cells/a.tif", data, "ZYX", **write)
    inventory = preflight(
        tmp_path / "exp", masks_folder=tmp_path / "masks", bind_headers=True
    ).masks
    return tmp_path / "exp", inventory


def test_the_mask_step_reads_with_its_own_limit(tmp_path, monkeypatch):
    # A limit above 1 GiB given to the step must reach the reader, or it would refuse a mask the
    # step's plan allows.
    root, inventory = _stack(tmp_path, **TILES, compression="zstd")
    seen = []

    def spy(*args, memory_limit, **kwargs):
        seen.append(memory_limit)
        return read_mask(*args, memory_limit=memory_limit, **kwargs)

    monkeypatch.setattr(mask_scan, "read_mask", spy)
    limit = 3 << 30
    mask_scan.scan_masks(inventory, root, memory_limit=limit)
    assert seen == [limit] * 4
    monkeypatch.setattr(
        "morphobricks_preprocessing.mask_representation.read_mask_plane",
        lambda *a, memory_limit, **k: seen.append(memory_limit) or np.zeros((2, 2), np.uint8),
    )
    (found,) = inventory.files
    _distinct(found, inventory.folder, root, plan_file(found, inventory.folder, root, limit))
    assert seen == [limit] * 8


def test_the_mask_step_reads_a_one_page_fiji_stack_plane_by_plane(tmp_path):
    # Its pages are not all listed, so it is not read by bands of rows: before, a stack over the
    # limit was refused (mask_step_memory) although one slice of it is small.
    root, inventory = _stack(tmp_path, truncate=True)
    (found,) = inventory.files
    plane = 256 * 256
    limit = (1 << 20) + plane * (1 + 4 + 40) + 255 * 112  # the plan of one slice alone
    assert plan_file(found, inventory.folder, root, limit).route == WHOLE_PLANE
    assert mask_scan.scan_masks(inventory, root, memory_limit=limit).images == 1
