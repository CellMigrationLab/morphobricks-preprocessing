"""A mask that lost its end is refused, never read as its first slice (found with issue #71).

An uncompressed ImageJ or OME-TIFF stack whose end is missing still opens, as one 2-D image: its
first slice. It is refused where its header was read before (the file no longer holds what the
header gave) and where it is read for the first time (the header shows that more should follow).
"""

from __future__ import annotations

import os
import struct

import numpy as np
import pytest
import tifffile

from described_tree import check_masks, run_described
from morphobricks_preprocessing import MaskFile, prefill_mapping, preflight, read_mask
from morphobricks_preprocessing.masks import FOLDER, read_mask_file
from morphobricks_preprocessing.masks import read as read_module
from morphobricks_preprocessing.masks.header import _mask_header
from morphobricks_preprocessing.masks.read import plane_read_pixels
from morphobricks_preprocessing.masks.window import read_mask_window
from morphobricks_preprocessing.run.mask_step import prepare_mask_step
from tiff_tree import write_data
from zarr_tree import write_labels, write_ngff

STACKS = {
    "ImageJ, a page per plane": {"imagej": True},
    "ImageJ, one page": {"imagej": True, "truncate": True},
    "OME-TIFF": {"ome": True},
}
DATA = np.arange(1, 7, dtype=np.uint16)[:, None, None] * np.ones((6, 64, 48), np.uint16)


def _write(path, axes="ZYX", data=DATA, **how):
    """Write a stack, as ``.ome.tif`` content when asked (the name does not matter)."""
    return write_data(path, data, axes, photometric="minisblack", **how)


def _cut(path, share):
    content = path.read_bytes()
    path.write_bytes(content[: int(len(content) * share)])


def _mask(folder, name="m.tif"):
    axes, shape, dtype = _mask_header(MaskFile("", "", name, FOLDER), folder, folder)
    return MaskFile("", "", name, FOLDER, shape, dtype, axes, axes)


@pytest.mark.parametrize("share", [0.9, 0.5, 0.25])
@pytest.mark.parametrize("axis", ["Z", "T"])
@pytest.mark.parametrize("kind", STACKS)
def test_a_stack_cut_after_its_header_was_read_is_refused(tmp_path, kind, axis, share):
    path = _write(tmp_path / "m.tif", f"{axis}YX", **STACKS[kind])
    mask = _mask(tmp_path)
    where = {axis.lower(): 3}
    np.testing.assert_array_equal(read_mask(mask, tmp_path, tmp_path, **where), DATA[3])
    _cut(path, share)
    said = r"the mask m\.tif is damaged or was changed: it now holds 64 x 48 pixels \(YX\), not "
    said += rf"the 6 x 64 x 48 pixels \({axis}YX\)"
    for plane in (where, {axis.lower(): 0}):  # its first slice too: the file is not the one read
        with pytest.raises(ValueError, match=said):
            read_mask(mask, tmp_path, tmp_path, **plane)
    with pytest.raises(ValueError, match=said):
        read_mask_window(mask, tmp_path, tmp_path, bounds=(0, 8, 0, 8), **where)
    with pytest.raises(ValueError, match=said):
        plane_read_pixels(mask, tmp_path, tmp_path)


@pytest.mark.parametrize("share", [0.98, 0.5, 0.25])
@pytest.mark.parametrize("kind", STACKS)
def test_a_stack_already_cut_is_refused_by_its_own_header(tmp_path, kind, share):
    path = _write(tmp_path / "m.tif", **STACKS[kind])
    _cut(path, share)
    with pytest.raises(
        ValueError,
        match=r"^the mask \S*m\.tif (is incomplete|could not be opened): .* save it again$",
    ):
        read_mask_file(path)


def test_a_stack_cut_anywhere_is_refused_or_read_right(tmp_path):
    # Cut inside a page header too: never an error of another kind, never another slice.
    for kind, how in STACKS.items():
        path = _write(tmp_path / "m.tif", data=DATA[:, :8, :8], **how)
        mask, content = _mask(tmp_path), path.read_bytes()
        for size in range(0, len(content), 7):
            path.write_bytes(content[:size])
            for z in (0, 3, 5):
                try:
                    plane = read_mask(mask, tmp_path, tmp_path, z=z)
                except ValueError as exc:
                    assert "the mask m.tif" in str(exc)
                    continue
                np.testing.assert_array_equal(plane, DATA[z, :8, :8], err_msg=f"{kind} {size}")


