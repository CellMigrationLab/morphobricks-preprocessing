"""Every page of an uncompressed stack is read from its own header, not from the first page's.

tifffile decides from the first page that pixels are stored in one run. A later page with gaps
between its strips, strips in another order or no pixels at all was then read wrong, with no error.
"""

import struct
import subprocess
import sys
import textwrap
from pathlib import Path

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import iter_planes, plane_layout, prefill_mapping
from morphobricks_preprocessing.mask_lineage import read_written
from morphobricks_preprocessing.masks import read_mask_file
from morphobricks_preprocessing.masks.parts import is_contiguous
from morphobricks_preprocessing.plane_channels import _decode_memory, read_xyc_plane
from morphobricks_preprocessing.planes import PlaneReadError, read_plane
from morphobricks_preprocessing.tiff_pieces import page_array, series_array
from morphobricks_preprocessing.window_reader import WindowReader
from morphobricks_preprocessing.windows import read_window

STACK = np.random.default_rng(0).integers(1, 60000, (3, 64, 48)).astype(np.uint16)
ZYX = prefill_mapping("ZYX")
WHOLE = (0, 64, 0, 48)
STRIPS = {"photometric": "minisblack", "rowsperstrip": 16}
TILES = {"photometric": "minisblack", "tile": (16, 48)}  # one tile across: also one run


def _move(path, number, order=(0, 1, 2, 3), *, gap=64, absent=False, short=None):
    """Store the strips of one page at the end of the file, in ``order``, with a gap after each.

    Their old place is overwritten. ``absent``: the page is not stored (offsets and counts 0).
    ``short``: the strip that loses its last half.
    """
    content = bytearray(path.read_bytes())
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[number].aspage() if number else tif.pages[0]
        offsets, counts = list(page.dataoffsets), list(page.databytecounts)
        kind, endian, big = "Tile" if page.is_tiled else "Strip", tif.byteorder, tif.is_bigtiff
        tags = [page.tags[f"{kind}{name}"].offset for name in ("Offsets", "ByteCounts")]
    stored = [bytes(content[a : a + n]) for a, n in zip(offsets, counts, strict=True)]
    for a, n in zip(offsets, counts, strict=True):
        content[a : a + n] = b"\x05" * n
    if short is not None:
        counts[short] //= 2
    for index in order:
        offsets[index] = len(content)
        content += stored[index][: counts[index]] + b"\x07" * gap
    if absent:
        offsets = counts = [0] * len(offsets)
    for tag, values in zip(tags, (offsets, counts), strict=True):
        # A table of its own: tifffile writes one table of byte counts for all pages of a stack.
        where = len(content)
        content += struct.pack(f"{endian}{len(values)}{'Q' if big else 'I'}", *values)
        if len(values) == 1:
            (where,) = values
        entry = struct.pack(
            f"{endian}HQQ" if big else f"{endian}HII", 16 if big else 4, len(values), where
        )
        content[tag + 2 : tag + 2 + len(entry)] = entry
    path.write_bytes(content)


def _stack(path, how=STRIPS, kind="ome"):
    tifffile.imwrite(path, STACK, metadata={"axes": "ZYX"}, **{kind: True}, **how)
    return path


def _overwrite(path, tag, value):
    with tifffile.TiffFile(path, mode="r+") as tif:
        for page in tif.pages:
            page.aspage().tags[tag].overwrite(value)


def _in_blocks(path, z):
    """Read a plane as a run reads one over its limit, in the smallest blocks."""
    limit = plane_layout(path, ZYX, memory_limit=1).block_memory_estimate
    for plane in iter_planes(path, ZYX, memory_limit=limit):
        if plane.z == z:
            assert plane.in_blocks
            whole = np.zeros(plane.shape, plane.dtype)
            for block in plane.blocks():
                rows, cols = block.pixels.shape
                whole[block.y : block.y + rows, block.x : block.x + cols] = block.pixels
            return whole
    raise AssertionError(f"no plane {z}")


def _cached_window(path, z):
    with WindowReader(path, ZYX, cache_bytes=1 << 20) as reader:
        return reader.read_window(bounds=WHOLE, z=z, channels=[0])[0]


