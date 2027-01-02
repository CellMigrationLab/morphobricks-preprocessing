"""Brightness in the order of imaging, from the times in the files (made-up values)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing.metadata import inspect_tiff
from morphobricks_preprocessing.report_page_card import answer_lines
from morphobricks_preprocessing.report_page_front import unseen
from morphobricks_preprocessing.report_page_order import FEWEST, in_order, order_card
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, row_of, with_findings


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("order"), axes="YX", shape=(32, 32))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def plate(inputs, values, timed=True):
    """One repeat of two conditions, its images taken one a minute in the order of ``values``."""
    half, start = len(values) // 2, datetime(2026, 1, 1, 9)
    found = intensity(
        {
            "a": {"rep1": [(5, v) for v in values[:half]]},
            "b": {"rep1": [(5, v) for v in values[half:]]},
        }
    )
    base = inputs.manifest.files[0]
    files = [
        replace(
            base,
            relative_path=s.source_relative_path,
            labels=(s.condition, "rep1", "single"),
            channel_ids=("DNA",),
        )
        for s in found.summaries
    ]
    ordered = [s.source_relative_path for c in "ab" for s in found.summaries if s.condition == c]
    times = {p: (start + timedelta(minutes=i)).isoformat() for i, p in enumerate(ordered)}
    page = with_findings(inputs, found)
    report = {**page.run_report, "acquisition_times": times} if timed else page.run_report
    return replace(page, manifest=replace(page.manifest, files=tuple(files)), run_report=report)


def test_a_brightness_that_falls_with_the_order_is_named(inputs):
    noise = np.random.default_rng(1).normal(1, 0.1, 40)
    even, falling = 1000 * noise, 1000 * noise * np.linspace(1, 0.4, 40)
    assert order_card(plate(inputs, even)) == []
    page = plate(inputs, falling)
    (card,) = order_card(page)
    assert card.title == "The brightness follows the order of imaging: DNA, in rep1"
    assert card.about.code == "brightness_follows_order" and len(card.about.images) == 40
    assert "dimmer" in card.body and "2026-01-01 09:00:00" in card.body
    assert "follows the order of imaging" in " ".join(answer_lines(row_of(page, "alike")))


def test_one_dark_end_that_is_no_trend_and_few_images_are_not_named(inputs):
    jumps = np.tile([200.0, 3000.0], 20)
    assert order_card(plate(inputs, jumps)) == []
    few = plate(inputs, np.linspace(3000, 500, FEWEST - 2))
    assert in_order(few) == order_card(few) == []


def test_without_times_the_page_says_that_it_was_not_checked(inputs):
    page = plate(inputs, np.linspace(3000, 500, 40), timed=False)
    assert order_card(page) == []
    assert any("order the images were taken" in line for line in unseen(page))
    assert not any("order" in line for line in unseen(plate(inputs, np.full(40, 500.0))))


@pytest.mark.parametrize(
    ("given", "read"),
    [
        ("2026:03:04 05:06:07", "2026-03-04T05:06:07"),
        ("2026-03-04T05:06:07.5Z", "2026-03-04T05:06:07.500000"),
        ("yesterday", None),
        (None, None),
    ],
)
def test_the_time_of_a_plain_tiff_is_read_from_its_header(tmp_path, given, read):
    path = tmp_path / "a.tif"
    tags = [] if given is None else [(306, "s", 0, given, True)]
    tifffile.imwrite(path, np.zeros((8, 8), np.uint16), extratags=tags)
    assert inspect_tiff(path).acquired == read


def test_the_acquisition_date_of_ome_comes_before_the_date_of_the_file(tmp_path):
    path = tmp_path / "a.ome.tif"
    tifffile.imwrite(path, np.zeros((8, 8), np.uint16), datetime=datetime(2030, 1, 1))
    assert inspect_tiff(path).acquired == "2030-01-01T00:00:00"
    metadata = {"axes": "YX", "AcquisitionDate": "2026-03-04T05:06:07"}
    tifffile.imwrite(path, np.zeros((8, 8), np.uint16), ome=True, metadata=metadata)
    text = tifffile.tiffcomment(path)
    if "AcquisitionDate" not in text:
        date = "<AcquisitionDate>2026-03-04T05:06:07</AcquisitionDate>"
        text = text.replace("<Pixels", f"{date}<Pixels")
        tifffile.tiffcomment(path, text)
    assert inspect_tiff(path).acquired == "2026-03-04T05:06:07"


def test_one_time_for_many_images_gives_no_order(inputs):
    page = plate(inputs, np.linspace(3000, 500, 40))
    days = {p: when[:10] for p, when in page.run_report["acquisition_times"].items()}
    days[next(iter(days))] = "2025-12-31"
    report = {**page.run_report, "acquisition_times": days}
    assert in_order(replace(page, run_report=report)) == []
