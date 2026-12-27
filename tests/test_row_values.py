"""The row values of this code equal a stored reference, or ``ROW_VALUES_SINCE`` is raised (#837).

The rows of an earlier version are kept after an upgrade when no value changed since
(:data:`morphobricks_preprocessing.versions.ROW_VALUES_SINCE`). This is the test that says so:
six pixel types, the default histogram range and the robust one, whole planes and blocks; and a
colour image, an OME-Zarr image, a time series and an image with missing values (NaN). When it fails
and the change is meant:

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
from morphobricks_preprocessing.discovery_report import REPORT_TEXT_FILENAME
from morphobricks_preprocessing.image_qc_table import read_image_qc
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.versions import (
    OLDEST_ROWS,
    ROW_PACKAGES,
    UNKNOWN_VERSION,
    recompute_reason,
)
from tiff_tree import write_data
from zarr_tree import write_ngff

REFERENCE = Path(__file__).with_name("data") / "row_values.json"
TYPES = ("uint8", "uint16", "int16", "uint32", "int32", "float32")
CASES = {
    "default range": {},
    "robust range": {"histogram_settings": HistogramSettings("robust", (5.0, 95.0))},
    "in blocks": {},
}
OTHERS = ("colour", "OME-Zarr", "time series", "missing values")
"""Images of another kind, each run once with the default range."""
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


def other_image(folder, kind):
    """Write an image of another kind; return its axes and the run's options."""
    image, two = folder / "exp/ctrl/r1/a.tif", pixels("float32" if "missing" in kind else "uint16")
    if kind == "colour":
        three = np.stack([*pixels("uint8"), pixels("uint8")[0] // 2], axis=-1)
        write_data(image, three, "YXS", photometric="rgb")
        return "YXS", {"image_type": "rgb"}
    if kind == "OME-Zarr":
        write_ngff(image.with_name("a.ome.zarr"), two, "cyx", chunks=(1, 128, 128))
        return "CYX", {}
    if kind == "time series":
        write_data(image, np.stack([two, two[:, ::-1] // 3]), "TCYX")
        return "TCYX", {}
    two[0, 100:140, 50:90] = np.nan  # the other channel is whole
    write_data(image, two, "CYX")
    return "CYX", {}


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
    found = run_values(folder, mapping, options)
    qc = read_image_qc(out / "image_qc.csv")
    assert all(row.read_in_blocks == (case == "in blocks") for row in qc)
    return found


def other_rows(folder, kind):
    """Run one image of another kind and return its row values as plain JSON data."""
    axes, options = other_image(folder, kind)
    return run_values(folder, prefill_mapping(axes), options)


def run_values(folder, mapping, options):
    """Run the image in ``folder`` and return the values of every row, plane by plane."""
    out = folder / "out"
    result = run_described(folder / "exp", mapping, output_folder=out, **options)
    assert result.written, [issue.message for issue in result.issues if issue.is_error]
    planes = read_plane_histograms(out / "plane_histograms.parquet")
    qc = read_image_qc(out / "image_qc.csv")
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
            for plane in planes
            for h in plane.histograms
        ],
        "qc": [{"status": row.qc.status, **metrics(row.qc)} for row in qc],
    }


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("dtype", TYPES)
def test_the_row_values_are_the_stored_ones(tmp_path, dtype, case):
    compare(rows_of(tmp_path, dtype, case), f"{dtype}, {case}")


@pytest.mark.parametrize("kind", OTHERS)
def test_the_row_values_of_other_images_are_the_stored_ones(tmp_path, kind):
    compare(other_rows(tmp_path, kind), kind)


def compare(found, name_in_reference):
    """Compare row values with the stored ones."""
    expected = json.loads(REFERENCE.read_text(encoding="utf-8"))[name_in_reference]
    assert found["histograms"] == expected["histograms"]
    for now, before in zip(found["qc"], expected["qc"], strict=True):
        assert now.keys() == before.keys()
        for name, value in before.items():
            close = pytest.approx(value, rel=1e-12, abs=0) if isinstance(value, float) else value
            assert now[name] == close, (name_in_reference, name)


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
    tested = versions.NORMALIZATION_TESTED
    monkeypatch.setitem(versions._LOADED, NORMALIZATION, "99.0.0")
    earlier = {**versions.row_versions(), NORMALIZATION: tested}
    assert f"{tested} (now 99.0.0)" in recompute_reason(earlier)
    monkeypatch.setattr(versions, "NORMALIZATION_TESTED", "99.0.0")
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


def test_wrong_rows_kept_by_a_second_version_are_computed_again_by_the_third(tmp_path, monkeypatch):
    """0.12.0 is wrong, 0.12.1 keeps its rows, 0.12.2 corrects them and raises the limit."""
    exp, out, oldest = tmp_path / "exp", tmp_path / "out", OLDEST_ROWS.format(PREPROCESSING)

    def run_as(version, since="0.12.0"):
        monkeypatch.setitem(versions._LOADED, PREPROCESSING, version)
        monkeypatch.setitem(versions.ROW_VALUES_SINCE, PREPROCESSING, since)
        result = run_described(exp, prefill_mapping("CYX"), output_folder=out)
        recorded = read_manifest(out / "run_manifest.json").versions
        assert recorded[PREPROCESSING] == version  # always the run's own
        by = recorded.get(oldest)
        said = f"computed by an earlier version: {oldest} {by}"
        assert (said in (out / REPORT_TEXT_FILENAME).read_text("utf-8")) == (by is not None)
        return result, by

    write_data(exp / "ctrl/r1/a.tif", pixels("uint8"), "CYX")
    assert run_as("0.12.0")[1] is None
    write_data(exp / "ctrl/r1/b.tif", pixels("uint8")[:, ::-1], "CYX")
    kept, by = run_as("0.12.1")
    assert kept.read == ("ctrl/r1/b.tif",) and by == "0.12.0"  # one row of each version
    again, by = run_as("0.12.1")
    assert again.read == () and by == "0.12.0"  # taken over from run to run
    corrected, by = run_as("0.12.2", since="0.12.1")
    assert corrected.read == ("ctrl/r1/a.tif", "ctrl/r1/b.tif") and by is None
    assert f"{PREPROCESSING} 0.12.0 (now 0.12.2)" in corrected.rebuild_reason
    after, by = run_as("0.12.3", since="0.12.1")
    assert after.read == () and by == "0.12.2"


def test_a_run_of_a_later_version_with_older_rows_is_not_kept(monkeypatch):
    monkeypatch.setitem(versions._LOADED, PREPROCESSING, "0.12.1")
    recorded = {**versions.row_versions(), PREPROCESSING: "0.13.0"}
    recorded[OLDEST_ROWS.format(PREPROCESSING)] = "0.12.0"
    assert "0.13.0 (now 0.12.1)" in recompute_reason(recorded)


if __name__ == "__main__":
    made = {}
    for dtype in TYPES:
        for case in CASES:
            with tempfile.TemporaryDirectory() as folder:
                made[f"{dtype}, {case}"] = rows_of(Path(folder), dtype, case)
    for kind in OTHERS:
        with tempfile.TemporaryDirectory() as folder:
            made[kind] = other_rows(Path(folder), kind)
    REFERENCE.write_text(json.dumps(made, indent=1) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.write(f"{REFERENCE}\n")
