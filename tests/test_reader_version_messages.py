"""The readers' ``RUN_FOLDER_VERSION`` messages, Spec ADR 0007 A14 (issue #751).

Each case of A14's table (a newer file of any kind; a run manifest or run report that is not
newer; a histogram table; a conversion record) is compared with the Spec's text, written out
here word for word, not built with the constructor under test. Each reader entry point is
checked: ``RunInputs.open`` (run manifest, histogram table, conversion record, run report),
``read_manifest`` (``ManifestVersionError``), the histogram table readers
(``read_records``, the report page's ``scan_table``). ``code``, ``paths`` and ``reason`` are
as before; a corrupt or missing manifest keeps its refusal.
"""

from __future__ import annotations

import json
import pickle
from dataclasses import replace

import pytest

from described_tree import run_described
from morphobricks_preprocessing import (
    CONVERSION_RECORD_FILENAME,
    AxisMapping,
    RunInputs,
    RunInputsError,
    convert_experiment,
    read_manifest,
)
from morphobricks_preprocessing import __version__ as RELEASE
from morphobricks_preprocessing import run_folder_errors as family
from morphobricks_preprocessing.manifest import ManifestFormatError, ManifestVersionError
from morphobricks_preprocessing.report_page_table import scan_table
from morphobricks_preprocessing.run_inputs_checks import read_records
from strict_tree import TYX, write_experiment
from test_convert_integrity import edit_record
from test_convert_run import SWAPPED, swapped_experiment
from test_manifest_version import as_version_5
from test_run_inputs_stopped import REPORT, _report, _stopped_v29

NEWER = (
    "RUN_FOLDER_VERSION: {path} was written by a newer preprocessing ({what} version {found}; "
    "this one, {release}, reads {expected}). Update first: install the current release of the "
    "MorphoBricks tool you are using, which brings its own preprocessing. Do not run "
    "preprocessing {release} into this folder: it would replace the newer run. Nothing was "
    "read or written."
)
MANIFEST_OR_REPORT = (
    "RUN_FOLDER_VERSION: {path} was written by another preprocessing ({what} version {found}; "
    "this one reads {expected}). Run preprocessing {release} again into the same output "
    "folder; nothing is converted. The experiment description (morphobricks.toml) is kept. "
    "Give everything else again: the axes, the excluded images, the masks folder and any "
    "setting you changed. Nothing was read or written."
)
TABLE = (
    "RUN_FOLDER_VERSION: {path} was written by another preprocessing ({what} version {found}; "
    "this one reads {expected}). Run preprocessing {release} again into the same output "
    "folder; nothing is converted. The experiment description (morphobricks.toml) and the "
    "settings of the old run are kept. Nothing was read or written."
)
RECORD = (
    "RUN_FOLDER_VERSION: {path} was written by another preprocessing ({what} version {found}; "
    "this one reads {expected}). Convert the original images again into a new folder, then "
    "run preprocessing {release} on that folder. Nothing was read or written."
)
MANIFEST = "run_manifest.json"
NAMED = AxisMapping("TYX", tuple("TYX"))


def _spec(template, path, what, found, expected):
    return template.format(path=path, what=what, found=found, expected=expected, release=RELEASE)


def _assert_version(refusal, text, path, what, found):
    assert refusal.code == "RUN_FOLDER_VERSION"
    assert str(refusal) == text
    assert refusal.paths == (str(path),) and refusal.reason == f"{what} version {found}"
    again = pickle.loads(pickle.dumps(refusal))
    assert (type(again), str(again), again.code) == (type(refusal), str(refusal), refusal.code)


def _run(tmp_path):
    root, out = write_experiment(tmp_path)
    assert run_described(root, TYX, output_folder=out).written
    return out


def _set_manifest(out, **changes):
    path = out / MANIFEST
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(changes)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# The constructor: one test for each row of A14's table ---------------------------------------


@pytest.mark.parametrize(
    ("what", "found", "expected"),
    [
        ("run manifest", "9", "8 or 7 or 6 or 5"),
        ("histogram table", "7", "6"),
        ("conversion record", "5", "4"),
        ("run report", "2", "1"),
    ],
)
def test_a14_newer_any_file(what, found, expected):
    refusal = family.run_folder_version("/out/f", what, found, expected)
    _assert_version(refusal, _spec(NEWER, "/out/f", what, found, expected), "/out/f", what, found)
    assert str(refusal) == str(family.run_folder_version_newer("/out/f", what, found, expected))


@pytest.mark.parametrize(
    ("what", "found", "expected", "template"),
    [
        ("run manifest", "4", "8 or 7 or 6 or 5", MANIFEST_OR_REPORT),
        ("run manifest", "6.5", "8 or 7 or 6 or 5", MANIFEST_OR_REPORT),  # not a whole number
        ("run manifest", "²", "8 or 7 or 6 or 5", MANIFEST_OR_REPORT),  # a digit, not an ASCII one
        ("run report", "0", "1", MANIFEST_OR_REPORT),
        ("histogram table", "5", "6", TABLE),
        ("conversion record", "3", "4", RECORD),
    ],
)
def test_a14_not_newer_by_file_kind(what, found, expected, template):
    refusal = family.run_folder_version("/out/f", what, found, expected, release="9.9.9")
    values = {"path": "/out/f", "what": what, "found": found, "expected": expected}
    text = template.format(**values, release="9.9.9")
    assert str(refusal) == text


