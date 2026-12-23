"""Z-stacks on every route: stacks beside projected copies, describe, and lone linked files.

Found by the real-volume rehearsal of the Z-stack plan (step Z3, rows 3, 5 and 1T).
"""

from __future__ import annotations

from argparse import Namespace
from dataclasses import replace

import numpy as np
import pytest
import tifffile

from consumer_tree import manifest_text, write_bundle
from described_tree import main_described, run_described
from file_sets import position_images
from file_sets import write_ome as write_set
from morphobricks_preprocessing import AxisMapping, RunMode, preflight, read_manifest
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.cli_next_steps import _z_stack_steps
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.dataset_axes import AxisAnswer
from morphobricks_preprocessing.dataset_describe import (
    DatasetDescription,
    FastStatements,
    describe_dataset,
)
from morphobricks_preprocessing.dataset_scan import scan_dataset
from morphobricks_preprocessing.metadata import inspect_image
from morphobricks_preprocessing.notebook_projection import copies_folder
from morphobricks_preprocessing.projection import Projection
from morphobricks_preprocessing.z_stack_service import copy_folders
from shell_split import split_command
from volume_tree import CALIBRATED, write_ome
from zarr_tree import write_ngff

STACK, COPY = "stack/r1/a.ome.tif", "projected/r1/a.ome.tif"
CLASH = "projected_copies_with_stacks"


def printed(out):
    """Return the arguments of each next command ``out`` prints."""
    lines = [split_command(x) for x in out.splitlines() if x.startswith("  morphobricks-")]
    return [words[1:] for words in lines]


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
    assert "publish the description again if a folder is left empty" in text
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
    out = capsys.readouterr().out
    text = " ".join(out.split())
    assert status == 0, text
    # both answers are there, neither chosen, and each command runs as it is printed
    assert "nothing is chosen for you" in text and "there is no default method" in text
    assert "The --axes roles are those the image headers suggest" in text
    check, run, *convert = printed(out)
    assert [check[0], run[0]] == ["check", "run"]
    assert "--keep-z-stacks" in check and "--keep-z-stacks" in run
    assert [c[c.index("--project") + 1] for c in convert] == ["max", "mean", "sum"]
    assert not any("--keep-z-stacks" in command for command in convert)
    for command in (check, run):
        assert main(command) == 0
    ran = said(capsys)
    assert "Channel identity: no channel could be checked." in ran and "see the list" not in ran
    after = ran.split("no channel could be checked.")[1].lstrip("\n")
    assert not after.startswith("  Limits:")  # they decided nothing
    assert "Intensity checks: not made. Every image is a Z-stack" in ran
    assert "0 images checked" not in ran and "no intensity warnings" not in ran


@pytest.mark.parametrize("beside", [False, True])
def test_the_printed_projections_run_and_their_copies_are_described_anew(tmp_path, capsys, beside):
    write_ome(
        tmp_path / "my exp/c/r/a.ome.tif", np.ones((5, 16, 16), np.uint16), "ZYX", **CALIBRATED
    )
    if beside:
        write_ome(
            tmp_path / "my exp/c/r/b.ome.tif", np.ones((16, 16), np.uint16), "YX", **CALIBRATED
        )
    where = [str(tmp_path / "my exp"), "--output", str(tmp_path / "out")]
    where += ["--missing-as-singleton"] if beside else []
    stated = [*STATED, "--confirmed-on", "2026-12-01", "--publish"]
    assert main(["describe", *where, *stated]) == 0
    projections = printed(capsys.readouterr().out)[2:]
    assert [c[0] for c in projections] == ["convert"] * 3
    for command in projections:  # one folder per method: a second one may be run too
        assert main(command) == 0
        describe, check, run = printed(capsys.readouterr().out)
        assert main([*describe, *stated]) == 0
        assert [c[0] for c in printed(capsys.readouterr().out)] == ["check", "run"]  # flat now
        assert main(check) == 0 and main(run) == 0
        capsys.readouterr()


