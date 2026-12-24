"""A TIFF stack cut at any byte is refused or read right, never taken for a shorter stack.

An OME-TIFF or a TIFF without metadata cut exactly between two pages opened as a complete stack of
the pages before the cut (issue #910 left this case). The last page's header links to a page that
is not in the file; complete files, in whatever form, have no such link.
"""

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, preflight
from morphobricks_preprocessing.metadata import inspect_tiff
from morphobricks_preprocessing.planes import PlaneReadError, read_plane
from morphobricks_preprocessing.tiff_incomplete import _header_cut

PLANES = 3
PIXELS = np.random.default_rng(0).integers(1, 200, (PLANES, 8, 8), dtype=np.uint8)
KINDS = ("plain", "ome", "tifffile", "imagej", "two series")
WAYS = {
    "strips": {},
    "zlib": {"compression": "zlib"},
    "tiles": {"tile": (16, 16)},
    "bigtiff": {"bigtiff": True},
}
FILES = [(kind, way) for kind in KINDS for way in WAYS if (kind, way) != ("imagej", "bigtiff")]


def write(path, kind, way="strips", pixels=PIXELS):
    how = {"photometric": "minisblack", **WAYS[way]}
    writer = {"bigtiff": how.pop("bigtiff", False), "ome": kind == "ome"}
    how["software"] = False  # a shorter header: fewer places to cut
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(path, imagej=kind == "imagej", **writer) as tif:
        if kind == "plain":
            for plane in pixels:
                tif.write(plane, metadata=None, contiguous=False, **how)
            return path
        for series in (pixels, pixels[:2]) if kind == "two series" else (pixels,):
            tif.write(series, metadata={"axes": "TYX"}, **how)
    return path


def cut_between_pages(path, page):
    with tifffile.TiffFile(path) as tif:
        start = tif.pages[page].offset
    path.write_bytes(path.read_bytes()[:start])


@pytest.mark.parametrize(("kind", "way"), FILES)
def test_a_stack_cut_at_any_byte_is_refused_or_read_right(tmp_path, kind, way):
    """Every byte of the file for each kind, and every fifth of its tiled and BigTIFF forms."""
    path = write(tmp_path / "a.tif", kind, way)
    whole, complete = path.read_bytes(), inspect_tiff(path)
    assert complete.readable and complete.shape == PIXELS.shape
    refused = 0
    for size in range(0, len(whole), 1 if way in ("strips", "zlib") else 5):
        path.write_bytes(whole[:size])
        found = inspect_tiff(path)
        if not found.readable:
            refused += "the file is incomplete: " in found.error
            continue
        assert found.shape == PIXELS.shape, size  # never fewer planes
        mapping = AxisMapping(axes=found.axes, roles=("T", "Y", "X"))
        for t in range(PLANES):
            try:
                plane = read_plane(path, mapping, t=t).pixels
            except PlaneReadError:
                continue
            assert np.array_equal(plane, PIXELS[t]), (size, t)
    assert refused > 0


@pytest.mark.parametrize("page", [2, 3, 4])
@pytest.mark.parametrize("kind", ["plain", "ome"])
def test_a_run_stops_on_a_stack_cut_between_two_planes(tmp_path, kind, page):
    root = tmp_path / "exp"
    pixels = np.concatenate([PIXELS, PIXELS])[:5]
    good, bad = "ctrl/rep1/a.tif", "ctrl/rep1/b.tif"
    write(root / good, kind, pixels=pixels)
    cut_between_pages(write(root / bad, kind, pixels=pixels), page)
    with tifffile.TiffFile(root / bad) as tif:
        assert tif.series[0].shape == (page, 8, 8)  # tifffile opens it as a shorter stack
    axes = "TYX" if kind == "ome" else "IYX"
    mapping = AxisMapping(axes=axes, roles=("T", "Y", "X"))
    result = run_described(root, mapping, output_folder=tmp_path / "out")
    assert not result.written
    (found,) = [issue for issue in result.issues if issue.code == "unreadable_tiff"]
    assert found.is_error and found.paths == (bad,)
    assert "incomplete" in found.message and "Copy the images again" in found.action
    # The header's own message, which the notebook shows for one image, says what is wrong.
    assert "is missing or cut and the end of the file is missing" in inspect_tiff(root / bad).error


def test_a_link_back_to_an_earlier_page_ends_the_search_and_is_no_cut(tmp_path):
    path = write(tmp_path / "a.tif", "plain")
    with tifffile.TiffFile(path) as tif:
        second, last = tif.pages[1].offset, tif.pages[2].offset
        entries = len(tif.pages[2].tags) * 12
    with open(path, "r+b") as handle:
        handle.seek(last + 2 + entries)
        handle.write(second.to_bytes(4, "little"))
    with tifffile.TiffFile(path) as tif:
        assert not _header_cut(tif)


def test_a_check_names_every_cut_stack_at_once(tmp_path):
    """Those cut inside the last plane's pixels too, not only in a second run."""
    root = tmp_path / "exp"
    pixels = np.random.default_rng(1).integers(1, 200, (6, 64, 64), dtype=np.uint8)
    write(root / "ctrl/rep1/whole.tif", "tifffile", "zlib", pixels)
    cut = [f"ctrl/rep1/cut_{share}.tif" for share in (30, 50, 70, 90, 96)]
    for rel in cut:
        path = write(root / rel, "tifffile", "zlib", pixels)
        path.write_bytes(path.read_bytes()[: path.stat().st_size * int(rel[-6:-4]) // 100])
    found = [issue for issue in preflight(root).issues if issue.is_error]
    assert [(issue.code, sorted(issue.paths)) for issue in found] == [("unreadable_tiff", cut)]


@pytest.mark.parametrize("way", ["strips", "zlib"])
def test_an_image_of_one_plane_cut_inside_its_pixels_is_unreadable(tmp_path, way):
    path = write(tmp_path / "a.tif", "plain", way, PIXELS[:1])
    assert inspect_tiff(path).readable
    path.write_bytes(path.read_bytes()[:-9])
    assert "the pixels of its last page are cut" in inspect_tiff(path).error
