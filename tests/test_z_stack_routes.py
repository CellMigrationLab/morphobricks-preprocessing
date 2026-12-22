"""Z-stacks on every route: stacks beside projected copies, describe, and lone linked files.

Found by the real-volume rehearsal of the Z-stack plan (step Z3, rows 3, 5 and 1T).
"""

from __future__ import annotations

import numpy as np
import pytest

from consumer_tree import manifest_text, write_bundle
from described_tree import main_described, run_described
from file_sets import position_images
from file_sets import write_ome as write_set
from morphobricks_preprocessing import AxisMapping, RunMode, preflight, read_manifest
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.metadata import inspect_image
from volume_tree import CALIBRATED, write_ome

STACK, COPY = "stack/r1/a.ome.tif", "projected/r1/a.ome.tif"
CLASH = "projected_copies_with_stacks"


def said(capsys):
    return " ".join(capsys.readouterr().out.split())


@pytest.fixture
def mixed_copies(tmp_path):
    """Copies made with one stack projected and the other left as it is (excluded)."""
    for path in (STACK, COPY):
        write_ome(tmp_path / "src" / path, np.full((5, 16, 16), 7, np.uint16), "ZYX", **CALIBRATED)
    made = ["convert", str(tmp_path / "src"), "--to", str(tmp_path / "exp"), "--axes", "ZYX"]
    assert main([*made, "--project", "max", "--exclude", STACK]) == 0
    return [str(tmp_path / "exp"), "--output", str(tmp_path / "out"), "--missing-as-singleton"]


@pytest.mark.parametrize("choice", [["--keep-z-stacks"], []])
@pytest.mark.parametrize("command", ["check", "run"])
def test_stacks_beside_projected_copies_are_refused_by_check_as_by_run(
    mixed_copies, capsys, command, choice
):
    """One run records one ``z_handling`` (contract §9): the way out is said, never a crash."""
    capsys.readouterr()
    assert main_described([command, *mixed_copies, *choice]) == 1
    text = said(capsys)
    assert "made with convert --project" in text and STACK in text
    assert "--exclude" in text and "their own experiment folder" in text
    assert "has not been chosen" not in text
    if command == "check":
        assert "--keep-z-stacks" not in text  # keeping them is no way out here


def test_an_app_is_not_asked_about_a_run_that_is_refused_for_everyone(mixed_copies, tmp_path):
    bundle = write_bundle(tmp_path / "app", manifest_text(volume_support='"none"'))
    asked = ConsumerRequest("toolx", False, (("toolx", bundle),))
    result = run_described(
        tmp_path / "exp",
        AxisMapping("ZYX", "ZYX"),
        output_folder=tmp_path / "out",
        missing_as_singleton=True,
        mode=RunMode(consumer=asked, keep_z_stacks=True),
    )
    assert [i.code for i in result.issues if i.is_error] == [CLASH]


def test_with_the_stack_excluded_the_projected_copies_run(mixed_copies, tmp_path):
    given = [*mixed_copies, "--exclude", STACK]
    for command in ("check", "run"):
        assert main_described([command, *given]) == 0
    assert read_manifest(tmp_path / "out/run_manifest.json").z_handling == {"projected": "max"}


STATED = ["--channels", "NUC", "--image-type", "channels", "--accept-ids", "--comparable"]


def test_the_command_line_describes_checks_and_runs_stacks(tmp_path, capsys):
    """Describing asks for no choice (ADR 0010 VZ1, VZ32): only the run needs it."""
    for rep in ("rep1", "rep2"):
        stack = np.full((5, 16, 16), 7, np.uint16)
        write_ome(tmp_path / f"exp/ctrl/{rep}/a.ome.tif", stack, "ZYX", **CALIBRATED)
    where = [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]
    assert main(["describe", *where]) == 0
    assert main(["describe", *where, "--strict"]) in (0, 1)  # its answers are the notebook's
    status = main(["describe", *where, *STATED, "--confirmed-on", "2026-12-01", "--publish"])
    text = said(capsys)
    assert status == 0, text
    assert "Z-stack" not in text and "--keep-z-stacks" not in text
    assert main(["check", *where, "--keep-z-stacks"]) == 0
    assert main(["run", *where, "--axes", "ZYX", "--keep-z-stacks"]) == 0


