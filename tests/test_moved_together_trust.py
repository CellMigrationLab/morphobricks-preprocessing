"""Mask checks of an experiment moved or copied with its masks (owner, 21 December 2026).

v0.11.2 trusted a recorded mask check only where the run recorded its masks folder (jf-B1,
strict relocation trust), so a whole experiment moved or copied with its masks (to another
disk, to Colab) lost its checks and CellPatcher refused its masks (``A_MASK_UNCHECKED``). A
masks folder that sits, relative to the experiment, where the recorded one sat counts as
moved together, and its checks stand for the files whose fingerprints they recorded. A masks
folder given anywhere else stays ``not yet checked``.
"""

import json
import os
import shutil
from types import SimpleNamespace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing.mask_representation import (
    REPRESENTATION_FILENAME,
    trusted_folder,
)
from morphobricks_preprocessing.run_inputs import RunInputs, RunInputsError
from morphobricks_preprocessing.run_inputs_error import MaskUncheckedError
from morphobricks_preprocessing.testing import make_clean_run

IMAGE = "ctrl/rep1/a.tif"


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(tmp_path / "clean", axes="YX", shape=(16, 20), mask_types=("Cells",))


def _image(inputs):
    (fov,) = [f for f in inputs.fovs() if f.relative_path.startswith("ctrl/rep1/a.")]
    return fov


def _checked(inputs):
    fov = _image(inputs)
    return inputs.mask_check_status("Cells", fov), fov


def _relabel(path):
    labels = tifffile.imread(path)
    tifffile.imwrite(path, np.where(labels > 0, 3 - labels, 0).astype(labels.dtype))


def test_the_check_stands_where_the_run_recorded_its_masks(clean):
    status, fov = _checked(RunInputs.open(clean.output))
    assert status == "checked"


@pytest.mark.parametrize("with_output", [False, True])
def test_a_whole_experiment_moved_with_its_masks_keeps_its_checks(clean, tmp_path, with_output):
    # CellPatcher's moved-experiment scenarios: experiment and masks moved side by side,
    # with or without the run's output folder.
    place = tmp_path / "other_disk"
    place.mkdir()
    experiment, masks = place / clean.experiment.name, place / clean.masks.name
    shutil.move(clean.experiment, experiment)
    shutil.move(clean.masks, masks)
    output = clean.output
    if with_output:
        output = place / clean.output.name
        shutil.move(clean.output, output)
    inputs = RunInputs.open(output, experiment_root=experiment, masks_root=masks)
    status, fov = _checked(inputs)
    assert status == "checked"
    assert inputs.read_mask(fov, "Cells").max() > 0


def test_a_copied_experiment_is_checked_where_it_is_read(clean, tmp_path):
    copy = tmp_path / "copy"
    experiment, masks = copy / clean.experiment.name, copy / clean.masks.name
    shutil.copytree(clean.experiment, experiment, copy_function=shutil.copy2)
    shutil.copytree(clean.masks, masks, copy_function=shutil.copy2)
    inputs = RunInputs.open(clean.output, experiment_root=experiment, masks_root=masks)
    status, fov = _checked(inputs)
    assert status == "checked"
    inputs.read_mask(fov, "Cells")
    # The check stands for the fingerprints it recorded: a mask changed in the copy is refused.
    (path,) = (masks / "Cells" / "ctrl" / "rep1").glob("a.*")
    _relabel(path)
    with pytest.raises(RunInputsError, match="Cells/ctrl/rep1/a"):
        RunInputs.open(clean.output, experiment_root=experiment, masks_root=masks)


def test_a_masks_folder_relocated_alone_stays_not_yet_checked(clean, tmp_path):
    moved = tmp_path / "elsewhere" / "masks"
    shutil.copytree(clean.masks, moved, copy_function=shutil.copy2)
    shutil.rmtree(clean.masks)
    inputs = RunInputs.open(clean.output, masks_root=moved)
    status, fov = _checked(inputs)
    assert status == "not yet checked"
    with pytest.raises(MaskUncheckedError, match="A_MASK_UNCHECKED"):
        inputs.read_mask(fov, "Cells")


def test_an_experiment_moved_without_its_masks_beside_it_stays_not_yet_checked(clean, tmp_path):
    # The experiment moved, the masks went to another relative place: not moved together.
    experiment, masks = tmp_path / "new" / "experiment", tmp_path / "new" / "deeper" / "masks"
    shutil.copytree(clean.experiment, experiment, copy_function=shutil.copy2)
    shutil.copytree(clean.masks, masks, copy_function=shutil.copy2)
    inputs = RunInputs.open(clean.output, experiment_root=experiment, masks_root=masks)
    assert _checked(inputs)[0] == "not yet checked"


def test_a_check_whose_recorded_fingerprint_changed_does_not_count_when_moved(clean, tmp_path):
    place = tmp_path / "moved"
    experiment, masks = place / clean.experiment.name, place / clean.masks.name
    shutil.copytree(clean.experiment, experiment, copy_function=shutil.copy2)
    shutil.copytree(clean.masks, masks, copy_function=shutil.copy2)
    status_file = clean.output / REPRESENTATION_FILENAME
    document = json.loads(status_file.read_text(encoding="utf-8"))
    for item in document["masks"]["Cells"]["files"]:
        item["size"] = item["size"] + 1
    status_file.write_text(json.dumps(document), encoding="utf-8")
    inputs = RunInputs.open(clean.output, experiment_root=experiment, masks_root=masks)
    assert _checked(inputs)[0] == "not yet checked"


