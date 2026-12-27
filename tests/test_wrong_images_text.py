"""An image with another number of channels, or a damaged one: the image and what to do are named.

From the first user's test of 0.12.0. The printed ``--exclude`` option is pasted, as a user does.
"""

from __future__ import annotations

import os
import shlex

import pytest

from channel_images import write_channels
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.discovery import discover_experiment
from test_discovery import issue, make_tree
from test_python_api import _ome, experiment

ODD = "ctrl/repeat_1/image_01.tif"
STATED = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]
STATED += ["--confirmed-on", "2026-12-27", "--publish"]


@pytest.fixture
def described(tmp_path):
    """Two conditions of two images, described; the output folder is the default one."""
    root = experiment(tmp_path / "my images")
    assert main(["describe", str(root), *STATED]) == 0
    return root


def exclude_option(text):
    """Return the arguments of the ``--exclude`` line, as the shell would split it."""
    line = next(line for line in text.splitlines() if line.strip().startswith("--exclude"))
    return [word.strip('"') for word in shlex.split(line, posix=os.name != "nt")]


def test_an_image_with_another_number_of_channels_is_named_with_what_to_do(described, capsys):
    _ome(described / ODD, ("DAPI", "Actin", "Mito"), seed=1)
    capsys.readouterr()
    assert main(["run", str(described)]) == 1
    said = capsys.readouterr().out
    assert f"{ODD}): channel_count: expected 2 channels (DNA, ACTIN), found 3 channels" in said
    assert "export it again" in said
    assert exclude_option(said) == ["--exclude", ODD]
    assert main(["run", str(described), *exclude_option(said)]) == 0


ALONE = "ctrl/day_1/A1/field_01.tif"


@pytest.fixture
def one_image_each(tmp_path):
    """Four acquisitions of one image each, as in the example data; not described yet."""
    root = tmp_path / "single"
    for seed, unit in enumerate(
        ["ctrl/day_1/A1", "ctrl/day_1/A2", "drug/day_1/B1", "drug/day_1/B2"]
    ):
        _ome(root / unit / "field_01.tif", ("DAPI", "Actin"), seed=seed)
    return root


def cut(path):
    """Cut the file inside its first page's header, as an interrupted copy does."""
    data = path.read_bytes()
    path.write_bytes(data[: len(data) // 2])


def test_check_reports_the_channel_count_the_headers_show(described, capsys):
    """Before: "Checks: no problems found", then run stopped."""
    _ome(described / ODD, ("DAPI", "Actin", "Mito"), seed=1)
    (described / "ctrl/repeat_1/image_02.tif").unlink()  # nothing in its folder to differ from
    capsys.readouterr()
    assert main(["check", str(described)]) == 1
    checked = capsys.readouterr().out
    assert main(["run", str(described)]) == 1
    ran = capsys.readouterr().out
    for said in (checked, ran):
        assert "channel_count: expected 2 channels (DNA, ACTIN), found 3 channels" in said
        assert exclude_option(said) == ["--exclude", ODD]


def test_the_only_image_of_an_acquisition_is_damaged(one_image_each, tmp_path, capsys):
    """Check says what stops run, with its cause; the printed option goes to describe."""
    root = one_image_each
    assert main(["describe", str(root), *STATED]) == 0
    cut(root / ALONE)
    for command in ("check", "run"):
        capsys.readouterr()
        assert main([command, str(root)]) == 1
        said = capsys.readouterr().out
        assert f"every image there was left out (excluded, or damaged): {ALONE}." in said
        assert "Copy or export a damaged image again" in said
        assert "with a new output folder (--output)" in said
        assert exclude_option(said) == ["--exclude", ALONE]
    new = ["--output", str(tmp_path / "new"), *exclude_option(said)]
    assert main(["describe", str(root), *STATED, *new]) == 0
    assert main(["run", str(root), *new]) == 0


def test_check_says_that_damaged_pixels_are_found_when_they_are_read(described, capsys):
    capsys.readouterr()
    assert main(["check", str(described)]) == 0
    said = capsys.readouterr().out
    assert "Only the headers were read" in said and "damaged is found when run reads it" in said


def test_only_the_image_damaged_before_describe_is_named(one_image_each, capsys):
    """The first image gives the channel names; before, all the others contradicted the list."""
    root = one_image_each
    cut(root / ALONE)
    assert main(["describe", str(root), *STATED]) == 1
    said = capsys.readouterr().out
    assert "1 image cannot be read" in said and ALONE in said
    assert "R_FAST_LAYOUT_CONTRADICTION" not in said and "contradict" not in said
    for good in ("A2/field_01.tif", "B1/field_01.tif", "B2/field_01.tif"):
        assert good not in said
    assert exclude_option(said) == ["--exclude", ALONE]
    assert main(["describe", str(root), *STATED, *exclude_option(said)]) == 0


def test_a_listed_name_that_no_header_holds_is_said_before_it_is_saved(one_image_each, capsys):
    """``Actinn`` was saved without a word; a header without names says nothing."""
    root = one_image_each
    given = ["--channels", "DAPI,Actinn", *STATED[2:]]
    for asked in (given[:-1], given):  # the preview, then the publication
        assert main(["describe", str(root), *asked]) == 0
        said = capsys.readouterr().out
        assert "Actinn is not among the channel names in the image headers (DAPI, Actin)" in said
        assert "If it is a typing error" in said


@pytest.mark.parametrize("names", [("Channel:0:0", "Channel:0:1"), ("C1", "C2"), None])
def test_headers_without_real_channel_names_give_no_warning(tmp_path, capsys, names):
    root = tmp_path / "unnamed"
    for seed, unit in enumerate(["ctrl/day_1", "drug/day_1"]):
        write_channels(root / unit / "f.tif", names, ["cells", "blobs"], seed=seed)
    assert main(["describe", str(root), *STATED]) == 0
    assert "not among the channel names" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "names", [("Ch1-T1", "Ch2-T1"), ("Hoechst 33342", "GFP"), ("Actin", "Tubulin")]
)
def test_the_users_own_channel_names_give_no_warning(tmp_path, capsys, names):
    """A stain's name where the header has a detector's or a dye's is no typing error."""
    root = tmp_path / "own_names"
    for seed, unit in enumerate(["ctrl/day_1", "drug/day_1"]):
        write_channels(root / unit / "f.tif", names, ["cells", "blobs"], seed=seed)
    given = ["--channels", "DAPI,Actin", *STATED[2:]]
    assert main(["describe", str(root), *given]) == 0
    assert "not among the channel names" not in capsys.readouterr().out


@pytest.mark.parametrize("top", ["my_masks/Cells", "Cells"])
def test_masks_inside_the_images_folder_are_moved_out_never_up(tmp_path, top):
    """By the folder's name, or because it repeats the images' folders (first user's test)."""
    images = [f"{c}/rep_{r}/A0{r}/f.tif" for c in ("ctrl", "drug") for r in (1, 2)]
    make_tree(tmp_path, [*images, *(f"{top}/{image}" for image in images)])
    found = issue(discover_experiment(tmp_path), "folder_too_deep")
    first = top.split("/")[0]
    assert found.action.startswith(f"{first} looks like masks.")
    assert "move them out of the experiment folder" in found.action
    assert "with --masks" in found.action


def test_images_one_folder_too_deep_are_still_moved_up(tmp_path):
    make_tree(tmp_path, ["cond/bio/tech/extra/a.tif", "cond/bio/tech2/a.tif"])
    found = issue(discover_experiment(tmp_path), "folder_too_deep")
    assert found.action.startswith("Move the images up into the technical-repeat folder")