def test_stacks_arranged_differently_get_the_reason_and_no_command(tmp_path, capsys):
    """No one ``--axes`` fits them, so no command could run, with or without the Z choice."""
    for name, shape, axes in (("a", (3, 5), "TZYX"), ("b", (5, 3), "ZTYX")):
        pixels = np.ones((*shape, 16, 16), np.uint16)
        write_ome(tmp_path / f"exp/c/r/{name}.ome.tif", pixels, axes, **CALIBRATED)
    where = [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]
    assert main(["describe", *where, *STATED, "--confirmed-on", "2026-12-01", "--publish"]) == 0
    out = capsys.readouterr().out
    assert printed(out) == [] and "ROLES" not in out
    why = "arranged differently: TZYX (1 image), ZTYX (1 image)"
    assert why in out and "Export the images again with the same dimension order" in out
    assert "as a separate experiment" in out and "describe each experiment again" in out
    for command in (["check", *where], ["run", *where], ["run", *where, "--axes", "TZYX"]):
        assert main([*command, "--keep-z-stacks"]) == 1
        text = said(capsys)
        assert why in text and "has not been chosen" not in text  # it was given
        assert main(command) == 1
        assert "has not been chosen" in said(capsys)


def test_the_next_commands_of_plane_images_name_no_z_choice(tmp_path, capsys):
    write_ome(tmp_path / "exp/c/r/a.ome.tif", np.ones((16, 16), np.uint16), "YX", **CALIBRATED)
    where = [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]
    assert main(["describe", *where, *STATED, "--confirmed-on", "2026-12-01", "--publish"]) == 0
    out = capsys.readouterr().out
    assert "Z-stack" not in out and [c[0] for c in printed(out)] == ["check", "run"]
    assert all("--keep-z-stacks" not in command for command in printed(out))


def test_the_command_line_describes_stacks_and_planes_together(tmp_path, capsys):
    """Reading a plane image as one depth slice is an answer that describe takes too."""
    write_ome(tmp_path / "exp/c/r/a.ome.tif", np.ones((5, 16, 16), np.uint16), "ZYX", **CALIBRATED)
    write_ome(tmp_path / "exp/c/r/b.ome.tif", np.ones((16, 16), np.uint16), "YX", **CALIBRATED)
    where = [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]
    publish = ["describe", *where, *STATED, "--confirmed-on", "2026-12-01", "--publish"]
    assert main(publish) == 1
    assert "--missing-as-singleton" in said(capsys)
    assert main([*publish, "--missing-as-singleton"]) == 0
    text = capsys.readouterr().out
    assert sum("--missing-as-singleton" in line for line in text.splitlines()) >= 2  # next steps
    given = [*where, "--keep-z-stacks", "--missing-as-singleton"]
    assert main(["check", *given]) == 0
    assert main(["run", *given, "--axes", "ZYX"]) == 0
    capsys.readouterr()
    assert main(["describe", *where, "--missing-as-singleton"]) == 1  # never silently ignored
    assert "--missing-as-singleton would change the published description" in said(capsys)


def test_python_statements_take_the_same_answer(tmp_path):
    write_ome(tmp_path / "exp/c/r/a.ome.tif", np.ones((5, 16, 16), np.uint16), "ZYX")
    write_ome(tmp_path / "exp/c/r/b.ome.tif", np.ones((16, 16), np.uint16), "YX")
    scan = scan_dataset(tmp_path / "exp", tmp_path / "out")
    stated = FastStatements(
        channels=["NUC"],
        image_type="channels",
        comparable=True,
        confirmed_on="2026-12-01",
        accept_ids=True,
    )
    assert not describe_dataset(scan, stated).ready
    assert describe_dataset(scan, stated, missing_as_singleton=True).ready


def test_an_unclear_missing_axis_is_not_answered_by_describe(tmp_path, capsys):
    """Two unnamed axes against one: which one is missing cannot be told, so it is refused."""
    (tmp_path / "exp/c/r").mkdir(parents=True)
    tifffile.imwrite(tmp_path / "exp/c/r/a.tif", np.ones((2, 5, 16, 16), np.uint16))
    tifffile.imwrite(tmp_path / "exp/c/r/b.tif", np.ones((5, 16, 16), np.uint16))
    given = [str(tmp_path / "exp"), "--output", str(tmp_path / "out"), "--missing-as-singleton"]
    assert main(["describe", *given, *STATED, "--confirmed-on", "2026-12-01", "--publish"]) == 1
    assert "it is not clear which ones are missing" in said(capsys)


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


@pytest.mark.parametrize("beside", ["alone", "a plane"])
@pytest.mark.parametrize("name", COMMANDS)
def test_no_command_advises_an_option_it_does_not_have(tmp_path, capsys, name, beside):
    exp, out, new = (str(tmp_path / part) for part in ("exp", "out", "new"))
    write_ome(tmp_path / "exp/ctrl/rep1/a.ome.tif", np.ones((5, 16, 16), np.uint16), "ZYX")
    if beside == "a plane":
        write_ome(tmp_path / "exp/ctrl/rep1/b.ome.tif", np.ones((16, 16), np.uint16), "YX")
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
    if command == "describe":  # its next commands are check and run, which take the options
        text = "\n".join(line for line in text.splitlines() if not line.startswith("  morpho"))
    with pytest.raises(SystemExit):
        main([command, "--help"])
    options_taken = capsys.readouterr().out
    for option in ("--keep-z-stacks", "--missing-as-singleton"):
        assert option not in text or option in options_taken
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


