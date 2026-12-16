"""A TIFF strip or tile that decodes to fewer pixels than its place is refused (#723).

From version 2026.11.12 tifffile fills what is missing with zeros; older versions gave an error.
Every test holds with both.
"""

import itertools

import imagecodecs
import numpy as np
import pytest
import tifffile

from described_tree import check_masks, run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.mask_lineage import read_written
from morphobricks_preprocessing.masks import MaskFile, read_mask_file
from morphobricks_preprocessing.masks.window import read_mask_window
from morphobricks_preprocessing.plane_channels import read_xyc_plane
from morphobricks_preprocessing.planes import PlaneReadError, read_plane
from morphobricks_preprocessing.tiff_pieces import page_array, series_array
from morphobricks_preprocessing.window_reader import WindowReader
from morphobricks_preprocessing.windows import read_window

DATA = np.random.default_rng(0).integers(1, 250, (40, 32)).astype(np.uint8)
YX = prefill_mapping("YX")
SHORT = r"it holds \d+ of \d+ bytes of pixels\. The file is damaged or incomplete: copy it again"
CODECS = ["lzw", "packbits", "deflate", "zstd", "lzma"]
WINDOW_CODECS = {"lzw", "deflate", "lzma"}  # the window reader refuses the others at once
WHOLE = (0, 40, 0, 32)


def _encoded(pixels, codec):
    return getattr(imagecodecs, f"{codec}_encode")(pixels.tobytes())


