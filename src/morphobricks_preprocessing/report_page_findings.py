"""What the report page puts first: findings grouped by what a reader does about them.

Several warnings can have one cause: a repeat stained on another day is named once per
condition, measurement and check. This module groups them, from the run's own checks only
(design ``html-report.md`` section 3b): :func:`shared_shifts` the differences between
biological repeats that go the same way in every condition compared, and :func:`standing_out`
the images far from the others of their repeat, the strongest difference first. The only
values computed here are ratios of recorded medians and percentiles. No check is added, and
no cause is stated.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from statistics import median

import numpy as np
from morphobricks_normalization.issues import IMAGE_INTENSITY_OUTLIER, REPEAT_INTENSITY_SHIFT
from morphobricks_normalization.repeat_comparison import RepeatComparison
from morphobricks_normalization.summaries import ImageSummary

from ._report_text import texts
from .channel_identity_model import ChannelFinding
from .intensity import IntensityReport
from .report_limits import ReportLimits
from .report_page_model import NO_REPEATS, About, PageInputs
from .report_page_repeats import HIGH, MEDIAN, always_apart, by_measurement, percentile_name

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


AT_MOST, AT_LEAST = say("bounds")
"""What a ratio is when the other images, or the image itself, are saturated."""


@dataclass(frozen=True)
class StandOut:
    """One image named by the image check: its largest named difference from its repeat.

    ``statistic`` is a measurement the check named it in and ``reference`` the median of the
    other images' values; ``channels`` is every channel the check named it in. ``bound`` is what
    the ratio is when one side is cut off at the highest value its pixel type holds:
    :data:`AT_MOST`, :data:`AT_LEAST`, or empty. ``limits`` are those of the run.
    """

    summary: ImageSummary
    channel: str
    statistic: str
    value: float
    reference: float
    channels: tuple[str, ...]
    bound: str = ""
    limits: ReportLimits = field(default_factory=ReportLimits)

    @property
    def path(self) -> str:
        """The image's path."""
        return self.summary.source_relative_path

    @property
    def near_zero(self) -> bool:
        """True when both values are too few grey levels for a ratio (:func:`near_zero`)."""
        return near_zero(self.limits, self.summary, self.value, self.reference)

    @property
    def ratio(self) -> float | None:
        """The image's value over the others'; None when one is 0 or below, or both near it."""
        if self.value <= 0 or self.reference <= 0 or self.near_zero:
            return None
        return self.value / self.reference

    @property
    def large(self) -> bool | None:
        """Whether the difference is ``image_fold_limit`` or more; None when saturation hides it."""
        if self.ratio is None:
            return False
        least = math.log2(self.limits.image_fold_limit)
        outward = self.bound == (AT_LEAST if self.ratio > 1 else AT_MOST)
        if self.bound and not (outward and self.change >= least):
            return None
        return self.change >= least

    @property
    def change(self) -> float:
        """The size of the difference, brighter or dimmer, in doublings.

        Without a ratio: infinite when one side is above 0 and the other not (an empty image
        among others), else 0, so that such an image is never ranked by a ratio it lacks. Two
        values near zero are 0 too: 3 grey levels against 0.5 is no large difference.
        """
        if self.ratio is not None:
            return abs(math.log2(self.ratio))
        if self.near_zero:
            return 0.0
        return math.inf if (self.value > 0) != (self.reference > 0) else 0.0


def same_repeat(intensity: IntensityReport, summary: ImageSummary) -> list[ImageSummary]:
    """Return the other images of ``summary``'s condition and biological repeat."""
    key = (summary.condition, summary.biological_repeat)
    return [
        s
        for s in intensity.summaries
        if (s.condition, s.biological_repeat) == key
        and s.source_relative_path != summary.source_relative_path
    ]


def _named_in(intensity: IntensityReport) -> dict[str, dict[str, set[str]]]:
    """Return the channels and measurements the outlier check named each image in.

    The warning says the measurement only in its message, whose start is fixed by the image,
    the channel and the measurement's name; a message that starts otherwise counts for both.
    """
    names = {MEDIAN: say("median_intensity"), HIGH: percentile_name(intensity)}
    found: dict[str, dict[str, set[str]]] = {}
    for issue in intensity.warnings:
        if issue.code != IMAGE_INTENSITY_OUTLIER or issue.channel is None:
            continue
        for path in issue.items:
            start = say("image_channel", path=path, channel=issue.channel)
            said = {s for s, name in names.items() if issue.message.startswith(f"{start}{name} ")}
            found.setdefault(path, {}).setdefault(issue.channel, set()).update(said or names)
    return found


