"""The image open in a viewer, saved as a run folder of one image (``prepare_open_image``).

The run folder must be the one the same image gives when it is saved as a file and goes through the
usual steps; whatever cannot be used is refused with a sentence, and then nothing is kept.
"""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from doc_examples import assert_same, written
from morphobricks_preprocessing import dataset_open_image, dataset_prepare
from morphobricks_preprocessing import workflow as wf
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)

SIZE = 0.598


def _planes(channels=("DNA", "Actin"), dtype=np.uint16):
    rng = np.random.default_rng(3)
    return {name: rng.integers(0, 4000, (48, 64)).astype(dtype) for name in channels}


def _labels():
    labels = np.zeros((48, 64), np.int64)  # as an image viewer holds them
    labels[4:14, 4:14], labels[20:30, 30:40], labels[40:, 50:] = 1, 2, 7
    return labels


def _prepare(output, planes=None, masks=None, pixel_size=SIZE, name="field_01"):
    return mp.prepare_open_image(
        _planes() if planes is None else planes, masks, pixel_size, name, output
    )


def _codes(prepared):
    return [issue.code for issue in prepared.warnings]


def test_the_run_folder_equals_that_of_the_same_image_saved_as_a_file(tmp_path):
    planes = _planes()
    masks = {"Cells": _labels(), "Region": _labels() > 1}
    made = _prepare(tmp_path / "viewer", planes, masks)

    images, masks_folder = tmp_path / "file" / "experiment", tmp_path / "file" / "masks"
    images.mkdir(parents=True)
    tifffile.imwrite(
        images / "field_01.tif",
        np.stack(list(planes.values())),
        ome=True,
        photometric="minisblack",
        metadata={
            "axes": "CYX",
            "Channel": {"Name": list(planes)},
            **{f"PhysicalSize{axis}": SIZE for axis in "XY"},
            **{f"PhysicalSize{axis}Unit": "µm" for axis in "XY"},
        },
    )
    for name, pixels in masks.items():
        (masks_folder / name).mkdir(parents=True)
        tifffile.imwrite(
            masks_folder / name / "field_01.tif",
            pixels.astype(np.int32 if name == "Cells" else np.uint8),
            photometric="minisblack",
            compression="zlib",
            metadata={"axes": "YX"},
        )
    output = tmp_path / "file" / "preprocessing"
    statements = mp.FastStatements(
        channels=list(planes),
        image_type="channels",
        comparable=True,
        accept_ids=True,
        confirmed_on=date.today().isoformat(),
    )
    assert mp.register_dataset(mp.scan_dataset(images, output), statements).published
    wf.register_masks(output, {"Cells": "instances", "Region": "binary"}, masks_folder=masks_folder)
    assert mp.preprocess_dataset(
        mp.plan_preprocessing(images, output, masks_folder=masks_folder)
    ).written
    assert wf.validate_masks(output_folder=output).ok

    assert not (made.output_folder / "report.html").exists()  # nobody opens it, and it takes long
    assert wf.validate_masks(output_folder=made.output_folder).ok  # this makes it
    routes = {
        "viewer": written(
            made.output_folder, made.folder / "experiment", made.folder / "masks", generated=True
        ),
        "file": written(output, images, masks_folder, generated=True),
    }
    assert_same(routes)
    opened = [mp.RunInputs.open(folder) for folder in (made.output_folder, output)]
    for name in planes:
        index = opened[0].channel_index(opened[0].fovs()[0], name)
        for run in opened:
            assert np.array_equal(run.read_plane(run.fovs()[0])[index], planes[name])
    for run in opened:
        assert np.array_equal(run.read_mask(run.fovs()[0], "Cells"), masks["Cells"])


def test_nothing_is_stated_about_conditions_and_the_folder_says_so(tmp_path):
    made = _prepare(tmp_path, masks={"Cells": _labels()})
    fov = mp.RunInputs.open(made.output_folder).fovs()[0]
    assert fov.key == ("single", "single", "single", "field_01")
    record = json.loads(made.record.read_text(encoding="utf-8"))
    assert record["stated"] == "one image, no condition or repeat stated"
    assert record["pixel_size_um"] == SIZE
    assert record["masks"] == {"Cells": {"name_given": "Cells", "representation": "instances"}}
    assert made.warnings == ()


def test_true_and_false_is_an_area_and_numbers_are_objects(tmp_path):
    made = _prepare(tmp_path, masks={"Cells": _labels(), "Region": _labels() > 0})
    found = mp.RunInputs.open(made.output_folder).mask_semantics()
    assert {name: mask.representation for name, mask in found.items()} == {
        "Cells": "instances",
        "Region": "binary",
    }


def test_the_same_image_twice_makes_two_folders_and_changes_nothing_in_the_first(tmp_path):
    first = _prepare(tmp_path)
    before = {p: p.read_bytes() for p in first.folder.rglob("*") if p.is_file()}
    second = _prepare(tmp_path)
    assert (first.folder.name, second.folder.name) == (
        "field_01_open_image",
        "field_01_open_image_2",
    )
    assert before == {p: p.read_bytes() for p in first.folder.rglob("*") if p.is_file()}
    image = "experiment/field_01.tif"
    assert (first.folder / image).read_bytes() == (second.folder / image).read_bytes()


