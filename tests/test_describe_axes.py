"""``describe --axes`` for images whose headers do not name their axes (issue #863)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from morphobricks_preprocessing import (
    AxisMapping,
    FastStatements,
    describe_dataset,
    read_manifest,
    register_dataset,
    scan_dataset,
)
from morphobricks_preprocessing.cli import main
from shell_split import split_command
from tiff_tree import write_plain
from volume_tree import write_ome

PUBLISH = ["--channels", "DNA", "--image-type", "channels", "--accept-ids", "--comparable"]
PUBLISH += ["--confirmed-on", "2026-12-01", "--publish"]
STATED = FastStatements(
    channels=["DNA"],
    image_type="channels",
    comparable=True,
    confirmed_on="2026-12-01",
    accept_ids=True,
)


@pytest.fixture
def stacks(tmp_path):
    """Two plain stacks: the header says three dimensions, not which."""
    for name in ("ctrl", "drug"):
        path = tmp_path / "exp" / name / "rep1" / "a.tif"
        path.parent.mkdir(parents=True)
        write_plain(path, np.arange(5 * 16 * 16, dtype=np.uint16).reshape(5, 16, 16))
    return [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]


def described(capsys, where, *options):
    status = main(["describe", *where, *PUBLISH, *options])
    return status, capsys.readouterr().out


def test_without_axes_the_refusal_names_the_option(stacks, tmp_path, capsys):
    status, out = described(capsys, stacks)
    assert status == 1 and "--axes ZYX" in out
    assert not (tmp_path / "out" / "morphobricks.toml").exists()


def test_the_z_stacks_are_described_and_the_printed_commands_run(stacks, tmp_path, capsys):
    status, out = described(capsys, stacks, "--axes", "ZYX")
    assert status == 0, out
    assert "The --axes roles are those you gave" in out and "headers suggest" not in out
    commands = [split_command(line)[1:] for line in out.splitlines() if "preprocessing run" in line]
    (run,) = [c for c in commands if "--keep-z-stacks" in c]
    assert run[run.index("--axes") + 1] == "ZYX" if "--axes" in run else "--axes=ZYX" in run
    assert main(run) == 0, capsys.readouterr().out
    assert read_manifest(tmp_path / "out" / "run_manifest.json").mapping.roles == tuple("ZYX")


def test_time_points_get_the_run_command_with_the_roles_given(stacks, capsys):
    status, out = described(capsys, stacks, "--axes", "TYX")
    assert status == 0 and "--keep-z-stacks" not in out and "TYX" in out
    status, out = described(capsys, stacks, "--axes", "TYX")  # the same statements again
    assert status == 0 and "Nothing changed" in out


@pytest.mark.parametrize("roles", ["CYX", "ZY", "ZYXX", "ZQX"])
def test_roles_that_do_not_fit_publish_nothing(stacks, tmp_path, capsys, roles):
    """CYX: five channels, not the one listed. The others: not one role for each axis."""
    status, out = described(capsys, stacks, "--axes", roles)
    assert status == 1 and "saved to" not in out
    assert (
        "expected 1 channels (DNA), found 5" if roles == "CYX" else "do not fit the images"
    ) in out
    assert not (tmp_path / "out" / "morphobricks.toml").exists()


def test_roles_against_a_named_axis_are_refused(tmp_path, capsys):
    write_ome(tmp_path / "exp/ctrl/rep1/a.ome.tif", np.zeros((5, 16, 16), np.uint16), "ZYX")
    status, out = described(capsys, [str(tmp_path / "exp")], "--axes", "TYX")
    assert status == 1 and "Not published" in out, out


def test_strict_mode_does_not_ignore_the_option(stacks, capsys):
    assert main(["describe", *stacks, "--strict", "--axes", "ZYX"]) == 1
    assert "--axes confirms the axis roles" in capsys.readouterr().out


def test_python_takes_the_roles_in_either_place(stacks):
    scan = scan_dataset(stacks[0], stacks[2])
    zyx = AxisMapping("IYX", "ZYX")
    assert describe_dataset(scan, STATED).unchecked
    assert describe_dataset(scan, STATED, axes=zyx).ready
    with pytest.raises(ValueError, match="given twice"):
        describe_dataset(scan, replace(STATED, axes="TYX"), axes=zyx)
    with pytest.raises(TypeError, match="axes"):
        replace(STATED, axes=3)
    made = register_dataset(scan, replace(STATED, axes="ZYX"))
    assert made.published and made.has_z_stacks and made.suggested_axes == zyx
