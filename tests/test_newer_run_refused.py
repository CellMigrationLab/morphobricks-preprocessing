"""A run folder made by a newer preprocessing is refused (Spec ADR 0007 A14, Q-A14; owner).

``run``, its plan and the mask step refuse an output folder whose run manifest has a later
``manifest_version``, before anything is read or written, with ``RUN_FOLDER_VERSION`` and A14's
newer-run message. The preprocessing release a run records is not compared (owner, 17 December
2026). A run of the same or an older version is taken as before.
"""

import json
import shutil
from dataclasses import replace

import pytest

from morphobricks_preprocessing import __version__, plan_preprocessing, run_experiment
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.dataset_masks import validate_masks
from morphobricks_preprocessing.discovery import default_output_folder
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.run.mask_step import prepare_mask_step
from morphobricks_preprocessing.run.newer_run import NEWER_RUN, newer_run_issues
from morphobricks_preprocessing.run_folder_errors import run_folder_version_newer
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.versions import package_versions

INSTALLED = package_versions()["morphobricks-preprocessing"]


def _a14(manifest, found, release=__version__):
    """Spec ADR 0007 A14's message for a newer run, written out here (not built by the code)."""
    return (
        f"RUN_FOLDER_VERSION: {manifest} was written by a newer preprocessing (run manifest "
        f"version {found}; this one, {release}, reads 8 or 7 or 6 or 5). Update first: install the "
        "current release of the MorphoBricks tool you are using, which brings its own "
        f"preprocessing. Do not run preprocessing {release} into this folder: it would replace "
        "the newer run. Nothing was read or written."
    )


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",))


def _record(clean, release=None, manifest_version=None, drop_manifest_version=False):
    path = clean.output / MANIFEST_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    if drop_manifest_version:
        del data["manifest_version"]
    if release is not None:
        data["versions"]["morphobricks-preprocessing"] = release
    if manifest_version is not None:
        data["manifest_version"] = manifest_version
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _snapshot(output):
    return {
        p.relative_to(output).as_posix(): p.read_bytes()
        for p in sorted(output.rglob("*"))
        if p.is_file()
    }


def test_the_code_is_run_folder_version():
    assert NEWER_RUN == "RUN_FOLDER_VERSION"


def test_the_constructor_gives_a14s_text_code_paths_and_reason(tmp_path):
    manifest = tmp_path / MANIFEST_FILENAME
    refusal = run_folder_version_newer(manifest, "run manifest", "9", "8 or 7 or 6 or 5", "0.11.0")
    assert str(refusal) == _a14(manifest, "9", "0.11.0")
    assert refusal.code == "RUN_FOLDER_VERSION"
    assert tuple(refusal.paths) == (str(manifest),)
    assert refusal.reason == "run manifest version 9"


@pytest.mark.parametrize("found", ["9", "99"])
def test_run_refuses_a_newer_manifest_and_writes_nothing(clean, capsys, found):
    _record(clean, manifest_version=found)
    before = _snapshot(clean.output)
    assert main(["run", str(clean.experiment), "--output", str(clean.output)]) == 1
    out = capsys.readouterr().out
    assert _a14(clean.output / MANIFEST_FILENAME, found) in out
    assert _snapshot(clean.output) == before  # no lock, log, report or publication


def test_the_issue_is_a14s_message(clean):
    _record(clean, manifest_version="9")
    manifest = clean.output / MANIFEST_FILENAME
    [issue] = newer_run_issues(clean.output)
    assert (issue.code, issue.message) == ("RUN_FOLDER_VERSION", _a14(manifest, "9"))
    assert issue.is_error and issue.paths == (manifest.as_posix(),)
    [named] = newer_run_issues(clean.output, installed="0.12.0")
    assert named.message == _a14(manifest, "9", "0.12.0")


def test_the_python_run_its_plan_and_the_mask_step_refuse_it(clean):
    _record(clean, manifest_version="9")
    before = _snapshot(clean.output)
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert not result.written
    assert [i.code for i in result.issues] == [NEWER_RUN]
    assert plan_preprocessing(clean.experiment, clean.output).refusal.code == NEWER_RUN
    masks = validate_masks(None, clean.output, masks_folder=clean.masks)
    assert [i.code for i in masks.issues] == [NEWER_RUN]
    assert main(["masks", "--output", str(clean.output)]) == 1
    assert _snapshot(clean.output) == before


