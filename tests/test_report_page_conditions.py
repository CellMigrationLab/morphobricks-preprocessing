"""The two comparisons of the report page: repeats of a condition, and conditions of a repeat.

What these tests hold: each ratio is of the means the section says; a difference between conditions
is shown and never a warning; a setting that differs is explained once; and the plots of the images
hold every image, the means the map compares, and the marks of the checks.
"""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from morphobricks_preprocessing import report_page_strips as strips
from morphobricks_preprocessing.description import Condition, Member, Repeat
from morphobricks_preprocessing.report_page_card import answer_lines
from morphobricks_preprocessing.report_page_plots import MAX_POINTS, Figures
from morphobricks_preprocessing.report_page_repeat_map import _in_words, _shown, condition_map
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import figure_rows, intensity, row_of, section_of, with_findings

THREE = {
    "A": {"r1": [(100, 900), (300, 900)], "r2": [(100, 900)]},
    "B": {"r1": [(400, 900)], "r2": [(300, 900)]},
    "C": {"r1": [(600, 900)], "r2": [(100, 900)]},
}
"""Medians: A 200, B 400, C 600 in r1; A 100, B 300, C 100 in r2."""


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("conditions"), axes="CYX", shape=(2, 32, 32))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


@pytest.fixture
def page(recorded):
    """Return a function: the page of the values given, each repeat one of its name everywhere."""

    def made(values, reference=None):
        """``reference``: the control of every other condition, or of each one named."""
        if not isinstance(reference, dict):
            reference = {c: reference for c in values if c != reference}
        found, first = intensity(values), recorded.manifest.files[0]
        files = tuple(
            replace(
                first,
                relative_path=s.source_relative_path,
                labels=(s.condition, s.biological_repeat, "single"),
                channel_ids=("DNA",),
            )
            for s in found.summaries
        )
        repeats = {
            repeat: {c: Member(repeat, 1, {}) for c, of in values.items() if repeat in of}
            for repeat in {repeat for of in values.values() for repeat in of}
        }
        description = replace(
            recorded.description,
            conditions={c: Condition(c, reference=reference.get(c)) for c in values},
            repeats={
                name: Repeat(True, "2027-01-01", members) for name, members in repeats.items()
            },
        )
        manifest = replace(recorded.manifest, files=files)
        inputs = replace(recorded, manifest=manifest, description=description, qc_rows=())
        return with_findings(inputs, found)

    return made


def images_of(drawn):
    """The saved values of the plots of the images: one line for each image."""
    (rows,) = (rows for rows in figure_rows(drawn) if "texture" in rows[0] and "image" in rows[0])
    return rows


def ratios(drawn, others):
    """The ratio of the median intensity by repeat and condition, as saved with the map."""
    name = f"median intensity, divided by the mean of {others}"
    return {
        (row["biological repeat"], row["condition"]): float(row[name])
        for row in figure_rows(drawn)[0]
    }


def test_each_condition_is_divided_by_the_others_of_its_repeat(page):
    found = ratios(condition_map(page(THREE)), "the other conditions of the repeat")
    assert found == pytest.approx(
        {
            ("r1", "A"): 200 / 500, ("r1", "B"): 400 / 400, ("r1", "C"): 600 / 300,
            ("r2", "A"): 100 / 200, ("r2", "B"): 300 / 100, ("r2", "C"): 100 / 200,
        },
        rel=1e-4,
    )  # fmt: skip


def test_with_a_control_each_condition_is_divided_by_it(page):
    found = ratios(condition_map(page(THREE, reference="A")), "the control of the repeat")
    assert found == pytest.approx(
        {("r1", "B"): 2, ("r1", "C"): 3, ("r2", "B"): 3, ("r2", "C"): 1}, rel=1e-4
    )


def test_a_difference_between_conditions_is_shown_and_is_no_warning(page):
    row = row_of(page(THREE), "conditions")
    first, *_, last = answer_lines(row)
    assert (
        first
        == "Each condition is compared with the other conditions of the same biological repeat."
    )
    assert last.startswith("Not assessed: ") and "the exposure" in last
    assert not row.warned and row.mark in ("know", "partial")
    assert "3.0-fold higher (DNA, median intensity: B in r2)" in " ".join(answer_lines(row))


@pytest.mark.parametrize(
    ("values", "why"),
    [
        ({"A": THREE["A"]}, "there is only one condition"),
        (
            {"A": {"r1": [(1, 9)]}, "B": {"r2": [(1, 9)]}},
            "no two conditions share a biological repeat",
        ),
    ],
)
def test_conditions_that_cannot_be_compared_say_why(page, values, why):
    row = row_of(page(values), "conditions")
    assert why in answer_lines(row)[-1] and "repeat-map" not in row.part.figure


