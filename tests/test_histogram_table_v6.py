"""The histogram table is plane_histograms.parquet, schema version 6 (Spec ADR 0008).

Serial, parallel (1, 2, 4 and ``auto`` workers) and resumed runs in one environment write the
same bytes and the same content digest (PQ5, PQ6), the one the manifest records with the file's
SHA-256. Staging keeps one small Parquet table per source file, written and read with
normalization's own writer and reader (owner decision of 1 December 2026): ``<stem>.parquet``,
staging version 3; a staging version 2 record (CSV rows) is discarded, never reused.
"""

import json
import os
import shutil

import pytest
from morphobricks_normalization import content_sha256, read_plane_histogram_table
from morphobricks_normalization.table_format import OUTPUT_FILENAME, SCHEMA_VERSION

from described_tree import run_described
from morphobricks_preprocessing import RunInputs, read_manifest
from morphobricks_preprocessing.manifest import file_sha256
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.run import resume as resume_module
from morphobricks_preprocessing.run.staging import STAGING_FOLDER, STAGING_VERSION
from test_resume import IMAGES, TYX, experiment, killed_run, report

__all__ = ["experiment"]  # the fixture, imported to apply here


def digests(out):
    table = out / OUTPUT_FILENAME
    manifest = read_manifest(out / "run_manifest.json")
    assert manifest.histogram_table_sha256 == file_sha256(table)
    assert manifest.histogram_table_content_sha256 == content_sha256(table)
    return table.read_bytes(), manifest.histogram_table_content_sha256


@pytest.mark.parametrize("workers", [2, 4, "auto"])
def test_workers_write_the_serial_table_and_content_digest(tmp_path, experiment, workers):
    root, _ = experiment
    serial = tmp_path / "serial"
    assert run_described(root, TYX, output_folder=serial).written
    out = tmp_path / f"w{workers}"
    mode = RunMode("restart", workers=workers)
    assert run_described(root, TYX, output_folder=out, mode=mode).written
    assert digests(out) == digests(serial)
    assert read_manifest(serial / "run_manifest.json").schema_version == str(SCHEMA_VERSION)


@pytest.mark.skipif(os.name != "posix", reason="SIGKILL is POSIX only")
@pytest.mark.parametrize("workers", [1, 4])
def test_a_resumed_run_writes_the_same_table_and_content_digest(tmp_path, experiment, workers):
    root, out = experiment
    reference = tmp_path / "reference"
    assert run_described(root, TYX, output_folder=reference).written
    killed_run(tmp_path, root, out, kill_at=4)
    staged = out / STAGING_FOLDER
    rows = sorted(staged.glob("*.parquet"))
    assert len(rows) == 3
    assert not [p for p in staged.glob("*.csv") if not p.name.endswith(".qc.csv")]
    for path in rows:  # each staged file is a valid table of its file's rows
        records = read_plane_histogram_table(path).records
        assert len({r.source_relative_path for r in records}) == 1
    for record in staged.glob("*.json"):
        assert json.loads(record.read_text(encoding="utf-8"))["staging_version"] == STAGING_VERSION
    mode = RunMode("restart", workers=workers)
    result = run_described(root, TYX, output_folder=out, mode=mode)
    assert result.written and result.resumed == tuple(IMAGES[:3])
    assert digests(out) == digests(reference)
    RunInputs.open(out)


@pytest.mark.skipif(os.name != "posix", reason="SIGKILL is POSIX only")
@pytest.mark.parametrize("version", ["2", "3", "4"])
def test_staged_rows_of_an_older_staging_version_are_discarded(tmp_path, experiment, version):
    root, out = experiment
    killed_run(tmp_path, root, out, kill_at=3)
    staged = out / STAGING_FOLDER
    for record in staged.glob("*.json"):  # as that version left them
        data = json.loads(record.read_text(encoding="utf-8"))
        data["staging_version"] = version
        record.write_text(json.dumps(data), encoding="utf-8")
        if version == "2":  # its rows were CSV
            shutil.move(record.with_suffix(".parquet"), record.with_suffix(".csv"))
    result = run_described(root, TYX, output_folder=out)
    assert STAGING_VERSION == "5"
    assert result.written and result.resumed == () and result.read == tuple(IMAGES)
    reasons = report(out)["staged_discarded"]
    assert len(reasons) == 2
    assert all(r.startswith("its staged rows could not be read") for r in reasons.values())
    assert not staged.exists()


def test_the_staging_writer_is_normalizations():
    # One writer for the staged and the published rows (ADR 0008 migration, preprocessing).
    from morphobricks_normalization import parquet_io

    from morphobricks_preprocessing.run import staging

    assert staging.write_plane_histograms is parquet_io.write_plane_histograms
    assert staging.read_plane_histograms is parquet_io.read_plane_histograms
    assert resume_module.stage_file is staging.stage_file