COMMANDS = {
    "describe": lambda exp, out, new: [exp, "--output", out],
    "describe --strict": lambda exp, out, new: [exp, "--output", out, "--strict"],
    "describe --publish": lambda exp, out, new: [
        *(exp, "--output", out, *STATED, "--confirmed-on", "2026-12-01", "--publish")
    ],
    "check": lambda exp, out, new: [exp, "--output", out],
    "run": lambda exp, out, new: [exp, "--output", out, "--axes", "ZYX"],
    "convert": lambda exp, out, new: [exp, "--to", new, "--axes", "ZYX"],
    "convert --project": lambda exp, out, new: [exp, "--to", new, "--axes", "ZYX"],
    "calibrate": lambda exp, out, new: [exp, "--output", out],
    "masks": lambda exp, out, new: ["--output", out],
    "declare-masks": lambda exp, out, new: ["--output", out, "--masks", new],
}


@pytest.mark.parametrize("name", COMMANDS)
def test_no_command_advises_an_option_it_does_not_have(tmp_path, capsys, name):
    exp, out, new = (str(tmp_path / part) for part in ("exp", "out", "new"))
    write_ome(tmp_path / "exp/ctrl/rep1/a.ome.tif", np.ones((5, 16, 16), np.uint16), "ZYX")
    (tmp_path / "masks").mkdir()
    new = str(tmp_path / "masks") if name == "declare-masks" else new
    command, *options = name.split()
    given = [command, *COMMANDS[name](exp, out, new)]
    given += [o for o in options if o not in given]
    given += ["max"] if name == "convert --project" else []
    if command in ("check", "run"):
        main_described([command, exp, "--output", out])  # described
        capsys.readouterr()
    try:
        main(given)
    except SystemExit as stopped:  # the parser: the test's own command line is wrong
        pytest.fail(f"{given} was not understood ({stopped.code})")
    printed = capsys.readouterr()
    text = printed.out + printed.err
    with pytest.raises(SystemExit):
        main([command, "--help"])
    if "--keep-z-stacks" in text.replace("run --keep-z-stacks", ""):
        assert "--keep-z-stacks" in capsys.readouterr().out
    assert ("has not been chosen" in text) == (command in ("check", "run"))


def test_a_lone_file_of_a_linked_set_is_refused_as_such(tmp_path, capsys):
    """The header says that the other planes are in files that are not there (row 5)."""
    folder = tmp_path / "exp/ctrl/rep1"
    names = [f"a_T{t}.ome.tif" for t in range(3)]
    images = position_images(t=3, z=2, side=16)
    write_set(folder, images, lambda p, t, z, c: names[t], skip=names[1:])
    (issue,) = [
        i for i in preflight(tmp_path / "exp").metadata.issues if i.code == "linked_files_missing"
    ]
    assert issue.is_error and issue.paths == ("ctrl/rep1/a_T0.ome.tif",)
    assert "part of a linked set" in issue.message
    assert "a_T1.ome.tif" in issue.message and "a_T2.ome.tif" in issue.message
    given = [str(tmp_path / "exp"), "--output", str(tmp_path / "out"), "--keep-z-stacks"]
    capsys.readouterr()
    assert main_described(["run", *given, "--axes", "TZYX"]) == 1
    text = said(capsys)
    assert "part of a linked set" in text and "damaged or incomplete" not in text


def test_a_file_that_holds_its_whole_image_needs_no_other_file(tmp_path):
    """Another position's file may be missing: this image is complete (contract §2)."""
    names = ["p0.ome.tif", "p1.ome.tif"]
    images = position_images(2, z=2, side=16)
    write_set(tmp_path / "exp/c/r", images, lambda p, t, z, c: names[p], skip=names[1:])
    codes = {i.code for i in preflight(tmp_path / "exp").metadata.issues}
    assert "linked_files_missing" not in codes


def test_a_renamed_file_that_holds_its_whole_image_needs_no_other_file(tmp_path):
    images = position_images(z=2, side=16)
    names = {"old.ome.tif": "new.ome.tif"}
    write_set(tmp_path / "exp/c/r", images, lambda p, t, z, c: "old.ome.tif", renamed=names)
    (header,) = preflight(tmp_path / "exp").metadata.files
    assert header.read_with_others and header.missing_files == ()


def test_only_the_files_that_are_not_there_are_named(tmp_path):
    names = [f"a_T{t}.ome.tif" for t in range(3)]
    images = position_images(t=3, side=16)
    write_set(tmp_path, images, lambda p, t, z, c: names[t], skip=names[2:])
    assert inspect_image(tmp_path / names[0]).missing_files == (names[2],)


def test_parts_that_are_there_are_named_once_as_one_image(tmp_path):
    names = [f"a_T{t}.ome.tif" for t in range(3)]
    images = position_images(t=3, side=16)
    write_set(tmp_path / "exp/c/r", images, lambda p, t, z, c: names[t], skip=names[2:])
    codes = [i.code for i in preflight(tmp_path / "exp").metadata.issues if i.is_error]
    assert codes == ["same_image_listed_twice"]