def test_two_conditions_are_one_row_for_each_repeat(page):
    two = {c: THREE[c] for c in "AB"}
    row = row_of(page(two), "conditions")
    name = "median intensity, A divided by B"
    rows = figure_rows(row.part.figure)[0]
    assert {r["biological repeat"]: float(r[name]) for r in rows} == pytest.approx(
        {"r1": 200 / 400, "r2": 100 / 300}, rel=1e-4
    )
    first, *_ = answer_lines(row)
    assert first == "A is divided by B in each biological repeat."
    assert "A ÷ B in r2" in " ".join(answer_lines(row)) and "A ÷ B:" in row.part.figure
    with_control = row_of(page(two, reference="A"), "conditions").part.figure
    assert {r["condition"] for r in figure_rows(with_control)[0]} == {"B"}


def test_a_control_in_no_repeat_of_the_others_is_the_reason_said(page):
    one = {"r1": [(100, 900)]}
    row = row_of(page({"A": {"r3": [(100, 900)]}, "B": one, "C": one}, reference="A"), "conditions")
    *others, last = answer_lines(row)
    assert "no control is in a biological repeat of the conditions it is marked for" in last
    assert "no two conditions share" not in last and "compared with" not in " ".join(others)


def test_a_condition_without_a_marked_control_is_named(page):
    row = row_of(page(THREE, reference={"B": "A"}), "conditions")
    first, *_, last = answer_lines(row)
    assert first == (
        "Each condition with a marked control is compared with it in the same biological repeat: "
        "B with A."
    )
    assert "C (no control is marked)" in last and "A (no" not in last
    assert {r["condition"] for r in figure_rows(row.part.figure)[0]} == {"B"}


def test_only_a_condition_compared_nowhere_is_named_without_some_repeats(page):
    values = THREE | {"D": {"r3": [(100, 900)]}, "B": THREE["B"] | {"r3": [(100, 900)]}}
    last = answer_lines(row_of(page(values, reference="A"), "conditions"))[-1]
    assert "B in some repeats, D (no image of the control in the same biological repeat)" in last


def test_each_of_two_controls_is_named_beside_its_conditions(page):
    row = row_of(page(THREE | {"D": THREE["B"]}, reference={"B": "A", "D": "C"}), "conditions")
    assert answer_lines(row)[0].endswith("biological repeat: B with A; D with C.")
    drawn = row.part.figure
    assert {(r["condition"], r["control"]) for r in figure_rows(drawn)[0]} == {
        ("B", "A"),
        ("D", "C"),
    }
    assert "control of this repeat (C)" in drawn and "its control (A, C)" in drawn


@pytest.mark.parametrize("reference", [None, "A"])
def test_a_mean_of_0_has_no_ratio_and_is_not_assessed(page, reference):
    values = THREE | {"A": {"r1": [(0, 900)], "r2": [(0, 900)]}}
    row = row_of(page(values, reference=reference), "conditions")
    assert "ratios where a mean is 0 or below: median intensity (DNA)" in answer_lines(row)[-1]
    calm = answer_lines(row_of(page(THREE, reference=reference), "conditions"))[-1]
    assert "0 or below" not in calm


@pytest.mark.parametrize(("ratio", "said"), [(99.4, "99×"), (99.6, "100×"), (1234, "1,234×")])
def test_a_large_ratio_is_never_a_power_of_ten(ratio, said):
    assert _shown(ratio) == said


def test_a_background_that_differs_is_a_visible_line_and_not_judged(page):
    values = {c: {"r1": [(1000, 9000)] * 5} for c in "AB"}
    inputs = page(values)
    summaries = tuple(
        replace(s, p_low=(300.0 if s.condition == "B" else 50.0,))
        for s in inputs.findings.intensity.summaries
    )
    found = replace(inputs.findings.intensity, summaries=summaries)
    row = row_of(with_findings(inputs, found), "conditions")
    (line,) = (x for x in answer_lines(row) if x.startswith("The background differs"))
    assert "in DNA:" in line and line.endswith("It is shown, not judged.") and not row.warned


def test_the_intensity_of_each_repeat_starts_at_zero_and_names_the_repeats(recorded):
    drawn = strips.conditions_overview(recorded)
    rows = figure_rows(drawn)[0]
    assert set(rows[0]) == {"condition", "biological repeat", "pooled median"}
    assert drawn.split("</svg>")[0].count("<circle") == len(rows)
    assert ">0</text>" in drawn and 'class="mean"' not in drawn
    assert "biological repeat" in drawn and ">repeats<" not in drawn


def test_a_setting_that_differs_gives_the_mark_here_and_is_explained_once(page):
    inputs = page(THREE)
    files = tuple(
        replace(f, shape=(2, 64, 64)) if f.labels[0] == "B" else f for f in inputs.manifest.files
    )
    inputs = replace(inputs, manifest=replace(inputs.manifest, files=files))
    row = row_of(inputs, "conditions")
    assert row.elsewhere and row.mark == "check" and not row.warned
    assert "What to do is in the section of this warning" in section_of(inputs, "conditions")


