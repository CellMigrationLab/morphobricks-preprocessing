"""A Cellpose batch records its masks' ``purpose`` (Spec ADR 0015 I3, migration step 4; #666).

The purpose is the output the user chose (``cells`` or ``nuclei``), never guessed: a job with
no output records null. The record is version 2; a version 1 record (no ``purpose``) is still
read, and a batch added to it writes version 2 with its earlier batches' purpose null (not
recorded).
"""

from __future__ import annotations

import json

import pytest

from morphobricks_preprocessing import segmentation_cellpose as cp
from morphobricks_preprocessing.segmentation_record import (
    PURPOSES,
    RECORD_VERSION,
    SegmentationError,
    SegmentationRecord,
    read_record,
    record_path,
    write_record,
)
from test_notebook_cellpose_cwd import setup  # the fixture: run, stand-in Cellpose, A and B
from test_segmentation_cellpose_direct import make_job
from test_segmentation_record import batch, second

__all__ = ["setup"]


@pytest.mark.parametrize("mask_type", ["Cells", "Nuclei"])
def test_the_cellpose_batch_records_the_output_chosen_as_its_purpose(setup, mask_type):
    job = make_job(setup.run.inputs, mask_type, masks_root=setup.a / "masks")
    result = cp.run_batch(job, batch_id="b1")
    assert result.batch.purpose == job.output == mask_type.lower()
    data = json.loads(record_path(job.masks_root, mask_type).read_text(encoding="utf-8"))
    assert data["record_version"] == RECORD_VERSION == 2
    assert [b["purpose"] for b in data["batches"]] == [mask_type.lower()]


def test_a_job_with_no_output_records_no_purpose(setup):
    job = make_job(setup.run.inputs, "Cells", masks_root=setup.a / "masks")
    job = cp.SegmentationJob(
        inputs=job.inputs,
        plan=job.plan,
        loaded=job.loaded,
        settings=job.settings,
        mask_type="Cells",
        masks_root=job.masks_root,
    )
    result = cp.run_batch(job, batch_id="b1")
    assert result.batch.purpose is None  # not stated, never guessed


def test_the_purposes_are_two_of_the_adrs_closed_list():
    from morphobricks_preprocessing.lineage_schema import PURPOSES as CLOSED

    assert PURPOSES == ("cells", "nuclei") and set(PURPOSES) < set(CLOSED)
    assert CLOSED == ("tissue_region", "cells", "nuclei", "fibres")
    with pytest.raises(SegmentationError, match="purpose must be one of"):
        batch(purpose="tissue_region")


def test_a_version_1_record_is_read_and_a_new_batch_writes_version_2(tmp_path):
    path = write_record(tmp_path, "Cells", batch())
    data = json.loads(path.read_text(encoding="utf-8"))
    data["record_version"] = 1
    for item in data["batches"]:
        del item["purpose"]
    path.write_text(json.dumps(data), encoding="utf-8")
    old = read_record(tmp_path, "Cells")
    assert old.batches[0].purpose is None
    write_record(tmp_path, "Cells", second(purpose="cells"))
    now = json.loads(path.read_text(encoding="utf-8"))
    assert now["record_version"] == 2
    assert [b["purpose"] for b in now["batches"]] == [None, "cells"]
    assert read_record(tmp_path, "Cells") == SegmentationRecord(
        "Cells", (old.batches[0], second(purpose="cells"))
    )


@pytest.mark.parametrize("version", [1, 2])
def test_purpose_belongs_to_version_2_only(tmp_path, version):
    path = write_record(tmp_path, "Cells", batch(purpose="nuclei"))
    data = json.loads(path.read_text(encoding="utf-8"))
    data["record_version"] = version
    if version == 2:
        del data["batches"][0]["purpose"]
    path.write_text(json.dumps(data), encoding="utf-8")
    word = "unknown purpose" if version == 1 else "missing purpose"
    with pytest.raises(SegmentationError, match=word):
        read_record(tmp_path, "Cells")
