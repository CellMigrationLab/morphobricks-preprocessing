"""The RUN_FOLDER_* family of Spec ADR 0007, raised by RunInputs.open (row E2, issue #598).

Each folder state is refused with its code, the constructor's exact text and no decoder call
(the spy of ``testing_spy``), before anything is read.
"""

from __future__ import annotations

import pickle

import pytest

from morphobricks_preprocessing import RunInputs, RunInputsError, UnrecordedFilesError
from morphobricks_preprocessing import run_folder_errors as family
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.testing import make_described_run
from morphobricks_preprocessing.testing_folder_states import (
    REPORT_STATES,
    STATES,
    derive_state,
    report_state,
)
from morphobricks_preprocessing.testing_spy import decoder_spy
from spec_pin import fixtures

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}


def _run(tmp_path):
    return make_described_run(tmp_path / "run", VALID["v01"].data)


def _refused(output, **roots):
    with decoder_spy() as calls, pytest.raises(RunInputsError) as raised:
        RunInputs.open(output, **roots)
    assert calls.total == 0, calls.counts  # refused before any pixel is decoded
    return raised.value


@pytest.mark.parametrize("state", sorted(STATES))
def test_each_folder_state_has_its_code_and_reads_nothing(tmp_path, state):
    run = _run(tmp_path)
    found = derive_state(run, state)
    refusal = _refused(found.output)
    assert refusal.code == found.code == STATES[state]


def test_the_texts_are_the_constructors(tmp_path):
    run = _run(tmp_path)
    found = derive_state(run, "image_changed")
    refusal = _refused(found.output)
    assert str(refusal) == str(family.run_folder_stale(list(found.paths), "fingerprint"))
    # A content-verified run hashes the mismatched image: it grew, so its content changed.
    assert (refusal.paths, refusal.reason) == (found.paths, "content")


def test_a_moved_experiment_names_the_root_and_opens_where_it_is(tmp_path):
    run = _run(tmp_path)
    count = len(RunInputs.open(run.output).files)
    derive_state(run, "images_moved")
    refusal = _refused(run.output)
    assert str(refusal) == str(family.run_folder_moved(count, run.experiment))
    moved = run.experiment.with_name(run.experiment.name + "_moved")
    assert len(RunInputs.open(run.output, experiment_root=moved).files) == count


def test_an_added_image_is_unrecorded_with_its_files(tmp_path):
    run = _run(tmp_path)
    found = derive_state(run, "image_added")
    refusal = _refused(found.output)
    assert isinstance(refusal, UnrecordedFilesError)
    assert refusal.files.images == found.paths and refusal.paths == found.paths
    assert str(refusal) == str(family.run_folder_unrecorded(found.paths))
    again = pickle.loads(pickle.dumps(refusal))
    assert (type(again), str(again), again.code) == (type(refusal), str(refusal), refusal.code)


def test_the_stale_text_says_first_to_find_out_why():
    """Word for word: running again replaces the evidence, so it is not the first advice (#843)."""
    assert str(family.run_folder_stale(["a.tif"], "content")) == (
        "RUN_FOLDER_STALE: 1 file(s) the run recorded changed or are gone since the run: a.tif. "
        "First find out why: preprocessing again accepts the files as they are now and replaces "
        "this run. If the change was not intended, put the original files back. If it was, run "
        "preprocessing again (and the mask step when a mask changed). Nothing was read or written."
    )


def test_a_manifest_of_another_version_is_run_folder_version(tmp_path):
    run = _run(tmp_path)
    found = derive_state(run, "manifest_version")
    refusal = _refused(found.output)
    path = found.output.resolve() / MANIFEST_FILENAME
    # A manifest names every version read (5 to 7 are still read), not "8" alone.
    assert str(refusal) == str(
        family.run_folder_version(path, "run manifest", "4", "8 or 7 or 6 or 5")
    )
    assert refusal.reason == "run manifest version 4"


def test_a_content_change_with_the_fingerprint_kept_is_stale_by_content(tmp_path):
    run = make_described_run(tmp_path / "run", VALID["v01"].data)
    description = run.output / DESCRIPTION_FILENAME
    description.write_bytes(description.read_bytes() + b"# edited\n")
    refusal = _refused(run.output)
    assert (refusal.code, refusal.paths, refusal.reason) == (
        "RUN_FOLDER_STALE",
        (DESCRIPTION_FILENAME,),
        "content",
    )


@pytest.mark.parametrize("state", sorted(REPORT_STATES))
def test_each_report_state_has_its_code(tmp_path, state):
    found = report_state(tmp_path / "out", state)
    refusal = _refused(found.output)
    assert refusal.code == REPORT_STATES[state]


def test_a_path_that_is_no_folder_is_not_a_run(tmp_path):
    missing = tmp_path / "missing"
    refusal = _refused(missing)
    assert str(refusal) == str(family.run_folder_not_a_run(missing.resolve()))
    a_file = tmp_path / "file.txt"
    a_file.write_text("x", encoding="utf-8")
    assert _refused(a_file).code == "RUN_FOLDER_NOT_A_RUN"


def test_every_constructor_gives_its_code_prefix_and_pickles():
    built = [
        family.run_folder_not_a_run("/out"),
        family.run_folder_version("/out/x", "histogram table", 4, "5", release="0.10.0"),
        family.run_folder_stale(["a"] * 12, "content"),
        family.run_folder_moved(3, "/exp", "masks"),
        family.run_folder_unrecorded(["a.tif", "b.tif"]),
        family.run_folder_busy("/out"),
        family.run_folder_layout("The output folder is inside the masks folder."),
        family.run_folder_content_not_recorded("/out"),
    ]
    for error in built:
        assert isinstance(error, RunInputsError)
        assert str(error).startswith(f"{error.code}: ")
        assert error.code in family.RUN_FOLDER_CODES
        again = pickle.loads(pickle.dumps(error))
        assert (str(again), again.code, again.paths, again.reason) == (
            str(error),
            error.code,
            error.paths,
            error.reason,
        )
    assert "version 4; this one reads 5" in str(built[1])  # a number shown as repr
    assert "a, a, a, a, a, a, a, a, a, a, and 2 more." in str(built[2])
    assert str(built[6]) == "RUN_FOLDER_LAYOUT: The output folder is inside the masks folder."


def test_the_constructors_refuse_what_is_not_theirs():
    with pytest.raises(ValueError, match="not a RUN_FOLDER"):
        family.RunFolderError("OTHER", "text")
    with pytest.raises(ValueError, match="is not one of"):
        family.run_folder_stale(["a"], "guessed")
    with pytest.raises(ValueError, match="at least one file"):
        family.run_folder_stale([], "content")
    with pytest.raises(ValueError, match="'images' or 'masks'"):
        family.run_folder_moved(1, "/x", "planes")
