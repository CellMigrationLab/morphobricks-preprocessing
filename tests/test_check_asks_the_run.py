"""``check`` asks the run's own review of the axis roles, so both give one answer (#831, #833)."""

from __future__ import annotations

import numpy as np
import pytest

from described_tree import main_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.conversion import convert_experiment
from morphobricks_preprocessing.conversion_record import read_record
from morphobricks_preprocessing.dataset_axes import axes_for_run
from morphobricks_preprocessing.metadata import inspect_image, inspect_images
from morphobricks_preprocessing.projection import Projection
from shell_split import split_command
from tiff_tree import write_data
from volume_tree import write_ome
from zarr_tree import needs_zarr3, write_ngff

STATED = ["--image-type", "channels", "--accept-ids", "--comparable"]
PUBLISH = [*STATED, "--confirmed-on", "2026-12-01", "--publish"]
OPTION = "--missing-as-singleton"
SIZES = {"T": 3, "C": 2, "Z": 1, "Y": 16, "X": 16, "I": 3}


def write(path, kind, axes, sizes):
    path.parent.mkdir(parents=True, exist_ok=True)
    shape = [sizes[axis] for axis in axes]
    pixels = np.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    if kind == "zarr":
        write_ngff(path.with_suffix(".ome.zarr"), pixels, axes=axes.lower())
    else:
        write_data(path.with_suffix(".tif"), pixels, axes=axes)


def experiment(tmp_path, images, *, channels=1, z=1, **other):
    """One image in each repeat folder; every image has ``channels`` channels."""
    sizes = {**SIZES, "C": channels, "Z": z, **other}
    for n, image in enumerate(images):
        kind, axes = image.split(":")
        write(tmp_path / f"exp/c/r{n}/image", kind, axes, sizes)
    return [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]


def described(capsys, where, channels=1):
    """Publish the description and return what ``describe`` printed."""
    names = ",".join(["DNA", "ACTIN"][:channels])
    status = main(["describe", *where, "--channels", names, *PUBLISH])
    out = capsys.readouterr().out
    assert status == 0, out
    return out


def printed(out):
    """The commands a text prints, as their arguments."""
    lines = [line.strip() for line in out.splitlines()]
    name = "morphobricks-preprocessing "
    return [split_command(line)[1:] for line in lines if line.startswith(name)]


# The images, their channels, and whether run needs --missing-as-singleton: "no", "headers"
# (for the roles the headers name; check suggests to leave a single-plane axis out) or "yes".
FIT = [
    (("zarr:TCYX", "zarr:CYX"), 2, "yes"),
    (("zarr:TYX", "zarr:YX"), 1, "yes"),
    (("zarr:TCYX", "zarr:TYX"), 1, "headers"),
    (("zarr:TYX", "zarr:TZYX", "zarr:ZYX"), 1, "yes"),
    (("zarr:TCYX", "zarr:TCYX"), 2, "no"),
    (("zarr:TYX", "zarr:TYX"), 1, "no"),
    (("zarr:ZYX", "zarr:YX"), 1, "headers"),
    (("zarr:CYX", "zarr:YX"), 1, "headers"),
    (("zarr:TZYX", "zarr:TYX"), 1, "headers"),
    (("tiff:TYX", "zarr:TYX"), 1, "no"),
    (("tiff:TYX", "zarr:YX"), 1, "yes"),
    (("tiff:TYX", "tiff:TYX"), 1, "no"),
]
"""Folders that can be run."""
NEVER = [
    ("zarr:TYX", "zarr:ZYX"),
    ("tiff:YX", "zarr:TYX"),
]
"""Folders of which no ``--axes`` fits every image."""