def _write(path, codec="lzw", *, short=True, tiled=True):
    """Write DATA in two strips or four tiles, the second one holding half its rows if short."""
    if tiled:
        full = np.zeros((64, 32), np.uint8)
        full[:40] = DATA
        pieces = [full[y : y + 32, x : x + 16] for y in (0, 32) for x in (0, 16)]
        how = {"tile": (32, 16)}
    else:
        pieces, how = [DATA[:20], DATA[20:]], {"rowsperstrip": 20}
    if short:
        pieces[1] = pieces[1][: len(pieces[1]) // 2]
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(path) as tif:
        tif.write(
            iter([_encoded(piece, codec) for piece in pieces]),
            shape=DATA.shape,
            dtype=DATA.dtype,
            photometric="minisblack",
            compression=codec,
            metadata={"axes": "YX"},
            **how,
        )
    return path


def _cached_window(path):
    with WindowReader(path, YX, cache_bytes=1 << 20) as reader:
        return reader.read_window(bounds=WHOLE, channels=[0])[0]


IMAGE_ROUTES = {
    "plane": lambda path: read_plane(path, YX).pixels,
    "plane in blocks": lambda path: read_plane(path, YX, memory_limit=5000, preview=True).pixels,
    "channels of a plane": lambda path: read_xyc_plane(path, YX)[0],
    "window": lambda path: read_window(path, YX, bounds=WHOLE, channels=[0])[0],
    "cached window": _cached_window,
}


@pytest.mark.parametrize("tiled", [True, False], ids=["tiles", "strips"])
@pytest.mark.parametrize("codec", CODECS)
def test_a_short_piece_is_refused_by_the_page_reader_and_by_the_windows(tmp_path, codec, tiled):
    path = _write(tmp_path / "a.tif", codec, short=False, tiled=tiled)
    routes = [IMAGE_ROUTES["plane"], *([IMAGE_ROUTES["window"]] if codec in WINDOW_CODECS else [])]
    for read in routes:
        np.testing.assert_array_equal(read(path), DATA)
    _write(path, codec, tiled=tiled)
    for read in routes:
        with pytest.raises(PlaneReadError, match=rf"Part 1 of a page of .*a\.tif .*{SHORT}"):
            read(path)


@pytest.mark.parametrize("route", IMAGE_ROUTES)
def test_every_image_route_refuses_a_short_piece(tmp_path, route):
    read = IMAGE_ROUTES[route]
    read(_write(tmp_path / "a.tif", short=False))
    with pytest.raises(PlaneReadError, match=rf"a\.tif .*{SHORT}"):
        read(_write(tmp_path / "a.tif"))


def test_a_run_stops_at_an_image_with_a_short_piece(tmp_path):
    _write(tmp_path / "exp/c/a.tif", short=False)
    _write(tmp_path / "exp/c/b.tif")
    result = run_described(tmp_path / "exp", YX)
    (issue,) = [issue for issue in result.issues if issue.severity == "error"]
    assert issue.code == "unreadable_planes"
    assert "b.tif" in str(issue) and "a.tif" not in str(issue)


def test_the_mask_step_and_a_mask_file_refuse_a_short_piece(tmp_path):
    for name in "ab":
        _write(tmp_path / f"exp/c/{name}.tif", short=False)
        mask = _write(tmp_path / f"masks/Cells/c/{name}.tif", short=False)
    np.testing.assert_array_equal(read_mask_file(mask), DATA)
    result = run_described(tmp_path / "exp", YX, masks_folder=tmp_path / "masks")
    _write(mask)
    with pytest.raises(ValueError, match=rf"b\.tif .*{SHORT}"):
        check_masks(result.output_folder)
    with pytest.raises(ValueError, match=rf"b\.tif .*{SHORT}"):
        read_mask_file(mask)
    with pytest.raises(ValueError, match=rf"b\.tif .*{SHORT}"):
        read_written(mask, "YX")
    found = MaskFile("Cells", "c/b.tif", "Cells/c/b.tif", "folder", (40, 32), "uint8", "YX")
    with pytest.raises(PlaneReadError, match=rf"b\.tif .*{SHORT}"):
        read_mask_window(found, tmp_path / "masks", tmp_path / "exp", bounds=WHOLE)


def test_one_short_page_of_a_mask_stack_is_refused_and_the_others_are_read(tmp_path):
    path = tmp_path / "m.tif"
    stack = np.stack([DATA, DATA[::-1]])
    with tifffile.TiffWriter(path) as tif:
        for number, plane in enumerate(stack):
            parts = [plane[:20], plane[20:30] if number else plane[20:]]
            tif.write(
                iter([_encoded(part, "lzw") for part in parts]),
                shape=plane.shape,
                dtype=plane.dtype,
                photometric="minisblack",
                compression="lzw",
                rowsperstrip=20,
                contiguous=False,
                description='{"axes": "ZYX", "shape": [2, 40, 32]}' if number == 0 else None,
                metadata=None,
            )
    np.testing.assert_array_equal(read_mask_file(path, z=0), stack[0])
    with pytest.raises(ValueError, match=rf"m\.tif .*{SHORT}"):
        read_mask_file(path, z=1)
    with tifffile.TiffFile(path) as tif, pytest.raises(PlaneReadError, match=SHORT):
        series_array(tif.series[0], path)


@pytest.mark.parametrize("bits", [8, 12])
def test_a_short_uncompressed_piece_is_refused(tmp_path, bits):
    path = tmp_path / "a.tif"
    data = DATA.astype(np.uint16) if bits == 12 else DATA
    how = {"bitspersample": 12, "rowsperstrip": 20} if bits == 12 else {"tile": (32, 16)}
    tifffile.imwrite(path, data, photometric="minisblack", metadata=None, **how)
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        np.testing.assert_array_equal(page_array(page, path), data)
        first, second, *rest = page.databytecounts
        page.databytecounts = (first, second // 2, *rest)
        with pytest.raises(PlaneReadError, match=SHORT):
            page_array(page, path)


def _same_as_tifffile(path, expected=None):
    with tifffile.TiffFile(path) as tif:
        page, series = tif.pages[0], tif.series[0]
        for ours, theirs in (
            (page_array(page, path), page.asarray()),
            (series_array(series, path), series.asarray()),
        ):
            assert (ours.dtype, ours.shape) == (theirs.dtype, theirs.shape)
            np.testing.assert_array_equal(ours, theirs)
            if expected is not None:
                np.testing.assert_array_equal(ours, expected)


@pytest.mark.parametrize("how", [{"tile": (32, 16)}, {"rowsperstrip": 9}], ids=["tiles", "strips"])
@pytest.mark.parametrize("dtype", ["u1", "i2", "u2", "u4", "f2", "f4", "f8"])
def test_complete_pages_are_the_ones_tifffile_reads(tmp_path, dtype, how):
    """The last strip and the edge tiles are shorter than the others (70 x 50 pixels)."""
    pixels = np.random.default_rng(1).integers(0, 90, (70, 50)).astype(dtype)
    predictors = [None, 3 if dtype[0] == "f" else 2]
    for order, codec, predictor in itertools.product("<>", [None, *CODECS], predictors):
        if predictor and codec in (None, "packbits"):
            continue
        tifffile.imwrite(
            tmp_path / "a.tif", pixels, byteorder=order, compression=codec, predictor=predictor,
            photometric="minisblack", metadata=None, **how,
        )  # fmt: skip
        _same_as_tifffile(tmp_path / "a.tif", pixels)


@pytest.mark.parametrize("codec", [None, "lzw", "deflate"])
def test_complete_stacks_colour_and_volumetric_pages_are_the_ones_tifffile_reads(tmp_path, codec):
    path = tmp_path / "a.tif"
    stack = np.random.default_rng(2).integers(0, 90, (3, 70, 50)).astype(np.uint16)
    for pixels, how in (
        (stack, {"imagej": True}),
        (stack, {"ome": True}),
        (stack, {"volumetric": True, "tile": (2, 32, 16)}),
        (stack, {"photometric": "rgb", "planarconfig": "separate", "tile": (32, 16)}),
        (np.moveaxis(stack, 0, -1), {"photometric": "rgb", "rowsperstrip": 9}),
    ):
        how = {"photometric": "minisblack", "compression": codec, **how}
        tifffile.imwrite(path, pixels, **how)
        _same_as_tifffile(path)


@pytest.mark.parametrize("bits", [1, 4, 10, 12])
def test_complete_packed_pixels_are_read(tmp_path, bits):
    """Each row is stored in whole bytes: 51 pixels of 12 bits in 77 bytes."""
    pixels = np.random.default_rng(3).integers(0, 2 ** min(bits, 8), (70, 51))
    pixels = pixels.astype(bool if bits == 1 else np.uint8 if bits < 8 else np.uint16)
    how = {} if bits == 1 else {"bitspersample": bits}
    tifffile.imwrite(
        tmp_path / "a.tif", pixels, rowsperstrip=9, photometric="minisblack", metadata=None, **how
    )
    _same_as_tifffile(tmp_path / "a.tif", pixels)


@pytest.mark.parametrize("codec", ["lzw", "packbits", "deflate"])
def test_forms_other_writers_use_are_read(tmp_path, codec):
    """Extra rows in the last strip, edge tiles without their part outside, absent tiles."""
    rows = np.zeros((60, 32), np.uint8)
    rows[:40] = DATA
    edge = [DATA[y : y + 32, x : x + 16] for y in (0, 32) for x in (0, 16)]
    absent = [DATA[:32, :16], None, None, DATA[8:40, 16:]]
    sparse = np.zeros((64, 32), np.uint8)
    sparse[:32, :16], sparse[32:, 16:] = absent[0], absent[3]
    for pieces, how, expected in (
        ([rows[:30], rows[30:]], {"rowsperstrip": 30}, DATA),
        (edge, {"tile": (32, 16)}, DATA),
        (absent, {"tile": (32, 16)}, sparse),
    ):
        path = tmp_path / "a.tif"
        with tifffile.TiffWriter(path) as tif:
            tif.write(
                iter([b"" if p is None else _encoded(p, codec) for p in pieces]),
                shape=expected.shape, dtype=np.uint8, compression=codec,
                photometric="minisblack", metadata=None, **how,
            )  # fmt: skip
        with tifffile.TiffFile(path) as tif:
            np.testing.assert_array_equal(page_array(tif.pages[0], path), expected)
