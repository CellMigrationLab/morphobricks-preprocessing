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


def by_measurement(intensity: IntensityReport) -> dict[tuple[str, str], list[RepeatComparison]]:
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
    for (channel, statistic), compared in by_measurement(intensity).items():
        named = [c for c in compared if intensity.is_named(c)]
        if named:
            lines.append(
                f"{channel}, {measure_name(intensity, statistic)}: "
                + _difference(inputs, named, len(compared), intensity.settings.repeat_fold_limit)
            )
    return lines


def dimmest_repeat(inputs: PageInputs, compared: Sequence[RepeatComparison]) -> str | None:
    """Return the repeat that is the dimmest in every one of ``compared``, by its declared ID.

    None when it is not always the same one, or when two repeats are equally dim.
    """
    found = set()
    for comparison in compared:
        least = min(comparison.values.values())
        equal = [repeat for repeat, value in comparison.values.items() if value == least]
        if len(equal) != 1:
            return None
        found.add(inputs.repeat(comparison.condition, equal[0]))
    return found.pop() if len(found) == 1 else None


def found_everywhere(inputs: PageInputs, intensity: IntensityReport) -> list[str]:
    """Return ``channel (repeat)`` where a difference is named in every condition compared.

    Only where the same repeat is the dimmest in each, and with two or more conditions
    compared: one condition shows nothing shared.
    """
    shared = {}
    for (channel, _), compared in by_measurement(intensity).items():
        dimmest = dimmest_repeat(inputs, compared)
        if len(compared) > 1 and dimmest and all(map(intensity.is_named, compared)):
            shared[f"{channel} ({dimmest} the dimmest)"] = None
    return list(shared)


def fold_text(found: RepeatComparison, limit: float) -> str:
    """Return a ratio with 3 digits, or as many as show that it does not reach ``limit``.

    Normalization's own rule says whether it does: a ratio equal to the limit but for rounding
    reaches it, and is written as the limit.
    """
    fold = found.fold or 0.0
    if fold >= 999.5:
        return f"{fold:.0f}"
    for digits in range(3, 17):
        text = f"{fold:.{digits}g}"
        if found.reaches(limit) or float(text) < limit:
            return text
    return repr(fold)


def _difference(
    inputs: PageInputs, named: Sequence[RepeatComparison], compared: int, limit: float
) -> str:
    """Return how far the repeats differ, in how many conditions, and which repeat is dimmest."""
    ordered = sorted(named, key=lambda c: c.fold or 0.0)
    low, high = fold_text(ordered[0], limit), fold_text(ordered[-1], limit)
    size = f"{low}-fold" if low == high else f"{low} to {high}-fold"
    text = f"{size} in {len(named)} of {plural(compared, 'condition')} compared"
    dimmest = dimmest_repeat(inputs, named)
    if len(named) == 1:
        where = f"; {dimmest} is the dimmest" if dimmest else ""
        return f"{text} ({named[0].condition}{where})."
    if dimmest:
        text += f"; {dimmest} is the dimmest in each"
        if len(named) == compared:
            text += (
                ", so look first at what the images of one repeat share: the day, the staining "
                "or the microscope settings"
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
            fold_text(c, intensity.settings.repeat_fold_limit),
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
    "by_measurement",
    "comparisons_table",
    "differences_html",
    "dimmest_repeat",
    "fold_text",
    "found_everywhere",
    "measure_name",
    "named_repeats",
    "shared_differences",
]