@pytest.mark.parametrize(("images", "channels", "asked"), FIT, ids=str)
def test_what_check_passes_the_run_takes(tmp_path, capsys, images, channels, asked):
    where = experiment(tmp_path, images, channels=channels)
    out = described(capsys, where, channels)
    commands = printed(out)
    assert [c[0] for c in commands] == ["check", "run"]
    assert all((OPTION in c) is (asked != "no") for c in commands)
    status = main(["check", *where])
    text = capsys.readouterr().out
    assert status == int(asked == "yes"), text
    if asked == "yes":  # the question the run asks, once, with the option that answers it
        assert text.count("lack some of the dimensions") == 1 and OPTION in text
    else:
        (suggested,) = printed(text)
        assert OPTION not in suggested and main([*suggested, "--mode", "full"]) == 0
        capsys.readouterr()
    assert main(commands[1]) == 0 and capsys.readouterr()  # as describe printed them
    assert main(commands[0]) == 0
    text = capsys.readouterr().out
    (suggested,) = printed(text)
    assert main(suggested) == 0, capsys.readouterr().out  # exactly what check printed


@pytest.mark.parametrize("images", NEVER, ids=str)
@pytest.mark.parametrize("option", [[], [OPTION]], ids=["asked", "confirmed"])
def test_images_no_axes_fit_stop_check_as_the_run(tmp_path, capsys, images, option):
    where = experiment(tmp_path, images)
    out = described(capsys, where)
    assert printed(out) == [] and "separate experiment" in out
    why = "do not match the axis roles of the experiment"
    assert out.count(why) == 1
    for command in ("check", "run"):
        assert main([command, *where, *option]) == 1
        assert capsys.readouterr().out.count(why) == 1, command


def test_tiffs_arranged_differently_get_the_reason_and_no_command(tmp_path, capsys):
    where = experiment(tmp_path, ("tiff:TCYX", "tiff:CTYX"), channels=2)
    out = described(capsys, where, 2)
    assert printed(out) == [] and out.count("arranged differently: ") == 1


def headers(tmp_path, images, **sizes):
    experiment(tmp_path, images, **sizes)
    suffix = {"zarr": ".ome.zarr", "tiff": ".tif"}
    names = [f"c/r{n}/image{suffix[i.split(':')[0]]}" for n, i in enumerate(images)]
    return inspect_images(tmp_path / "exp", names).files


def test_an_axis_without_a_role_yet_is_left_to_the_user(tmp_path):
    """A plain stack may be T: with that role the run takes the time series beside it."""
    answer = axes_for_run(headers(tmp_path, ("tiff:IYX", "zarr:TYX")))
    assert answer.refused == () and answer.mapping.roles_string == "-YX"


def test_a_single_plane_axis_is_left_without_a_role_rather_than_asked_about(tmp_path):
    answer = axes_for_run(headers(tmp_path, ("zarr:ZYX", "zarr:YX")))
    assert answer.refused == () and answer.mapping.roles_string == "-YX"
    assert answer.single_planes  # the headers' own ZYX would need the user's word


def test_no_readable_image_gives_no_answer():
    answer = axes_for_run([])
    assert answer.mapping is None and answer.refused == ()


STACK = {"Z": 3, "C": 1, "T": 3, "Q": 1, "Y": 16, "X": 16}
MADE = [
    ("CYX beside CYX, Q", ["QCYX", "QCYX"], [{"C": 2}, {"C": 2}], "-CYX", []),
    ("time points beside none", ["TYX", "YX"], [{}, {}], "TYX", ["--missing-as-singleton"]),
    ("one channel, ZCYX", ["ZCYX", "ZCYX"], [{}, {}], "ZCYX", ["--project", "max"]),
    ("one channel, CZYX", ["CZYX", "CZYX"], [{}, {}], "CZYX", ["--project", "mean"]),
    ("one time point beside three", ["TZYX"] * 2, [{}, {"T": 1}], "TZYX", ["--project", "max"]),
    ("one channel beside two", ["ZCYX"] * 2, [{"C": 2}, {}], "ZCYX", ["--project", "max"]),
    ("three axes", ["TZCYX"] * 2, [{"C": 2}, {"C": 2, "T": 1}], "TZCYX", ["--project", "sum"]),
    ("an axis without a role", ["QZYX", "QZYX"], [{}, {}], "-ZYX", ["--project", "max"]),
]