ROUTES = {
    "plane": lambda path, z: read_plane(path, ZYX, z=z).pixels,
    "plane in blocks": _in_blocks,
    "channels of a plane": lambda path, z: read_xyc_plane(path, ZYX, z=z)[0],
    "window": lambda path, z: read_window(path, ZYX, bounds=WHOLE, z=z, channels=[0])[0],
    "cached window": _cached_window,
    "mask plane": lambda path, z: read_mask_file(path, z=z),
    "written mask": lambda path, z: read_written(path, "ZYX")[z],
}


def _all_right(path, expected, absent=None):
    """Compare every route. The plane ``absent`` is not stored: an image of zeros, no mask."""
    for name, read in ROUTES.items():
        for z, plane in enumerate(expected):
            if absent is not None and name in ("written mask", "mask plane" if z == absent else ""):
                with pytest.raises(ValueError, match="stores no pixels"):
                    read(path, z)
                continue
            np.testing.assert_array_equal(read(path, z), plane, err_msg=f"{name}, z={z}")


@pytest.mark.parametrize(
    ("kind", "how"),
    [("ome", STRIPS), ("ome", TILES), ("imagej", STRIPS)],
    ids=["ome strips", "ome tiles", "imagej strips"],
)
@pytest.mark.parametrize("number", [1, 2], ids=["middle page", "last page"])
@pytest.mark.parametrize(
    "change",
    [
        {},
        {"order": (3, 2, 1, 0)},
        {"order": (0, 2, 1, 3), "gap": 0},
        {"absent": True},
    ],
    ids=["gaps", "reversed", "two swapped", "absent"],
)
def test_a_later_page_stored_otherwise_is_read_right(tmp_path, kind, how, number, change):
    path = _stack(tmp_path / "a.tif", how, kind)
    _all_right(path, STACK)  # its intact neighbour
    _move(path, number, **change)
    expected = STACK.copy()
    if change.get("absent"):
        expected[number] = 0
    _all_right(path, expected, number if change.get("absent") else None)


def test_the_first_page_with_gaps_and_the_others_in_one_run(tmp_path):
    path = _stack(tmp_path / "a.tif")
    _move(path, 0)
    _all_right(path, STACK)


def test_a_page_that_starts_in_its_place_but_continues_elsewhere_is_read_right(tmp_path):
    """The pages follow each other by their first strips: tifffile takes the stack for one run."""
    path = _stack(tmp_path / "a.tif")
    content = bytearray(path.read_bytes())
    with tifffile.TiffFile(path) as tif:
        a, b, c, d = tif.pages[1].dataoffsets
    content[b : b + 1536], content[c : c + 1536] = content[c : c + 1536], content[b : b + 1536]
    path.write_bytes(content)
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[1].aspage().tags["StripOffsets"].overwrite((a, c, b, d))
    with tifffile.TiffFile(path) as tif:
        assert tif.series[0].dataoffset is not None
        np.testing.assert_array_equal(series_array(tif.series[0], path), STACK)
    _all_right(path, STACK)


@pytest.mark.parametrize(
    "form", [{"byteorder": ">"}, {"bigtiff": True}, {"byteorder": ">", "bigtiff": True}], ids=str
)
@pytest.mark.parametrize("change", [{}, {"order": (3, 1, 0, 2)}], ids=["gaps", "another order"])
def test_big_endian_and_bigtiff_files_are_read_right(tmp_path, form, change):
    path = _stack(tmp_path / "a.tif", {**STRIPS, **form})
    _move(path, 1, **change)
    _all_right(path, STACK)