def test_a_lone_file_of_the_second_position_names_the_files_of_that_position(tmp_path):
    names = [[f"p{p}_T{t}.ome.tif" for t in range(2)] for p in range(2)]
    images = position_images(2, t=2, side=16)
    others = [names[0][0], names[0][1], names[1][1]]
    write_set(tmp_path, images, lambda p, t, z, c: names[p][t], skip=others)
    assert inspect_image(tmp_path / names[1][0]).missing_files == (names[1][1],)


@pytest.mark.parametrize("uuids", [True, False])
def test_a_renamed_incomplete_file_is_not_called_part_of_a_set(tmp_path, uuids):
    """Its header names one file only, which is the file itself: other planes are just missing."""
    write_set(
        tmp_path / "exp/c/r",
        position_images(z=3, side=16),
        lambda p, t, z, c: "old.ome.tif",
        renamed={"old.ome.tif": "new.ome.tif"},
        uuids=uuids,
        written=2,
    )
    report = preflight(tmp_path / "exp").metadata
    assert report.files[0].missing_files == ()
    assert "linked_files_missing" not in {issue.code for issue in report.issues}


@pytest.mark.parametrize(
    "how",
    [
        {"renamed": {"a_T0.ome.tif": "new.ome.tif"}},
        {"renamed": {"a_T0.ome.tif": "A_T0.ome.tif"}, "uuids": False},
    ],
    ids=["by its UUID", "by its name in another case"],
)
def test_the_file_itself_is_never_named_as_missing(tmp_path, how):
    """The header knows the file by its UUID, or else by its name in any case."""
    names = [f"a_T{t}.ome.tif" for t in range(3)]
    images = position_images(t=3, side=16)
    write_set(tmp_path, images, lambda p, t, z, c: names[t], skip=names[1:], **how)
    (path,) = tmp_path.iterdir()
    assert inspect_image(path).missing_files == tuple(names[1:])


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


def test_the_printed_copy_folders_are_the_notebooks(tmp_path):
    """So the notebook finds copies that the command line made."""
    found = copy_folders(tmp_path)
    assert found == {method: copies_folder(tmp_path, Projection(method)) for method in found}


@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside a TIFF"])
def test_no_projection_is_printed_for_ome_zarr_images(tmp_path, capsys, beside):
    """OME-Zarr images cannot be projected, so the commands would stop (``convert``'s rule)."""
    write_ngff(tmp_path / "exp/c/r/a.ome.zarr", np.ones((5, 16, 16), np.uint16), "zyx")
    if beside:
        stack = np.ones((5, 16, 16), np.uint16)
        write_ome(tmp_path / "exp/c/r/b.ome.tif", stack, "ZYX", **CALIBRATED)
    where = [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]
    stated = [*STATED, "--confirmed-on", "2026-12-01", "--publish"]
    assert main(["describe", *where, *stated]) == 0
    out = capsys.readouterr().out
    check, run = printed(out)
    assert "Making 2-D copies needs TIFF images, and 1 image here is OME-Zarr" in out
    assert "--project" not in out and "Choose what to do" not in out  # one way is left
    assert main(check) == 0 and main(run) == 0


def test_projection_is_printed_when_the_ome_zarr_images_are_left_out(tmp_path):
    stack = np.ones((5, 16, 16), np.uint16)
    write_ngff(tmp_path / "exp/c/r/a.ome.zarr", stack, "zyx")
    write_ome(tmp_path / "exp/c/r/b.ome.tif", stack, "ZYX", **CALIBRATED)
    scan = scan_dataset(tmp_path / "exp", tmp_path / "out", exclude=["c/r/a.ome.zarr"])
    args = Namespace(experiment="exp", output="out", axes=None)
    for given, found in ((scan.excluded, 3), ((), 0)):
        result = DatasetDescription(
            replace(scan, excluded=given),
            has_z_stacks=True,
            suggested_axes=AxisMapping("ZYX", "ZYX"),
            run_axes=AxisAnswer(AxisMapping("ZYX", "ZYX")),
        )
        lines = _z_stack_steps(args, list(given), result, "exp")
        assert sum("--project" in line for line in lines) == found
