"""The report page's account of how far biological repeats differ (design ``html-report.md``).

From normalization's own comparisons (``compare_repeats``, one per condition, channel and
measurement): a table of them all, and one sentence per channel and measurement saying in how
many conditions a difference was named and whether the same repeat is the dimmest each time.
Pure: nothing is measured here, and which repeat is unusual is never said.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from morphobricks_normalization.repeat_comparison import MIN_REPEATS_JUDGED, RepeatComparison

from .intensity import IntensityReport
from .report_kit import esc, table_html
from .report_page_model import PageInputs
from .validation import plural

MEDIAN = "median"
HIGH = "p_high"
LOW = "p_low"
NO_VALUES = "no image of the condition has pixels in the channel"


def measure_name(statistic: str) -> str:
    """Return a measurement's name on the page: middle brightness or brightest pixels."""
    return "middle brightness" if statistic == MEDIAN else "brightest pixels"


TISSUE_ONLY, WITH_GLASS = "tissue only", "with the glass"
"""What a median of a colour image of stained tissue is of; the page shows both kinds."""


def pixels_of(name: str, intensity: IntensityReport | None, which: str) -> str:
    """Return ``name`` of a measure with the pixels it is of, where the page has two kinds."""
    return f"{name}, {which}" if intensity is not None and intensity.tissue else name


def percentile_name(intensity: IntensityReport) -> str:
    """Return the technical name of the brightest pixels' value, such as ``99.8th percentile``."""
    return f"{intensity.high_percentile:g}th percentile"


OFFSET = (
    "The camera's offset and the background are not taken off, so the true fold above the "
    "background is usually larger."
)
"""What every fold and ratio of the page leaves in, said where they stand."""


def offset_note(intensity: IntensityReport) -> str:
    """Return :data:`OFFSET` with a leading space; empty for stained tissue on bright glass."""
    return "" if intensity.tissue else f" {OFFSET}"


def measures_note(intensity: IntensityReport) -> str:
    """Return what the page's two measures of brightness are."""
    if intensity.tissue:
        return (
            "Middle brightness: the median of the stained pixels of the image, the bare glass "
            "left out, so an image with less tissue is not brighter for that."
        )
    return (
        "Middle brightness: the median of all pixels of the image, background included, so it "
        "also depends on how much of the image cells cover. Brightest pixels: the value that "
        f"only the brightest {100 - intensity.high_percentile:.3g} % of the pixels pass (the "
        f"{percentile_name(intensity)}). Fewer pixels than that, such as a speck of very bright "
        f"debris, do not show in it. {OFFSET}"
    )


def outlier_groups(intensity: IntensityReport) -> tuple[int, int]:
    """Return the groups of the image comparison and those below ``min_images``.

    Counted here for the page (design section 3), never judged here.
    """
    sizes = intensity.group_sizes
    small = sum(1 for n in sizes.values() if n < intensity.settings.min_images)
    return len(sizes), small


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


@dataclass(frozen=True)
class Assessed:
    """What the repeat section says it assessed (:func:`assessed`, ChatGPT fo F4)."""

    compared: int
    unassessed: int
    coverage: str
    counts: tuple[tuple[str, int], ...]
    table: str


def assessed(intensity: IntensityReport, notes: bool) -> Assessed:
    """Return the conditions compared (with a ratio), those not assessed, and the table of why.

    ``coverage`` is ``none`` without any ratio, ``partial`` with a condition of one repeat, a
    measurement without a ratio or a note (``notes``), else ``full``: never green without a ratio.
    """
    few = intensity.conditions_with_few_repeats()
    conditions = {s.condition for s in intensity.summaries}
    with_ratio, missing = coverage(intensity)
    compared = len(with_ratio)
    partial = few or notes or missing
    counts = (
        ("conditions", len(conditions)),
        (f"with {MIN_REPEATS_JUDGED} or more repeats", len(conditions) - len(few)),
        ("compared (a ratio in at least one measurement)", compared),
    )
    table = (
        "<h3>Not assessed</h3>"
        + table_html(
            ("condition", "channel", "measurement", "why no ratio"),
            [(c, ch, measure_name(st), why) for c, ch, st, why in missing],
        )
        if missing
        else ""
    )
    return Assessed(
        compared,
        len(conditions) - len(few) - compared,
        "none" if compared == 0 else "partial" if partial else "full",
        counts,
        table,
    )


def shared_differences(inputs: PageInputs, intensity: IntensityReport) -> list[str]:
    """Return one sentence per channel and measurement with a named difference.

    Repeats are named by their declared ID, so the same day is recognised in every condition. A
    difference found in one condition only, or not always with the same repeat, says so by its
    counts; no cause is named as certain.
    """
    lines = []
    _, missing = coverage(intensity)
    for (channel, statistic), compared in by_measurement(intensity).items():
        named = [c for c in compared if intensity.is_named(c)]
        if named:
            limit = intensity.settings.repeat_fold_limit
            text = _difference(inputs, named, len(compared), limit)
            if unassessed := _unassessed(missing, channel, statistic):
                text = text[:-1] + f"; not assessed in {plural(unassessed, 'condition')}."
            lines.append(f"{channel}, {measure_name(statistic)}: {text}")
    return lines


