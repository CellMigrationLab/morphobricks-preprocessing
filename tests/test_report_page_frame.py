"""Every section of the report page: a question, a short answer, what shows it, how to read it."""

import gc
import re
import tomllib
import weakref
from dataclasses import replace
from pathlib import Path

import pytest

from morphobricks_preprocessing import report_page
from morphobricks_preprocessing.report_kit import esc, table_html
from morphobricks_preprocessing.report_page import render_report
from morphobricks_preprocessing.report_page_card import first_part
from morphobricks_preprocessing.report_page_data import csv_link
from morphobricks_preprocessing.report_page_model import About, Action, Coverage
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_pooled import conditions_overview
from morphobricks_preprocessing.report_page_sections import (
    HOME,
    SECTIONS,
    mark,
    rows_of,
    words,
)
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import ODD, intensity, render_page, row_of, section_of, with_findings


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("frame"), axes="CYX", shape=(2, 32, 32))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def test_the_page_has_its_questions_in_the_order_of_the_table_and_each_assumption(inputs):
    page = render_page(inputs, ())
    rows = [r for r in rows_of(inputs) if r.shown]
    places = [page.index(f'<section class="card" id="{r.section.key}"') for r in rows]
    assert places == sorted(places) and len(SECTIONS) == 19
    for row in rows:
        title = words(row.section)["title"]
        assert title.endswith("?") and page.count(f"<h2>{title}") == 1
        assert f'href="#{row.section.key}"' in page  # the side menu
        assumes = words(row.section).get("assumes")
        assert (assumes is None) is (row.section.key in ("first", "unchecked", "files"))
        made = row.coverage is None or row.coverage.done or row.coverage.partly or row.warned
        for part, text in (assumes if isinstance(assumes, dict) else {"": assumes or ""}).items():
            kept = not part or row.warned or not row.coverage or part in (row.coverage.parts or ())
            assert not text or page.count(esc(text)) == bool(made and kept)  # of no other check
    for row in rows_of(inputs):
        assert row.shown or words(row.section)["absent"] in page


def test_every_finding_has_one_section():
    """Of the run's warnings and of the page's own findings; none falls back on another section."""
    each = [code for section in SECTIONS for code in section.codes]
    assert len(each) == len(set(each)) == len(HOME)
    warnings = Path(report_page.__file__).parent / "report_text" / "warnings.toml"
    told = tomllib.loads(warnings.read_text(encoding="utf-8"))
    codes = {code for code, words_of in told.items() if isinstance(words_of, dict)}
    assert codes and codes <= set(HOME)
    named = set()
    for path in Path(report_page.__file__).parent.glob("report_page*.py"):
        named |= set(re.findall(r'About\(\s*"(\w+)"', path.read_text(encoding="utf-8")))
    assert named and named <= set(HOME)


@pytest.mark.parametrize(
    ("found", "done", "total", "expected"),
    [
        (1, 0, 4, "check"),  # a warning wins
        (1, 4, 4, "check"),
        (0, 4, 4, "ok"),
        (0, 3, 4, "partial"),
        (0, 0, 4, "none"),
        (0, 0, 0, ""),
    ],
)
def test_the_mark_is_a_tick_only_where_every_image_was_looked_at(found, done, total, expected):
    assert mark(found, Coverage(done, total)) == expected
    assert mark(found, None) == ("check" if found else "")


def test_a_note_changes_no_mark_and_a_serious_finding_comes_first(inputs):
    issue = {"severity": "warning", "message": "M.", "paths": ["a"], "action": "A."}
    page = replace(inputs, run_report={"issues": [{**issue, "code": "empty_folder"}]})
    row = row_of(page, "read")
    assert (row.mark, len(row.warned), len(row.noted)) == ("ok", 0, 1)
    assert "Also noted" in section_of(page, "read")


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
    shown = render_page(page, ())
    assert warned and not any(i.message in shown for i in warned)
    assert len(row_of(page, "unlike").warned) == 1 and not row_of(page, "read").warned


def test_no_repeat_is_named_where_nobody_described_them(inputs):
    files = tuple(
        replace(f, labels=(f.labels[0], "single", "single")) for f in inputs.manifest.files
    )
    alone = replace(inputs, manifest=replace(inputs.manifest, files=files), description=None)
    shown = conditions_overview(alone, Figures([], 1000, []))
    assert "all images of one condition (the repeats are not described)" in shown
    assert "one biological repeat" not in shown and "not described</td>" in shown


def test_nothing_to_look_at_is_no_all_clear_where_checks_were_not_made(inputs):
    (body, _) = first_part([replace(r, warned=()) for r in rows_of(inputs)], True, 4)
    assert "This says nothing about what was not checked." in body
    assert "Not assessed:" in body


def test_the_first_list_counts_what_is_not_named_and_says_when_all_can_mislead(inputs):
    files = tuple(f.relative_path for f in inputs.manifest.files)
    rows, about = rows_of(inputs), About("x", images=(files[0],))
    named = Action("a.tif is unlike the others", "", (), about)
    counted = Action("Images differ", "", (), replace(about, images=files[:2]))

    def told(*found):
        warned = tuple(enumerate(found, 1))
        return first_part([replace(rows[0], warned=warned)], True, 4, inputs=inputs)[0]

    assert "each of these can look like" in told(named, counted)
    assert "1 of these can look like" in told(named, replace(counted, compare=False))
    assert told(named, counted).count('class="note"') == 2
    assert "1 of 4 images" in told(named) and "2 of 4 images" in told(counted)


def test_a_page_is_not_kept_once_it_is_written(inputs):
    made = [render_report(replace(inputs, written_by=f"version {i}"), ()) for i in range(2)]
    kept = [weakref.ref(report) for report in made]
    assert made[0].page != made[1].page
    del made
    gc.collect()
    assert [ref() for ref in kept] == [None, None]
