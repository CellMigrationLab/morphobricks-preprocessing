"""The mask statuses and the relationships report are never left from two generations (#426).

``describe_masks`` writes ``mask_representation.json`` (the statuses) and then
``mask_relationships.json`` (the report), each atomically. When the report could not be written,
the new statuses stayed beside the old report: a mixed pair. The statuses as they were are now
put back (or removed, when there were none) before the error goes on.
"""

import os

import numpy as np
import pytest
import tifffile

from described_tree import without_mask_step
from morphobricks_preprocessing.mask_representation import REPRESENTATION_FILENAME
from morphobricks_preprocessing.mask_scan import MASK_REPORT_FILENAME
from morphobricks_preprocessing.run import describe_masks, mask_step, prepare_mask_step
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture
def clean(tmp_path):
    return without_mask_step(
        make_clean_run(tmp_path, axes="YX", shape=(8, 8), mask_types=("Cells", "Nuclei"))
    )


def _pair(output):
    return {
        name: (output / name).read_bytes() if (output / name).exists() else None
        for name in (REPRESENTATION_FILENAME, MASK_REPORT_FILENAME)
    }


def _fail_report(monkeypatch):
    def full(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(mask_step, "write_mask_report", full)


def test_a_report_that_cannot_be_written_leaves_the_published_pair(clean, monkeypatch):
    assert describe_masks(prepare_mask_step(None, clean.output)).refusal is None
    before = _pair(clean.output)
    assert all(before.values())
    mask = next(clean.masks.rglob("*.tif"))
    data = tifffile.imread(mask)
    tifffile.imwrite(mask, np.where(data > 0, data, 7).astype(data.dtype))  # another mask
    os.utime(mask, (1, 1))
    # Refused before it is read, unless a run recorded it: here only the writing is tested.
    monkeypatch.setattr(mask_step, "recorded_mask_issues", lambda *args: ())
    monkeypatch.setattr(mask_step, "refuse_other_contents", lambda *args: None)
    _fail_report(monkeypatch)
    with pytest.raises(OSError, match="disk full"):
        describe_masks(prepare_mask_step(None, clean.output))
    assert _pair(clean.output) == before


def test_a_first_report_that_cannot_be_written_leaves_no_statuses(clean, monkeypatch):
    assert _pair(clean.output) == {REPRESENTATION_FILENAME: None, MASK_REPORT_FILENAME: None}
    _fail_report(monkeypatch)
    with pytest.raises(OSError, match="disk full"):
        describe_masks(prepare_mask_step(None, clean.output))
    assert _pair(clean.output) == {REPRESENTATION_FILENAME: None, MASK_REPORT_FILENAME: None}
