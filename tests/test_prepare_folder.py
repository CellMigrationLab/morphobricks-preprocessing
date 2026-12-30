"""A folder of images checked, then prepared, with a short form's answers (``prepare_folder``)."""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from doc_examples import assert_same, written
from morphobricks_preprocessing import workflow as wf
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)
from test_python_api import _ome

DAY = "2026-12-30"
NAME = "images_MorphoBricks_Preprocessing"


def _answers(**changes):
    given = {
        "channels": ["DNA", "FN"],
        "image_type": "channels",
        "comparable": True,
        "accept_ids": True,
        "confirmed_on": DAY,
    }
    return wf.FolderAnswers(**{**given, **changes})


def _images(folder, conditions=("ctrl", "treated"), names=("DNA", "FN")):
    for condition in conditions:
        for repeat in (1, 2):
            _ome(folder / "images" / condition / f"repeat_0{repeat}" / "f1.tif", names, seed=repeat)
    return folder / "images"


def _masks(images, folder, mask_type="Cells"):
    for image in sorted(images.rglob("*.tif")):
        labels = np.zeros(tifffile.TiffFile(image).series[0].shape[-2:], np.uint16)
        labels[1:3, 1:3], labels[5:7, 5:7] = 1, 2
        path = folder / "masks" / mask_type / image.relative_to(images)
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, labels, photometric="minisblack", metadata={"axes": "YX"})
    return folder / "masks"


