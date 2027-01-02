"""The report page's account of how far biological repeats differ (design ``html-report.md``).

From normalization's own comparisons (``compare_repeats``, one per condition, channel and
measurement): a table of them all, and the words for a ratio and a measure.
Pure: nothing is measured here. :func:`apart` alone says which repeat stands apart from the others.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from statistics import median

import numpy as np
from morphobricks_normalization.repeat_comparison import RepeatComparison

from ._report_text import texts
from .intensity import IntensityReport
from .report_kit import table_html
from .report_page_design import repeats_by_condition, undescribed_repeats
from .report_page_marks import number
from .report_page_model import PageInputs

say = texts("repeats")

FOLDS = "every-comparison"
"""The id of the table of comparisons: it holds the values of the map of repeats."""

Place = tuple[str, str]
"""A condition and a biological repeat, by their folders."""
Places = Mapping[Place, Sequence[Place]]
"""Each place compared, with those it is compared with."""


def _every_place(inputs: PageInputs) -> list[Place]:
    return sorted({f.labels[:2] for f in inputs.manifest.files})


def other_repeats(inputs: PageInputs) -> Places:
    """Return each biological repeat with the other repeats of its condition."""
    every = _every_place(inputs)
    return {a: [b for b in every if b[0] == a[0] and b != a] for a in every}


def controls(inputs: PageInputs) -> dict[str, str]:
    """Return the folder of each condition with a marked control, with that of its control."""
    described = {} if inputs.description is None else inputs.description.conditions
    return {
        c.source_folder: described[c.reference].source_folder
        for c in described.values()
        if c.reference in described
    }


def other_conditions(inputs: PageInputs) -> Places:
    """Return each condition of a repeat with the others of that repeat, or with its control there.

    One with nothing to compare it with is left out. So is every one when nobody described the
    repeats: two folders of one name are then not known to be one repeat.
    """
    if undescribed_repeats(inputs) or not repeats_by_condition(inputs):
        return {}
    control, repeats = controls(inputs), {}
    for place in _every_place(inputs):
        repeats.setdefault(inputs.repeat(*place), []).append(place)
    found = {
        a: [b for b in those if b != a and (not control or b[0] == control.get(a[0]))]
        for those in repeats.values()
        for a in those
    }
    return {place: others for place, others in found.items() if others}


MEDIAN = "median"
HIGH = "p_high"
LOW = "p_low"


def measure_name(statistic: str) -> str:
    """Return a measurement's name on the page: middle intensity or brightest pixels."""
    return say("middle_intensity") if statistic == MEDIAN else say("brightest_pixels")


TISSUE_ONLY, WITH_GLASS = say("tissue_only")
"""What a median of a colour image of stained tissue is of; the page shows both kinds."""


def pixels_of(name: str, intensity: IntensityReport | None, which: str) -> str:
    """Return ``name`` of a measure with the pixels it is of, where the page has two kinds."""
    return f"{name}, {which}" if intensity is not None and intensity.tissue else name


def percentile_name(intensity: IntensityReport) -> str:
    """Return the technical name of the brightest pixels' value, such as ``99.8th percentile``."""
    return say("percentile", high_percentile=intensity.high_percentile)


OFFSET = say("offset")
"""What every fold and ratio of the page leaves in, said where they stand."""


def offset_note(intensity: IntensityReport) -> str:
    """Return :data:`OFFSET` with a leading space; empty for stained tissue on bright glass."""
    return "" if intensity.tissue else f" {OFFSET}"


def measures_note(intensity: IntensityReport) -> str:
    """Return what the page's two measures of brightness are."""
    if intensity.tissue:
        return say("median_of_tissue")
    return say(
        "median_of_all",
        percent=100 - intensity.high_percentile,
        intensity=percentile_name(intensity),
    )


def named_repeats(
    intensity: IntensityReport,
    channel: str,
    statistic: str,
    explained: Collection[tuple[str, str, str]] = (),
) -> set[tuple[str, str]]:
    """Return the ``(condition, repeat)`` pairs named as different in one measurement.

    Not those of ``explained``: a named image makes them (:mod:`.report_page_one_image`).
    The one that stands apart (:func:`apart`), else both ends: which is unusual is then not known.
    """
    found, limit = set(), intensity.settings.repeat_fold_limit
    for c in intensity.comparisons:
        if (c.condition, c.channel, c.statistic) in explained:
            continue
        if (c.channel, c.statistic) == (channel, statistic) and intensity.is_named(c):
            one = apart(c, limit)
            found |= {(c.condition, r) for r in ((one,) if one else (c.lowest, c.highest)) if r}
    return found


