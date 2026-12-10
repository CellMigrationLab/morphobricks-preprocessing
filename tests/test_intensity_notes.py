"""Normalization 0.11.0's info notes are notes, not intensity warnings (owner decisions 137, 138).

Normalization 0.11.0 says when an intensity check could not be made, with notes of severity
``info`` (CHANGELOG v0.11.0: ``image_outlier_not_assessable``, ``repeat_shift_not_assessable``,
``saturation_not_assessable``), and judges shifted repeats only in a condition with at least
``MIN_REPEATS_JUDGED`` (4) biological repeats (#134).
"""

import html
import json

import numpy as np
import pytest
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.records import PlaneRecord

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from described_tree import run_described  # noqa: E402
from morphobricks_preprocessing import prefill_mapping  # noqa: E402
from morphobricks_preprocessing.intensity import NOTE_CODES, check_intensities  # noqa: E402
from morphobricks_preprocessing.notebook_plots import IntensityPanel, intensity_notes_html  # noqa: E402
from tiff_tree import write_data  # noqa: E402

PLAIN = "Shifted repeats were not checked: this needs at least 4 biological repeats."


def repeats(count, images=5):
    """Records of condition 'ctrl': ``count`` biological repeats of ``images`` images each."""
    rng = np.random.default_rng(7)
    records = []
    for r in range(1, count + 1):
        for i in range(images):
            plane = rng.normal(100 + rng.normal(0, 3), 15, (16, 16)).astype(np.float32)
            records.append(
                PlaneRecord(
                    source_relative_path=f"ctrl/rep{r}/img_{i}.tif",
                    condition="ctrl",
                    biological_repeat=f"rep{r}",
                    technical_repeat="single",
                    histograms=[compute_plane_histogram(plane)],
                    z=0,
                    position_id=f"img_{i}",
                    channels=("C0",),
                )
            )
    return records


def test_fewer_than_4_repeats_get_a_plain_note_not_a_warning():
    three = check_intensities(repeats(3))
    assert [i.code for i in three.notes] == ["repeat_shift_not_assessable"]
    assert "repeat_shift_not_assessable" not in {i.code for i in three.warnings}
    notes = html.unescape(intensity_notes_html(three))
    assert "<b>Notes</b>" in notes and "mb-warn" not in notes and "mb-info" not in notes
    assert (
        f"{PLAIN} Condition 'ctrl' has 3 biological repeats; its images (fields of view) do not "
        "count as repeats."
    ) in notes
    assert "Shift not assessable" in notes  # the note's row, with its label
    four = check_intensities(repeats(4))
    assert not four.notes and intensity_notes_html(four) == ""


def test_the_panel_shows_notes_apart_and_counts_only_warnings():
    # Before, the panel raised KeyError on the first note, and the statistics step and the
    # plots stopped with it.
    panel = IntensityPanel("Intensity checks", "")
    panel.outlier_limit.value = 100  # no warning: only the note is left
    panel.show(repeats(3))
    report = panel.report
    assert report.notes and not report.warnings
    assert "mb-ok" in panel.status.value and "No intensity warnings." in panel.status.value
    assert "no intensity warnings, 1 note." in panel.status.value
    assert panel.findings.value == "" and PLAIN in html.unescape(panel.notes.value)
    assert "📈 0</div><div class='mb-tile-label'>shifted repeats" in panel.tiles.value
    assert bytes(panel.boxes.value).startswith(b"\x89PNG")


def test_notes_stay_out_of_the_run_report(tmp_path):
    # Owner decision 137: report.json has no INFO severity; notes are not written as warnings.
    root = tmp_path / "exp"
    rng = np.random.default_rng(5)
    for i, level in enumerate([100, 101, 99, 102, 98]):
        image = np.clip(rng.normal(level, 8, (2, 16, 16)), 0, 254).astype(np.uint8)
        write_data(root / f"ctrl/rep1/img_{i}.tif", image, axes="TYX")
    result = run_described(root, prefill_mapping("TYX"))
    assert result.written and result.intensity.notes and result.intensity.warnings
    issues = json.loads(result.report_path.read_text())["issues"]
    codes = {issue["code"] for issue in issues}
    assert {i.code for i in result.intensity.warnings} <= codes  # the warnings are reported
    assert not codes & set(NOTE_CODES)
    assert {issue["severity"] for issue in issues} <= {"warning", "error"}
