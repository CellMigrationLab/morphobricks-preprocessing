"""``check`` and ``run`` give the same answer for the same folder and options.

A small permanent form of the grid used to review the Z-stack step (Z3): one folder of each
kind, each checked and then run with the roles of its headers.
"""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

from described_tree import describe_tree, main_described
from morphobricks_preprocessing import dataset_check
from morphobricks_preprocessing.cli import main
from tiff_tree import write_data
from volume_tree import CALIBRATED, write_ome

KEEP, SINGLE = "--keep-z-stacks", "--missing-as-singleton"
FOLDERS = {  # images (axes, shape), the mask of the first one, options, accepted
    "planes": (["YX", "YX"], None, [], True),
    "stacks, no choice": (["ZYX", "ZYX"], None, [], False),
    "stacks": (["ZYX", "ZYX"], None, [KEEP], True),
    "stack and plane, no choice": (["ZYX", "YX"], None, [KEEP], False),
    "stack and plane": (["ZYX", "YX"], None, [KEEP, SINGLE], True),
    "channels, arranged differently": (["TCYX", "CTYX"], None, [], False),
    "channels, one arrangement": (["TCYX", "TCYX"], None, [], True),
    "mask of a plane": (["YX"], ("YX", ()), [], True),
    "stack mask of a plane": (["YX"], ("ZYX", (5,)), [], False),
    "mask of a stack": (["ZYX"], ("ZYX", (5,)), [KEEP], True),
    "2-D mask of a stack": (["ZYX"], ("YX", ()), [KEEP], False),
    "mask of a stack, 4 slices of 5": (["ZYX"], ("ZYX", (4,)), [KEEP], False),
    "mask of a stack, named as time": (["ZYX"], ("TYX", (5,)), [KEEP], False),
    "mask of a time-lapse": (["TYX"], ("TYX", (3,)), [], True),
    "2-D mask of a time-lapse": (["TYX"], ("YX", ()), [], False),
    "mask of a time-lapse, 2 times of 3": (["TYX"], ("TYX", (2,)), [], False),
    "mask of another size": (["YX"], ("YX", None), [], False),
}
LENGTHS = {"Z": 5, "T": 3, "C": 2}


def _write(tmp_path, images, mask):
    for number, axes in enumerate(images):
        shape = (*(LENGTHS[a] for a in axes[:-2]), 16, 16)
        path = tmp_path / f"exp/ctrl/rep1/{'ab'[number]}.ome.tif"
        write_ome(path, np.full(shape, 7 + number, np.uint16), axes, **CALIBRATED)
    if mask is not None:
        axes, lengths = mask
        shape = (12, 16) if lengths is None else (*lengths, 16, 16)
        path = tmp_path / "masks/Cells/ctrl/rep1/a.ome.tif"
        write_ome(path, np.ones(shape, np.uint8), axes)


@pytest.mark.parametrize("kind", FOLDERS)
def test_check_answers_as_run_does(tmp_path, capsys, kind):
    images, mask, options, accepted = FOLDERS[kind]
    _write(tmp_path, images, mask)
    given = [str(tmp_path / "exp"), "--output", str(tmp_path / "out"), *options]
    given += ["--masks", str(tmp_path / "masks")] if mask else []
    # Described with the roles stated first, so that ``run`` cannot fail for want of one.
    roles = ["--axes", max(images, key=len)]
    checked = main_described(["check", *given])
    said = capsys.readouterr().out
    ran = main(["run", *given, *roles])
    assert (checked, ran) == ((0, 0) if accepted else (1, 1)), said
    lines = [line for line in said.splitlines() if line.startswith(("Error:", "Warning:"))]
    assert len(lines) == len(set(lines))  # one finding is said once


def test_unnamed_axes_are_left_to_the_run(tmp_path, capsys):
    """Only the run is told that a plain stack is a time-lapse, so check does not judge its mask."""
    image, mask = tmp_path / "exp/ctrl/rep1/a.tif", tmp_path / "masks/Cells/ctrl/rep1/a.ome.tif"
    image.parent.mkdir(parents=True)
    tifffile.imwrite(image, np.full((3, 16, 16), 7, np.uint16), photometric="minisblack")
    write_ome(mask, np.ones((3, 16, 16), np.uint8), "TYX")
    given = [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]
    given += ["--masks", str(tmp_path / "masks")]
    describe_tree(tmp_path / "exp", tmp_path / "out", "TYX", masks_folder=tmp_path / "masks")
    assert main(["check", *given]) == 0, capsys.readouterr().out
    assert main(["run", *given, "--axes", "TYX"]) == 0


