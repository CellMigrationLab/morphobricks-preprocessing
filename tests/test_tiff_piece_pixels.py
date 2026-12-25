"""A TIFF strip or tile that decodes to fewer pixels than its place is refused (#723).

From version 2026.11.12 tifffile fills what is missing with zeros; older versions gave an error.
Every test holds with both.
"""

import itertools
import os
import signal
import sys
import time

import imagecodecs
import numpy as np
import pytest
import tifffile

from described_tree import check_masks, run_described
from morphobricks_preprocessing import prefill_mapping, tiff_pieces
from morphobricks_preprocessing.mask_lineage import read_written
from morphobricks_preprocessing.masks import MaskFile, read_mask_file
from morphobricks_preprocessing.masks.window import read_mask_window
from morphobricks_preprocessing.piece_threads import sum_pieces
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


def test_a_run_leaves_out_an_image_with_a_short_piece(tmp_path):
    _write(tmp_path / "exp/c/a.tif", short=False)
    _write(tmp_path / "exp/c/b.tif")
    result = run_described(tmp_path / "exp", YX)
    assert result.written and result.damaged == ("c/b.tif",)
    (issue,) = [issue for issue in result.issues if issue.code == "damaged_images_left_out"]
    assert "b.tif" in str(issue) and "a.tif" not in str(issue)


def test_the_mask_step_and_a_mask_file_refuse_a_short_piece(tmp_path):
    for name in "ab":
        _write(tmp_path / f"exp/c/{name}.tif", short=False)
        mask = _write(tmp_path / f"masks/Cells/c/{name}.tif", short=False)
    np.testing.assert_array_equal(read_mask_file(mask), DATA)
    _write(mask)  # a run reads the masks' headers only
    result = run_described(tmp_path / "exp", YX, masks_folder=tmp_path / "masks")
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


def _change_tags(path, **values):
    with tifffile.TiffFile(path, mode="r+") as tif:
        for name, value in values.items():
            tif.pages[0].tags[name].overwrite(value)


def _tables(path):
    with tifffile.TiffFile(path) as tif:
        return tif.pages[0].dataoffsets, tif.pages[0].databytecounts


def _without_tables(path):
    """Rename both strip tables to private tags, as if the header had never held them."""
    content = bytearray(path.read_bytes())
    with tifffile.TiffFile(path) as tif:
        for number, code in enumerate((273, 279)):
            where = tif.pages[0].tags[code].offset
            content[where : where + 2] = (60000 + number).to_bytes(2, "little")
    path.write_bytes(content)


LISTS = r"its header lists \d+ of its \d+ strips or tiles"
EVERY_ROUTE = {
    **IMAGE_ROUTES,
    "mask file": read_mask_file,
    "written mask": lambda path: read_written(path, "YX"),
}


@pytest.mark.parametrize("route", EVERY_ROUTE)
@pytest.mark.parametrize("codec", ["zlib", None])
@pytest.mark.parametrize("missing", ["offsets and counts", "counts", "tables"])
def test_a_page_whose_header_does_not_list_every_piece_is_refused(tmp_path, route, codec, missing):
    """Without this check the pixels of the pieces not listed were whatever was in memory."""
    path = tmp_path / "a.tif"
    tifffile.imwrite(
        path, DATA, compression=codec, rowsperstrip=10, photometric="minisblack",
        metadata={"axes": "YX"},
    )  # fmt: skip
    EVERY_ROUTE[route](path)
    offsets, counts = _tables(path)
    if missing == "tables":
        _without_tables(path)
    else:
        _change_tags(path, StripByteCounts=counts[:-1])
        if missing != "counts":
            _change_tags(path, StripOffsets=offsets[:-1])
    with pytest.raises((PlaneReadError, ValueError), match=rf"a\.tif .*{LISTS}"):
        EVERY_ROUTE[route](path)


@pytest.mark.parametrize("codec", ["zlib", None])
def test_a_page_whose_header_lists_a_piece_too_many_is_read(tmp_path, codec):
    path = tmp_path / "a.tif"
    how = {"compression": codec, "rowsperstrip": 10, "photometric": "minisblack"}
    tifffile.imwrite(path, DATA, metadata={"axes": "YX"}, **how)
    offsets, counts = _tables(path)
    _change_tags(path, StripOffsets=(*offsets, offsets[-1]), StripByteCounts=(*counts, counts[-1]))
    for route in ("plane", "window", "mask file", "written mask"):
        np.testing.assert_array_equal(EVERY_ROUTE[route](path), DATA, err_msg=route)