def test_many_rows_show_the_largest_differences_and_list_the_rest(page):
    values = {f"c{i:02d}": {"r1": [(100 + i, 900)]} for i in range(60)}
    drawn = condition_map(page(values))
    assert drawn.count("<rect") == 40 * 7 and "of 60" in drawn
    assert len(figure_rows(drawn)[0]) == 60 and "The other rows" in drawn


def drawn_of(inputs, most=MAX_POINTS):
    return strips.repeat_strips(inputs, Figures([], 10_000, [], most))


def test_every_image_is_a_point_and_the_line_is_the_mean_the_map_compares(page):
    drawn = drawn_of(page(THREE))
    rows = images_of(drawn)
    assert [(r["condition"], r["biological repeat"]) for r in rows[:3]] == [
        ("A", "r1"), ("A", "r1"), ("A", "r2"),
    ]  # fmt: skip
    assert len(rows) == 7 and rows[1]["median intensity"] == "300"
    assert "(n = 1-2 fields of view per repeat, two biological repeats)" in drawn
    first = drawn.split("(B) ")[0]
    assert first.count("<circle") == 7 and "mean of 2 images: 200" in first
    assert all(f"({letter}) " in drawn for letter in "ABCDEFG")
    how, legend = drawn.split("</details>")[0].split("For a figure legend")
    assert "No statistical test" in how and "No statistical test" not in legend


def test_the_numbers_of_the_axis_have_room(page):
    drawn = drawn_of(page({"A": {"r1": [(4_000_000, 5_000_000)], "r2": [(4_100_000, 5_000_000)]}}))
    at = re.search(r'x="([\d.]+)"[^>]*text-anchor="end">4,000,000<', drawn)
    assert float(at[1]) >= 62


def test_a_repeat_named_by_a_check_is_marked_in_colour_and_with_a_sign(page):
    values = {c: {"r1": [(100, 900)], "r2": [(100, 300)], "r3": [(100, 800)]} for c in "AB"}
    drawn = drawn_of(page(values))
    middle, brightest = re.split(r"\([A-G]\) ", drawn)[1:3]
    assert "hot" not in middle and brightest.count('class="hot') == 2 == brightest.count("⚠")


def test_many_conditions_show_those_whose_repeats_differ_most(page):
    values = {
        f"condition {i:02d}": {"r1": [(100, 900)], "r2": [(100 + 2 * i, 900)]} for i in range(40)
    }
    inputs = page(values)
    drawn = drawn_of(inputs)
    shown = int(re.search(r"(\d+) of 40 conditions are drawn", drawn)[1])
    rows = images_of(drawn)
    assert 1 < shown < 40 and len(rows) == 2 * shown  # the data are of the conditions drawn
    assert "condition 39" in {r["condition"] for r in rows}
    assert "condition 00" not in {r["condition"] for r in rows}


def test_the_file_of_every_value_is_named_only_when_the_run_has_it(page):
    values = {
        f"condition {i:02d}": {"r1": [(100, 900)], "r2": [(100 + 2 * i, 900)]} for i in range(40)
    }
    inputs = page(values)
    assert "this figure. The values of every image are in image_qc.csv" in drawn_of(inputs)
    stacks = drawn_of(replace(inputs, manifest=replace(inputs.manifest, image_qc=None)))
    assert "40 conditions are drawn" in stacks and "image_qc.csv" not in stacks


@pytest.mark.parametrize(
    ("ratio", "said"),
    [(0.16, "6.2-fold lower"), (3.0, "3.0-fold higher"), (250, "250-fold higher"),
     (1.01, "under 1.05-fold")],
)  # fmt: skip
def test_the_largest_difference_is_said_as_fold_higher_or_lower(ratio, said):
    assert _in_words(ratio) == said


def test_more_conditions_are_drawn_where_the_page_has_room(page):
    values = {
        f"condition {i:02d}": {"r1": [(100, 900)], "r2": [(100 + 2 * i, 900)]} for i in range(40)
    }
    inputs, sizes, shown = page(values), [], []
    for room in (0, 12_000, 10**7):
        figures = Figures([], 10_000, [], 300, room=room)
        drawn = strips.repeat_strips(inputs, figures)
        said = re.search(r"(\d+) of 40 conditions are drawn", drawn)
        assert figures.lacking == bool(said)
        shown.append(int(said[1]) if said else 40)
        sizes.append(len(drawn))
        assert len(images_of(drawn)) == 2 * shown[-1]
    assert shown[0] < shown[1] < shown[2] == 40 and sizes[1] - sizes[0] <= 12_000


def test_many_images_are_thinned_and_the_page_says_so(page):
    values = {"A": {r: [(100 + i, 900) for i in range(150)] for r in ("r1", "r2")}}
    drawn = drawn_of(page(values))
    assert drawn.split("(B) ")[0].count("<circle") <= strips.MOST
    assert "points are drawn, chosen evenly" in drawn and "mean of 150 images" in drawn
