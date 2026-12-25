"""``check`` and ``describe`` answer as ``run`` does for folders the run refuses.

The arrangement test belongs in ``tests/test_check_agrees_with_run.py`` once that file is on
``main``.
"""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.he_tissue_file import check_written
from morphobricks_preprocessing.mask_lineage import read_written
from tiff_tree import write_data

FOLDERS = ("c1/r1", "c1/r2", "c2/r1", "c2/r2")
IMAGES = [f"{folder}/{name}.tif" for folder in FOLDERS for name in ("a", "b")]
STATED = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]
PUBLISH = [*STATED, "--confirmed-on", "2026-12-01", "--publish"]
NO_PAGE = {
    "tiff": b"II*\0\0\0\0\0",
    "bigtiff": b"II+\0\x08\0\0\0" + bytes(8),
}
"""A TIFF header whose first page is nowhere: ``tifffile`` opens it, with no page."""


@pytest.fixture
def root(tmp_path):
    for image in IMAGES:
        path = tmp_path / "exp" / image
        path.parent.mkdir(parents=True, exist_ok=True)
        pixels = np.arange(512, dtype=np.uint16).reshape(2, 16, 16)
        write_data(path, pixels, axes="CYX")
    return tmp_path / "exp"


def said(capsys, status, command, root, *options):
    """The text of a command with the output folder ``out``, whose exit status is checked."""
    where = [str(root), "--output", str(root.parent / "out")]
    assert main([command, *where, *options]) == status
    return " ".join(capsys.readouterr().out.split())


@pytest.mark.parametrize("header", NO_PAGE.values(), ids=NO_PAGE)
def test_a_tiff_header_without_a_page_is_a_damaged_file(root, capsys, header):
    said(capsys, 0, "describe", root, *PUBLISH)
    (root / IMAGES[0]).write_bytes(header)
    convert = ("convert", "--axes", "CYX", "--to", str(root.parent / "copies"))
    for status, command, *options in ((0, "check"), (3, "run", "--axes", "CYX")):
        out = said(capsys, status, command, root, *options)
        assert "1 image cannot be read and was left out" in out and IMAGES[0] in out
    out = said(capsys, 1, *convert[:1], root, *convert[1:])  # it copies every image
    assert "1 image could not be opened as TIFF files" in out and IMAGES[0] in out


@pytest.mark.parametrize("header", NO_PAGE.values(), ids=NO_PAGE)
def test_a_mask_file_without_a_page_is_refused_as_its_readers_document(tmp_path, header):
    path = tmp_path / "mask.tif"
    path.write_bytes(header)
    with pytest.raises(ValueError, match="holds no image"):
        read_written(path, "YX")
    with pytest.raises(ValueError, match="holds no image"):
        check_written(path, (16, 16))


def test_plane_images_arranged_differently_stop_check_as_they_stop_the_run(root, capsys):
    for image in IMAGES:
        write_data(root / image, np.ones((3, 2, 16, 16), np.uint16), axes="TCYX")
    write_data(root / IMAGES[0], np.ones((2, 3, 16, 16), np.uint16), axes="CTYX")
    said(capsys, 0, "describe", root, *PUBLISH)
    why = "arranged differently: TCYX (7 images), CTYX (1 image)"
    for command, *options in (("check",), ("run",), ("run", "--axes", "TCYX")):
        out = said(capsys, 1, command, root, *options)
        assert out.count(why) == 1, command
    assert (root.parent / "out/discovery_report.json").read_text("utf-8").count(why) == 1
    said(capsys, 0, "check", root, "--exclude", IMAGES[0])  # the others agree


@pytest.mark.parametrize("path", ["c1/r1/", "./c1/r1/", "c1/", ".", "./"])
def test_a_folder_to_leave_out_may_end_in_a_slash(root, capsys, path):
    said(capsys, 0, "describe", root, *PUBLISH)
    out = said(capsys, 0, "check", root, "--exclude", path)
    assert "a folder excludes nothing" in out and "Check the spelling" not in out


@pytest.mark.parametrize("options", [PUBLISH, STATED, []], ids=["publish", "preview", "draft"])
def test_describe_says_that_every_image_was_left_out(root, capsys, options):
    leave_out = [word for image in IMAGES for word in ("--exclude", image)]
    out = said(capsys, 1, "describe", root, *leave_out, *options)
    assert "Every image of the experiment is excluded" in out and "E_MISSING_FIELD" not in out
    assert not (root.parent / "out").exists()
