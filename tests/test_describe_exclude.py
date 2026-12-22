"""``describe --publish --exclude``: an excluded image is not checked, so it stops nothing."""

from __future__ import annotations

import numpy as np
import pytest

from channel_images import write_rgb
from morphobricks_preprocessing.cli import main
from tiff_tree import write_data

FOLDERS = ("c1/r1", "c1/r2", "c2/r1", "c2/r2")
STATED = ["--accept-ids", "--comparable", "--confirmed-on", "2026-12-01", "--publish"]
PLANES = ["--channels", "DNA", "--image-type", "channels", *STATED]
COLOUR = ["--channels", "R,G,B", "--image-type", "rgb", *STATED]
LEFT_OUT = "c1/r1/a.tif"


def experiment(root, *, rgb=False):
    for folder in FOLDERS:
        for name in ("a", "b"):
            path = root / folder / f"{name}.tif"
            path.parent.mkdir(parents=True, exist_ok=True)
            if rgb:
                write_rgb(path)
            else:
                write_data(path, np.arange(256, dtype=np.uint16).reshape(16, 16), axes="YX")
    return root


@pytest.mark.parametrize("kind", ["plane", "colour", "damaged"])
def test_a_folder_with_one_image_left_out_is_published_and_run(tmp_path, capsys, kind):
    root = experiment(tmp_path / "exp", rgb=kind == "colour")
    if kind == "damaged":
        (root / LEFT_OUT).write_bytes(b"II*\0broken")
    where = [str(root), "--output", str(tmp_path / "out"), "--exclude", LEFT_OUT]
    stated, axes = (COLOUR, "YXC") if kind == "colour" else (PLANES, "YX")
    assert main(["describe", *where, *stated]) == 0, capsys.readouterr().out
    assert "could not be checked" not in capsys.readouterr().out
    assert main(["run", *where, "--axes", axes]) == 0, capsys.readouterr().out


def test_an_image_that_stays_is_still_checked(tmp_path, capsys):
    """Leaving one image out does not leave its folder unchecked."""
    root = experiment(tmp_path / "exp")
    write_rgb(root / "c1/r1/b.tif")
    where = [str(root), "--output", str(tmp_path / "out"), "--exclude", LEFT_OUT]
    assert main(["describe", *where, *PLANES]) == 1
    out = capsys.readouterr().out
    assert "c1/r1/b.tif" in out and not (tmp_path / "out/morphobricks.toml").exists()


@pytest.mark.parametrize(("path", "folder"), [("c1/r1", True), ("c1/r1/nope.tif", False)])
def test_a_folder_to_leave_out_is_told_that_single_images_are_expected(
    tmp_path, capsys, path, folder
):
    root = experiment(tmp_path / "exp")
    where = [str(root), "--output", str(tmp_path / "out")]
    assert main(["describe", *where, *PLANES]) == 0
    capsys.readouterr()
    assert main(["check", *where, "--exclude", path]) == 0
    out = capsys.readouterr().out
    assert "1 excluded path does not match any analysed image" in out
    assert ("a folder excludes nothing" in out) is folder
    assert ("Check the spelling of the paths" in out) is not folder
