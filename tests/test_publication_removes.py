"""A committed publication removes only the files a run may remove (#398)."""

import json
import os
import shutil

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import MANIFEST_FILENAME, AxisMapping
from morphobricks_preprocessing.manifest import file_sha256
from morphobricks_preprocessing.run.generation import (
    PUBLICATION_RECORD,
    PublicationIncompleteError,
    finish_publication,
    staged_generation,
)
from morphobricks_preprocessing.run.lock import output_lock
from morphobricks_preprocessing.run.modes import RunMode
from test_publication import MASK_REPORT, first_generation, staged_copy
from tiff_tree import write_plain

TABLE = "plane_histograms.parquet"


def files(folder):
    """Every file under ``folder`` with its bytes, the publication folder included."""
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def committed(out, removes, publishes_table=True):
    """Leave a committed publication; by default its record publishes the histogram table."""
    leftover = staged_copy(out, removes)
    if publishes_table:
        record = json.loads((leftover / PUBLICATION_RECORD).read_text(encoding="utf-8"))
        record["files"][TABLE] = file_sha256(out / TABLE)
        (leftover / PUBLICATION_RECORD).write_text(json.dumps(record), encoding="utf-8")
    (leftover / MANIFEST_FILENAME).unlink()  # the manifest moved: committed
    return leftover


@pytest.mark.parametrize(
    "removes",
    [
        ["../outside.txt"],
        [TABLE],  # a table the record publishes itself (Z2 review: never removed)
        [MANIFEST_FILENAME],
        [MASK_REPORT, "../outside.txt"],  # one allowed entry does not excuse another
        ["sub/mask_relationships.json"],
        [7],
        [None],
    ],
)
def test_a_record_removing_any_other_file_is_refused_and_removes_nothing(tmp_path, removes):
    root, out = first_generation(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("not the run's", encoding="utf-8")
    leftover = committed(out, removes)
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match="cannot remove") as caught:
        finish_publication(out)
    assert str(leftover) in str(caught.value)
    assert outside.read_text(encoding="utf-8") == "not the run's"
    assert files(out) == before and (out / MASK_REPORT).exists()
    assert leftover.exists()  # kept for the user to look at, never discarded as uncommitted


def test_an_absolute_path_is_refused(tmp_path):
    root, out = first_generation(tmp_path)
    victim = tmp_path / "victim.txt"
    victim.write_text("x", encoding="utf-8")
    committed(out, [os.fspath(victim)])
    with pytest.raises(PublicationIncompleteError):
        finish_publication(out)
    assert victim.exists()


def test_the_lock_refuses_the_same_record_before_anything_runs(tmp_path):
    root, out = first_generation(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("x", encoding="utf-8")
    committed(out, ["../outside.txt"])
    with pytest.raises(PublicationIncompleteError), output_lock(out):
        pass
    assert outside.exists()


def test_the_mask_report_is_still_removed(tmp_path):
    root, out = first_generation(tmp_path)
    leftover = committed(out, [MASK_REPORT])
    assert finish_publication(out) == "finished"
    assert not leftover.exists() and not (out / MASK_REPORT).exists()


def test_a_generation_that_removes_a_file_it_publishes_is_refused_when_recorded(tmp_path):
    root, out = first_generation(tmp_path)
    before = files(out)
    with (
        pytest.raises(ValueError, match="never a file it publishes"),
        staged_generation(out, removes=[TABLE]) as staged,
    ):
        for name in (TABLE, MANIFEST_FILENAME):
            shutil.copy2(out / name, staged / name)
    assert files(out) == before  # nothing committed, the publication folder discarded


@pytest.mark.parametrize("name", [TABLE, "image_qc.csv"])
def test_a_table_the_manifest_records_is_never_removed(tmp_path, name):
    # The record edited twice once the table was moved into place: dropped from its files, added
    # to its removals. The manifest in place still records the table (Z2 review).
    root, out = first_generation(tmp_path)
    leftover = committed(out, [MASK_REPORT, name], publishes_table=False)
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match=f"cannot remove {name}: "):
        finish_publication(out)
    assert files(out) == before and leftover.exists()


def test_a_run_of_volumes_removes_the_tables_of_an_earlier_run(tmp_path):
    # A run whose every image is a volume publishes no table and removes the earlier ones (P99);
    # stopped after its commit, the next one finishes the removal.
    root, out = tmp_path / "exp", tmp_path / "out"
    for path in ("ctrl/rep1/a.tif", "drug/rep1/b.tif"):
        write_plain(root / path, np.arange(5 * 16 * 16, dtype=np.uint16).reshape(5, 16, 16))
    assert run_described(root, AxisMapping("IYX", "TYX"), output_folder=out).written
    tables = {name: (out / name).read_bytes() for name in (TABLE, "image_qc.csv")}
    keep = RunMode(keep_z_stacks=True)
    assert run_described(root, AxisMapping("IYX", "ZYX"), output_folder=out, mode=keep).written
    for name, data in tables.items():
        assert not (out / name).exists()
        (out / name).write_bytes(data)
    committed(out, list(tables), publishes_table=False)
    assert finish_publication(out) == "finished"
    assert not any((out / name).exists() for name in tables)
