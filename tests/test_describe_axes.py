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
    validate_dataset,
)
from morphobricks_preprocessing.cli import main
from shell_split import split_command
from tiff_tree import write_plain
from volume_tree import calibrate_all, write_ome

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


def write_masks(folder):
    """One mask of the whole stack for each image of ``stacks``."""
    for name in ("ctrl", "drug"):
        path = folder / "masks" / "nuclei" / name / "rep1" / "a.tif"
        path.parent.mkdir(parents=True)
        write_plain(path, np.ones((5, 16, 16), dtype=np.uint16))


def kept_commands(out, name):
    """The printed commands ``name`` that keep the Z-stacks, as their arguments."""
    lines = [line for line in out.splitlines() if f"preprocessing {name} " in line]
    return [split_command(line)[1:] for line in lines if "--keep-z-stacks" in line]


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


def test_no_printed_command_asks_again_for_axes_that_were_named(stacks, tmp_path, capsys):
    """Issue #914: the check printed for images with a stated Z size and masks of Z-stacks."""
    write_masks(tmp_path)
    status, out = described(capsys, stacks, "--axes", "ZYX")
    assert status == 0, out
    calibrate_all(tmp_path / "out")
    with (tmp_path / "out" / "calibration.csv").open("a", encoding="utf-8") as sizes:
        sizes.write(".,Z,1,um\n")
    declared = ["--type", "nuclei=instances", "--masks", str(tmp_path / "masks")]
    assert main(["declare-masks", *stacks[1:], *declared]) == 0, capsys.readouterr().out
    masks = ["--masks", str(tmp_path / "masks"), "--mask-axes", "nuclei=ZYX"]
    capsys.readouterr()
    for name in ("check", "run"):
        (command,) = kept_commands(out, name)
        assert main([*command, *masks]) == 0, capsys.readouterr().out
        text = capsys.readouterr().out
        assert "No role is chosen" not in text and "needs a role" not in text
        assert "no such axis" not in text and "Suggested axis roles" not in text


@pytest.mark.parametrize("roles", ["ZYX", "TYX", "CYX", "-YX", "ZXY", "ZYXC"])
@pytest.mark.parametrize("choice", [(), ("--keep-z-stacks",)])
def test_check_refuses_the_roles_that_run_refuses(stacks, tmp_path, capsys, roles, choice):
    assert described(capsys, stacks, "--axes", "ZYX")[0] == 0
    errors = {}
    for name in ("check", "run"):
        status = main([name, *stacks, f"--axes={roles}", *choice])
        text = capsys.readouterr().out
        found = [line for line in text.splitlines() if line.startswith(("Error", "--axes"))]
        errors[name] = (status, sorted(set(found)))
    assert errors["check"] == errors["run"]
    assert (errors["run"][0] == 0) == (roles == "TYX" or (roles == "ZYX" and choice != ()))


def test_python_takes_the_axes_as_check_does(stacks, tmp_path):
    root, out = stacks[0], stacks[2]
    register_dataset(scan_dataset(root, out), replace(STATED, axes="ZYX"))
    unnamed = validate_dataset(root, out, keep_z_stacks=True)
    assert "unassigned_axis" in {issue.code for issue in unnamed.issues}
    for axes in ("ZYX", AxisMapping("IYX", tuple("ZYX"))):
        named = validate_dataset(root, out, keep_z_stacks=True, axes=axes)
        assert named.ok and named.suggested_axes.roles == tuple("ZYX")
        assert {issue.code for issue in named.issues} <= {"axes_not_named", "missing_pixel_size"}
    (tmp_path / "out" / "discovery_report.json").unlink()
    refused = validate_dataset(root, out, axes="ZYXC")
    assert [issue.code for issue in refused.issues] == ["axes_do_not_fit"] and not refused.ok
    assert not (tmp_path / "out" / "discovery_report.json").exists()
    with pytest.raises(TypeError):
        validate_dataset(root, out, axis="ZYX")
