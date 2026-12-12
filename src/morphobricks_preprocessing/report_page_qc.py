"""How the HTML report presents each image QC metric (design ``html-report.md`` section 6).

A presentation registry only: the metrics, their definitions and ``image_qc.csv`` are
:mod:`.image_qc` and contract §19's, and nothing here computes, thresholds or ranks a value.
Each entry names the metric, says what it measures and what it does not, its range, how the
page draws it and how a blank value is shown. A metric recorded in a table but missing here is
still shown, under its identifier, with "no description yet" (:func:`metric_info`), so a future
metric never disappears from the page; a test fails for every metric of
:data:`.image_qc.METRICS` without an entry.
"""

from __future__ import annotations

from dataclasses import dataclass

STRIP = "strip"
"""Presentation: one point per channel plane, grouped by condition and biological repeat."""
BLANK_TEXT = "blank, never zero: the table records why"
"""How a blank value is shown: counted with its recorded reasons, never plotted as 0."""

OFFSET = (
    "Divided by the plane's mean or its square: a background offset or pedestal changes it, "
    "so compare it only between images with the same offset (same camera and settings)."
)
BLOCKS = (
    "Planes read in blocks leave out the pixel pairs that cross a block edge; compare it only "
    "between planes read the same way."
)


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
    presentation
        How it is drawn (:data:`STRIP`).
    log_scale
        True to draw it on a log axis (positive ratios spanning orders of magnitude).
    """

    metric: str
    name: str
    definition: str
    value_range: str
    limits: str
    presentation: str = STRIP
    log_scale: bool = False

    @property
    def missing(self) -> str:
        """How a blank value is shown."""
        return BLANK_TEXT


def _correlation(lag: int) -> MetricInfo:
    """Return the entry of the neighbour correlation at ``lag`` pixels."""
    return MetricInfo(
        f"correlation_{lag}",
        f"Neighbour correlation at {lag} px",
        f"Pearson correlation of each pixel with the pixel {lag} to the right and {lag} below "
        "(the mean of the two directions).",
        "-1 to 1",
        "Near 0 for an empty field of camera noise, high for fields with structure; optics "
        "and binning can correlate noise, so read it as a flag, not a verdict. Not "
        "CellProfiler's texture correlation. " + BLOCKS,
    )


QC_METRICS = {
    info.metric: info
    for info in (
        MetricInfo(
            "otsu_threshold",
            "Otsu threshold",
            "The two-class Otsu threshold of the plane's histogram.",
            "in the image's intensity units",
            "Two-class Otsu always splits, also a histogram with one mode.",
        ),
        MetricInfo(
            "otsu_separation",
            "Otsu separation",
            "Between-class variance at the Otsu threshold over the total variance.",
            "0 to 1",
            "How two-class the histogram is, not evidence that the image contains cells: an "
            "empty noisy field and a dense field can both read about 0.64.",
        ),
        MetricInfo(
            "foreground_fraction",
            "Share above the Otsu threshold",
            "Share of the finite pixels above the Otsu threshold.",
            "0 to 1",
            "Not cell coverage: on unimodal noise it is about 0.5.",
        ),
        MetricInfo(
            "entropy",
            "Entropy",
            "Shannon entropy of the histogram regrouped into 64 bins over the plane's own range.",
            "0 to 6 bits",
            "Relative to the plane's own minimum and maximum, so one bright pixel changes it.",
        ),
        MetricInfo(
            "normalized_variance",
            "Normalised variance",
            "Variance over the squared mean (the squared coefficient of variation).",
            "0 or more",
            OFFSET,
            log_scale=True,
        ),
        MetricInfo(
            "tenengrad",
            "Tenengrad (central differences)",
            "Mean squared central difference in X and Y over the squared mean.",
            "0 or more",
            "Descriptive: structure, background, acquisition and block-wise reading change it, "
            "not focus alone; not the Sobel Tenengrad. " + OFFSET + " " + BLOCKS,
            log_scale=True,
        ),
        MetricInfo(
            "laplacian_variance",
            "Variance of the Laplacian",
            "Variance of the 4-neighbour Laplacian over the squared mean.",
            "0 or more",
            "Descriptive: structure, background, acquisition and block-wise reading change it, "
            "not focus alone. " + OFFSET + " " + BLOCKS,
            log_scale=True,
        ),
        _correlation(1),
        _correlation(4),
        _correlation(16),
        MetricInfo(
            "local_focus_median",
            "Local variance, median tile",
            "Median over an 8 x 8 grid of tiles of each tile's variance over the squared mean.",
            "0 or more",
            "Descriptive, best read on dense fields. " + OFFSET,
            log_scale=True,
        ),
        MetricInfo(
            "local_focus_p10",
            "Local variance, 10th percentile tile",
            "10th percentile over the 64 tiles of each tile's variance over the squared mean.",
            "0 or more",
            "Sensitive to content coverage, especially in sparse fields: it falls with the "
            "share of empty tiles as well as with blur, so it is not a direct measure of blur. "
            + OFFSET,
            log_scale=True,
        ),
        MetricInfo(
            "tile_mean_cv",
            "Unevenness of tile means",
            "Standard deviation of the 64 tile means over their mean.",
            "0 or more",
            "Uneven content or illumination, not illumination alone. " + OFFSET,
        ),
    )
}


def metric_info(metric: str) -> MetricInfo:
    """Return the entry of ``metric``; a metric without one under its identifier."""
    found = QC_METRICS.get(metric)
    if found is not None:
        return found
    return MetricInfo(metric, metric, "No description yet.", "not described", "Not described yet.")


__all__ = ["BLANK_TEXT", "QC_METRICS", "STRIP", "MetricInfo", "metric_info"]