def test_the_reduced_pictures_of_a_stack_are_read_right(tmp_path):
    """A pyramid keeps its smaller pictures in SubIFDs: each has a header of its own too."""
    path, small = tmp_path / "a.tif", STACK[:, ::2, ::2]
    with tifffile.TiffWriter(path, ome=True) as tif:
        tif.write(STACK, subifds=1, metadata={"axes": "ZYX"}, **STRIPS)
        tif.write(small, subfiletype=1, photometric="minisblack", rowsperstrip=8)
    _move(path, 1)
    _all_right(path, STACK)
    content = bytearray(path.read_bytes())
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[1].aspage().pages[0].aspage()  # the second plane's reduced picture
        (a, b, c, d), size = page.dataoffsets, page.databytecounts[0]
    content[a : a + size], content[c : c + size] = content[c : c + size], content[a : a + size]
    path.write_bytes(content)
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[1].aspage().pages[0].aspage().tags["StripOffsets"].overwrite((c, b, a, d))
    with tifffile.TiffFile(path) as tif:
        np.testing.assert_array_equal(series_array(tif.series[0].levels[1], path), small)
    _all_right(path, STACK)


def test_one_strip_per_page_is_read_wherever_it_is(tmp_path):
    path = _stack(tmp_path / "a.tif", {"photometric": "minisblack"})
    _move(path, 1, (0,))
    _all_right(path, STACK)
    _move(path, 1, (0,), absent=True)
    _all_right(path, np.stack([STACK[0], np.zeros_like(STACK[0]), STACK[2]]), 1)


def test_channels_and_time_points_are_read_right(tmp_path):
    pixels = np.random.default_rng(1).integers(1, 60000, (2, 3, 64, 48)).astype(np.uint16)
    path, mapping = tmp_path / "a.tif", prefill_mapping("TCYX")
    tifffile.imwrite(path, pixels, ome=True, metadata={"axes": "TCYX"}, **STRIPS)
    _move(path, 2)  # t=0, c=2
    _move(path, 4, (2, 0, 3, 1))  # t=1, c=1
    _move(path, 5, absent=True)  # t=1, c=2
    pixels[1, 2] = 0
    for t in range(2):
        np.testing.assert_array_equal(read_xyc_plane(path, mapping, t=t), pixels[t])
        window = read_window(path, mapping, bounds=WHOLE, t=t, channels=[0, 1, 2])
        np.testing.assert_array_equal(np.stack(list(window)), pixels[t])
        for c in range(3):
            plane = read_plane(path, mapping, t=t, c=c).pixels
            np.testing.assert_array_equal(plane, pixels[t, c], err_msg=f"t={t}, c={c}")


@pytest.mark.parametrize("route", ROUTES)
def test_a_short_strip_of_a_later_page_is_refused(tmp_path, route):
    """tifffile gives a later page the byte counts of the first: its own say the strip is short."""
    path = _stack(tmp_path / "a.tif")
    _move(path, 1, short=2)
    np.testing.assert_array_equal(read_plane(path, ZYX, z=2).pixels, STACK[2])
    with pytest.raises((PlaneReadError, ValueError), match=r"a\.tif .*it holds 768 of 1536 bytes"):
        ROUTES[route](path, 1)


def test_a_page_of_another_height_is_refused(tmp_path):
    path = _stack(tmp_path / "a.tif")
    _move(path, 1)
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[1].aspage().tags["ImageLength"].overwrite(60)
    for route in ("plane", "window", "mask plane"):
        with pytest.raises((PlaneReadError, ValueError), match="not that of the first page"):
            ROUTES[route](path, 1)


def test_the_memory_of_a_page_read_in_pieces_is_counted(tmp_path):
    path = _stack(tmp_path / "a.tif")
    _move(path, 1)
    with tifffile.TiffFile(path) as tif:
        first, second = tif.series[0].pages[0], tif.series[0].pages[1]
        assert _decode_memory(first.keyframe, first) == 0
        assert _decode_memory(second.keyframe, second) > 0


def test_no_header_is_read_again_for_an_ordinary_stack(tmp_path, monkeypatch):
    """The later pages of a stack are light on purpose: thousands of full headers take seconds."""
    path = _stack(tmp_path / "a.tif")
    again = []
    aspage = tifffile.TiffFrame.aspage
    monkeypatch.setattr(
        tifffile.TiffFrame, "aspage", lambda self: again.append(self.index) or aspage(self)
    )
    for z in range(3):
        ROUTES["plane"](path, z), ROUTES["window"](path, z)
    read_written(path, "ZYX")
    assert again == []
    _move(path, 1)
    again.clear()
    ROUTES["plane"](path, 1), ROUTES["plane"](path, 2)
    assert again == [1]