@pytest.mark.parametrize("stage", ["opening", "series", "shape", "axes"])
@pytest.mark.parametrize("error", [struct.error, IndexError, RuntimeError, tifffile.TiffFileError])
def test_any_header_error_is_one_refusal_with_what_to_do(tmp_path, monkeypatch, stage, error):
    # Which error a damaged header gives, and when, depends on the version of tifffile.
    path = _write(tmp_path / "m.tif")
    mask = _mask(tmp_path)

    def fail(self):
        raise error("a damaged header")

    if stage == "opening":
        monkeypatch.setattr(tifffile, "TiffFile", lambda *args, **kwargs: fail(None))
    else:
        owner = tifffile.TiffFile if stage == "series" else tifffile.TiffPageSeries
        monkeypatch.setattr(owner, stage, property(fail))
    said = r"could not be opened: a damaged header\. .* Copy or save it again$"
    with pytest.raises(ValueError, match=said):
        read_mask_file(path)
    with pytest.raises(ValueError, match=said):
        read_mask(mask, tmp_path, tmp_path, z=0)


def test_a_mask_replaced_by_one_of_other_axes_is_refused(tmp_path):
    # The same lengths with time points in place of depth slices: no plane is taken for another.
    path = _write(tmp_path / "m.tif", "TYX")
    mask = _mask(tmp_path)
    _write(path, "ZYX")
    with pytest.raises(ValueError, match=r"\(ZYX\), not the 6 x 64 x 48 pixels \(TYX\)"):
        read_mask(mask, tmp_path, tmp_path, t=3)


def test_a_label_image_replaced_by_a_smaller_one_is_refused(tmp_path):
    image = write_ngff(tmp_path / "a.ome.zarr", np.zeros(DATA.shape, np.uint8), "zyx")
    write_labels(image, {"cells": DATA[:4]}, "zyx")
    mask = MaskFile("", "", "a.ome.zarr/labels/cells", "ome-zarr", DATA.shape, DATA.dtype, "ZYX")
    with pytest.raises(ValueError, match="is damaged or was changed: it now holds 4 x 64 x 48"):
        read_mask(mask, None, tmp_path, z=1)
    with pytest.raises(ValueError, match="is damaged or was changed"):
        read_mask_window(mask, None, tmp_path, bounds=(0, 8, 0, 8), z=1)


def test_complete_masks_of_one_plane_are_still_read(tmp_path):
    # Among them, one slice saved with the description of the stack it came from.
    stack = _write(tmp_path / "stack.tif", imagej=True)
    with tifffile.TiffFile(stack) as tif:
        description = tif.pages[0].description
    assert "slices=6" in description
    ways = {
        "imagej": {"imagej": True},
        "ome": {"ome": True},
        "plain": {"metadata": None},
        "copied": {"metadata": None, "description": description},
        "big": {"bigtiff": True},
        "big-endian": {"byteorder": ">"},
    }
    for name, how in ways.items():
        path = tmp_path / f"{name}.tif"
        tifffile.imwrite(path, DATA[2], photometric="minisblack", **how)
        np.testing.assert_array_equal(read_mask_file(path), DATA[2], err_msg=name)


@pytest.mark.parametrize("when", ["before the run", "before the mask step"])
def test_the_run_and_the_mask_step_refuse_an_incomplete_mask(tmp_path, when):
    # Before: with a 2-D image the first slice was taken as the mask, and the mask step counted
    # the first slice of a stack cut after the run.
    root, masks = tmp_path / "exp", tmp_path / "masks"
    early = when == "before the run"
    image, axes = (DATA[0], "YX") if early else (DATA, "TYX")
    write_data(root / "ctrl/a.tif", image, axes)
    mask = _write(masks / "Cells/ctrl/a.tif", "TYX", imagej=True)
    if early:
        _cut(mask, 0.9)
        issues = preflight(root, masks_folder=masks).masks.issues
        assert [(i.code, i.is_error, i.paths) for i in issues] == [
            ("unreadable_mask", True, ("Cells/ctrl/a.tif",))
        ]
        return
    result = run_described(root, prefill_mapping(axes), masks_folder=masks)
    check_masks(result.output_folder)
    _cut(mask, 0.9)
    step = prepare_mask_step(None, result.output_folder)
    assert not step.ready
    assert [i.code for i in step.issues if i.is_error] == ["unreadable_mask"]


# A file cut while it is read ---------------------------------------------------------------


