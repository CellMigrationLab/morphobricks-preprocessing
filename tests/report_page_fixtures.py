"""Checks with chosen values, and one card of the to-do list, for the report page's tests."""

from __future__ import annotations

import csv
import html
import re
from dataclasses import replace

from morphobricks_normalization.summaries import ImageSummary

from morphobricks_preprocessing.image_unlike import with_unlike
from morphobricks_preprocessing.intensity import IntensityCheckSettings, summaries_report
from morphobricks_preprocessing.report_page import render_report
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_card import section_html
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_sections import drawn, in_order, rows_of


def intensity(values, channels=("DNA",), **settings):
    """Checks of ``{condition: {repeat: [(median, high), ...]}}``, the same in every channel."""
    n = len(channels)
    summaries = [
        ImageSummary(
            f"{condition}/{repeat}/{i:02d}.tif", condition, repeat, "single", "uint16",
            (1.0, 99.8), channels, (float(median),) * n, (1.0,) * n, (float(high),) * n,
            (0.0,) * n, (True,) * n,
        )
        for condition, repeats in values.items()
        for repeat, images in repeats.items()
        for i, (median, high) in enumerate(images)
    ]  # fmt: skip
    return with_unlike(summaries_report(summaries, IntensityCheckSettings(**settings)), ())


def render_page(inputs, outputs):
    """The page's text alone, without the findings recorded beside it."""
    return render_report(inputs, outputs).page


def row_of(inputs, key, figures=None):
    """One section of the page, drawn; None where the page does not have it."""
    rows = [r for r in rows_of(inputs) if r.section.key == key]
    return next(iter(drawn(rows, inputs, figures or Figures([], 10_000, []))), None)


def section_of(inputs, key, figures=None):
    """The markup of one section of the page."""
    return section_html(row_of(inputs, key, figures), in_order(actions(inputs)))


def with_findings(inputs, found, identity=None):
    return replace(inputs, findings=replace(inputs.findings, intensity=found, identity=identity))


def figure_rows(drawn):
    """The saved values of each figure of ``drawn`` that is an SVG: one dict for each line."""
    saved = re.findall(r'data-csv="([^"]*)"', drawn)
    return [list(csv.DictReader(html.unescape(text).splitlines())) for text in saved]


DIM_DAY = {c: {"day1": [(100, 900)], "day2": [(100, 300)], "day3": [(100, 800)]} for c in "AB"}
SPREAD = [(100 + i, 500 + 3 * i) for i in range(10)]
ODD = {"A": {"day1": [*SPREAD, (100, 2000), (100, 9000), (20, 500)]}}


def card(inputs, start):
    (found,) = [a for a in actions(inputs) if a.title.startswith(start)]
    return found