def test_masks_with_only_the_output_folder_gives_a14s_message(clean, capsys, caplog):
    """Review of #747: refused before the recorded experiment is read from that manifest."""
    _record(clean, manifest_version="9")
    before = _snapshot(clean.output)
    assert main(["masks", "--output", str(clean.output)]) == 1
    out = capsys.readouterr().out
    assert _a14(clean.output / MANIFEST_FILENAME, "9") in out
    assert "experiment_not_recorded" not in out and "Traceback" not in caplog.text
    assert _snapshot(clean.output) == before


def test_the_python_run_with_only_the_output_folder_gives_a14s_message(clean, caplog):
    """Review of #747 (F1): refused before the recorded experiment is read from that manifest."""
    _record(clean, manifest_version="9")
    before = _snapshot(clean.output)
    result = run_experiment(output_folder=clean.output)
    assert not result.written
    assert [(i.code, i.message) for i in result.issues] == [
        (NEWER_RUN, _a14(clean.output / MANIFEST_FILENAME, "9"))
    ]
    assert "Cannot read" not in caplog.text
    assert _snapshot(clean.output) == before


def test_the_plan_with_only_the_output_folder_gives_a14s_message(clean, caplog):
    """Review of #747 (F1): not experiment_not_recorded."""
    _record(clean, manifest_version="9")
    refusal = plan_preprocessing(None, clean.output).refusal
    manifest = clean.output / MANIFEST_FILENAME
    assert (refusal.code, refusal.message) == (NEWER_RUN, _a14(manifest, "9"))
    assert "Cannot read" not in caplog.text


def test_the_python_run_does_not_read_the_newer_manifest_for_its_masks(clean, caplog):
    """Review of #747 (F2): refused before the recorded masks folder is read from it."""
    _record(clean, manifest_version="9")
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert [i.code for i in result.issues] == [NEWER_RUN]
    assert "Cannot read" not in caplog.text


def test_the_mask_step_refuses_it_in_the_default_output_folder(clean):
    default = default_output_folder(clean.experiment)
    shutil.move(clean.output, default)
    clean = replace(clean, output=default)
    _record(clean, manifest_version="9")
    before = _snapshot(default)
    step = prepare_mask_step(clean.experiment, None, masks_folder=clean.masks)
    assert step.refusal is not None and step.refusal.code == NEWER_RUN
    assert _snapshot(default) == before


@pytest.mark.parametrize("release", ["99.0.0", "0.10.2", "0.0.0+unknown", "not a version"])
def test_a_later_recorded_release_alone_is_not_newer(clean, release):
    """Owner, 17 December 2026: newer is a later manifest_version only."""
    _record(clean, release=release)
    assert newer_run_issues(clean.output) == []
    assert newer_run_issues(clean.output, installed="0.1.0") == []
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert result.written, result.issues


@pytest.mark.parametrize("version", [None, "7", "6"])
def test_a_run_of_the_same_or_an_older_manifest_version_goes_on(clean, version):
    if version is not None:
        _record(clean, manifest_version=version)
    assert newer_run_issues(clean.output) == []


def test_the_run_goes_on_over_its_own_manifest_version(clean):
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert result.written, result.issues
    recorded = json.loads((clean.output / MANIFEST_FILENAME).read_text(encoding="utf-8"))
    assert recorded["versions"]["morphobricks-preprocessing"] == INSTALLED


@pytest.mark.parametrize("version", ["7.1", "8a", " 8", "", 8, None, "\u0668"])
def test_a_manifest_version_that_is_not_a_whole_number_is_left_to_the_readers(clean, version):
    _record(clean, manifest_version=version, drop_manifest_version=version is None)
    assert newer_run_issues(clean.output) == []


def test_no_run_and_an_unreadable_manifest_are_left_to_the_readers(tmp_path, clean):
    assert newer_run_issues(tmp_path) == []
    (clean.output / MANIFEST_FILENAME).write_text("{not json", encoding="utf-8")
    assert newer_run_issues(clean.output) == []
    (clean.output / MANIFEST_FILENAME).write_text('["9"]', encoding="utf-8")
    assert newer_run_issues(clean.output) == []