@pytest.mark.parametrize("how", [{"truncate": True}, {"volumetric": True, "tile": (1, 16, 16)}])
def test_a_mask_cut_during_the_read_is_an_error_naming_it(tmp_path, monkeypatch, how):
    # A mapped file would end Python here (a bus error); a read gives an error.
    # Larger than what Python 3.14 reads ahead (128 KiB): else the cut file is already read.
    path = _write(tmp_path / "m.tif", data=np.tile(DATA, (1, 4, 4)), **how)
    mask = _mask(tmp_path)
    done = []

    def cut_first(name):
        real = getattr(tifffile.FileHandle, name)

        def reading(self, *args, **kwargs):
            if armed and not done:
                done.append(name)
                os.truncate(path, 4000)
            return real(self, *args, **kwargs)

        monkeypatch.setattr(tifffile.FileHandle, name, reading)

    armed = []
    for name in ("read_array", "read_segments", "read"):
        cut_first(name)
    opened = tifffile.TiffPageSeries.dataoffset

    class Armed:
        """Start cutting once the header is read."""

        def __get__(self, series, owner=None):
            value = opened.__get__(series, owner)
            armed.append(True)
            return value

    monkeypatch.setattr(tifffile.TiffPageSeries, "dataoffset", Armed())
    if "tile" in how:
        armed.append(True)
    with pytest.raises(ValueError, match=r"the mask .*m\.tif"):
        read_mask(mask, tmp_path, tmp_path, z=5)
    assert done


@pytest.mark.parametrize("axes", ["YX", "ZYX"])
@pytest.mark.parametrize(
    "how",
    [
        {"tile": (16, 16)},
        {"tile": (16, 16), "compression": "lzw"},
        {"rowsperstrip": 9, "compression": "lzw"},
        {"rowsperstrip": 9, "compression": "packbits"},
        {"volumetric": True, "tile": (1, 16, 16), "compression": "zstd"},
    ],
)
def test_a_cut_page_never_gives_a_plane_with_pixels_missing(tmp_path, axes, how):
    # tifffile from 2026.11.12 on fills what is missing with zeros instead of raising an error.
    data = np.random.default_rng(3).integers(1, 250, (3, 64, 48)).astype(np.uint8)
    path = _write(tmp_path / "m.tif", axes, data[0] if axes == "YX" else data, **how)
    content = path.read_bytes()
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        ends = [o + n for o, n in zip(page.dataoffsets, page.databytecounts, strict=True)]
    read = []
    for size in (*ends, *(end - 1 for end in ends), *(end - 60 for end in ends)):
        path.write_bytes(content[:size])
        try:
            plane = read_mask_file(path, z=None if axes == "YX" else 0)
        except ValueError as exc:
            assert "m.tif" in str(exc)
            continue
        read.append(size)
        np.testing.assert_array_equal(plane, data[0], err_msg=str(size))
    assert axes == "ZYX" or set(read) <= {max(ends)}


def test_a_page_cut_during_the_decoding_is_refused(tmp_path, monkeypatch):
    path = _write(tmp_path / "m.tif", data=DATA, tile=(16, 16))
    mask = _mask(tmp_path)
    decode = read_module.page_array

    def cut_then_zeros(*args):  # the file loses its end while the page is decoded
        pixels = decode(*args)
        os.truncate(path, 4000)
        return pixels

    monkeypatch.setattr(read_module, "page_array", cut_then_zeros)
    with pytest.raises(ValueError, match=r"the mask m\.tif cannot be read: the file ends before"):
        read_mask(mask, tmp_path, tmp_path, z=5)


def test_a_one_page_stack_cut_before_the_read_keeps_its_complete_slices(tmp_path):
    path = _write(tmp_path / "m.tif", truncate=True)  # its header still names six slices
    _cut(path, 0.6)
    np.testing.assert_array_equal(read_mask_file(path, z=2), DATA[2])
    for z in (3, 5):
        with pytest.raises(ValueError, match=r"the mask .*m\.tif cannot be read"):
            read_mask_file(path, z=z)


