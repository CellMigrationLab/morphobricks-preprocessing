"""Every section of the report page: a question, a short answer, what shows it, how to read it."""

import gc
import weakref
from dataclasses import replace

import pytest

from morphobricks_preprocessing.report_kit import reading_html, table_html
from morphobricks_preprocessing.report_page import _overviews, _sections, render_report
from morphobricks_preprocessing.report_page_data import csv_link
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_pooled import conditions_overview
from morphobricks_preprocessing.report_page_sections import data_section
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_summary import experiment_card
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import ODD, intensity, with_findings


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("frame"), axes="CYX", shape=(2, 32, 32))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def test_every_section_is_a_question_with_an_answer_and_how_to_read_it(inputs):
    sections = _sections(inputs, (), Figures([], 1000, []))
    for section in sections:
        assert "?" in section.title and section.headline, section.key
        assert section.content.startswith('<p class="answer">'), section.key
        assert section.key == "limits" or "How to read this" in section.content
    shown = _overviews(inputs, sections, ())
    assert shown
    for overview in shown:
        assert overview.title.endswith("?") and overview.answer, overview.key
        assert '</h2><p class="answer">' in overview.card, overview.key


def test_what_is_assumed_is_said_only_where_something_is():
    assert "and what it assumes" in reading_html("How.", "most images are good.")
    assert "assume" not in reading_html("How.") and reading_html("") == ""


def test_a_table_has_no_blank_cell_and_wide_columns_only_for_long_texts():
    shown = table_html(("a", "b"), [("", "word " * 20)])
    assert "<td>none</td>" in shown and shown.count('class="long"') == 2


def test_a_long_table_is_folded_whole_and_its_line_names_what_is_inside():
    rows = [(f"row {n}", "b") for n in range(30)]
    above, _, inside = table_html(("image", "why"), rows).partition("<details><summary>")
    assert above == "" and inside.startswith("Show the table: 30 rows, with image, why</summary>")
    assert all(name in inside for name, _ in rows)
    named = table_html(("image", "why"), rows[:2], fold="Both images")
    assert named.startswith("<details><summary>Both images</summary>")


def test_a_page_links_only_to_the_tables_its_run_wrote(inputs):
    assert 'href="image_qc.csv" download>Data (CSV)</a>' in csv_link(inputs, "image_qc.csv")
    assert csv_link(replace(inputs, records_used=()), "image_qc.csv") == ""


def test_a_warning_of_an_image_is_listed_once_and_counted_where_it_is_not(inputs):
    found = intensity(ODD)
    warned = [i for i in found.warnings if i.code == "image_intensity_outlier"]
    issue = {"code": "image_intensity_outlier", "severity": "warning", "paths": ["p.tif"]}
    issues = [{**issue, "message": i.message, "action": ""} for i in warned]
    page = replace(with_findings(inputs, found), run_report={"issues": issues})
    section = data_section(page)
    assert warned and not any(i.message in section.body for i in warned)
    assert "listed further down" in section.body
    assert f"{len(warned)} warning" in section.headline


def test_no_repeat_is_named_where_nobody_described_them(inputs):
    files = tuple(
        replace(f, labels=(f.labels[0], "single", "single")) for f in inputs.manifest.files
    )
    alone = replace(inputs, manifest=replace(inputs.manifest, files=files), description=None)
    shown = conditions_overview(alone, Figures([], 1000, []))
    assert "all images of one condition (the repeats are not described)" in shown
    assert "one biological repeat" not in shown and "not described</td>" in shown


def test_nothing_to_look_at_is_no_all_clear_where_checks_were_not_made(inputs):
    assert "but some checks were not made" in experiment_card(inputs, ())


def test_a_page_is_not_kept_once_it_is_written(inputs):
    made = [render_report(replace(inputs, written_by=f"version {i}"), ()) for i in range(2)]
    kept = [weakref.ref(report) for report in made]
    assert made[0].page != made[1].page
    del made
    gc.collect()
    assert [ref() for ref in kept] == [None, None]