def _files(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def test_a_check_shows_the_table_and_writes_nothing(tmp_path):
    images = _images(tmp_path)
    masks = _masks(images, tmp_path)
    before = _files(tmp_path)
    found = mp.prepare_folder(images, masks, _answers(accept_ids=False), tmp_path / "out", True)
    assert found.ready and found.output_folder is None and found.run is None
    assert [(r.condition, r.repeat, r.images, r.technical_repeats) for r in found.table] == [
        ("ctrl", "repeat_01", 1, 0),
        ("ctrl", "repeat_02", 1, 0),
        ("treated", "repeat_01", 1, 0),
        ("treated", "repeat_02", 1, 0),
    ]
    assert found.masks == {"Cells": "instances"}
    assert "masks_taken_as_objects" in [issue.code for issue in found.warnings]
    assert _files(tmp_path) == before


def test_the_run_folder_equals_that_of_the_usual_steps(tmp_path):
    images = _images(tmp_path)
    masks = _masks(images, tmp_path)
    seen = []
    made = mp.prepare_folder(
        images, masks, _answers(), tmp_path / "out", False, progress=lambda *a: seen.append(a)
    )
    assert made.output_folder == tmp_path / "out" / NAME and seen[-1][:2] == (4, 4)

    output = tmp_path / "steps"
    statements = mp.FastStatements(
        channels=["DNA", "FN"],
        image_type="channels",
        comparable=True,
        accept_ids=True,
        confirmed_on=DAY,
    )
    assert mp.register_dataset(mp.scan_dataset(images, output), statements).published
    wf.register_masks(output, {"Cells": "instances"}, masks_folder=masks)
    plan = mp.plan_preprocessing(images, output, masks_folder=masks)
    assert mp.preprocess_dataset(plan).written
    assert wf.validate_masks(output_folder=output).ok
    assert_same(
        {
            "one call": written(made.output_folder, images, masks),
            "steps": written(output, images, masks),
        }
    )


def test_a_second_run_never_writes_over_the_first(tmp_path):
    images = _images(tmp_path)
    folders = [
        mp.prepare_folder(images, None, _answers(), tmp_path / "out", False).output_folder.name
        for _ in range(2)
    ]
    assert folders == [NAME, f"{NAME}_2"]


def test_a_reserved_folder_name_is_shown_with_the_name_it_gets(tmp_path):
    images = _images(tmp_path, ("control", "treated"))
    found = mp.prepare_folder(images, None, _answers(), tmp_path / "out", True)
    assert found.ready
    assert {(row.condition, row.condition_id) for row in found.table} == {
        ("control", "ctrl"),
        ("treated", "treated"),
    }
    assert "'control' is called 'ctrl'" in found.warnings[0].message
    made = mp.prepare_folder(images, None, _answers(), tmp_path / "out", False)
    conditions = {fov.condition_id for fov in mp.RunInputs.open(made.output_folder).fovs()}
    assert conditions == {"ctrl", "treated"}
    named = mp.prepare_folder(
        images, None, _answers(ids={"control": "DMSO"}), tmp_path / "out", True
    )
    assert named.table[0].condition_id == "DMSO"


def test_an_area_is_said_in_the_answers(tmp_path):
    images = _images(tmp_path)
    masks = _masks(images, tmp_path, "Regions")
    for path in masks.rglob("*.tif"):
        pixels = (tifffile.imread(path) > 0).astype(np.uint8)
        tifffile.imwrite(path, pixels, photometric="minisblack", metadata={"axes": "YX"})
    assumed = mp.prepare_folder(images, masks, _answers(), tmp_path / "out", False)
    assert "one_number_for_all" in [issue.code for issue in assumed.warnings]
    area = _answers(masks={"Regions": "binary"})
    said = mp.prepare_folder(images, masks, area, tmp_path / "out", False)
    assert said.masks == {"Regions": "binary"}
    assert not {"one_number_for_all", "masks_taken_as_objects"} & {i.code for i in said.warnings}


def test_colour_images_need_no_channel_names(tmp_path):
    path = tmp_path / "images" / "a" / "r1" / "f1.tif"
    path.parent.mkdir(parents=True)
    pixels = np.random.default_rng(1).integers(0, 255, (32, 32, 3), dtype=np.uint8)
    tifffile.imwrite(path, pixels, photometric="rgb")
    answers = _answers(channels=[], image_type="rgb")
    made = mp.prepare_folder(tmp_path / "images", None, answers, tmp_path / "out", False)
    assert mp.RunInputs.open(made.output_folder).manifest.image_type == "rgb"


PROBLEMS = {
    "No channel is named": {"channels": []},
    "have the same name": {"channels": ["DNA", "DNA"]},
    "The images name 2 channels": {"channels": ["DNA"]},
    "image type": {"image_type": ""},
    "prepared and imaged the same way": {"comparable": False},
    "The day of these answers": {"confirmed_on": None},
    "Colour images have the channels": {"image_type": "rgb"},
    "no masks called Nuclei": {"masks": {"Nuclei": "instances"}},
}


@pytest.mark.parametrize("said", PROBLEMS)
def test_a_missing_answer_is_a_sentence_for_a_form(tmp_path, said):
    images = _images(tmp_path)
    answers = _answers(**PROBLEMS[said])
    found = mp.prepare_folder(images, None, answers, tmp_path / "out", True)
    assert not found.ready and said in found.problems[0].message
    assert "--" not in found.problems[0].message + found.problems[0].action
    assert len(found.table) == 4  # what was found is shown all the same
    with pytest.raises(wf.NotPrepared, match=said) as refused:
        mp.prepare_folder(images, None, answers, tmp_path / "out", False)
    assert refused.value.issues == found.problems
    assert not (tmp_path / "out").exists()


def test_the_table_must_be_confirmed(tmp_path):
    with pytest.raises(wf.NotPrepared, match="was not confirmed"):
        mp.prepare_folder(
            _images(tmp_path), None, _answers(accept_ids=False), tmp_path / "out", False
        )
    assert not (tmp_path / "out").exists()


def test_swapped_channel_names_are_a_warning(tmp_path):
    answers = _answers(channels=["FN", "DNA"])
    found = mp.prepare_folder(_images(tmp_path), None, answers, tmp_path / "out", True)
    assert found.ready
    assert "channel_order_differs_from_header" in [issue.code for issue in found.warnings]


@pytest.mark.parametrize(
    ("shape", "axes", "code"),
    [((4, 2, 16, 16), "ZCYX", "z_stacks_not_chosen"), ((2, 16, 16), None, "unassigned_axis")],
)
def test_what_the_form_does_not_ask_is_sent_to_the_notebook(tmp_path, shape, axes, code):
    path = tmp_path / "images" / "a" / "r1" / "f1.tif"
    path.parent.mkdir(parents=True)
    options = {} if axes is None else {"ome": True, "metadata": {"axes": axes}}
    tifffile.imwrite(path, np.zeros(shape, np.uint16), photometric="minisblack", **options)
    found = mp.prepare_folder(tmp_path / "images", None, _answers(), tmp_path / "out", True)
    assert code in [problem.code for problem in found.problems]
    assert all("notebook" in problem.action for problem in found.problems)
    if axes is None:  # a caller that knows the axes says them
        given = _answers(axes="CYX")
        assert mp.prepare_folder(
            tmp_path / "images", None, given, tmp_path / "out", False
        ).run.written


def test_folders_that_cannot_be_used(tmp_path):
    images = _images(tmp_path)
    for wrong in ((tmp_path / "no", None), (images, tmp_path / "no"), ("", None)):
        with pytest.raises(wf.NotPrepared, match="was not found"):
            mp.prepare_folder(*wrong, _answers(), tmp_path / "out", True)
    (tmp_path / "empty").mkdir()
    for masks in (images, tmp_path / "empty"):
        assert not mp.prepare_folder(images, masks, _answers(), tmp_path / "out", True).ready
    before = _files(images)
    with pytest.raises(wf.NotPrepared, match="inside the experiment"):
        mp.prepare_folder(images, None, _answers(), images / "out", False)
    assert _files(images) == before and not (images / "out").exists()


def test_answers_of_the_wrong_kind_are_the_callers_mistake():
    with pytest.raises(ValueError, match="instances"):
        _answers(masks={"Cells": "objects"})
    with pytest.raises(TypeError, match="mapping"):
        _answers(masks=["Cells"])