@needs_zarr3
@pytest.mark.parametrize(
    ("images", "sizes", "roles", "options"), [m[1:] for m in MADE], ids=[m[0] for m in MADE]
)
@pytest.mark.parametrize("store", ["ome-tiff", "ome-zarr"])
def test_every_command_convert_prints_works(tmp_path, capsys, images, sizes, roles, options, store):
    """The run's own answer on the copies' headers gives the roles and the option (#836)."""
    if store == "ome-zarr" and "Q" in images[0] and not options:
        store = "ome-tiff"  # OME-Zarr has no unnamed axis: the same case again
    for n, (axes, own) in enumerate(zip(images, sizes, strict=True)):
        write(tmp_path / f"exp/c/r{n}/image", "tiff", axes, {**STACK, **own})
    out, copies = str(tmp_path / "out"), str(tmp_path / "copies")
    made = ["convert", str(tmp_path / "exp"), "--to", copies, "--output", out, f"--axes={roles}"]
    assert main([*made, *options, "--store", store]) == 0
    text = capsys.readouterr().out
    describe, check, run = printed(text)
    channels = {"DNA,ACTIN" if own.get("C") == 2 else "DNA" for own in sizes}
    if len(channels) > 1:  # one list cannot name both: the user's own answers, in the notebook
        assert main_described(check) == 0 and main_described(run) == 0, capsys.readouterr().out
        return
    assert main([*describe, "--channels", *channels, *PUBLISH]) == 0, capsys.readouterr().out
    assert main(check) == 0 and main(run) == 0, capsys.readouterr().out


def test_convert_gives_the_run_that_keeps_z_stacks_and_leaves_the_choice(tmp_path, capsys):
    """A plain ``run`` would ask for the Z choice, which only the user can make."""
    source, _, out = experiment(tmp_path, ["tiff:ZYX"] * 2, z=3)
    made = ["convert", source, "--to", str(tmp_path / "copies"), "--output", out, "--axes", "ZYX"]
    assert main(made) == 0
    text = capsys.readouterr().out
    describe, kept = printed(text)
    assert "To keep the 3-D stacks" in text and "--keep-z-stacks" in kept
    assert "describe then prints the next commands" in " ".join(text.split())
    assert main([*describe, "--channels", "DNA", *PUBLISH]) == 0
    check, run, *_ = printed(capsys.readouterr().out)
    assert main(check) == 0 and main(run) == 0 and main(kept) == 0


@needs_zarr3
@pytest.mark.parametrize("axes", ["ZYX", "ZCYX", "CZYX"])
@pytest.mark.parametrize("store", ["ome-tiff", "ome-zarr"])
def test_a_projection_keeps_the_name_of_its_one_channel(tmp_path, axes, store):
    pixels = np.arange(3 * 16 * 16, dtype=np.uint16)
    shape = [{"Z": 3, "C": 1}.get(axis, 16) for axis in axes]
    write_ome(tmp_path / "exp/a.ome.tif", pixels.reshape(shape), axes, Channel={"Name": ["DNA"]})
    header = inspect_image(tmp_path / "exp/a.ome.tif", "a.ome.tif")  # may leave the C axis out
    made = convert_experiment(
        tmp_path / "exp",
        prefill_mapping(header.axes),
        tmp_path / "copies",
        projection=Projection("max"),
        store=store,
    )
    (name,) = made.projected
    copy = next(p for p in (tmp_path / "copies").iterdir() if ".ome." in p.name)
    assert made.written and inspect_image(copy, copy.name).raw_channel_names == ("DNA",)
    record, _ = read_record(tmp_path / "copies")
    assert tuple(record.files[0].channel_names) == ("DNA",)


def test_describe_prints_roles_that_begin_with_a_dash_so_that_they_are_read(tmp_path, capsys):
    """``--axes -ZCYX`` would be read as an option."""
    where = experiment(tmp_path, ["tiff:QZCYX"] * 2, channels=2, z=3, Q=1)
    check, run, *_ = printed(described(capsys, where, 2))
    assert "--axes=-ZCYX" in run and "--keep-z-stacks" in run
    assert main(check) == 0 and main(run) == 0, capsys.readouterr().out


