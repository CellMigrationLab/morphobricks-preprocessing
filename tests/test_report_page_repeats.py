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
from morphobricks_preprocessing.report_kit import tabs_html
from morphobricks_preprocessing.report_kit_script import PLOTLY_SCRIPT
from morphobricks_preprocessing.report_page_card import answer_lines
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_repeats import (
    HIGH,
    MEDIAN,
    always_apart,
    by_measurement,
    comparisons_table,
    fold_text,
    measures_note,
    named_repeats,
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


def test_the_repeat_that_stands_apart_is_the_same_in_every_condition_or_none(inputs):
    """By its declared name, and in the conditions given."""

    def one(values, statistic=MEDIAN):
        return always_apart(inputs, by_measurement(report(values))["DNA", statistic], 1.5)

    assert one(SAME_DAY, HIGH) == ("day2", False)
    assert one({"A": {"x": (100, 500), "y": (200, 500)}}) is None  # of two, neither
    bright = {"a": (100, 500), "b": (100, 500), "d": (200, 500)}
    assert one({"A": bright, "B": bright}) == ("d", True)
    assert one({"A": bright, "B": {"a": (200, 500), "b": (100, 500), "d": (100, 500)}}) is None
    pairs = {"a": (100, 500), "b": (100, 500), "d": (200, 500), "e": (200, 500)}
    assert one({"A": pairs}) is None  # equally far


def test_the_tab_of_the_first_warning_is_open_and_marked():
    items = [("DNA", "one"), ("Mito", "two"), ("ER", "three")]
    shown = tabs_html("x", items, "Channels", ["Mito", "ER"])
    assert 'aria-controls="x-panel-1" aria-selected="true"' in shown
    assert shown.count('aria-selected="true"') == 1
    assert ">Mito ⚠<" in shown and ">ER ⚠<" in shown and ">DNA<" in shown
    assert 'aria-controls="x-panel-0" aria-selected="true"' in tabs_html("x", items, "Channels")


def test_repeats_are_named_by_measurement():
    found = report(SAME_DAY)
    assert named_repeats(found, "DNA", MEDIAN) == set()
    assert named_repeats(found, "DNA", HIGH) == {(c, "day2") for c in "ABC"}


def test_every_comparison_is_listed_with_its_values(inputs):
    table = comparisons_table(inputs, report(SAME_DAY, limit=2.7))
    assert table.count("<tr>") == 1 + 2 * 3  # the header, then median and percentile each
    assert "day2 (250)" in table and "day1 (700)" in table and ">2.8<" in table
    assert table.count("<td>yes</td>") == 1
    assert comparisons_table(inputs, report({"A": {"x": (1, 2)}})) == ""


def test_the_section_draws_the_measurement_in_which_a_difference_is_named(inputs):
    shown, figures = section(inputs, SAME_DAY)
    assert shown.mark == "check"
    assert " ".join(answer_lines(shown)).startswith("day2 is dimmer than the other repeats in DNA")
    assert [s["id"] for s in figures.specs][:2] == ["repeats-0", "repeats-0-high"]
    quiet, figures = section(inputs, SAME_DAY, limit=3)
    assert quiet.mark == "partial" and "(9 of 9 images)" in " ".join(answer_lines(quiet))
    assert "repeats-0-high" not in [s["id"] for s in figures.specs]


def test_one_repeat_per_condition_is_not_compared_and_never_green(inputs):
    shown, _ = section(inputs, {"A": {"x": (1, 2)}, "B": {"x": (5, 9)}})
    assert shown.mark == "none" and "a condition needs two biological repeats" in " ".join(
        answer_lines(shown)
    )
    assert "Not compared, with one biological repeat: A, B." in shown.part.details


def test_two_repeats_are_compared_and_no_repeat_is_called_the_unusual_one(inputs):
    shown, _ = section(inputs, {"A": {"x": (100, 200), "y": (160, 200)}})
    assert len(shown.warned) == 1 and "does not say which repeat is unusual" in shown.part.details
    assert "shifted" not in shown.part.figure + shown.part.details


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
    assert ">≈1.5<" in comparisons_table(inputs, found) and "1.4999" not in comparisons_table(
        inputs, found
    )


def test_the_percentile_figure_draws_percentiles_and_marks_its_own_differences(inputs):
    _, figures = section(inputs, SAME_DAY)
    median, high = figures.specs[0], figures.specs[1]
    assert max(median["points"]["y"]) == 101 and max(high["points"]["y"]) == 700
    assert not any(c["marked"] for c in median["clusters"])
    assert [c["repeat"] for c in high["clusters"] if c["marked"]] == ["day2"] * 3


def test_the_brightest_pixels_are_said_to_miss_a_speck_unless_only_the_stain_is_measured():
    found = report(SAME_DAY)
    assert "debris" in measures_note(found) and "99.8th percentile" in measures_note(found)
    assert "debris" not in measures_note(replace(found, tissue=True))


def test_the_page_never_says_shifted():
    assert "shifted" not in PLOTLY_SCRIPT
