"""``check`` asks the run's own review of the axis roles, so both give one answer (#831, #833)."""

from __future__ import annotations

import shlex

import numpy as np
import pytest

from described_tree import main_described
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.dataset_axes import axes_for_run
from morphobricks_preprocessing.metadata import inspect_images
from tiff_tree import write_data
from zarr_tree import write_ngff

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
    return [shlex.split(line)[1:] for line in lines if line.startswith(name)]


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


def test_the_commands_convert_prints_work(tmp_path, capsys):
    """An axis left without a role stays so in the copies: ``--axes=-CYX``, which can be read."""
    source, _, out = experiment(tmp_path, ["tiff:QCYX"] * 2, channels=2, Q=1)
    copies = str(tmp_path / "copies")
    assert main(["convert", source, "--to", copies, "--output", out, "--axes=-CYX"]) == 0
    describe, check, run = printed(capsys.readouterr().out)
    assert describe[0] == "describe" and "--axes=-CYX" in run
    # describe --publish does not take a Q axis, so the description is written by the test
    assert main_described(check) == 0
    assert main_described(run) == 0, capsys.readouterr().out


def test_the_commands_of_a_projection_with_an_axis_without_a_role_work(tmp_path, capsys):
    source, _, out = experiment(tmp_path, ["tiff:QZYX"] * 2, z=3, Q=1)
    copies = str(tmp_path / "copies")
    made = ["convert", source, "--to", copies, "--output", out, "--axes=-ZYX", "--project", "max"]
    assert main(made) == 0
    describe, check, run = printed(capsys.readouterr().out)
    assert main([*describe, "--channels", "DNA", *PUBLISH]) == 0
    assert main(check) == 0 and main(run) == 0, capsys.readouterr().out
