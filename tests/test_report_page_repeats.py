"""The report page's account of how far biological repeats differ (owner, 15 December 2026).

What these tests hold: the sentences and the table come from normalization's own comparisons;
a repeat is named by its declared ID in every condition; the same dimmest repeat everywhere is
said to point to what those images share, never stated as the cause; and which repeat is unusual
is never said.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from morphobricks_normalization.summaries import ImageSummary

from morphobricks_preprocessing.intensity import IntensityCheckSettings, summaries_report
from morphobricks_preprocessing.report_page_repeats import (
    HIGH,
    MEDIAN,
    comparisons_table,
    found_everywhere,
    named_repeats,
    shared_differences,
)
from morphobricks_preprocessing.report_page_sections import Figures, repeats_section
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_vignettes import vignettes
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("repeats"), axes="CYX", shape=(2, 32, 32))
    none = lambda *_: vignettes((), run.experiment, None, False)  # noqa: E731
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")), none)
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
    return repeats_section(found, figures), figures


def test_the_same_repeat_in_every_condition_is_said_once(inputs):
    (line,) = shared_differences(inputs, report(SAME_DAY))
    assert line == (
        "DNA, 99.8th percentile: 2.59 to 2.8-fold in 3 of 3 conditions compared; day2 is the "
        "dimmest in each. The same repeat differs in every condition, so look first at what "
        "those images share: the day, the staining or the microscope settings."
    )


def test_a_difference_in_some_conditions_points_to_nothing(inputs):
    values = {**SAME_DAY, "D": {"day1": (100, 500), "day2": (100, 500)}}
    assert found_everywhere(inputs, report(values)) == []
    (line,) = shared_differences(inputs, report(values))
    assert "in 3 of 4 conditions compared; day2 is the dimmest in each." in line
    assert "look first" not in line
    one = {"A": {"x": (100, 500), "y": (200, 500)}, "B": {"x": (100, 500), "y": (100, 500)}}
    assert shared_differences(inputs, report(one)) == [
        "DNA, median: 2-fold in 1 of 2 conditions compared (A; x is the dimmest)."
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
    assert shown.headline == (
        "3 differences between repeats named; in every condition: DNA (day2 the dimmest)"
    )
    assert "check" in shown.chips
    assert [s["id"] for s in figures.specs][:2] == ["repeats-0", "repeats-0-high"]
    quiet, figures = section(inputs, SAME_DAY, limit=3)
    assert quiet.headline == "no difference named among the conditions compared"
    assert quiet.chips == ("ok",)
    assert "repeats-0-high" not in [s["id"] for s in figures.specs]


def test_one_repeat_per_condition_is_not_compared_and_never_green(inputs):
    shown, _ = section(inputs, {"A": {"x": (1, 2)}, "B": {"x": (5, 9)}})
    assert shown.headline == "not compared: each condition has one biological repeat"
    assert shown.chips == ("none",) and "Not compared, with one biological repeat: A, B." in (
        shown.body
    )


def test_two_repeats_are_compared_and_no_repeat_is_called_the_unusual_one(inputs):
    shown, _ = section(inputs, {"A": {"x": (100, 200), "y": (160, 200)}})
    assert shown.headline == "1 difference between repeats named"
    assert "does not say which repeat is unusual" in shown.intro
    assert "shifted" not in shown.intro + shown.body
