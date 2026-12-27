"""What ``check`` and ``run`` print for stacks: axis without a role, and slices saved as files."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing.cli import main

STATED = [
    "--channels",
    "DNA",
    "--image-type",
    "channels",
    "--accept-ids",
    "--comparable",
    "--confirmed-on",
    "2026-12-27",
]


def _described(root: Path, names: list[str], shape: tuple[int, ...], *axes: str) -> str:
    for condition in ("lower", "upper"):
        folder = root / "exp" / condition / "rep1"
        folder.mkdir(parents=True)
        for name in names:
            image = np.random.default_rng(0).integers(100, 1000, shape, dtype=np.uint16)
            tifffile.imwrite(folder / name, image, photometric="minisblack", metadata=None)
    experiment = str(root / "exp")
    assert main(["describe", experiment, *STATED, *axes, "--publish"]) == 0
    return experiment


def test_an_axis_without_a_role_is_a_problem_of_check_and_run_names_the_roles(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    experiment = _described(tmp_path, ["f1.tif"], (12, 32, 32), "--axes", "ZYX")
    capsys.readouterr()
    assert main(["check", experiment]) == 0
    said = capsys.readouterr().out
    assert "Checks: an axis still needs a role" in said and "no problems found" not in said
    assert main(["run", experiment, "--keep-z-stacks"]) == 1
    said = capsys.readouterr().out
    assert "--axes=-YX" not in said
    offered = [line.split() for line in said.splitlines() if line.strip().startswith("add ")]
    depth = next(words[1:] for words in offered if "ZYX" in words)
    assert depth == ["--axes", "ZYX", "--keep-z-stacks"]
    assert main(["run", experiment, *depth]) == 0  # following it works


@pytest.mark.parametrize("sliced", [True, False])
def test_check_and_run_say_that_slice_files_count_as_images(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], sliced: bool
) -> None:
    names = [f"f1_z{k:02d}.tif" if sliced else f"f{k}.tif" for k in range(3)]
    experiment = _described(tmp_path, names, (32, 32))
    note = "By their names, 6 images look like slices of 2 Z-stacks. Each counts as an image"
    for command in ("check", "run"):
        capsys.readouterr()
        assert main([command, experiment]) == 0
        assert (note in capsys.readouterr().out) is sliced, command
