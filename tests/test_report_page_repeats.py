"""The report page's account of how far biological repeats differ (owner, 15 December 2026).

What these tests hold: the sentences and the table come from normalization's own comparisons;
a repeat is named by its declared ID in every condition; the same dimmest repeat everywhere is
said to point to what those images share, never stated as the cause; and which repeat is unusual
is never said.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from morphobricks_normalization.repeat_comparison import RepeatComparison
from morphobricks_normalization.summaries import ImageSummary

from morphobricks_preprocessing.intensity import IntensityCheckSettings, summaries_report
from morphobricks_preprocessing.report_kit import list_html
from morphobricks_preprocessing.report_kit_script import PLOTLY_SCRIPT
from morphobricks_preprocessing.report_page_card import answer_text
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_repeats import (
    HIGH,
    MEDIAN,
    comparisons_table,
    fold_text,
    measures_note,
    named_repeats,
    shared_differences,
)
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import row_of


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("repeats"), axes="CYX", shape=(2, 32, 32))
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    return replace(found, description=None)  # repeats are then shown by their folder


def report(values, limit=1.5):
    """Checks of ``{condition: {repeat: (median, high)}}``, one image per repeat, channel DNA."""
    summaries = [
        ImageSummary(
            f"{condition}/{repeat}/a.tif", condition, repeat, "single", "uint16", (1.0, 99.8),
            ("DNA",), (float(median),), (1.0,), (float(high),), (0.0,), (True,),
        )
        for condition, repeats in values.items()
        for repeat, (median, high) in repeats.items()
    ]  # fmt: skip
    return summaries_report(summaries, IntensityCheckSettings(repeat_fold_limit=limit))


SAME_DAY = {
    c: {"day1": (100, 700), "day2": (101, 250 + 10 * i), "day3": (99, 600)}
    for i, c in enumerate("ABC")
}


def section(inputs, values, limit=1.5):
    figures = Figures([], 10_000, [])
    found = replace(inputs, findings=replace(inputs.findings, intensity=report(values, limit)))
    first, files = inputs.manifest.files[0], []
    for s in found.findings.intensity.summaries:
        labels = (s.condition, s.biological_repeat, "single")
        files.append(replace(first, relative_path=s.source_relative_path, labels=labels))
    found = replace(found, manifest=replace(inputs.manifest, files=tuple(files)))
    return row_of(found, "alike", figures), figures


def test_the_same_repeat_in_every_condition_is_said_once(inputs):
    (line,) = shared_differences(inputs, report(SAME_DAY))
    assert line == (
        "DNA, brightest pixels: 2.59 to 2.8-fold in 3 of 3 conditions compared; day2 is the "
        "dimmest in each, so "
        "look first at what the images of one repeat share: the day, the staining or the "
        "microscope settings."
    )


def test_a_difference_in_some_conditions_points_to_nothing(inputs):
    values = {**SAME_DAY, "D": {"day1": (100, 500), "day2": (100, 500)}}
    (line,) = shared_differences(inputs, report(values))
    assert "in 3 of 4 conditions compared; day2 is the dimmest in each." in line
    assert "look first" not in line
    one = {"A": {"x": (100, 500), "y": (200, 500)}, "B": {"x": (100, 500), "y": (100, 500)}}
    assert shared_differences(inputs, report(one)) == [
        "DNA, middle brightness: 2-fold in 1 of 2 conditions compared (A; x is the dimmest)."
    ]
    crossed = {"A": {"x": (100, 500), "y": (200, 500)}, "B": {"x": (200, 500), "y": (100, 500)}}
    (line,) = shared_differences(inputs, report(crossed))
    assert line.endswith("in 2 of 2 conditions compared.")


def test_repeats_are_named_by_measurement():
    found = report(SAME_DAY)
    assert named_repeats(found, "DNA", MEDIAN) == set()
    assert named_repeats(found, "DNA", HIGH) == {(c, d) for c in "ABC" for d in ("day1", "day2")}


def test_every_comparison_is_listed_with_its_values(inputs):
    table = comparisons_table(inputs, report(SAME_DAY, limit=2.7))
    assert table.count("<tr>") == 1 + 2 * 3  # the header, then median and percentile each
    assert "day2 (250)" in table and "day1 (700)" in table and ">2.8<" in table
    assert table.count("<td>yes</td>") == 1
    assert comparisons_table(inputs, report({"A": {"x": (1, 2)}})) == ""


def test_the_section_draws_the_measurement_in_which_a_difference_is_named(inputs):
    shown, figures = section(inputs, SAME_DAY)
    assert shown.mark == "check"
    assert answer_text(shown).startswith("DNA: day2 is the dimmest repeat in every condition.")
    assert [s["id"] for s in figures.specs][:2] == ["repeats-0", "repeats-0-high"]
    quiet, figures = section(inputs, SAME_DAY, limit=3)
    assert quiet.mark == "ok" and answer_text(quiet).startswith("Nothing found in 9 of 9 images")
    assert "repeats-0-high" not in [s["id"] for s in figures.specs]


def test_one_repeat_per_condition_is_not_compared_and_never_green(inputs):
    shown, _ = section(inputs, {"A": {"x": (1, 2)}, "B": {"x": (5, 9)}})
    assert shown.mark == "none" and "a condition needs two biological repeats" in answer_text(shown)
    assert "Not compared, with one biological repeat: A, B." in shown.part.details


def test_two_repeats_are_compared_and_no_repeat_is_called_the_unusual_one(inputs):
    shown, _ = section(inputs, {"A": {"x": (100, 200), "y": (160, 200)}})
    assert len(shown.warned) == 1 and "does not say which repeat is unusual" in shown.part.details
    assert "shifted" not in shown.part.figure + shown.part.details


def test_equally_dim_repeats_are_not_told_apart(inputs):
    values = {c: {"a": (100, 500), "b": (100, 500), "d": (200, 500)} for c in "AB"}
    assert shared_differences(inputs, report(values)) == [
        "DNA, middle brightness: 2-fold in 2 of 2 conditions compared."
    ]


def test_a_ratio_just_below_the_limit_is_never_written_as_the_limit():
    def shown(fold):
        return fold_text(RepeatComparison("A", "DNA", "median", {}, fold=fold), 1.5)

    assert [shown(f) for f in (1.496, 1.4999, 1.5, 2.456, 999.7, 12345.6)] == [
        "1.496", "1.4999", "1.5", "2.46", "1000", "12346",
    ]  # fmt: skip


def test_a_ratio_equal_to_the_limit_but_for_rounding_is_named_and_written_as_it(inputs):
    found = report({"A": {"day1": (108.4, 500), "day2": (162.6, 500)}})
    (named,) = [c for c in found.comparisons if found.is_named(c)]
    assert named.fold < 1.5  # 1.4999999999999998
    (line,) = shared_differences(inputs, found)
    assert "DNA, middle brightness: ≈1.5-fold in 1 of 1 condition compared" in line  # fo F3
    assert ">≈1.5<" in comparisons_table(inputs, found) and "1.4999" not in comparisons_table(
        inputs, found
    )


def test_repeats_are_shown_by_their_declared_name_and_escaped(inputs):
    names = {("A", "x"): "<b>day 1</b>", ("B", "y"): "<b>day 1</b>"}

    class Named:
        def repeat(self, condition, folder):
            return names.get((condition, folder), folder)

    values = {"A": {"x": (100, 500), "z": (200, 500)}, "B": {"y": (100, 500), "z": (200, 500)}}
    shown = list_html(shared_differences(Named(), report(values)))
    assert "&lt;b&gt;day 1&lt;/b&gt; is the dimmest in each" in shown and "<b>" not in shown


def test_the_percentile_figure_draws_percentiles_and_marks_its_own_differences(inputs):
    _, figures = section(inputs, SAME_DAY)
    median, high = figures.specs[0], figures.specs[1]
    assert max(median["points"]["y"]) == 101 and max(high["points"]["y"]) == 700
    assert not any(c["marked"] for c in median["clusters"])
    assert [c["repeat"] for c in high["clusters"] if c["marked"]] == ["day1", "day2"] * 3


def test_the_brightest_pixels_are_said_to_miss_a_speck_unless_only_the_stain_is_measured():
    found = report(SAME_DAY)
    assert "debris" in measures_note(found) and "99.8th percentile" in measures_note(found)
    assert "debris" not in measures_note(replace(found, tissue=True))


def test_the_page_never_says_shifted():
    assert "shifted" not in PLOTLY_SCRIPT
