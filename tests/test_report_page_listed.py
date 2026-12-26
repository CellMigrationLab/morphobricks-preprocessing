"""Only differences of 2-fold or more between images are listed; the others are counted."""

from dataclasses import replace
from types import SimpleNamespace as Fake

import pytest

from morphobricks_preprocessing.notebook_report_link import warnings_summary
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.report_page_findings import standing_out
from morphobricks_preprocessing.report_page_listed import (
    listed,
    listed_findings,
    listed_issues,
    smaller_text,
)
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, render_page

SAME = [(1000 + i, 5000 + i) for i in range(12)]


def _found(*odd):
    return intensity({"A": {"day1": [*SAME, *odd]}})


def _paths(report):
    return [i.path[-6:-4] for i in standing_out(report)]


def test_a_difference_is_listed_from_two_fold_either_way():
    # The middle of the others is about 1006: 2.1-fold, 1.9-fold, then the same downwards.
    found = _found((2120, 5005), (1910, 5005), (479, 5005), (530, 5005))
    assert sorted(_paths(found)) == ["12", "13", "14", "15"]
    shown, smaller = listed(found)
    assert sorted(_paths(shown)) == ["12", "14"]
    assert smaller == ("A/day1/13.tif", "A/day1/15.tif")
    assert found.issues != shown.issues and shown.summaries == found.summaries


def test_a_difference_a_saturated_value_hides_is_listed_from_one_and_a_half_fold():
    others = [(1000, v) for v in (34000, 34100, 34200, 34300, 34400)]
    shown, smaller = listed(intensity({"A": {"day1": [*others, (1000, 65535)]}}))
    assert _paths(shown) == ["05"] and smaller == ()  # 1.9-fold at least: it can be 2-fold
    shown, smaller = listed(intensity({"A": {"day1": [*others, (1000, 65000)]}}))
    assert _paths(shown) == [] and len(smaller) == 1  # not saturated: 1.9-fold it is


def test_the_limit_is_the_runs_setting():
    found = _found((2500, 5005), (3500, 5005))
    assert len(listed(found)[1]) == 0
    limits = ReportLimits(image_fold_limit=3)
    shown, smaller = listed(replace(found, limits=limits))
    assert _paths(shown) == ["13"] and "less than 3-fold" in smaller_text(smaller, limits)


def test_an_empty_image_is_listed_and_two_values_near_zero_are_not():
    empty, small = listed(_found((0, 0)))
    assert _paths(empty) == ["12"] and small == ()
    dim = intensity({"A": {"day1": [(1 + i % 2, 900 + i) for i in range(12)] + [(9, 905)]}})
    assert standing_out(dim)[0].near_zero  # 9 grey levels against 1.5 is no "6-fold"
    shown, small = listed(dim)
    assert standing_out(shown) == [] and small == ("A/day1/12.tif",)


def test_other_checks_are_kept_whatever_their_size():
    found = _found((1100, 5005))
    other = replace(found.issues[0], code="saturated_image")
    shown, smaller = listed(replace(found, issues=(*found.issues, other)))
    assert smaller == ("A/day1/12.tif",) and [i.code for i in shown.warnings] == ["saturated_image"]
    rows = [
        {"code": "image_intensity_outlier", "paths": ["A/day1/12.tif"]},
        {"code": "image_intensity_outlier", "paths": ["A/day1/13.tif"]},
        {"code": "saturated_image", "paths": ["A/day1/12.tif"]},
        {"code": "image_intensity_outlier"},
    ]
    assert listed_issues(rows, smaller) == rows[1:]


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("listed"), axes="CYX", shape=(2, 64, 64))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def test_the_page_says_how_many_are_not_listed_and_where_they_are(inputs):
    found = _found((1100, 5005))
    issues = [
        {"code": i.code, "severity": "warning", "message": i.message, "paths": list(i.items)}
        for i in found.warnings
    ]
    given = replace(
        inputs,
        findings=listed_findings(replace(inputs.findings, intensity=found)),
        run_report={**(inputs.run_report or {}), "issues": issues},
    )
    page = render_page(given, ())
    line = "1 image differs less than 2-fold from the others of the same repeat"
    assert line in page and "discovery_report.txt" in page
    assert "no image flagged" in page and "stands out" not in page
    assert "Each warning is in a card above" not in page
    assert "no warning recorded, besides small differences in 1 image." in page
    assert "robust deviations from 1" not in page  # its message is in the text file only


def test_the_notebook_lists_the_same_images():
    found = _found((2120, 5005), (1910, 5005))
    shown = warnings_summary(Fake(intensity=found, channel_identity=None))
    assert "A/day1/12.tif" in shown and "A/day1/13.tif" not in shown
    assert "1 image differs less than 2-fold" in shown