@pytest.mark.parametrize("change", ["rows per strip", "byte count"])
def test_one_uncompressed_strip_with_a_wrong_header_value_is_read(tmp_path, change):
    """The strip holds the whole page, and its pixels follow each other whatever the header says."""
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, DATA, photometric="minisblack", metadata={"axes": "YX"})
    if change == "rows per strip":
        _change_tags(path, RowsPerStrip=10)
    else:
        _change_tags(path, StripByteCounts=DATA.size // 2)
    for route in ("plane", "mask file", "written mask"):
        np.testing.assert_array_equal(EVERY_ROUTE[route](path), DATA, err_msg=route)
    if change == "byte count":
        np.testing.assert_array_equal(IMAGE_ROUTES["window"](path), DATA)
    else:
        with pytest.raises(PlaneReadError, match=LISTS):  # its strips have no place of their own
            IMAGE_ROUTES["window"](path)


def _uncompressed_tiles(path, pieces):
    """Write uncompressed tiles of any length: their stored bytes as they are, then the header."""
    with tifffile.TiffWriter(path) as tif:
        tif.write(
            iter([piece.tobytes().ljust(512, b"\0") for piece in pieces]),
            shape=DATA.shape, dtype=np.uint8, photometric="minisblack", tile=(32, 16),
            metadata={"axes": "YX"},
        )  # fmt: skip
    _change_tags(path, TileByteCounts=tuple(piece.size for piece in pieces))
    return path


TILES = [DATA[y : y + 32, x : x + 16] for y in (0, 32) for x in (0, 16)]


@pytest.mark.parametrize("route", EVERY_ROUTE)
def test_an_uncompressed_tile_with_half_its_rows_is_refused(tmp_path, route):
    """The windows gave the pixels that follow the tile in the file: those of the next tile."""
    path = _uncompressed_tiles(tmp_path / "a.tif", [TILES[0], TILES[1][:16], *TILES[2:]])
    with pytest.raises((PlaneReadError, ValueError), match=rf"a\.tif .*{SHORT}"):
        EVERY_ROUTE[route](path)


def test_uncompressed_edge_tiles_stored_without_their_part_outside_are_read(tmp_path):
    """The lower tiles hold the 8 rows inside the page only; then also a tile cut in its width."""
    path = _uncompressed_tiles(tmp_path / "a.tif", TILES)
    for route in ("plane", "window", "cached window", "mask file"):
        np.testing.assert_array_equal(EVERY_ROUTE[route](path), DATA, err_msg=route)
    narrow = DATA[:32, :24]
    tiles = [narrow[:, :16], narrow[:, 16:]]
    with tifffile.TiffWriter(path) as tif:
        tif.write(
            iter([tile.tobytes().ljust(512, b"\0") for tile in tiles]),
            shape=narrow.shape, dtype=np.uint8, photometric="minisblack", tile=(32, 16),
            metadata={"axes": "YX"},
        )  # fmt: skip
    _change_tags(path, TileByteCounts=(512, 256))
    np.testing.assert_array_equal(read_plane(path, YX).pixels, narrow)
    window = read_window(path, YX, bounds=(3, 31, 10, 24), channels=[0])[0]
    np.testing.assert_array_equal(window, narrow[3:31, 10:24])


IMAGE_ENCODERS = {
    "lerc": lambda a: imagecodecs.lerc_encode(a, level=0),
    "jpeg2000": lambda a: imagecodecs.jpeg2k_encode(a, level=0),
    "png": imagecodecs.png_encode,
    "jpegxl": lambda a: imagecodecs.jpegxl_encode(a, lossless=True),
    "webp": lambda a: imagecodecs.webp_encode(a, lossless=True),
    "webp, old code": lambda a: imagecodecs.webp_encode(a, lossless=True),
}


@pytest.mark.parametrize("codec", IMAGE_ENCODERS)
def test_a_short_piece_of_an_image_codec_is_refused(tmp_path, codec):
    path = tmp_path / "a.tif"
    webp = codec.startswith("webp")
    pixels = np.stack([DATA] * 3, axis=-1) if webp else DATA
    for rows in (40, 30):
        pieces = [np.ascontiguousarray(p) for p in (pixels[:20], pixels[20:rows])]
        with tifffile.TiffWriter(path) as tif:
            tif.write(
                iter([bytes(IMAGE_ENCODERS[codec](piece)) for piece in pieces]),
                shape=pixels.shape, dtype=np.uint8, photometric="rgb" if webp else "minisblack",
                compression=codec.split(",")[0], rowsperstrip=20, metadata=None,
            )  # fmt: skip
        if "old" in codec:
            _change_tags(path, Compression=34927)
        with tifffile.TiffFile(path) as tif:
            if rows == 40:
                np.testing.assert_array_equal(page_array(tif.pages[0], path), pixels)
                continue
            with pytest.raises((PlaneReadError, ValueError)):
                page_array(tif.pages[0], path)


def test_every_codec_tifffile_decodes_is_counted_compared_or_named_as_not_noticed():
    """A codec a later tifffile adds must be put in one of the groups before it is read."""
    decoded = set()
    for code in range(1, 65536):
        try:
            tifffile.TIFF.DECOMPRESSORS[code]
        except KeyError:
            continue
        decoded.add(code)
    ccitt = {2, 3, 4}
    counted = tiff_pieces._COUNTED_COMPRESSIONS
    assert {1, 5, 8, 34887} <= decoded
    assert decoded <= counted | set(tifffile.TIFF.IMAGE_COMPRESSIONS) | ccitt
    assert not counted & (set(tifffile.TIFF.IMAGE_COMPRESSIONS) | ccitt)


def test_a_grey_jpeg_page_and_series_have_the_shape_tifffile_gives(tmp_path):
    pixels = np.add.outer(np.arange(64), np.arange(48)).astype(np.uint8)
    tifffile.imwrite(
        tmp_path / "a.tif", pixels, compression="jpeg", photometric="minisblack", metadata=None
    )
    _same_as_tifffile(tmp_path / "a.tif")


def test_no_reader_returns_pixels_that_no_piece_filled(tmp_path, monkeypatch):
    """A second safety: here the list of pieces itself loses one."""
    path = _write(tmp_path / "a.tif", short=False)
    gaps = r"its strips or tiles hold \d+ of 1280 pixels"
    boxes = tiff_pieces._box_pieces
    monkeypatch.setattr(tiff_pieces, "_box_pieces", lambda *args: list(boxes(*args))[:-1])
    with pytest.raises(PlaneReadError, match=gaps):
        IMAGE_ROUTES["window"](path)
    monkeypatch.setattr(tiff_pieces, "piece_count", lambda *args: 3)
    with pytest.raises(PlaneReadError, match=gaps):
        IMAGE_ROUTES["plane"](path)


@pytest.mark.parametrize("threads", [0, 1, 4])
def test_the_first_of_several_damaged_pieces_is_named(tmp_path, monkeypatch, threads):
    monkeypatch.setattr(tifffile.TiffPage, "maxworkers", threads)
    path = tmp_path / "a.tif"
    data = np.random.default_rng(0).integers(0, 900, (3000, 40)).astype(np.uint16)
    tifffile.imwrite(path, data, photometric="minisblack", compression="zlib", rowsperstrip=1)
    with tifffile.TiffFile(path) as tif:
        offsets = tif.pages[0].dataoffsets
    with open(path, "r+b") as stream:
        for piece in (1234, 1235, 1237, 2900):
            stream.seek(offsets[piece])
            stream.write(b"\xff" * 8)
    for _ in range(5):
        with pytest.raises(PlaneReadError, match=r"Part 1234 of a page of .*a\.tif"):
            read_plane(path, YX)


@pytest.mark.parametrize("threads", [1, 4])
def test_an_error_stops_the_other_threads_and_the_first_piece_gives_it(threads):
    begun = []

    def work(number):
        begun.append(number)
        if number == 10:
            time.sleep(0.05)  # later pieces fail before it
        if number >= 10:
            raise ValueError(f"piece {number}")
        return number

    with pytest.raises(ValueError, match="^piece 10$"):
        sum_pieces(work, 10_000, threads)
    assert len(begun) <= 10 + threads
    assert sum_pieces(lambda number: number, 10_000, threads) == sum(range(10_000))
    assert sum_pieces(lambda number: number, 0, threads) == 0


@pytest.mark.skipif(sys.platform == "win32", reason="a process cannot interrupt itself so there")
def test_an_interrupt_stops_the_threads():
    done = []

    def work(number):
        if number == 20:
            os.kill(os.getpid(), signal.SIGINT)
        time.sleep(0.01)
        done.append(number)
        return 1

    with pytest.raises(KeyboardInterrupt):
        sum_pieces(work, 1000, 4)
    assert len(done) < 200
    stopped_at = len(done)
    time.sleep(0.1)
    assert len(done) == stopped_at
