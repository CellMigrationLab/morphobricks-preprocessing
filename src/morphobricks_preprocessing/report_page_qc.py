"""How the HTML report presents each image QC metric (design ``html-report.md`` section 6).

A presentation registry only: the metrics, their definitions and ``image_qc.csv`` are
:mod:`.image_qc` and contract §19's, and nothing here computes, thresholds or ranks a value.
Each entry names the metric and says what it measures, what it does not, and its range; its words
are in ``report_text/qc.toml``. A metric
recorded in a table but unknown here is still shown, under its identifier, with "no description
yet" (:func:`metric_info`), so a metric never disappears from the page.
"""

from __future__ import annotations

from dataclasses import dataclass

from ._report_text import texts
from .image_qc import METRICS, TILE_GRID

say = texts("qc")


@dataclass(frozen=True)
class MetricInfo:
    """How the page presents one recorded QC metric.

    Attributes
    ----------
    metric
        The column of ``image_qc.csv``.
    name
        Its name on the page.
    definition
        What it measures, in plain words (contract §19 is exact).
    value_range
        Its unit or range.
    limits
        What it does not measure, and what changes it besides the image's look.
    """

    metric: str
    name: str
    definition: str
    value_range: str
    limits: str


SHARPNESS = tuple(
    metric
    for metric in METRICS
    if metric.startswith(("tenengrad", "laplacian", "local_focus", "correlation_"))
    or metric in ("normalized_variance", "tile_mean_cv")
)
"""The measures shown in the section on focus."""


def _info(metric: str) -> MetricInfo:
    """Return the entry of ``metric``: ``correlation_4`` is the correlation at 4 pixels."""
    name, _, lag = metric.rpartition("_")
    text = (
        say("correlation", lag=lag)
        if name == "correlation"
        else say(metric, grid=TILE_GRID, tiles=TILE_GRID**2)
    )
    return MetricInfo(metric, **text)


QC_METRICS = {metric: _info(metric) for metric in METRICS}


def metric_info(metric: str) -> MetricInfo:
    """Return the entry of ``metric``; a metric without one under its identifier."""
    found = QC_METRICS.get(metric)
    if found is not None:
        return found
    return MetricInfo(metric, metric, **say("no_entry"))


__all__ = ["QC_METRICS", "SHARPNESS", "MetricInfo", "metric_info"]