def test_a_projected_tree_that_still_holds_a_stack_is_refused_by_both(tmp_path):
    _write(tmp_path, ["ZYX", "ZYX"], None)
    source, copies = str(tmp_path / "exp"), str(tmp_path / "copies")
    made = ["convert", source, "--to", copies, "--axes", "ZYX", "--project", "max"]
    assert main([*made, "--exclude", "ctrl/rep1/b.ome.tif"]) == 0
    given = [copies, "--output", str(tmp_path / "out"), KEEP, SINGLE]
    assert main_described(["check", *given]) == 1
    assert main(["run", *given, "--axes", "ZYX"]) == 1


def test_the_advice_for_a_mask_names_the_axes_of_its_image(tmp_path, capsys):
    """A stack's mask needs depth slices (ZYX), a time-lapse's time points (TYX)."""
    for kind, named, other in (
        ("2-D mask of a stack", ("depth slice", "=ZYX"), ("time point of", "TYX")),
        ("2-D mask of a time-lapse", ("time point", "=TYX"), ("depth slice of", "ZYX")),
        ("stack mask of a plane", ("2-D",), ("=ZYX", "=TYX")),
    ):
        folder = tmp_path / kind.replace(" ", "_")
        images, mask, options, _ = FOLDERS[kind]
        _write(folder, images, mask)
        given = [str(folder / "exp"), "--output", str(folder / "out"), *options]
        assert main_described(["check", *given, "--masks", str(folder / "masks")]) == 1
        text = " ".join(capsys.readouterr().out.split())
        advice = text[text.index("of its image") :]
        assert all(word in advice for word in named), advice
        assert not any(word in advice for word in other), advice


@pytest.mark.parametrize(("depth", "accepted"), [(3, True), (1, False)])
def test_an_axis_of_one_plane_left_without_a_role_does_not_hide_the_mask(
    tmp_path, capsys, depth, accepted
):
    write_data(tmp_path / "exp/ctrl/rep1/a.tif", np.ones((1, 3, 8, 8), np.uint8), axes="QZYX")
    pixels, axes = np.ones((3, 8, 8), np.uint8), "ZYX"
    if depth == 1:
        pixels, axes = pixels[0], "YX"
    write_data(tmp_path / "masks/Cells/ctrl/rep1/a.tif", pixels, axes=axes)
    given = [str(tmp_path / "exp"), "--output", str(tmp_path / "out"), KEEP, "--axes=-ZYX"]
    given += ["--masks", str(tmp_path / "masks")]
    describe_tree(tmp_path / "exp", tmp_path / "out", "-ZYX", masks_folder=tmp_path / "masks")
    for command in ("check", "run"):
        assert main([command, *given]) == (0 if accepted else 1), capsys.readouterr().out
        assert ("1 mask does not have the time" in capsys.readouterr().out) is not accepted, command


def test_check_warns_of_a_plane_the_run_refuses_at_its_default_memory_limit(
    tmp_path, capsys, monkeypatch
):
    """One compressed piece holds the plane; a warning, as ``run --memory-limit`` may allow it.

    Only the large image is opened again for it, not the ordinary one beside it.
    """
    planned = []
    original = dataset_check.check_planes
    monkeypatch.setattr(
        dataset_check, "check_planes", lambda root, m: planned.extend(m) or original(root, m)
    )
    write_data(tmp_path / "exp/ctrl/rep1/b.tif", np.zeros((2048, 2048), np.uint16), axes="YX")
    path = tmp_path / "exp/ctrl/rep1/a.tif"
    pixels = np.zeros((8192, 8192), np.uint16)
    write_data(path, pixels, axes="YX", compression="zlib", rowsperstrip=8192)
    given = [str(tmp_path / "exp"), "--output", str(tmp_path / "out"), "--axes", "YX"]
    refused = "1 image is too large to open within the memory limit of 1.0 GiB"
    assert main_described(["check", *given]) == 0
    checked = capsys.readouterr().out
    assert f"Warning: {refused}" in checked
    assert planned == ["ctrl/rep1/a.tif"]
    assert main(["run", *given]) == 1
    ran = capsys.readouterr().out
    assert f"Error: {refused}" in ran
    way_out = [line for line in checked.splitlines() if "convert" in line and "--to" in line]
    assert len(way_out) == 1 and way_out[0] in ran.splitlines()