def _lsm(path, *, gap):
    """Write three channels, each in one strip, under the Zeiss tag; with a gap between them."""
    pixels = np.random.default_rng(2).integers(1, 200, (3, 64, 48)).astype(np.uint8)
    how = {"photometric": "rgb", "planarconfig": "separate", "metadata": None}
    with tifffile.TiffWriter(path, byteorder="<") as tif:
        tif.write(pixels, extratags=[(34412, 7, 8, b"\0" * 8, True)], **how)
        tif.write(pixels[:, ::4, ::4], **how)  # its thumbnail
    if gap:
        _move(path, 0, (0, 1, 2))
    return pixels


@pytest.mark.parametrize("gap", [False, True])
def test_the_channels_of_an_lsm_page_are_read_where_the_header_puts_them(tmp_path, gap):
    path = tmp_path / "a.lsm"
    pixels = _lsm(path, gap=gap)
    with tifffile.TiffFile(path) as tif:
        assert tif.pages[0].is_lsm and tif.pages[0].is_contiguous
        np.testing.assert_array_equal(page_array(tif.pages[0], path), pixels)


ONE_ROUTES = {
    "plane": lambda path: read_plane(path, prefill_mapping("YX")).pixels,
    "window": lambda path: read_window(path, prefill_mapping("YX"), bounds=WHOLE, channels=[0])[0],
    "mask": read_mask_file,
    "written mask": lambda path: read_written(path, "YX"),
}


@pytest.mark.parametrize("route", ONE_ROUTES)
def test_strips_that_the_rows_per_strip_hide_are_refused_when_stored_apart(tmp_path, route):
    """Four strips, but 64 rows per strip for 64 rows: tifffile keeps the first strip only."""
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, STACK[0], metadata={"axes": "YX"}, **STRIPS)
    _move(path, 0)
    np.testing.assert_array_equal(ONE_ROUTES[route](path), STACK[0])
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags["RowsPerStrip"].overwrite(64)
    with pytest.raises(
        (PlaneReadError, ValueError), match=r"a\.tif .*lists 4 strips, but .* save it again"
    ):
        ONE_ROUTES[route](path)


@pytest.mark.parametrize("route", ONE_ROUTES)
def test_strips_that_the_rows_per_strip_hide_are_read_when_they_are_one_run(tmp_path, route):
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, STACK[0], metadata={"axes": "YX"}, **STRIPS)
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags["RowsPerStrip"].overwrite(64)
    np.testing.assert_array_equal(ONE_ROUTES[route](path), STACK[0])


WHOLE_PLANES = ("plane", "channels of a plane", "mask plane", "written mask")


@pytest.mark.parametrize("route", WHOLE_PLANES)
def test_one_strip_with_no_rows_per_strip_is_read_right(tmp_path, route):
    """A header that gives 0 rows per strip: a page in one strip is one run all the same."""
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, STACK, ome=True, metadata={"axes": "ZYX"}, photometric="minisblack")
    expected = [ROUTES[route](path, z) for z in range(3)]
    _overwrite(path, "RowsPerStrip", 0)
    with tifffile.TiffFile(path) as tif:
        assert tif.pages[0].rowsperstrip == 0
    for z, plane in enumerate(expected):
        np.testing.assert_array_equal(ROUTES[route](path, z), plane)


@pytest.mark.parametrize("route", ["plane", "mask", "written mask"])
def test_one_page_with_no_rows_per_strip_is_read_right(tmp_path, route):
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, STACK[0], metadata={"axes": "YX"}, photometric="minisblack")
    _overwrite(path, "RowsPerStrip", 0)
    np.testing.assert_array_equal(ONE_ROUTES[route](path), STACK[0])


