"""The row values of this code equal a stored reference, or ``ROW_VALUES_SINCE`` is raised (#837).

The rows of an earlier version are kept after an upgrade when no value changed since
(:data:`morphobricks_preprocessing.versions.ROW_VALUES_SINCE`). This is the test that says so:
six pixel types, the default histogram range and the robust one, whole planes and blocks. When it
fails and the change is meant:

1. set ``ROW_VALUES_SINCE[ROW_PACKAGES[0]]`` to the release that will have the change;
2. write the reference again: ``PYTHONPATH=src:tests python tests/test_row_values.py``.

Histograms are compared exactly. Image QC metrics are compared within 1e-12, relative: their last
digits may differ between computers. The pixels are whole-number arithmetic, the same everywhere.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import tomllib
from dataclasses import fields
from pathlib import Path

import numpy as np
import pytest
from morphobricks_normalization import HistogramSettings
from morphobricks_normalization.parquet_io import read_plane_histograms

from described_tree import run_described
from morphobricks_preprocessing import plane_layout, prefill_mapping, versions
from morphobricks_preprocessing.image_qc_table import read_image_qc
from morphobricks_preprocessing.versions import ROW_PACKAGES, UNKNOWN_VERSION, recompute_reason
from tiff_tree import write_data

REFERENCE = Path(__file__).with_name("data") / "row_values.json"
TYPES = ("uint8", "uint16", "int16", "uint32", "int32", "float32")
CASES = {
    "default range": {},
    "robust range": {"histogram_settings": HistogramSettings("robust", (5.0, 95.0))},
    "in blocks": {},
}
PREPROCESSING, NORMALIZATION = ROW_PACKAGES


def pixels(dtype):
    """Two channels of blurred steps and whole-number noise; some negative or fractional."""
    y, x = np.mgrid[:320, :400].astype(np.int64)
    noise = ((y * 7919 + x * 104729 + y * x * 31) ^ (y << 3)) % 23
    ramp = (y * 3 + x * 2) % 131 + 90 * ((y // 40 + x // 50) % 2)
    both = np.stack([ramp + noise, 40 + noise * 5])
    if dtype in ("int16", "int32"):
        both = both - 60
    return (both / 4 if dtype == "float32" else both).astype(dtype)


def metrics(qc):
    """Return every metric of an image QC row by name."""
    return {f.name: getattr(qc, f.name) for f in fields(qc) if f.name not in ("status", "reasons")}


def rows_of(folder, dtype, case):
    """Run one image and return its row values as plain JSON data."""
    image = folder / "exp/ctrl/r1/a.tif"
    write_data(image, pixels(dtype), "CYX", compression="zlib", rowsperstrip=8)
    mapping, options, out = prefill_mapping("CYX"), dict(CASES[case]), folder / "out"
    if case == "in blocks":  # the smallest limit the plane can be read at
        smallest = plane_layout(image, mapping, memory_limit=1).block_memory_estimate
        options["memory_limit"] = smallest
    result = run_described(folder / "exp", mapping, output_folder=out, **options)
    assert result.written, [issue.message for issue in result.issues if issue.is_error]
    (plane,) = read_plane_histograms(out / "plane_histograms.parquet")
    qc = read_image_qc(out / "image_qc.csv")
    assert all(row.read_in_blocks == (case == "in blocks") for row in qc)
    return {
        "histograms": [
            {
                "counts_sha256": hashlib.sha256(
                    np.asarray(h.counts, dtype="<i8").tobytes()
                ).hexdigest(),
                "bins": len(h.counts),
                "range": [float(h.binning_min), float(h.binning_max)],
                "outside": [int(h.underflow.count), int(h.overflow.count)],
                "pixels": [float(h.pixel_min), float(h.pixel_max), int(h.valid_pixel_count)],
            }
            for h in plane.histograms
        ],
        "qc": [{"status": row.qc.status, **metrics(row.qc)} for row in qc],
    }


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("dtype", TYPES)
def test_the_row_values_are_the_stored_ones(tmp_path, dtype, case):
    expected = json.loads(REFERENCE.read_text(encoding="utf-8"))[f"{dtype}, {case}"]
    found = rows_of(tmp_path, dtype, case)
    assert found["histograms"] == expected["histograms"]
    for now, before in zip(found["qc"], expected["qc"], strict=True):
        assert now.keys() == before.keys()
        for name, value in before.items():
            close = pytest.approx(value, rel=1e-12, abs=0) if isinstance(value, float) else value
            assert now[name] == close, (dtype, case, name)


def test_the_normalization_tested_is_the_pinned_one():
    text = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert tomllib.loads(text)["project"]["dependencies"]
    assert f"normalization v{versions.NORMALIZATION_TESTED}" in text


@pytest.mark.parametrize(
    ("since", "recorded", "now", "kept"),
    [
        ("0.12.0", "0.12.0", "0.12.1", True),
        ("0.12.0", "0.12.1", "0.13.0", True),
        ("0.12.0", "0.9.0", "0.12.1", False),  # by order, not as text
        ("0.12.0", "0.11.3", "0.12.1", False),
        ("0.12.0", "0.11.3", "0.11.3", True),  # the same version, whatever the first one is
        ("0.12.0", "0.13.0", "0.12.1", False),  # a later one: what it changed is not known here
        ("0.12.0", "0.12.0rc1", "0.12.1", False),
        ("0.12.0", "0.12.0", "0.12.1.dev3", False),
        ("0.12.0", "not recorded", "0.12.1", False),
        ("0.12.0", UNKNOWN_VERSION, UNKNOWN_VERSION, False),
    ],
)
def test_which_earlier_versions_keep_their_rows(monkeypatch, since, recorded, now, kept):
    monkeypatch.setitem(versions.ROW_VALUES_SINCE, PREPROCESSING, since)
    monkeypatch.setitem(versions._LOADED, PREPROCESSING, now)
    earlier = {**versions.row_versions(), PREPROCESSING: recorded}
    assert (recompute_reason(earlier) is None) == kept


def test_a_normalization_the_reference_was_not_compared_with_keeps_no_earlier_row(monkeypatch):
    monkeypatch.setitem(versions._LOADED, NORMALIZATION, "0.12.2")
    earlier = {**versions.row_versions(), NORMALIZATION: "0.12.1"}
    assert "0.12.1 (now 0.12.2)" in recompute_reason(earlier)
    monkeypatch.setattr(versions, "NORMALIZATION_TESTED", "0.12.2")
    assert recompute_reason(earlier) is None


def test_the_first_run_after_an_upgrade_keeps_the_rows(tmp_path, monkeypatch):
    write_data(tmp_path / "exp/ctrl/r1/a.tif", pixels("uint8"), "CYX")
    run = {"output_folder": tmp_path / "out"}
    monkeypatch.setitem(versions._LOADED, PREPROCESSING, "0.12.0")
    first = run_described(tmp_path / "exp", prefill_mapping("CYX"), **run)
    assert first.read == ("ctrl/r1/a.tif",)
    monkeypatch.setitem(versions._LOADED, PREPROCESSING, "0.12.1")
    second = run_described(tmp_path / "exp", prefill_mapping("CYX"), **run)
    assert second.read == () and second.rebuild_reason is None


if __name__ == "__main__":
    made = {}
    for dtype in TYPES:
        for case in CASES:
            with tempfile.TemporaryDirectory() as folder:
                made[f"{dtype}, {case}"] = rows_of(Path(folder), dtype, case)
    REFERENCE.write_text(json.dumps(made, indent=1) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.write(f"{REFERENCE}\n")
