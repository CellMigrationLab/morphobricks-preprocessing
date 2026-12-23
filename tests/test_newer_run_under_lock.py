"""A newer run is refused again under the output folder's lock, on every write (ChatGPT ip-B1).

Spec ADR 0007 A14: preprocessing never writes into a run made by a newer preprocessing. The
check before the lock (``run``, its plan, ``prepare_mask_step``) leaves a window: a mask step
prepared before a newer run was published, or a newer run published between that check and the
lock. :func:`.run.lock.output_lock` checks again once the lock is held, so every write into a run
folder is refused with the same ``RUN_FOLDER_VERSION`` and A14's message, and no byte changes.

The race is made deterministic with a hook on the lock: the newer manifest is written just
before the lock is taken, after every check the caller makes on its own.
"""

import hashlib
import json

import pytest

from morphobricks_preprocessing import run_experiment
from morphobricks_preprocessing.calibration import Calibration
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.mask_declare import ignore_masks
from morphobricks_preprocessing.notebook_output import _record_headers
from morphobricks_preprocessing.run import draft_file
from morphobricks_preprocessing.run import lock as lock_module
from morphobricks_preprocessing.run.calibrate import update_calibration, write_calibration
from morphobricks_preprocessing.run.check_step import write_check_report
from morphobricks_preprocessing.run.description_file import publish_description
from morphobricks_preprocessing.run.description_run import load_description
from morphobricks_preprocessing.run.lock import output_lock
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run.newer_run import NEWER_RUN, NewerRunRefused, newer_run_issues
from morphobricks_preprocessing.run.preflight import preflight
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",))


def _publish_newer(output, version="9"):
    """Write the run manifest as a newer preprocessing's run would (a later manifest_version)."""
    path = output / MANIFEST_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    data["manifest_version"] = version
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _folder_hash(output):
    """One SHA-256 over every file's path and bytes (the lock file included, were it left)."""
    digest = hashlib.sha256()
    for path in sorted(output.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(output).as_posix().encode() + b"\0")
            digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()


@pytest.fixture
def race(monkeypatch, clean):
    """Publish a newer run just before the lock is taken; record the folder's hash then."""
    taken = monkeypatch.setattr
    real = lock_module.folder_lock
    hashes = []

    def published_first(folder):
        if not hashes:
            _publish_newer(clean.output)
            hashes.append(_folder_hash(clean.output))
        return real(folder)

    taken(lock_module, "folder_lock", published_first)
    return hashes


def _refused_unchanged(clean, hashes):
    assert hashes, "the lock was never taken"
    assert _folder_hash(clean.output) == hashes[0]


def _a14(clean):
    [issue] = newer_run_issues(clean.output)
    return issue


def test_the_lock_refuses_a_run_published_newer_before_it(clean, race):
    with pytest.raises(NewerRunRefused) as raised:
        with output_lock(clean.output):
            pytest.fail("the block ran over a newer run")
    assert raised.value.issue == _a14(clean)
    assert str(raised.value) == _a14(clean).message
    _refused_unchanged(clean, race)


def test_the_run_refuses_a_newer_run_published_after_its_check(clean, race):
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert not result.written
    assert list(result.issues) == [_a14(clean)]
    _refused_unchanged(clean, race)


def test_a_mask_step_prepared_before_a_newer_run_writes_nothing(clean):
    step = prepare_mask_step(clean.experiment, clean.output, masks_folder=clean.masks)
    assert step.ready and step.refusal is None
    _publish_newer(clean.output)  # a stale prepared step
    before = _folder_hash(clean.output)
    result = describe_masks(step)
    assert result.refusal == _a14(clean)
    assert result.path is None and result.report is None
    assert _folder_hash(clean.output) == before


def test_the_mask_step_refuses_a_newer_run_published_just_before_the_lock(clean, race):
    step = prepare_mask_step(clean.experiment, clean.output, masks_folder=clean.masks)
    result = describe_masks(step)
    assert result.refusal == _a14(clean)
    _refused_unchanged(clean, race)


def test_the_check_report_refuses_a_newer_run(clean, race):
    pre = preflight(clean.experiment, clean.output)
    path, issue = write_check_report(pre, clean.output)
    assert (path, issue) == (None, _a14(clean))
    _refused_unchanged(clean, race)


def test_the_check_record_is_not_written_over_a_newer_run(clean, race):
    pre = preflight(clean.experiment, clean.output, bind_headers=True)
    assert pre.header_fingerprints
    _record_headers(pre, clean.output)  # a cache: logged, not raised
    _refused_unchanged(clean, race)


def test_publishing_a_description_refuses_a_newer_run(clean, race):
    described, _ = load_description(clean.output)
    with pytest.raises(NewerRunRefused) as raised:
        publish_description(clean.output, described.description, base_sha256=None)
    assert raised.value.issue == _a14(clean)
    _refused_unchanged(clean, race)


def test_saving_and_publishing_a_draft_refuse_a_newer_run(clean, race, monkeypatch):
    # The answers are checked before the lock; only what happens under it is tested here.
    for name in ("apply_answers", "require_current_spec", "answers_from_bytes"):
        monkeypatch.setattr(draft_file, name, lambda *a, **k: None)
    monkeypatch.setattr(draft_file, "answers_to_bytes", lambda answers: b"{}")
    with pytest.raises(NewerRunRefused):
        draft_file.save_draft(clean.output, None, None)
    with pytest.raises(NewerRunRefused):
        draft_file.publish_draft(clean.output, None, channel_counts={})
    _refused_unchanged(clean, race)


def test_the_calibration_file_refuses_a_newer_run(clean, race):
    with pytest.raises(NewerRunRefused):
        write_calibration(Calibration(), clean.output)
    with pytest.raises(NewerRunRefused):
        update_calibration(clean.output, lambda current: current)
    _refused_unchanged(clean, race)


def test_the_ignored_masks_list_refuses_a_newer_run(clean, race):
    with pytest.raises(NewerRunRefused):
        ignore_masks(clean.output, ["Nuclei"])
    _refused_unchanged(clean, race)


def test_the_refusal_is_run_folder_version(clean, race):
    with pytest.raises(NewerRunRefused) as raised, output_lock(clean.output):
        pass
    assert raised.value.issue.code == NEWER_RUN


def test_a_run_of_this_version_still_takes_the_lock(clean):
    with output_lock(clean.output):
        pass
    assert run_experiment(clean.experiment, output_folder=clean.output).written