def others_middle(found: RepeatComparison, repeat: str) -> float:
    """Return the middle value of the repeats of a condition but ``repeat``."""
    return median(value for name, value in found.values.items() if name != repeat)


def apart(found: RepeatComparison, limit: float) -> str | None:
    """Return the repeat that stands apart: the furthest from the middle value of the others.

    As a ratio, and ``limit``-fold or more. None with two repeats, as each is then as far from the
    other, and when two are equally far. The one rule for the repeat a page names.
    """
    if len(found.values) < 3 or min(found.values.values()) <= 0:
        return None
    far = {r: abs(math.log2(v / others_middle(found, r))) for r, v in found.values.items()}
    first, second = sorted(far, key=lambda r: -far[r])[:2]
    if math.isclose(far[first], far[second]) or far[first] < math.log2(limit) - 1e-12:
        return None
    return first


def by_measurement(intensity: IntensityReport) -> dict[tuple[str, str], list[RepeatComparison]]:
    """Return the comparisons with a ratio by ``(channel, statistic)``, one per condition."""
    groups: dict[tuple[str, str], list[RepeatComparison]] = {}
    for found in intensity.comparisons:
        if found.fold is not None:
            groups.setdefault((found.channel, found.statistic), []).append(found)
    return groups


def not_assessed_table(intensity: IntensityReport) -> str:
    """Return the measurements of the conditions without a ratio, with why; empty without any."""
    rows = [(c, ch, measure_name(st), why) for c, ch, st, why in coverage(intensity)[1]]
    return f"<h3>{say('not_assessed')}</h3>{table_html(say('columns'), rows)}" if rows else ""


def always_apart(
    inputs: PageInputs, compared: Sequence[RepeatComparison], limit: float
) -> tuple[str, bool] | None:
    """Return the repeat that stands apart in every one of ``compared``, and if it is brighter.

    By its declared ID; None when the conditions do not agree on it (:func:`apart`).
    """
    found = set()
    for c in compared:
        if (one := apart(c, limit)) is None:
            return None
        found.add((inputs.repeat(c.condition, one), c.values[one] > others_middle(c, one)))
    return found.pop() if len(found) == 1 else None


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
        return say("too_large")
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
                why = comparison.reason if comparison is not None else say("no_values")
                missing.append((condition, channel, statistic, why))
    return compared, missing


def comparisons_table(
    inputs: PageInputs,
    intensity: IntensityReport,
    explained: Collection[tuple[str, str, str]] = (),
) -> str:
    """Return the table of every comparison with a ratio, the largest first."""
    flagged = say("flagged")
    found = [c for c in intensity.comparisons if c.fold is not None]
    found.sort(key=lambda c: (-(c.fold or 0), c.condition, c.channel, c.statistic))
    rows = [
        (
            inputs.condition(c.condition),
            c.channel,
            measure_name(c.statistic),
            fold_text(c, intensity.settings.repeat_fold_limit),
            repeat_value(inputs, c, c.lowest),
            repeat_value(inputs, c, c.highest),
            flagged[
                "by_image"
                if (c.condition, c.channel, c.statistic) in explained
                else "yes"
                if intensity.is_named(c)
                else "no"
            ],
        )
        for c in found
    ]
    if not rows:
        return ""
    headers = ("condition", "channel", "measurement", "fold", "lowest", "highest", "flagged")
    return table_html(headers, rows, numeric=(3,), key=FOLDS, fold=say("every_comparison"))


def repeat_value(inputs: PageInputs, found: RepeatComparison, repeat: str | None) -> str:
    """Return ``repeat (value)`` with the repeat's declared ID."""
    if repeat is None:
        return ""
    return f"{inputs.repeat(found.condition, repeat)} ({number(found.values[repeat])})"


__all__ = [
    "HIGH",
    "LOW",
    "MEDIAN",
    "Place",
    "Places",
    "always_apart",
    "apart",
    "by_measurement",
    "comparisons_table",
    "controls",
    "coverage",
    "fold_text",
    "limit_text",
    "measure_name",
    "measures_note",
    "offset_note",
    "pixels_of",
    "percentile_name",
    "named_repeats",
    "other_conditions",
    "other_repeats",
    "others_middle",
    "repeat_value",
]
