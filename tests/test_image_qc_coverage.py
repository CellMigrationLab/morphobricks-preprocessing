"""The image QC table covers every plane and channel of a version 7 run (ADR 0010 VC3, P90)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, RunInputs
from morphobricks_preprocessing._io import file_sha256
from morphobricks_preprocessing.image_qc_table import coverage_problem, read_image_qc
from morphobricks_preprocessing.run import pipeline
from morphobricks_preprocessing.run.generation import PUBLISH_FOLDER
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from morphobricks_preprocessing.run_inputs_error import RunInputsError
from older_manifests import as_version_6
from volume_tree import manifest_data, stack, write_manifest_data, write_ome

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
TCYX = AxisMapping("TCYX", "TCYX")


@pytest.fixture
def qc_run(tmp_path):
    """Two images of two time points and two channels: eight QC rows."""
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / A, stack(t=2, c=2), "TCYX")
    write_ome(root / B, stack(t=2, c=2, start=7), "TCYX")
    assert run_described(root, TCYX, output_folder=out).written
    return out


def rewritten(out, edit, record=True):
    """Edit the table's lines; ``record`` writes its new SHA-256 in the manifest."""
    path = out / "image_qc.csv"
    head, *lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    assert len(lines) == 8
    path.write_text("".join([head, *edit(lines)]), encoding="utf-8")
    if record:
        data = manifest_data(out)
        data["image_qc"]["sha256"] = file_sha256(path)
        write_manifest_data(out, data)


@pytest.mark.parametrize(
    ("edit", "said"),
    [
        (lambda lines: lines[:-1], f"has no row for channel .* of {B} .t = 1, z = 0."),
        (lambda lines: lines[4:], f"has no row for channel .* of {A} .t = 0, z = 0."),
        (lambda lines: [*lines, lines[0]], f"has a row for channel .* of {A} .*more than once"),
        (
            lambda lines: [*lines, lines[0].replace("a.ome", "c.ome")],
            "has a row for .*, which the histogram table does not have",
        ),
    ],
    ids=["one channel", "one image", "twice", "unknown image"],
)
def test_p90_a_table_that_is_not_complete_is_refused(qc_run, edit, said):
    rewritten(qc_run, edit)
    with pytest.raises(RunInputsError, match=f"The image QC table image_qc.csv {said}") as caught:
        RunInputs.open(qc_run)
    assert "every image is read again" in str(caught.value)


def test_p90_a_missing_or_changed_table_is_named_with_what_rebuilds_it(qc_run):
    rewritten(qc_run, lambda lines: lines[:-1], record=False)
    with pytest.raises(
        RunFolderError, match="image_qc.csv is not the one this run wrote"
    ) as changed:
        RunInputs.open(qc_run)
    (qc_run / "image_qc.csv").unlink()
    with pytest.raises(RunFolderError, match="table image_qc.csv is missing") as missing:
        RunInputs.open(qc_run)
    assert (changed.value.reason, missing.value.reason) == ("content", "fingerprint")
    for caught in (changed, missing):
        assert (caught.value.code, caught.value.paths) == ("RUN_FOLDER_STALE", ("image_qc.csv",))
        said = str(caught.value)
        assert "running preprocessing again into the same output folder" in said
        assert "every image is read again, and the same images give the same intensities" in said


def test_p90_running_again_rebuilds_the_table_as_the_refusal_says(qc_run):
    before = (qc_run / "image_qc.csv").read_bytes(), manifest_data(qc_run)
    (qc_run / "image_qc.csv").unlink()
    result = run_described(qc_run.parent / "exp", TCYX, output_folder=qc_run)
    assert result.written and len(result.read) == 2
    assert ((qc_run / "image_qc.csv").read_bytes(), manifest_data(qc_run)) == before
    RunInputs.open(qc_run)


def test_the_table_of_an_unfinished_publication_is_found(qc_run):
    (qc_run / PUBLISH_FOLDER).mkdir()
    (qc_run / "image_qc.csv").rename(qc_run / PUBLISH_FOLDER / "image_qc.csv")
    RunInputs.open(qc_run)


def test_an_older_run_opens_whatever_its_table_is(qc_run):
    write_manifest_data(qc_run, as_version_6(manifest_data(qc_run)))
    (qc_run / "image_qc.csv").unlink()
    assert len(RunInputs.open(qc_run).fovs()) == 2


def test_a_row_of_a_volume_has_no_place(qc_run):
    """A volume has no histogram row, so a QC row of it is one the table does not have."""
    rows, records = read_image_qc(qc_run / "image_qc.csv"), RunInputs.open(qc_run).histograms()
    assert coverage_problem(rows, records) is None
    without_b = [r for r in records if r.source_relative_path != B]
    assert f"of {B}" in coverage_problem(rows, without_b)


def test_the_run_does_not_publish_an_incomplete_table(tmp_path, monkeypatch):
    real = pipeline.write_generation
    monkeypatch.setattr(
        pipeline,
        "write_generation",
        lambda run, rows, *rest: real(run, replace(rows, qc=rows.qc[:-1]), *rest),
    )
    write_ome(tmp_path / "exp" / A, stack(t=2, c=2), "TCYX")
    with pytest.raises(ValueError, match="the image QC table has no row for channel"):
        run_described(tmp_path / "exp", TCYX, output_folder=tmp_path / "out")
    assert not (tmp_path / "out" / "run_manifest.json").exists()
