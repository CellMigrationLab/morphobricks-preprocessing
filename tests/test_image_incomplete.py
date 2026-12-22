"""An image stack that lost its end is unreadable, never read as its first plane (issue #716).

An uncompressed ImageJ or OME-TIFF stack whose end is missing still opens, as one 2-D image: its
first plane. When every image of a run was cut, a ``YX`` mapping matched them all and the run used
the first plane of each. The header shows what is missing (the check masks use, #712).
"""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping, preflight
from morphobricks_preprocessing.metadata import inspect_tiff
from tiff_tree import write_data

STACKS = {
    "ImageJ, a page per plane": {"imagej": True},
    "ImageJ, one page": {"imagej": True, "truncate": True},
    "OME-TIFF": {"ome": True},
}
DATA = np.arange(1, 7, dtype=np.uint16)[:, None, None] * np.ones((6, 64, 48), np.uint16)


def _cut(path, share):
    content = path.read_bytes()
    path.write_bytes(content[: int(len(content) * share)])


@pytest.mark.parametrize("share", [0.9, 0.5])
@pytest.mark.parametrize("axes", ["TYX", "CYX"])
@pytest.mark.parametrize("kind", STACKS)
def test_a_cut_stack_is_unreadable(tmp_path, kind, axes, share):
    path = write_data(tmp_path / "a.tif", DATA, axes, photometric="minisblack", **STACKS[kind])
    _cut(path, share)
    meta = inspect_tiff(path)
    assert not meta.readable
    assert "incomplete" in meta.error


def test_a_run_of_cut_stacks_mapped_yx_stops(tmp_path):
    root = tmp_path / "exp"
    for name in ("ctrl/a.tif", "ctrl/b.tif"):
        path = write_data(root / name, DATA, "TYX", photometric="minisblack", imagej=True)
        _cut(path, 0.9)
    pre = preflight(root)
    assert not pre.ok
    assert [(i.code, i.paths) for i in pre.issues if i.code == "unreadable_tiff"] == [
        ("unreadable_tiff", ("ctrl/a.tif", "ctrl/b.tif"))
    ]
    result = run_described(root, prefill_mapping("YX"), output_folder=tmp_path / "out")
    assert not result.ok


def test_complete_images_of_one_plane_are_still_readable(tmp_path):
    # Among them, one plane saved with the description of the stack it came from.
    stack = write_data(tmp_path / "stack.tif", DATA, "ZYX", photometric="minisblack", imagej=True)
    with tifffile.TiffFile(stack) as tif:
        description = tif.pages[0].description
    ways = {
        "imagej": {"imagej": True},
        "ome": {"ome": True},
        "plain": {"metadata": None},
        "copied": {"metadata": None, "description": description},
        "big": {"bigtiff": True},
        "big-endian": {"byteorder": ">"},
        "rgb": {"photometric": "rgb"},
    }
    for name, how in ways.items():
        path = tmp_path / f"{name}.tif"
        data = np.stack([DATA[2]] * 3, -1).astype(np.uint8) if name == "rgb" else DATA[2]
        tifffile.imwrite(path, data, **{"photometric": "minisblack", **how})
        assert inspect_tiff(path).readable, name


@pytest.mark.parametrize("kind", STACKS)
def test_complete_stacks_are_still_readable(tmp_path, kind):
    path = write_data(tmp_path / "a.tif", DATA, "TYX", photometric="minisblack", **STACKS[kind])
    meta = inspect_tiff(path)
    assert meta.readable and meta.shape == DATA.shape


@pytest.mark.parametrize("how", [{"imagej": True}, {"ome": True}])
def test_a_cut_rgb_stack_is_unreadable(tmp_path, how):
    # Samples (S) are part of the one plane: a cut TYXS stack opens as YXS, and is refused too.
    path = tmp_path / "a.tif"
    rgb = np.stack([DATA.astype(np.uint8)] * 3, -1)
    tifffile.imwrite(path, rgb, photometric="rgb", **how)
    _cut(path, 0.5)
    meta = inspect_tiff(path)
    assert not meta.readable and "incomplete" in meta.error


@pytest.mark.parametrize("rows", [1, 2, 63])
def test_an_imagej_stack_cut_just_past_its_first_plane_is_unreadable(tmp_path, rows):
    # One page for every plane: the file holds the first plane and a few rows of the second.
    path = write_data(
        tmp_path / "a.tif", DATA, "TYX", photometric="minisblack", imagej=True, truncate=True
    )
    with tifffile.TiffFile(path) as tif:
        start = tif.pages.first.dataoffsets[0]
    plane, row = DATA[0].nbytes, DATA[0, 0].nbytes
    content = path.read_bytes()
    path.write_bytes(content[: start + plane + rows * row])
    meta = inspect_tiff(path)
    assert not meta.readable and "incomplete" in meta.error