def _others_middle(
    others: Sequence[ImageSummary], channel: str, statistic: str
) -> tuple[float | None, bool]:
    """Return the median of the ``others``' values, images of the same repeat; None without any.

    With True when it is a lowest estimate: it would be higher without the saturated values.
    """
    pairs = [(s, v) for s in others if (v := recorded_value(s, channel, statistic)) is not None]
    if not pairs:
        return None, False
    middle = median(v for _, v in pairs)
    return middle, median(math.inf if _full(s, v) else v for s, v in pairs) > middle


def _full(summary: ImageSummary, value: float) -> bool:
    """Return True for the highest value the image's pixel type holds: the true one is unknown."""
    dtype = np.dtype(summary.dtype)
    return dtype.kind in "iu" and value >= np.iinfo(dtype).max


def warned_channels(inputs: PageInputs, intensity: IntensityReport) -> list[str]:
    """Return the channels in which a check names a repeat, the most important first."""
    first = [shift.channel for shift in shared_shifts(inputs, intensity)]
    return first + [c for c in intensity.channel_ids if intensity.shifted_repeats(c)]


def flagged_measures(intensity: IntensityReport, shifts: Sequence[SharedShift]) -> dict[str, str]:
    """Return, by channel, the measurement that raised its largest flag; none where none did.

    The repeats that differ in every condition first, then any other repeats, then single images.
    """
    others = sorted(other_differences(intensity, shifts), key=lambda c: -(c.fold or 0.0))
    found: dict[str, str] = {}
    for item in (*shifts, *others, *standing_out(intensity)):
        found.setdefault(item.channel, item.statistic)
    return found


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


def standing_out(intensity: IntensityReport) -> list[StandOut]:
    """Return the images the outlier check names, the largest difference first.

    The order only says where to look first: the check's own limit decides what is named, and
    only a measurement it named is shown.
    """
    by_path = {s.source_relative_path: s for s in intensity.summaries}
    found = []
    for path, named in _named_in(intensity).items():
        summary, channels = by_path[path], tuple(sorted(named))
        others = same_repeat(intensity, summary)
        measured = []
        for channel in channels:
            for statistic in sorted(named[channel]):
                value = recorded_value(summary, channel, statistic)
                middle, low = _others_middle(others, channel, statistic)
                if value is not None and middle is not None:
                    full = _full(summary, value)
                    bound = "" if full == low else AT_LEAST if full else AT_MOST
                    measured.append(
                        StandOut(
                            summary,
                            channel,
                            statistic,
                            value,
                            middle,
                            channels,
                            bound,
                            intensity.limits,
                        )  # fmt: skip
                    )
        if measured:
            found.append(max(measured, key=lambda m: (m.change, m.ratio is not None)))
    return sorted(found, key=lambda m: (-m.change, m.path))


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


def beside_swaps(inputs: PageInputs) -> set[tuple]:
    """Return the wells or dishes of a repeat in which two channels may be exchanged elsewhere.

    They were probably imaged the same way, in every condition: not named, and not as expected.
    """
    identity = inputs.findings.identity
    if identity is None:
        return set()
    swapped = {f.unit for f in identity.findings if f.code != UNLIKE_OTHERS}
    repeats = {inputs.place(unit)[1] for unit in swapped} - {NO_REPEATS}
    units = {f.labels for f in inputs.manifest.files}
    return {u for u in units if inputs.place(u)[1] in repeats} - swapped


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


def unexplained(inputs: PageInputs) -> list[ChannelFinding]:
    """Return the channels that look unlike themselves for no difference between repeats.

    None of a channel that cannot be judged (:func:`unjudged`).
    """
    intensity, identity = inputs.findings.intensity, inputs.findings.identity
    named = [c for c in (intensity.comparisons if intensity else ()) if intensity.is_named(c)]
    unknown = unjudged(inputs)
    return [
        f
        for f in (identity.findings if identity else ())
        if not explained_by(f, named) and not (f.code == UNLIKE_OTHERS and f.channel in unknown)
    ]


__all__ = [
    "AT_LEAST",
    "AT_MOST",
    "SharedShift",
    "StandOut",
    "UNLIKE_OTHERS",
    "beside_swaps",
    "explained_by",
    "flagged_measures",
    "near_zero",
    "other_differences",
    "recorded_value",
    "repeats_about",
    "same_repeat",
    "shared_shifts",
    "unexplained",
    "unjudged",
    "standing_out",
    "unbound_fold",
]
