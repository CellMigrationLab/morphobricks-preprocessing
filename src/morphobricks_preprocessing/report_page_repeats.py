"""The report page's account of how far biological repeats differ (design ``html-report.md``).

From normalization's own comparisons (``compare_repeats``, one per condition, channel and
measurement): a table of them all, and one sentence per channel and measurement saying in how
many conditions a difference was named and whether the same repeat is the dimmest each time.
Pure: nothing is measured here, and which repeat is unusual is never said.
"""

from __future__ import annotations

from collections.abc import Sequence

from morphobricks_normalization.repeat_comparison import RepeatComparison

from .intensity import IntensityReport
from .report_kit import esc, table_html
from .report_page_model import PageInputs
from .validation import plural

MEDIAN = "median"
HIGH = "p_high"


def measure_name(intensity: IntensityReport, statistic: str) -> str:
    """Return a measurement's name: ``median`` or ``99.8th percentile``."""
    return "median" if statistic == MEDIAN else f"{intensity.high_percentile:g}th percentile"


def named_repeats(intensity: IntensityReport, channel: str, statistic: str) -> set[tuple[str, str]]:
    """Return the ``(condition, repeat)`` pairs named as different in one measurement."""
    return {
        (c.condition, repeat)
        for c in intensity.comparisons
        if c.channel == channel and c.statistic == statistic and intensity.is_named(c)
        for repeat in (c.lowest, c.highest)
        if repeat is not None
    }


def _by_measurement(intensity: IntensityReport) -> dict[tuple[str, str], list[RepeatComparison]]:
    """Return the comparisons with a ratio by ``(channel, statistic)``, one per condition."""
    groups: dict[tuple[str, str], list[RepeatComparison]] = {}
    for found in intensity.comparisons:
        if found.fold is not None:
            groups.setdefault((found.channel, found.statistic), []).append(found)
    return groups


def shared_differences(inputs: PageInputs, intensity: IntensityReport) -> list[str]:
    """Return one sentence per channel and measurement with a named difference.

    Repeats are named by their declared ID, so the same day is recognised in every condition. A
    difference found in one condition only, or not always with the same repeat, says so by its
    counts; no cause is named as certain.
    """
    lines = []
    for (channel, statistic), compared in _by_measurement(intensity).items():
        named = [c for c in compared if intensity.is_named(c)]
        if named:
            lines.append(
                f"{channel}, {measure_name(intensity, statistic)}: "
                + _difference(inputs, named, len(compared))
            )
    return lines


def found_everywhere(inputs: PageInputs, intensity: IntensityReport) -> list[str]:
    """Return ``channel (repeat)`` where that repeat is the dimmest, and named, in every condition.

    Only with two or more conditions compared: one condition shows nothing shared.
    """
    shared = {}
    for (channel, _), compared in _by_measurement(intensity).items():
        dimmest = {inputs.repeat(c.condition, c.lowest) for c in compared if c.lowest is not None}
        if len(compared) > 1 and len(dimmest) == 1 and all(map(intensity.is_named, compared)):
            shared[f"{channel} ({next(iter(dimmest))} the dimmest)"] = None
    return list(shared)


def _difference(inputs: PageInputs, named: Sequence[RepeatComparison], compared: int) -> str:
    """Return how far the repeats differ, in how many conditions, and which repeat is dimmest."""
    folds = sorted(c.fold for c in named if c.fold is not None)
    low, high = f"{folds[0]:.3g}", f"{folds[-1]:.3g}"
    size = f"{low}-fold" if low == high else f"{low} to {high}-fold"
    text = f"{size} in {len(named)} of {plural(compared, 'condition')} compared"
    dimmest = {inputs.repeat(c.condition, c.lowest) for c in named if c.lowest is not None}
    if len(named) == 1:
        return f"{text} ({named[0].condition}; {next(iter(dimmest))} is the dimmest)."
    if len(dimmest) == 1:
        text += f"; {next(iter(dimmest))} is the dimmest in each"
        if len(named) == compared:
            text += (
                ". The same repeat differs in every condition, so look first at what those "
                "images share: the day, the staining or the microscope settings"
            )
    return f"{text}."


def comparisons_table(inputs: PageInputs, intensity: IntensityReport) -> str:
    """Return the table of every comparison with a ratio, the largest first."""
    found = [c for c in intensity.comparisons if c.fold is not None]
    found.sort(key=lambda c: (-(c.fold or 0), c.condition, c.channel, c.statistic))
    rows = [
        (
            c.condition,
            c.channel,
            measure_name(intensity, c.statistic),
            f"{c.fold:.3g}",
            _repeat_value(inputs, c, c.lowest),
            _repeat_value(inputs, c, c.highest),
            "yes" if intensity.is_named(c) else "",
        )
        for c in found
    ]
    if not rows:
        return ""
    headers = ("condition", "channel", "measurement", "fold", "dimmest", "brightest", "named")
    return "<h3>Every comparison</h3>" + table_html(headers, rows, numeric=(3,))


def _repeat_value(inputs: PageInputs, found: RepeatComparison, repeat: str | None) -> str:
    """Return ``repeat (value)`` with the repeat's declared ID."""
    if repeat is None:
        return ""
    value = found.values[repeat]
    shown = f"{value:.0f}" if 1e4 <= value < 1e7 else f"{value:.4g}"
    return f"{inputs.repeat(found.condition, repeat)} ({shown})"


def differences_html(inputs: PageInputs, intensity: IntensityReport) -> str:
    """Return the sentences of :func:`shared_differences` as a list; empty without any."""
    lines = shared_differences(inputs, intensity)
    return "<ul>" + "".join(f"<li>{esc(line)}</li>" for line in lines) + "</ul>" if lines else ""


__all__ = [
    "HIGH",
    "MEDIAN",
    "comparisons_table",
    "differences_html",
    "found_everywhere",
    "measure_name",
    "named_repeats",
    "shared_differences",
]