def _unassessed(missing: Sequence[tuple[str, str, str, str]], channel: str, statistic: str) -> int:
    """Return how many conditions have no ratio in one measurement."""
    return sum(1 for _, ch, st, _ in missing if (ch, st) == (channel, statistic))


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
    _, missing = coverage(intensity)
    for (channel, statistic), compared in by_measurement(intensity).items():
        dimmest = dimmest_repeat(inputs, compared)
        if len(compared) > 1 and dimmest and all(map(intensity.is_named, compared)):
            # Scoped to the measurement and its conditions with a ratio (ChatGPT fo F4).
            n, unassessed = len(compared), _unassessed(missing, channel, statistic)
            scope = f"{n} of {n} conditions compared"
            scope += f"; not assessed in {unassessed}" if unassessed else ""
            measure = measure_name(statistic)
            shared[f"{channel}, {measure} ({dimmest} the dimmest in {scope})"] = None
    return list(shared)


def limit_text(limit: float) -> str:
    """Return the fold limit exactly as set: the shortest text that reads back as the same float.

    ``:g`` rounds to six digits, so a custom limit such as 1.000005 would show as 1 (fo F3).
    """
    return np.format_float_positional(limit, trim="-")


def fold_text(found: RepeatComparison, limit: float) -> str:
    """Return a ratio rounded so that it never contradicts whether it reaches ``limit``.

    Three significant digits, or as many more as keep a named ratio at or above the limit and an
    unnamed one below it (ChatGPT fo F3; never in scientific notation). Normalization's own rule
    says whether it reaches it: a ratio below the limit but equal to it within float rounding
    reaches it, and is written ``≈`` the exact limit. A ratio past float64 says so.
    """
    fold = found.fold or 0.0
    if not math.isfinite(fold):
        return "past float64 (more than 1.8e308)"
    named = found.reaches(limit)
    if named and fold < limit:  # equal but for rounding (normalization's ROUNDING)
        return "≈" + limit_text(limit)
    whole = len(str(int(fold)))
    for digits in range(max(3, whole), max(18, whole + 1)):  # whole digits at least
        text = np.format_float_positional(fold, precision=digits, fractional=False, trim="-")
        if (float(text) >= limit) == named:
            return text
    return np.format_float_positional(fold, trim="-")  # every digit, never scientific


def coverage(intensity: IntensityReport) -> tuple[set[str], list[tuple[str, str, str, str]]]:
    """Return the conditions with a ratio, and every measurement of a condition left without one.

    A condition counts as compared only when at least one of its channels and measurements has
    a ratio (ChatGPT fo F4): two repeats whose channel is blank in every image, missing from all
    but one, or not above 0 give none. Each measurement of a condition with two or more repeats
    and no ratio is ``(condition, channel, statistic, why)``; conditions with one repeat are
    listed apart (:meth:`.intensity.IntensityReport.conditions_with_few_repeats`).
    """
    few = {condition for condition, _ in intensity.conditions_with_few_repeats()}
    channels: dict[str, set[str]] = {}
    for summary in intensity.summaries:
        channels.setdefault(summary.condition, set()).update(summary.channels)
    found = {(c.condition, c.channel, c.statistic): c for c in intensity.comparisons}
    compared, missing = set(), []
    for condition in sorted(set(channels) - few):
        for channel in sorted(channels[condition]):
            for statistic in (MEDIAN, HIGH):
                comparison = found.get((condition, channel, statistic))
                if comparison is not None and comparison.fold is not None:
                    compared.add(condition)
                    continue
                why = comparison.reason if comparison is not None else NO_VALUES
                missing.append((condition, channel, statistic, why))
    return compared, missing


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
        return f"{text} ({inputs.condition(named[0].condition)}{where})."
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
            inputs.condition(c.condition),
            c.channel,
            measure_name(c.statistic),
            fold_text(c, intensity.settings.repeat_fold_limit),
            _repeat_value(inputs, c, c.lowest),
            _repeat_value(inputs, c, c.highest),
            "yes" if intensity.is_named(c) else "",
        )
        for c in found
    ]
    if not rows:
        return ""
    headers = ("condition", "channel", "measurement", "fold", "dimmest", "brightest", "flagged")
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
    "LOW",
    "Assessed",
    "MEDIAN",
    "assessed",
    "by_measurement",
    "comparisons_table",
    "coverage",
    "differences_html",
    "dimmest_repeat",
    "fold_text",
    "found_everywhere",
    "limit_text",
    "measure_name",
    "measures_note",
    "offset_note",
    "pixels_of",
    "outlier_groups",
    "percentile_name",
    "named_repeats",
    "shared_differences",
]