@pytest.mark.parametrize(
    ("given", "used"),
    [
        ("field_01.tif", "field_01"),
        ("sample é 3: DAPI/405", "sample e 3_ DAPI_405"),
        ("none", "image_none"),
        ("CON", "image_CON"),
        ("", "image"),
        (".tif", "image"),
        ("細胞", "image"),
        ("x" * 300, "x" * 80),
    ],
)
def test_the_name_of_a_layer_becomes_a_name_every_tool_can_use(tmp_path, given, used):
    made = _prepare(tmp_path, name=given)
    assert made.name == mp.RunInputs.open(made.output_folder).fovs()[0].key[3] == used
    changed = given != "field_01.tif"
    assert _codes(made) == ["name_changed"] * changed
    assert json.loads(made.record.read_text(encoding="utf-8"))["name_given"] == given


def test_channel_and_mask_names_become_ids_and_the_header_keeps_the_name_given(tmp_path):
    names = ("DAPI (405)", "488 nm", "R", "dapi_405")
    made = _prepare(tmp_path, _planes(names), {"cell": _labels(), "My region": _labels() > 0})
    assert made.channels == {
        "DAPI (405)": "DAPI_405",
        "488 nm": "Channel_488_nm",
        "R": "R_channel",
        "dapi_405": "dapi_405_channel",
    }
    assert made.masks == {"cell": "cell_mask", "My region": "My_region"}
    fov = mp.RunInputs.open(made.output_folder).fovs()[0]
    assert (fov.channel_names, fov.channel_ids) == (names, tuple(made.channels.values()))
    assert _codes(made) == ["name_changed"] * 6


def test_what_can_be_used_is_used_with_a_warning(tmp_path):
    one = (_labels() > 0).astype(np.uint8)
    made = _prepare(tmp_path, masks={"Cells": one, "Nuclei": one * 0}, pixel_size=None)
    assert _codes(made) == ["no_objects", "one_number_for_all", "W_AXIS_UNCALIBRATED"]
    assert all(issue.message and issue.action for issue in made.warnings)
    assert "command" not in " ".join(map(str, made.warnings))


@pytest.mark.parametrize("dtype", [np.uint8, np.float32])
def test_one_channel_of_another_pixel_type(tmp_path, dtype):
    planes = _planes(("DNA",), dtype)
    run = mp.RunInputs.open(_prepare(tmp_path, planes).output_folder)
    assert np.array_equal(np.squeeze(run.read_plane(run.fovs()[0])), planes["DNA"])


PLANE = np.ones((48, 64), np.uint16)
REFUSED = {
    "no_channel": {"planes": {}},
    "not_a_plane": {"planes": {"DNA": np.ones((3, 48, 64), np.uint16)}},
    "pixel_type": {"planes": {"DNA": PLANE > 0}},
    "channels_differ": {"planes": {"DNA": PLANE, "Actin": PLANE.astype(np.uint8)}},
    "names_missing": {"planes": {"": PLANE}},
    "mask_size": {"masks": {"Cells": _labels()[1:]}},
    "mask_not_usable": {"masks": {"Cells": _labels() / 2}},
    "pixel_size": {"pixel_size": 0},
    "no_output_folder": {"output": ""},
}


@pytest.mark.parametrize("code", REFUSED)
def test_what_cannot_be_used_is_refused_with_a_sentence_and_nothing_is_kept(tmp_path, code):
    with pytest.raises(wf.NotPrepared) as refused:
        _prepare(**{"output": tmp_path / "results", **REFUSED[code]})
    assert refused.value.code == code
    assert str(refused.value) == f"{refused.value.message} {refused.value.action}"
    assert list(tmp_path.iterdir()) == []


def test_a_wrong_argument_is_the_callers_mistake(tmp_path):
    with pytest.raises(TypeError, match="planes|channels"):
        _prepare(tmp_path, planes=np.ones((2, 8, 8)))


@pytest.mark.parametrize("error", [KeyboardInterrupt, wf.NotPrepared("x", "Why.", "What.")])
def test_a_failure_or_an_interrupt_leaves_no_folder(tmp_path, monkeypatch, error):
    def stopped(*args, **options):
        raise error

    monkeypatch.setattr(dataset_prepare, "preprocess_dataset", stopped)
    with pytest.raises(error if isinstance(error, type) else type(error)):
        _prepare(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_a_folder_that_cannot_be_written_is_refused(tmp_path):
    (tmp_path / "file").write_text("not a folder")
    with pytest.raises(wf.NotPrepared):
        _prepare(tmp_path / "file")


def test_no_image_file_is_read_before_the_run_reads_its_own(tmp_path, monkeypatch):
    seen = []
    real = dataset_open_image.scan_dataset
    monkeypatch.setattr(
        dataset_open_image, "scan_dataset", lambda *a: seen.append(a[0]) or real(*a)
    )
    made = _prepare(tmp_path)
    assert seen == [made.folder / "experiment"]