@pytest.mark.skipif(os.name == "nt", reason="symbolic links need privileges on Windows")
def test_a_moved_masks_file_replaced_by_a_link_is_still_refused(clean, tmp_path):
    place = tmp_path / "moved"
    experiment, masks = place / clean.experiment.name, place / clean.masks.name
    shutil.copytree(clean.experiment, experiment, copy_function=shutil.copy2)
    shutil.copytree(clean.masks, masks, copy_function=shutil.copy2)
    (path,) = (masks / "Cells" / "ctrl" / "rep1").glob("a.*")
    original = clean.masks / path.relative_to(masks)
    path.unlink()
    path.symlink_to(original)
    with pytest.raises(RunInputsError, match="(?s)RUN_FOLDER_LAYOUT.*link in the masks folder"):
        RunInputs.open(clean.output, experiment_root=experiment, masks_root=masks)


@pytest.mark.skipif(os.name == "nt", reason="symbolic links need privileges on Windows")
@pytest.mark.parametrize("given", [False, True])
@pytest.mark.parametrize("copied", [False, True])
def test_a_link_left_at_the_recorded_masks_folder_does_not_carry_the_check(
    clean, tmp_path, copied, given
):
    """jn-B1: the recorded folder is compared as written, so a link put there is not followed."""
    moved = tmp_path / "elsewhere" / "masks"
    shutil.copytree(clean.masks, moved, copy_function=shutil.copy2)
    if copied:
        clean.masks.rename(tmp_path / "kept")
    else:
        shutil.rmtree(clean.masks)
    clean.masks.symlink_to(moved, target_is_directory=True)
    inputs = RunInputs.open(clean.output, masks_root=moved if given else None)
    status, fov = _checked(inputs)
    assert status == "not yet checked"
    with pytest.raises(MaskUncheckedError, match="A_MASK_UNCHECKED"):
        inputs.read_mask(fov, "Cells")


@pytest.mark.skipif(os.name == "nt", reason="symbolic links need privileges on Windows")
def test_a_link_to_the_recorded_masks_folder_keeps_the_check(clean, tmp_path):
    link = tmp_path / "shortcut"
    link.symlink_to(clean.masks, target_is_directory=True)
    status, fov = _checked(RunInputs.open(clean.output, masks_root=link))
    assert status == "checked"


@pytest.mark.skipif(os.name == "nt", reason="symbolic links need privileges on Windows")
def test_trusted_folder_with_a_redirected_parent(tmp_path):
    (tmp_path / "b" / "masks").mkdir(parents=True)
    (tmp_path / "b" / "experiment").mkdir()
    (tmp_path / "a").symlink_to(tmp_path / "b", target_is_directory=True)
    was = _manifest(tmp_path / "x" / "experiment", tmp_path / "a" / "masks")
    assert trusted_folder(was, tmp_path / "a" / "masks", tmp_path / "x" / "experiment") is None
    # The experiment behind the same link moved with its masks: they keep their checks.
    was = _manifest(tmp_path / "a" / "experiment", tmp_path / "a" / "masks")
    recorded = str(tmp_path / "a" / "masks")
    assert trusted_folder(was, recorded, tmp_path / "a" / "experiment") == recorded


def _manifest(root, folder):
    return SimpleNamespace(experiment_root=str(root), masks={"folder": str(folder)})


def test_trusted_folder_compares_the_place_relative_to_the_experiment(tmp_path):
    was = _manifest(tmp_path / "a" / "experiment", tmp_path / "a" / "masks")
    recorded = str(tmp_path / "a" / "masks")
    assert trusted_folder(was, tmp_path / "a" / "masks") == recorded
    assert trusted_folder(was, tmp_path / "a" / "masks", tmp_path / "b" / "experiment") == recorded
    moved = (tmp_path / "b" / "masks", tmp_path / "b" / "experiment")
    assert trusted_folder(was, *moved) == recorded
    assert trusted_folder(was, tmp_path / "b" / "masks") is None  # no experiment folder given
    assert trusted_folder(was, tmp_path / "b" / "m", tmp_path / "b" / "experiment") is None
    assert trusted_folder(was, tmp_path / "b" / "masks", tmp_path / "c" / "experiment") is None
    assert trusted_folder(was, None, tmp_path / "b" / "experiment") is None
    no_root = SimpleNamespace(masks={"folder": recorded})
    assert trusted_folder(no_root, *moved) is None
    assert trusted_folder(SimpleNamespace(masks=None), *moved) is None


def _page_states(output, experiment, masks):
    from morphobricks_preprocessing.report_page_source import recorded_page_inputs

    page = recorded_page_inputs(output, experiment, ((), (None, "")), masks)
    assert page.masks.files
    return {f.state for f in page.masks.files}


def test_the_report_follows_the_moved_together_rule_as_the_gates_do(clean, tmp_path):
    """#780 on #782: the report page trusts a masks folder moved with its experiment, and
    still not one relocated alone, exactly as ``mask_check_status``."""
    alone = tmp_path / "alone"
    shutil.copytree(clean.masks, alone, copy_function=shutil.copy2)
    gates = RunInputs.open(clean.output, masks_root=alone)
    assert gates.mask_check_status("Cells", _image(gates)) == "not yet checked"
    assert "checked" not in _page_states(clean.output, clean.experiment, alone)
    place = tmp_path / "other_disk"
    place.mkdir()
    experiment, masks = place / clean.experiment.name, place / clean.masks.name
    shutil.move(clean.experiment, experiment)
    shutil.move(clean.masks, masks)
    gates = RunInputs.open(clean.output, experiment_root=experiment, masks_root=masks)
    assert gates.mask_check_status("Cells", _image(gates)) == "checked"
    assert _page_states(clean.output, experiment, masks) == {"checked"}