def _metamorph(path, *, gap):
    """Write a MetaMorph stack: one header, which lists the strips of the first plane only."""
    times = struct.pack("<18I", *[1, 1, 2450000, 0, 2450000, 0] * 3)
    tags = [(33628, 4, 1, 0, True), (33629, 5, 9, (1,) * 18, True)]
    tifffile.imwrite(path, STACK[0], byteorder="<", metadata=None, extratags=tags, **STRIPS)
    content = bytearray(path.read_bytes())
    (start,) = struct.unpack("<I", content[4:8])
    (number,) = struct.unpack("<H", content[start : start + 2])
    for entry in range(start + 2, start + 2 + 12 * number, 12):
        code = struct.unpack("<H", content[entry : entry + 2])[0]
        if code in (33628, 33629):
            values = times if code == 33629 else struct.pack("<2I", 4, 0)
            count = 3 if code == 33629 else 1
            content[entry + 4 : entry + 12] = struct.pack("<II", count, len(content))
            content += values
    first = len(content)
    path.write_bytes(content + STACK.tobytes())
    offsets = [first + 1536 * n for n in range(4)]
    if gap:
        offsets[3] += 1536
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags["StripOffsets"].overwrite(tuple(offsets))


def test_a_metamorph_stack_is_read_only_when_its_first_plane_is_one_run(tmp_path):
    path = tmp_path / "a.stk"
    _metamorph(path, gap=False)
    np.testing.assert_array_equal(read_written(path, "ZYX"), STACK)
    for counts in ((0,) * 4, (STACK.nbytes,) * 4):  # as some writers give them: not used
        with tifffile.TiffFile(path, mode="r+") as tif:
            tif.pages[0].tags["StripByteCounts"].overwrite(counts)
        np.testing.assert_array_equal(read_written(path, "ZYX"), STACK)
        np.testing.assert_array_equal(read_mask_file(path, z=1), STACK[1])
    _metamorph(path, gap=True)
    with pytest.raises(ValueError, match=r"a\.stk cannot be read: .*not where the other planes"):
        read_written(path, "ZYX")


def test_a_page_in_the_second_file_of_an_ome_set_is_read_right(tmp_path):
    """tifffile closes the other files of a set: the header is read again all the same."""
    names = ["a.ome.tif", "b.ome.tif"]
    uuids = [f"urn:uuid:00000000-0000-0000-0000-00000000000{n}" for n in (1, 2)]
    data = "".join(
        f'<TiffData IFD="{z % 2}" FirstZ="{z}" PlaneCount="1"><UUID FileName="{names[z // 2]}">'
        f"{uuids[z // 2]}</UUID></TiffData>"
        for z in range(4)
    )
    pixels = np.concatenate([STACK, STACK[:1, ::-1]])
    for n, name in enumerate(names):
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?><OME '
            'xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06" '
            f'UUID="{uuids[n]}"><Image ID="Image:0"><Pixels ID="Pixels:0" '
            'DimensionOrder="XYZCT" Type="uint16" SizeX="48" SizeY="64" SizeZ="4" SizeC="1" '
            f'SizeT="1"><Channel ID="Channel:0:0"/>{data}</Pixels></Image></OME>'
        )
        tifffile.imwrite(
            tmp_path / name, pixels[2 * n : 2 * n + 2], description=xml, metadata=None, **STRIPS
        )
    _move(tmp_path / names[1], 1)
    for z in range(4):
        plane = read_plane(tmp_path / names[0], ZYX, z=z).pixels
        np.testing.assert_array_equal(plane, pixels[z], err_msg=f"z={z}")


@pytest.mark.parametrize("change", [{}, {"order": (3, 2, 1, 0)}], ids=["gaps", "reversed"])
def test_a_mask_plane_read_at_its_place_follows_each_page(tmp_path, change):
    """Pages that are not the mask's planes (here rows by depth) are still read by their header."""
    path, data = tmp_path / "m.tif", np.moveaxis(STACK, 0, 1)[:5]  # YZX: each page is one row
    data = np.repeat(data, 22, axis=1)[:, :64]
    tifffile.imwrite(path, data, metadata={"axes": "YZX"}, **STRIPS)
    with tifffile.TiffFile(path) as tif:
        assert is_contiguous(tif.series[0])
    np.testing.assert_array_equal(read_mask_file(path, z=40), data[:, 40])
    _move(path, 2, **change)
    for z in (0, 40, 63):
        np.testing.assert_array_equal(read_mask_file(path, z=z), data[:, z])
    with tifffile.TiffFile(path) as tif:
        assert tif.series[0].dataoffset is not None and not is_contiguous(tif.series[0])