def test_the_commands_of_a_projection_with_an_axis_without_a_role_work(tmp_path, capsys):
    source, _, out = experiment(tmp_path, ["tiff:QZYX"] * 2, z=3, Q=1)
    copies = str(tmp_path / "copies")
    made = ["convert", source, "--to", copies, "--output", out, "--axes=-ZYX", "--project", "max"]
    assert main(made) == 0
    describe, check, run = printed(capsys.readouterr().out)
    assert main([*describe, "--channels", "DNA", *PUBLISH]) == 0
    assert main(check) == 0 and main(run) == 0, capsys.readouterr().out


OPEN = [
    ("tiff:QCYX", {"Q": 3}, {"ZCYX", "TCYX"}),
    ("tiff:QZCYX", {"Q": 3, "z": 2}, {"TZCYX"}),
]


@pytest.mark.parametrize(("image", "sizes", "roles"), OPEN, ids=[o[0] for o in OPEN])
def test_an_unnamed_axis_with_several_planes_needs_a_role(tmp_path, capsys, image, sizes, roles):
    """``--axes=-CYX`` was suggested, which ``run`` refuses; every command now printed works."""
    where = experiment(tmp_path, [image] * 2, channels=2, **sizes)
    out = described(capsys, where, 2)
    keep = ["--keep-z-stacks"] if "Z" in image else []
    assert main(["check", *where, *keep]) == 0
    checked = capsys.readouterr().out
    assert "unassigned_axis" in (tmp_path / "out/discovery_report.json").read_text()
    for text in (out, checked):
        assert "The axis Q (more than one plane) needs a role" in " ".join(text.split())
        assert "--axes=-" not in text and "Suggested option for 'run'" not in text
        runs = [command for command in printed(text) if command[0] == "run"]
        assert {command[command.index("--axes") + 1] for command in runs} == roles
        for command in runs:
            assert main([*command, "--mode", "full"]) == 0, capsys.readouterr().out
        capsys.readouterr()


def test_the_run_of_a_single_plane_axis_without_a_name_is_printed_with_its_roles(tmp_path, capsys):
    where = experiment(tmp_path, ["tiff:QCYX"] * 2, channels=2, Q=1)
    check, run = printed(described(capsys, where, 2))
    assert "--axes=-CYX" in run
    assert main(check) == 0 and main(run) == 0, capsys.readouterr().out


def test_copies_with_one_plane_along_an_unnamed_axis_can_be_described(tmp_path, capsys):
    """One plane cannot be several channels, so the header states one channel."""
    source, _, out = experiment(tmp_path, ["tiff:QYX"] * 2, Q=1)
    made = ["convert", source, "--to", str(tmp_path / "copies"), "--output", out, "--axes=-YX"]
    assert main(made) == 0
    describe, check, run = printed(capsys.readouterr().out)
    assert main([*describe, "--channels", "DNA", *PUBLISH]) == 0, capsys.readouterr().out
    assert main(check) == 0 and main(run) == 0, capsys.readouterr().out


def test_an_unnamed_axis_with_several_planes_may_be_the_channels(tmp_path, capsys):
    where = experiment(tmp_path, ["tiff:QYX"] * 2, Q=3)
    assert main(["describe", *where, "--channels", "DNA", *PUBLISH]) == 1
    assert "name their axes" in " ".join(capsys.readouterr().out.split())
    (one, *_) = headers(tmp_path / "again", ("tiff:QYX", "tiff:QYX"), Q=3)
    assert {m.roles_string for m in axes_for_run([one]).choices} == {"ZYX", "CYX", "TYX"}


def test_an_unnamed_axis_beside_a_time_series_is_given_the_role_the_run_takes(tmp_path, capsys):
    """The run refuses the OME-Zarr image, not the TIFF's single-plane axis Q (#860)."""
    where = experiment(tmp_path, ("tiff:QZYX", "zarr:TZYX"), Q=1)
    out = described(capsys, where)
    assert main(["check", *where]) == 0
    text = capsys.readouterr().out
    assert "The axis Q needs a role" in text and "--axes=-ZYX" not in out + text
    for commands in (printed(out)[1:], printed(text)):
        (command,) = commands
        assert "--axes=TZYX" in " ".join(command).replace("--axes TZYX", "--axes=TZYX")
        assert main([*command, "--mode", "full"]) == 0, capsys.readouterr().out
        capsys.readouterr()