def test_a_version_that_is_not_text_is_not_newer_and_shown_as_written():
    refusal = family.run_folder_version("/out/f", "run manifest", 8, "8 or 7 or 6 or 5")
    assert str(refusal) == _spec(
        MANIFEST_OR_REPORT, "/out/f", "run manifest", 8, "8 or 7 or 6 or 5"
    )


def test_an_unknown_file_kind_is_refused():
    with pytest.raises(ValueError, match="'histogram' is not one of"):
        family.run_folder_version("/out/f", "histogram", "1", "6")


# RunInputs.open and read_manifest: the run manifest (A14a, A14b) ---------------------------


@pytest.mark.parametrize(
    ("found", "template"),
    [("9", NEWER), ("4", MANIFEST_OR_REPORT), ("6.5", MANIFEST_OR_REPORT)],
    ids=["A14a newer", "A14b older", "A14b not a whole number"],
)
def test_the_run_manifest_readers_give_a14s_message(tmp_path, found, template):
    out = _run(tmp_path)
    path = _set_manifest(out, manifest_version=found)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(out)
    resolved = out.resolve() / MANIFEST
    text = _spec(template, resolved, "run manifest", found, "8 or 7 or 6 or 5")
    _assert_version(raised.value, text, resolved, "run manifest", found)
    with pytest.raises(ManifestVersionError) as read:
        read_manifest(path)
    assert str(read.value) == _spec(template, path, "run manifest", found, "8 or 7 or 6 or 5")
    assert read.value.found == found and isinstance(read.value, ManifestFormatError)


@pytest.mark.parametrize("damage", [b"{not json", b"[]", None], ids=["corrupt", "list", "gone"])
def test_a_corrupt_or_missing_manifest_keeps_its_refusal(tmp_path, damage):
    out = _run(tmp_path)
    path = out / MANIFEST
    if damage is None:
        path.unlink()
        with pytest.raises(RunInputsError) as raised:
            RunInputs.open(out)
        assert raised.value.code == "RUN_FOLDER_NOT_A_RUN"
        return
    path.write_bytes(damage)
    for read in (lambda: RunInputs.open(out), lambda: read_manifest(path)):
        with pytest.raises(ManifestFormatError) as raised:
            read()
        assert not isinstance(raised.value, ManifestVersionError)
        assert "RUN_FOLDER_VERSION" not in str(raised.value)
        assert "is not a valid manifest" in str(raised.value)


# The histogram table (A14c) ---------------------------------------------------------------


def test_a14c_a_version_5_table_gives_the_table_message(tmp_path):
    out = _run(tmp_path)
    old = as_version_5(out)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(out)
    _assert_version(
        raised.value, _spec(TABLE, old.resolve(), "histogram table", "5", "6"), old.resolve(),
        "histogram table", "5",
    )  # fmt: skip


@pytest.mark.parametrize(
    "reader",
    [lambda table, manifest, _: read_records(table, manifest), scan_table],
    ids=["read_records", "report page"],
)
@pytest.mark.parametrize(("found", "template"), [("7", NEWER), ("4", TABLE)])
def test_the_table_readers_give_a14s_message(tmp_path, reader, found, template):
    out = _run(tmp_path)
    manifest = replace(read_manifest(out / MANIFEST), schema_version=found)
    table = out / "plane_histograms.parquet"
    with pytest.raises(RunInputsError) as raised:
        reader(table, manifest, None)
    text = _spec(template, table, "histogram table", found, "6")
    _assert_version(raised.value, text, table, "histogram table", found)


# The conversion record and the run report (A14d) -----------------------------------------


@pytest.mark.parametrize(("found", "template"), [("5", NEWER), ("3", RECORD)])
def test_a14d_the_conversion_record(tmp_path, found, template):
    exp, copies, out = swapped_experiment(tmp_path / "exp"), tmp_path / "copies", tmp_path / "o"
    assert convert_experiment(exp, SWAPPED, copies).written
    assert run_described(copies, NAMED, output_folder=out).written
    sha256 = edit_record(copies, lambda data: data.update(record_version=found))
    _set_manifest(out, conversion_record_sha256=sha256)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(out)
    record = copies.resolve() / CONVERSION_RECORD_FILENAME
    text = _spec(template, record, "conversion record", found, "4")
    _assert_version(raised.value, text, record, "conversion record", found)


@pytest.mark.parametrize(("found", "template"), [("2", NEWER), ("0", MANIFEST_OR_REPORT)])
def test_a14d_the_run_report(tmp_path, found, template):
    _, out = _stopped_v29(tmp_path)
    (out / REPORT).write_text(json.dumps(_report(out) | {"report_version": found}), "utf-8")
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(out)
    path = out.resolve() / REPORT
    _assert_version(raised.value, _spec(template, path, "run report", found, "1"), path,
                    "run report", found)  # fmt: skip


def test_without_the_newer_branch_the_newer_case_fails(tmp_path, monkeypatch):
    # Mutation check: with the newer branch removed, A14a gives the older text and the test above
    # that compares with the Spec's newer message would fail.
    out = _run(tmp_path)
    _set_manifest(out, manifest_version="9")
    monkeypatch.setattr(family, "is_newer", lambda found, expected: False)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(out)
    resolved = out.resolve() / MANIFEST
    assert str(raised.value) != _spec(NEWER, resolved, "run manifest", "9", "8 or 7 or 6 or 5")
    assert "was written by another preprocessing" in str(raised.value)
