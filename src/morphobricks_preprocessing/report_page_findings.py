"""What the report page puts first: findings grouped by what a reader does about them.

Several warnings can have one cause: a repeat stained on another day is named once per
condition, measurement and check. This module groups them, from the run's own checks only
(design ``html-report.md`` section 3b): :func:`shared_shifts` the differences between
biological repeats that go the same way in every condition compared. The only
values computed here are ratios of recorded medians and percentiles. No check is added, and
no cause is stated.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from statistics import median

import numpy as np
from morphobricks_normalization.issues import REPEAT_INTENSITY_SHIFT
from morphobricks_normalization.repeat_comparison import RepeatComparison
from morphobricks_normalization.summaries import ImageSummary

from ._report_text import texts
from .channel_identity_model import ChannelFinding
from .intensity import IntensityReport
from .report_limits import ReportLimits
from .report_page_model import NO_REPEATS, About, PageInputs
from .report_page_repeats import always_apart, by_measurement

say = texts("common")

UNLIKE_OTHERS = "channel_unlike_others"


def recorded_value(summary: ImageSummary, channel: str, statistic: str) -> float | None:
    """Return an image's recorded value in ``channel``; None without one.

    ``statistic`` is ``median``, ``p_low`` or ``p_high`` (:data:`.report_page_repeats.MEDIAN`).
    """
    if channel not in summary.channels:
        return None
    value = getattr(summary, statistic)[summary.channels.index(channel)]
    return None if value is None or not math.isfinite(value) else float(value)


def near_zero(limits: ReportLimits, summary: ImageSummary, *values: float) -> bool:
    """Return True when all the values are so few grey levels that their ratio says nothing.

    Below ``near_zero_limit``: 3 against 0.5 is not "6x".

    Whole-number images only: a decimal number has no smallest step to compare with.
    """
    return np.dtype(summary.dtype).kind in "iu" and max(values) < limits.near_zero_limit


@dataclass(frozen=True)
class SharedShift:
    """One channel whose repeats differ the same way in every condition compared.

    ``repeat`` is the declared ID of the repeat that stands apart, ``brighter`` or dimmer than the
    others; ``statistic`` is the measurement it differs most in and
    ``comparisons`` its comparisons, one per condition; ``statistics`` every measurement in which
    the same is found.
    """

    channel: str
    repeat: str
    statistic: str
    comparisons: tuple[RepeatComparison, ...]
    statistics: tuple[str, ...]
    brighter: bool = False

    def ends(self) -> tuple[RepeatComparison, RepeatComparison]:
        """Return the comparisons with the smallest and the largest ratio."""
        ordered = sorted(self.comparisons, key=lambda c: c.fold or 0.0)
        return ordered[0], ordered[-1]


def shared_shifts(inputs: PageInputs, intensity: IntensityReport) -> list[SharedShift]:
    """Return the differences named in every condition compared, the same repeat apart in each.

    By :func:`.report_page_repeats.apart`. Two or more conditions must have been compared; the
    largest difference first.
    """
    found: dict[tuple[str, tuple[str, bool]], dict[str, list[RepeatComparison]]] = {}
    limit = intensity.settings.repeat_fold_limit
    for (channel, statistic), compared in by_measurement(intensity).items():
        one = always_apart(inputs, compared, limit)
        if len(compared) > 1 and one and all(map(intensity.is_named, compared)):
            found.setdefault((channel, one), {})[statistic] = compared
    shifts = []
    for (channel, (repeat, brighter)), measured in found.items():
        most = max(sorted(measured), key=lambda s: median(c.fold or 0.0 for c in measured[s]))
        shifts.append(
            SharedShift(
                channel, repeat, most, tuple(measured[most]), tuple(sorted(measured)), brighter
            )
        )
    return sorted(shifts, key=lambda s: (-(s.ends()[1].fold or 0.0), s.channel))


def other_differences(
    intensity: IntensityReport, shifts: Sequence[SharedShift]
) -> list[RepeatComparison]:
    """Return the named differences between repeats that no shared shift covers.

    A shared shift covers its channel in both measures where the same repeat stands apart the
    same way: one finding, not two.
    """
    covered = {(s.channel, statistic) for s in shifts for statistic in s.statistics}
    known = {
        (c.channel, c.condition, c.highest if s.brighter else c.lowest, s.brighter)
        for s in shifts
        for c in s.comparisons
    }

    def told(c: RepeatComparison) -> bool:
        where = c.channel, c.condition
        ends = {(*where, c.lowest, False), (*where, c.highest, True)}
        return (c.channel, c.statistic) in covered or bool(ends & known)

    return [c for c in intensity.comparisons if intensity.is_named(c) and not told(c)]


def same_repeat(intensity: IntensityReport, summary: ImageSummary) -> list[ImageSummary]:
    """Return the other images of ``summary``'s condition and biological repeat."""
    key = (summary.condition, summary.biological_repeat)
    return [
        s
        for s in intensity.summaries
        if (s.condition, s.biological_repeat) == key
        and s.source_relative_path != summary.source_relative_path
    ]