def test_the_script_of_the_changelog_finds_the_files_read_wrong(tmp_path):
    """Users of older releases check their files with it: it needs tifffile alone."""
    changelog = (Path(__file__).parents[1] / "CHANGELOG.md").read_text(encoding="utf-8")
    entry = changelog[changelog.index("Later pages of an uncompressed TIFF stack") :]
    script = tmp_path / "check_stack.py"
    script.write_text(textwrap.dedent(entry.split("```python\n")[1].split("```")[0]), "utf-8")
    files = tmp_path / "data/day 1"
    files.mkdir(parents=True)
    expected = {}

    def add(name, said, how=STRIPS, **change):
        path = _stack(files / name, how)
        if "number" in change:
            _move(path, change.pop("number"), **change)
        expected[name] = said
        return path

    add("ordinary.tif", "not affected")
    add("one strip.tif", "not affected", {"photometric": "minisblack"})
    add("one strip moved.tif", "not affected", {"photometric": "minisblack"}, number=1, order=(0,))
    add("compressed.tif", "not affected", {**STRIPS, "compression": "zlib"}, number=1)
    add("gaps.TIF", "pages [2] could be read wrong", number=1)
    add("tiles.tiff", "pages [3] could be read wrong", TILES, number=2, order=(1, 0, 2, 3), gap=0)
    add("absent.tif", "pages [2] could be read wrong", number=1, absent=True)
    tifffile.imwrite(files / "hidden in one run.tif", STACK[0], **STRIPS)
    _overwrite(files / "hidden in one run.tif", "RowsPerStrip", 64)
    expected["hidden in one run.tif"] = "not affected"
    tifffile.imwrite(files / "hidden apart.tif", STACK[0], **STRIPS)
    _move(files / "hidden apart.tif", 0)
    _overwrite(files / "hidden apart.tif", "RowsPerStrip", 64)
    expected["hidden apart.tif"] = "pages [1] could be read wrong"
    with tifffile.TiffWriter(files / "thumbnail first.tif") as tif:
        tif.write(STACK[0, ::4, ::4], photometric="minisblack")
        tif.write(STACK, metadata={"axes": "ZYX"}, **STRIPS)
    _move(files / "thumbnail first.tif", 2)
    expected["thumbnail first.tif"] = "pages [3] could be read wrong"
    with tifffile.TiffWriter(files / "two images.tif") as tif:  # each is judged by its own pages
        tif.write(STACK[0], **STRIPS)
        tif.write(STACK[1].astype(np.uint8), **STRIPS)
    _move(files / "two images.tif", 1)
    expected["two images.tif"] = "not affected"
    _metamorph(files / "no sizes.stk", gap=False)
    _overwrite(files / "no sizes.stk", "StripByteCounts", (0,) * 4)
    expected["no sizes.stk"] = "pages [1"  # named although it is read right: the changelog says so
    (files / "broken.tif").write_bytes(b"not a TIFF file")
    expected["broken.tif"] = "not checked (not a TIFF file"

    def run(*arguments):
        command = [sys.executable, str(script), *map(str, arguments)]
        done = subprocess.run(command, capture_output=True, text=True, check=True)
        lines = [line.rsplit(" - ", 1) for line in done.stdout.splitlines()]
        return {Path(path).name: said for path, said in lines}

    found = run(tmp_path / "data")
    assert set(found) == set(expected)
    for name, said in expected.items():
        assert found[name].startswith(said), (name, found[name])
    assert run(files / "gaps.TIF", files / "ordinary.tif") == {
        name: expected[name] for name in ("gaps.TIF", "ordinary.tif")
    }
