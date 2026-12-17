"""A run folder made by a newer preprocessing is refused (Spec ADR 0007 A14, Q-A14; owner, 16 Dec).

``run``, its plan and the mask step refuse an output folder whose run was made by a newer
preprocessing (a later recorded release, PEP 440, or a later ``manifest_version``), before anything
is read or written, naming both releases and what to do. A run of the same or an older release is
taken as before. A release that cannot be compared (``0.0.0+unknown``, missing, not PEP 440) is
not refused: it is logged as a warning.
"""

import json
import logging
import shutil
from dataclasses import replace

import pytest

from morphobricks_preprocessing import plan_preprocessing, run_experiment
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.dataset_masks import validate_masks
from morphobricks_preprocessing.discovery import default_output_folder
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.run.mask_step import prepare_mask_step
from morphobricks_preprocessing.run.newer_run import (
    NEWER_RUN,
    newer_release,
    newer_run_issues,
    release_key,
)
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.versions import package_versions

INSTALLED = package_versions()["morphobricks-preprocessing"]


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",))


def _record(clean, release=None, manifest_version=None, drop=False):
    path = clean.output / MANIFEST_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    if drop:
        del data["versions"]["morphobricks-preprocessing"]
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


@pytest.mark.parametrize(
    ("lower", "higher"),
    [
        ("0.10.1", "0.11.0"),
        ("0.10.1", "0.10.10"),
        ("0.11.0.dev3", "0.11.0a1"),
        ("0.11.0a1", "0.11.0b1"),
        ("0.11.0b2", "0.11.0rc1"),
        ("0.11.0rc1", "0.11.0"),
        ("0.11.0", "0.11.0.post1"),
        ("0.11.0.post1.dev2", "0.11.0.post1"),
        ("0.11.0", "0.11.0.post1.dev2"),
        ("0.11.0", "1.0"),
    ],
)
def test_releases_are_ordered_as_pep_440(lower, higher):
    assert newer_release(higher, lower) is True
    assert newer_release(lower, higher) is False


@pytest.mark.parametrize("same", ["0.11", "0.11.0", "v0.11.0", "0.11.0+g1a2b3c", "0.11.0+local.7"])
def test_a_local_label_and_trailing_zeros_are_left_out(same):
    assert release_key(same) == release_key("0.11.0")
    assert newer_release(same, "0.11.0") is False


@pytest.mark.parametrize("unknown", ["0.0.0+unknown", None, "", "latest", "0.11.0-final", 7])
def test_a_release_that_cannot_be_compared_is_unknown(unknown):
    assert newer_release(unknown, "0.10.1") is None
    assert newer_release("99.0", unknown) is None


@pytest.mark.parametrize("record", [{"release": "99.0.0"}, {"manifest_version": "99"}])
def test_run_refuses_a_newer_run_and_writes_nothing(clean, capsys, record):
    _record(clean, **record)
    before = _snapshot(clean.output)
    assert main(["run", str(clean.experiment), "--output", str(clean.output)]) == 1
    out = capsys.readouterr().out
    message = next(line for line in out.splitlines() if "newer preprocessing" in line)
    if "release" in record:
        made_by = f"{record['release']}, run manifest version 7"
        use = f"Use preprocessing {record['release']} or later"
    else:
        made_by = f"run manifest version {record['manifest_version']}"
        use = f"Use a preprocessing that reads run manifest version {record['manifest_version']}"
    assert (
        f"The output folder holds a run made by a newer preprocessing ({made_by}); this one is "
        f"{INSTALLED} (it reads run manifest version 7 or 6 or 5), and running it here would "
        "replace that run. Nothing was read or written."
    ) in message
    assert use in out
    assert "or choose a new output folder" in out
    assert _snapshot(clean.output) == before  # no lock, log, report or publication


def test_the_python_run_its_plan_and_the_mask_step_refuse_it(clean):
    _record(clean, release="99.0.0")
    before = _snapshot(clean.output)
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert not result.written
    assert [i.code for i in result.issues] == [NEWER_RUN]
    assert plan_preprocessing(clean.experiment, clean.output).refusal.code == NEWER_RUN
    masks = validate_masks(None, clean.output, masks_folder=clean.masks)
    assert [i.code for i in masks.issues] == [NEWER_RUN]
    assert main(["masks", "--output", str(clean.output)]) == 1
    assert _snapshot(clean.output) == before


@pytest.mark.parametrize("drop", [True, False], ids=["no-release", "same-release"])
def test_a_newer_manifest_alone_names_only_the_manifest_version(clean, capsys, drop):
    _record(clean, manifest_version="8", drop=drop)
    assert main(["run", str(clean.experiment), "--output", str(clean.output)]) == 1
    out = capsys.readouterr().out
    assert f"newer preprocessing (run manifest version 8); this one is {INSTALLED} " in out
    assert "Use a preprocessing that reads run manifest version 8 (install" in out
    assert " or later" not in out


def test_the_mask_step_refuses_it_in_the_default_output_folder(clean):
    default = default_output_folder(clean.experiment)
    shutil.move(clean.output, default)
    clean = replace(clean, output=default)
    _record(clean, release="99.0.0")
    before = _snapshot(default)
    step = prepare_mask_step(clean.experiment, None, masks_folder=clean.masks)
    assert step.refusal is not None and step.refusal.code == NEWER_RUN
    assert _snapshot(default) == before


@pytest.mark.parametrize("release", [None, "0.1.0", "0.10.1rc1"])
def test_a_run_of_the_same_or_an_older_release_goes_on(clean, release):
    if release is not None:
        _record(clean, release=release)
    assert newer_run_issues(clean.output) == []
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert result.written, result.issues
    recorded = json.loads((clean.output / MANIFEST_FILENAME).read_text(encoding="utf-8"))
    assert recorded["versions"]["morphobricks-preprocessing"] == INSTALLED


@pytest.mark.parametrize("release", ["0.0.0+unknown", "not a version", None])
def test_an_unknown_release_is_not_refused_but_logged(clean, caplog, release):
    _record(clean, release=release, drop=release is None)
    with caplog.at_level(logging.WARNING, logger="morphobricks_preprocessing.run.newer_run"):
        assert newer_run_issues(clean.output) == []
    assert "Cannot tell whether the run" in caplog.text
    assert "taken as not newer" in caplog.text


def test_an_unknown_installed_release_refuses_only_a_newer_manifest(clean):
    _record(clean, release="99.0.0")
    assert newer_run_issues(clean.output, installed="0.0.0+unknown") == []
    _record(clean, manifest_version="8")
    assert [i.code for i in newer_run_issues(clean.output, "0.0.0+unknown")] == [NEWER_RUN]


def test_an_older_installed_release_refuses_the_recorded_one(clean):
    assert [i.code for i in newer_run_issues(clean.output, installed="0.1.0")] == [NEWER_RUN]
    assert newer_run_issues(clean.output, installed=INSTALLED) == []


def test_no_run_and_an_unreadable_manifest_are_left_to_the_readers(tmp_path, clean):
    assert newer_run_issues(tmp_path) == []
    (clean.output / MANIFEST_FILENAME).write_text("{not json", encoding="utf-8")
    assert newer_run_issues(clean.output) == []