def _full(summary: ImageSummary, value: float) -> bool:
    """Return True for the highest value the image's pixel type holds: the true one is unknown."""
    dtype = np.dtype(summary.dtype)
    return dtype.kind in "iu" and value >= np.iinfo(dtype).max


def unbound_fold(
    limits: ReportLimits, first: ImageSummary, value: float, other: ImageSummary, against: float
) -> float | None:
    """Return ``against`` over ``value``; None where a ratio of the two says nothing.

    That is with a value of 0 or below, both a few grey levels, or one at the highest value its
    pixel type holds, whose true size is not known.
    """
    if min(value, against) <= 0 or near_zero(limits, first, value, against):
        return None
    return None if _full(first, value) or _full(other, against) else against / value


def repeats_about(found: Iterable[RepeatComparison]) -> About:
    """Return differences between repeats as data."""
    channels, conditions = zip(*((c.channel, c.condition) for c in found), strict=True)
    return About(REPEAT_INTENSITY_SHIFT, channels=channels, conditions=conditions)


def explained_by(finding: ChannelFinding, differences: Iterable[RepeatComparison]) -> bool:
    """Return True when a channel only looks unlike itself where its whole repeat differs.

    It is then of the dimmest or the brightest repeat of one of these ``differences``: the page
    cannot say which of the two is the unusual one. A possible swap is never explained by one.
    """
    condition, repeat = finding.unit[0], finding.unit[1]
    return finding.code == UNLIKE_OTHERS and any(
        (finding.channel, condition) == (c.channel, c.condition) and repeat in (c.lowest, c.highest)
        for c in differences
    )


def _exchanged(inputs: PageInputs) -> set[tuple]:
    """Return the wells or dishes in which channels look exchanged."""
    identity = inputs.findings.identity
    return {f.unit for f in (identity.findings if identity else ()) if f.code != UNLIKE_OTHERS}


def exchanged_repeats(inputs: PageInputs) -> set[str]:
    """Return the repeats in which channels look exchanged in half of the wells or dishes or more.

    Fewer say nothing of the whole repeat: one nearly empty well can look like it.
    """
    swapped = Counter(inputs.place(unit)[1] for unit in _exchanged(inputs))
    every = Counter(inputs.place(unit)[1] for unit in {f.labels for f in inputs.manifest.files})
    return {repeat for repeat, n in swapped.items() if 2 * n >= every[repeat]}


def beside_swaps(inputs: PageInputs) -> set[tuple]:
    """Return the other wells or dishes of :func:`exchanged_repeats`.

    They were probably imaged the same way, in every condition: not named, and not as expected.
    """
    repeats = exchanged_repeats(inputs) - {NO_REPEATS}
    units = {f.labels for f in inputs.manifest.files}
    return {u for u in units if inputs.place(u)[1] in repeats} - _exchanged(inputs)


def unjudged(inputs: PageInputs) -> dict[str, tuple[int, int]]:
    """Return the channels whose usual look is not known: how many wells differ, of how many.

    The check takes most wells or dishes to be right. Where more than half of them look unlike the
    others in a channel, there is no standard to judge that channel with.
    """
    identity = inputs.findings.identity
    if identity is None:
        return {}
    left = {(n.unit, n.channel) for n in identity.not_checked}
    units = {(s.unit, s.channel) for s in identity.signatures} - left
    seen = Counter(channel for _, channel in units)
    found = {(f.unit, f.channel) for f in identity.findings if f.code == UNLIKE_OTHERS}
    odd = Counter(channel for _, channel in found)
    return {c: (n, seen[c]) for c, n in sorted(odd.items()) if 2 * n > seen[c]}


__all__ = [
    "SharedShift",
    "UNLIKE_OTHERS",
    "beside_swaps",
    "exchanged_repeats",
    "explained_by",
    "near_zero",
    "other_differences",
    "recorded_value",
    "repeats_about",
    "same_repeat",
    "shared_shifts",
    "unjudged",
    "unbound_fold",
]
