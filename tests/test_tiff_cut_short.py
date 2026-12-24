"""A TIFF stack cut short is refused as other unreadable images are, naming the file (#910).

An interrupted copy or a full disk leaves the start of the file. ``tifffile`` finds a page's
header only when that page is asked for, so a stack whose first page announces the others opens,
and the pages lost raised ``tifffile``'s own ``IndexError`` or ``TiffFileError``. A file cut in
its first header, and a page whose own pixels are cut, were refused already.
"""

import json
import re

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import RunMode, prefill_mapping
from morphobricks_preprocessing.discovery_report import REPORT_FILENAME
from morphobricks_preprocessing.plane_channels import read_xyc_plane, xyc_plane_memory
from morphobricks_preprocessing.planes import PlaneReadError, iter_planes, plane_layout, read_plane
from morphobricks_preprocessing.run.staging import STAGING_FOLDER
from morphobricks_preprocessing.windows import read_window

TYX = prefill_mapping("TYX")
PLANES, SIDE = 5, 256
IN_BLOCKS = 4_000_000  # bytes: a plane of these files is then read in blocks
KINDS = {
    "uncompressed": {},
    "strips": {"rowsperstrip": 32},
    "zlib": {"compression": "zlib", "rowsperstrip": 32},
    "tiles": {"compression": "zlib", "tile": (64, 64)},
    "imagej": {"imagej": True},
}


def write_stack(path, seed=0, **kind):
    """Write a time stack and return where the header of each page starts."""
    pixels = np.random.default_rng(seed).integers(0, 200, (PLANES, SIDE, SIDE), dtype=np.uint16)
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(path, pixels, photometric="minisblack", metadata={"axes": "TYX"}, **kind)
    with tifffile.TiffFile(path) as tif:
        return [int(page.offset) for page in tif.pages]


def cut(path, size):
    path.write_bytes(path.read_bytes()[:size])


def missing(path, page):
    """Return the pattern of the refusal: the page, the file, and what to do."""
    named = re.escape(f"Page {page} of {path} is missing from the file.")
    return f"^{named} The file is damaged or incomplete: copy it again from the original"


CUTS = [(kind, place) for kind in KINDS for place in ("page list", "page header")]
CUTS += [("uncompressed", "pixels"), ("strips", "pixels")]  # their headers follow all the pixels


@pytest.fixture(params=CUTS, ids=lambda param: "-".join(param).replace(" ", "-"))
def stack(request, tmp_path):
    """A stack cut before the header of its third page, inside it, or in the middle of its pixels.

    Returns the file and the first page whose header is lost.
    """
    kind, place = request.param
    path = tmp_path / "stack.tif"
    headers = write_stack(path, **KINDS[kind])
    if place == "pixels":
        cut(path, path.stat().st_size // 2)
        return path, 1
    cut(path, headers[2] + (0 if place == "page list" else 20))
    return path, 2


def test_reading_a_lost_page_names_the_file_and_what_to_do(stack):
    path, lost = stack
    with pytest.raises(PlaneReadError, match=missing(path, lost)):
        read_plane(path, TYX, t=lost)
    with pytest.raises(PlaneReadError, match=missing(path, lost)):
        read_xyc_plane(path, TYX, t=lost)
    with pytest.raises(PlaneReadError, match=missing(path, lost)):
        read_window(path, TYX, bounds=(0, 8, 0, 8), channels=[0], t=lost)
    with pytest.raises(PlaneReadError, match=missing(path, lost)):
        list(iter_planes(path, TYX))


def test_the_memory_of_a_cut_stack_is_still_planned_and_its_blocks_refused(stack):
    """A lost page counts as the first one in the plan, as a page no file holds always did."""
    path, lost = stack
    assert xyc_plane_memory(path, TYX, t=lost) > 0
    assert plane_layout(path, TYX, memory_limit=IN_BLOCKS).in_blocks
    with pytest.raises(PlaneReadError, match=missing(path, lost)):
        for plane in iter_planes(path, TYX, memory_limit=IN_BLOCKS):
            assert plane.in_blocks


@pytest.mark.parametrize("workers", [1, 2])
@pytest.mark.parametrize("kind", ["uncompressed", "zlib"])
def test_a_run_names_the_cut_image_and_reads_the_others(tmp_path, kind, workers):
    """As any image that cannot be read: ``unreadable_planes``, no table, the others read."""
    root, out = tmp_path / "exp", tmp_path / "out"
    good, bad, also_good = (f"ctrl/rep1/{name}.tif" for name in "abc")
    write_stack(root / good, 1, **KINDS[kind])
    write_stack(root / also_good, 2, **KINDS[kind])
    cut(root / bad, write_stack(root / bad, 3, **KINDS[kind])[3])
    result = run_described(root, TYX, output_folder=out, mode=RunMode(workers=workers))
    assert not result.written
    (found,) = [issue for issue in result.issues if issue.is_error]
    assert (found.code, found.paths) == ("unreadable_planes", (bad,))
    assert f"Page 3 of {bad} is missing from the file. The file is damaged" in found.message
    assert good not in found.message and also_good not in found.message
    assert str(root) not in found.message
    report = json.loads((out / REPORT_FILENAME).read_text(encoding="utf-8"))
    assert list(report["unreadable_planes"]) == [bad]
    assert result.read == (good, also_good)
    assert len(list((out / STAGING_FOLDER).glob("*.json"))) == 2  # kept for the next run