@pytest.mark.parametrize("tags", [("TileByteCounts", "TileOffsets"), ("TileByteCounts",)])
@pytest.mark.parametrize("compression", [None, "zlib"])
def test_an_empty_tile_is_background(tmp_path, compression, tags):
    # A tile with a byte count of 0 was never written: its pixels are 0. With an offset left in
    # the header, reading every tile at once shifted the tiles after it, or failed.
    how = {"volumetric": True, "tile": (1, 32, 16), "compression": compression}
    path = _write(tmp_path / "m.tif", **how)
    with tifffile.TiffFile(path, mode="r+") as tif:
        for tag in tags:
            values = list(tif.pages[0].tags[tag].value)
            values[1] = 0  # not the first: the tiles after it would move into its place
            tif.pages[0].tags[tag].overwrite(values)
    expected = DATA[0].copy()
    expected[:32, 16:32] = 0
    np.testing.assert_array_equal(read_mask_file(path, z=0), expected)
    np.testing.assert_array_equal(read_mask_file(path, z=1), DATA[1])


# What every message says ------------------------------------------------------------------

ADVICE = r"^the mask \S*m\.tif cannot be read: .*([Cc]opy|save) .*again"


@pytest.mark.parametrize(
    "error",
    [
        ValueError("failed to read 3840 bytes, got 2812"),
        IndexError("index 1 out of range(1)"),
        RuntimeError("lzw_decode returned LZW_CORRUPT"),
        struct.error("unpack requires a buffer of 4 bytes"),
        tifffile.TiffFileError("corrupted strip cannot be reshaped from (9,) to (16,)"),
        ValueError(),
    ],
    ids=lambda error: f"{type(error).__name__} {error}"[:24],
)
@pytest.mark.parametrize("kind", ["a page per plane", "one plane", "planes together"])
def test_every_error_of_the_decoder_names_the_mask_and_says_what_to_do(
    tmp_path, monkeypatch, kind, error
):
    how, axes, data = {
        "a page per plane": ({}, "ZYX", DATA),
        "one plane": ({}, "YX", DATA[0]),
        "planes together": ({"volumetric": True, "compression": "zstd"}, "ZYX", DATA),
    }[kind]
    path = _write(tmp_path / "m.tif", axes, data, **how)
    z = None if axes == "YX" else 1
    np.testing.assert_array_equal(read_mask_file(path, z=z), data if z is None else data[z])

    def fail(*args, **kwargs):
        raise error

    for reader in ("page_array", "series_array"):  # one page, and every page
        monkeypatch.setattr(read_module, reader, fail)
    with pytest.raises(ValueError, match=ADVICE) as found:
        read_mask_file(path, z=z)
    assert (str(error) or "ValueError") in str(found.value)


def test_a_damaged_part_of_a_mask_read_in_parts_says_what_to_do_once(tmp_path):
    path = _write(tmp_path / "m.tif", volumetric=True, tile=(1, 16, 16), compression="zlib")
    with tifffile.TiffFile(path) as tif:
        place = tif.pages[0].dataoffsets[12 * 3]  # the first tile of z=3
    with open(path, "r+b") as stream:
        stream.seek(place)
        stream.write(b"\xff" * 8)
    np.testing.assert_array_equal(read_mask_file(path, z=2), DATA[2])
    with pytest.raises(ValueError, match=ADVICE) as found:
        read_mask_file(path, z=3)
    assert str(found.value).lower().count(" again") == 1


def test_a_tiff_file_without_an_image_is_refused_by_name(tmp_path, caplog):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    write_data(root / "ctrl/a.tif", DATA[0], "YX")
    path = masks / "Cells/ctrl/a.tif"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"II*\0\0\0\0\0")  # a TIFF header that leads to no page
    said = r"the mask \S*a\.tif could not be opened: it holds no image\. .* Copy or save it again$"
    with pytest.raises(ValueError, match=said):
        read_mask_file(path)
    mask = MaskFile("", "", "Cells/ctrl/a.tif", FOLDER, (64, 48), np.dtype(np.uint16), "YX")
    with pytest.raises(ValueError, match=said):
        read_mask(mask, masks, root)
    caplog.set_level("DEBUG", logger="morphobricks_preprocessing")
    (issue,) = preflight(root, masks_folder=masks).masks.issues
    assert issue.code == "unreadable_mask" and "it holds no image" in caplog.text


def test_a_complete_mask_whose_header_gives_too_many_bytes_is_refused(tmp_path):
    path = _write(tmp_path / "m.tif", "YX", DATA[0], compression="zlib")
    np.testing.assert_array_equal(read_mask_file(path), DATA[0])
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags["StripByteCounts"].overwrite(path.stat().st_size)
    with pytest.raises(ValueError, match=ADVICE):
        read_mask_file(path)
