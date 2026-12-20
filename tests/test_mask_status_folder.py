"""A mask step on another masks folder never checks the run's masks (ChatGPT ix B1, #762).

The mask status (``mask_representation.json``) kept each file's path and fingerprint only, and
a copy of the masks folder keeps both: the mask step given that copy wrote its checks into the
run's output folder, where they counted for the run's own masks (``mask_check_status``, the
``A_MASK_UNCHECKED`` gate, the report). The step now leaves the status as it was for another
folder than the run recorded, and each status names the folder it was read from.
"""

from __future__ import annotations

import json
import shutil

import pytest

from morphobricks_preprocessing import RunInputs
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.mask_representation import LEGACY_NOTE, REPRESENTATION_FILENAME
from morphobricks_preprocessing.mask_scan import MASK_REPORT_FILENAME
from morphobricks_preprocessing.report_page_source import mask_page
from morphobricks_preprocessing.run.mask_step import STATUS_KEPT, describe_masks, prepare_mask_step
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(tmp_path, mask_types=("Cells",))


def statuses(clean):
    inputs = RunInputs.open(clean.output)
    return {f.relative_path: inputs.mask_check_status("Cells", f) for f in inputs.fovs()}


def test_the_status_names_the_folder_it_was_read_from(clean):
    status = json.loads((clean.output / REPRESENTATION_FILENAME).read_text())
    files = status["masks"]["Cells"]["files"]
    assert files and {f["folder"] for f in files} == {str(clean.masks.resolve())}
    assert set(statuses(clean).values()) == {"checked"}


def test_a_step_on_a_copy_leaves_the_status_as_it_was(clean, tmp_path):
    other = tmp_path / "copy"
    shutil.copytree(clean.masks, other)  # same paths, sizes and times
    path = clean.output / REPRESENTATION_FILENAME
    before = path.read_bytes()
    result = describe_masks(prepare_mask_step(clean.experiment, clean.output, masks_folder=other))
    assert STATUS_KEPT in {issue.code for issue in result.issues}
    assert path.read_bytes() == before
    assert set(statuses(clean).values()) == {"checked"}


def test_a_step_on_a_copy_never_checks_the_run_masks(clean, tmp_path):
    other = tmp_path / "copy"
    shutil.copytree(clean.masks, other)
    (clean.output / REPRESENTATION_FILENAME).unlink()
    assert set(statuses(clean).values()) == {"not yet checked"}
    describe_masks(prepare_mask_step(clean.experiment, clean.output, masks_folder=other))
    assert not (clean.output / REPRESENTATION_FILENAME).exists()
    assert set(statuses(clean).values()) == {"not yet checked"}
    describe_masks(prepare_mask_step(clean.experiment, clean.output))  # the run's own folder
    assert set(statuses(clean).values()) == {"checked"}


def test_a_status_read_from_another_folder_does_not_count(clean, tmp_path):
    path = clean.output / REPRESENTATION_FILENAME
    status = json.loads(path.read_text())
    for item in status["masks"]["Cells"]["files"]:
        item["folder"] = str(tmp_path / "copy")
    path.write_text(json.dumps(status))
    assert set(statuses(clean).values()) == {"not yet checked"}


def test_a_v0_11_0_status_without_a_folder_is_not_yet_checked(clean):
    """Not grandfathered (owner, 20 December 2026): the mask step is run once more."""
    path = clean.output / REPRESENTATION_FILENAME
    status = json.loads(path.read_text())
    for item in status["masks"]["Cells"]["files"]:
        del item["folder"]  # as written by v0.11.0
    path.write_text(json.dumps(status))
    assert set(statuses(clean).values()) == {"not yet checked"}
    inputs = RunInputs.open(clean.output)
    page = mask_page(
        read_manifest(clean.output / "run_manifest.json"),
        inputs.description(),
        clean.output,
        masks_root=clean.masks,
    )
    assert {(f.state, f.message) for f in page.files} == {("not yet checked", LEGACY_NOTE)}
    describe_masks(prepare_mask_step(clean.experiment, clean.output))
    assert set(statuses(clean).values()) == {"checked"}


def test_a_step_on_a_copy_writes_no_relationships_into_the_run(clean, tmp_path):
    """Review of #766: the other folder's relationships are written nowhere in the output."""
    other = tmp_path / "copy"
    shutil.copytree(clean.masks, other)
    report = clean.output / MASK_REPORT_FILENAME
    report.unlink(missing_ok=True)
    result = describe_masks(prepare_mask_step(clean.experiment, clean.output, masks_folder=other))
    assert result.report is not None and result.path is None
    assert not report.exists()
    assert not list(clean.output.rglob(MASK_REPORT_FILENAME))
    warning = next(i for i in result.issues if i.code == STATUS_KEPT)
    assert "no mask_relationships.json is written" in warning.message
    own = describe_masks(prepare_mask_step(clean.experiment, clean.output))
    assert own.path == report and report.is_file()


def test_the_report_trusts_a_mask_check_only_where_the_consumer_gates_do(clean, tmp_path):
    """#777 review: the page used the recorded folder, so it said "checked" for masks read from
    another folder while ``mask_check_status`` (``trusted_folder``) said "not yet checked"."""
    from morphobricks_preprocessing.report_page_source import recorded_page_inputs

    other = tmp_path / "copy"
    shutil.copytree(clean.masks, other)
    gates = RunInputs.open(clean.output, masks_root=other)
    assert {gates.mask_check_status("Cells", f) for f in gates.fovs()} == {"not yet checked"}
    page = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")), other)
    assert page.masks.files and "checked" not in {f.state for f in page.masks.files}
    own = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")))
    assert {f.state for f in own.masks.files} == {"checked"}
    # The page the mask step writes after a step on the copy says the same as the gates.
    describe_masks(prepare_mask_step(clean.experiment, clean.output, masks_folder=other))
    html = (clean.output / "report.html").read_text(encoding="utf-8")
    assert "validation no longer applies" in html
