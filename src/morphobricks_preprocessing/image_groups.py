"""Images unlike the others of their condition, biological repeat and channel.

:func:`far_from_others` is the one rule: normalization's own for the brightness of an image
(contract section 7.2). A value is far from the others when it is more than ``outlier_limit``
robust spreads from their middle, in a group of ``min_images`` images or more; both limits are
those of the run. :func:`unlike_others` applies it to the measures of ``image_qc.csv`` and groups
them in :data:`QUESTIONS`, as several measures of one thing are not several findings. Focus has
its own check (:mod:`.image_focus`).

The spread of a few images is badly known, and often far too small. So a group is never judged by
a spread smaller than the usual one of the run's groups in that measure and channel
(:func:`far_flags`), and a group no other can lend its spread to is judged from
:data:`.image_check_limits.FEWEST_ALONE` images on (:func:`alone`).

An image that stands out is something to look at, never a verdict: nothing is left out. Pure.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import replace
from operator import attrgetter
from statistics import median, stdev

import numpy as np
from morphobricks_normalization.checks import IntensityCheckSettings, intensity_checks
from morphobricks_normalization.issues import IMAGE_INTENSITY_OUTLIER
from morphobricks_normalization.normalization import NORMAL_CONSISTENCY
from morphobricks_normalization.summaries import ImageSummary

from .image_check_limits import FEWEST_ALONE
from .image_checks_model import CheckResult, Flag, result_of
from .image_qc import ImageQc
from .image_qc_table import IDENTITY
from .image_type import RGB
from .intensity import IntensityReport
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_findings import StandOut, standing_out
from .report_page_front import in_named_series, series_of
from .report_page_model import PageInputs
from .stack_sum import summed

UNLIKE, STANDS_OUT = "image_unlike_others", "image_stands_out"
BRIGHTNESS = "brightness"
QUESTIONS = {
    "evenness": ("tile_mean_cv",),
    "amount": ("foreground_fraction",),
    "contrast": ("otsu_separation", "otsu_threshold", "normalized_variance"),
    "texture": ("correlation_4", "correlation_16", "entropy"),
    BRIGHTNESS: (),
}
"""What is asked of an image, and the measures that answer it. Brightness is the run's own check."""
LOGGED = frozenset({"otsu_threshold", "normalized_variance"})
"""Measures that are compared as ratios: the spread is that of their logarithm."""
MANY_QUESTIONS = 3
"""An image is one to check when it stands out in this many questions."""

STACK, FILM, COLOUR = "z_stacks", "films", "colour_images"
FEW, NO_VALUE, UNAVAILABLE = "few_images", "no_value", "not_available"
ALONE, NO_STANDARD = "few_images_alone", "no_standard"
"""Why an image is not checked (in words: ``reasons`` of ``image_findings.toml``)."""

Group = tuple[str, str, str]
"""A condition, a biological repeat and a channel (or a mask)."""
Values = Mapping[Group, Mapping[str, float]]
"""One measure: its value of each image, by group and path."""


def single_images(
    files: Iterable[FileEntry], image_type: str, sums: Collection[str] = ()
) -> dict[str, str]:
    """Return why images are no single images of their own: stacks, films and colour, by path.

    A film saved as one file for each time point counts as a film. ``sums`` are the Z-stacks
    whose sum of slices stands for them (:mod:`.stack_sum`).
    """
    files = list(files)
    moving = {path for paths in series_of(f.relative_path for f in files) for path in paths}
    reasons = {}
    for f in files:
        if image_type == RGB:
            reasons[f.relative_path] = COLOUR
        elif f.z_count > 1 and f.relative_path not in sums:
            reasons[f.relative_path] = STACK
        elif f.t_count > 1 or f.relative_path in moving:
            reasons[f.relative_path] = FILM
    return reasons


def far_from_others(
    used: Mapping[str, float], settings: IntensityCheckSettings, *, least: float = 0.0
) -> dict[str, float]:
    """Return the images far from the others, and how many spreads (below 0: lower).

    A spread is that of the others, or ``least`` where that is larger. Empty for a group under
    ``min_images``, or one whose other images all have the same value.
    """
    # Normalization's check, given this measure in place of the median brightness.
    named = {
        path
        for issue in intensity_checks([_as_summary(p, v) for p, v in used.items()], settings)
        if issue.code == IMAGE_INTENSITY_OUTLIER
        for path in issue.items
    }
    far = {path: _spreads(used, path, least) for path in used if path in named}
    return {path: by for path, by in far.items() if abs(by) > settings.outlier_limit}


def _as_summary(path: str, value: float) -> ImageSummary:
    """Return a measure of an image as the brightness check reads it."""
    one, none = (float(value),), (None,)
    dtype = np.dtype(np.float64)
    return ImageSummary(
        path, "", "", "", dtype, (1.0, 99.8), ("value",), one, none, none, none, none
    )


def _spreads(values: Mapping[str, float], path: str, least: float) -> float:
    """Return how many robust spreads of the others an image named is from their middle."""
    others = [value for other, value in values.items() if other != path]
    return (values[path] - median(others)) / max(_spread(others) or stdev(others), least)


def _spread(values: Iterable[float]) -> float:
    """Return the robust spread of some values: the median distance from their middle, scaled."""
    values = list(values)
    middle = median(values)
    return NORMAL_CONSISTENCY * median(abs(value - middle) for value in values)


def _usual_spreads(used: Values, settings: IntensityCheckSettings) -> dict[str, float]:
    """Return the median spread of the groups of each channel, of those large enough to compare."""
    spreads = defaultdict(list)
    for (_, _, channel), values in used.items():
        if len(values) >= settings.min_images:
            # The spread of n values of a bell curve is this much too small, by simulation.
            n = len(values)
            spreads[channel].append(_spread(values.values()) * n / (n - 1.2))
    return {channel: median(found) for channel, found in spreads.items()}


def alone(grouped: Values, settings: IntensityCheckSettings) -> set[str]:
    """Return the images of a group with few images and no other group of its channel to lend one.

    Their spread is badly known: what stands out there is listed and is no finding.
    """
    large = defaultdict(list)
    for (_, _, channel), values in grouped.items():
        if len(values) >= settings.min_images:
            large[channel].append(values)
    return {
        path
        for groups in large.values()
        if len(groups) == 1 and len(groups[0]) < FEWEST_ALONE
        for path in groups[0]
    }


def no_standard(groups: Iterable[Collection[str]], named: Collection[str]) -> set[str]:
    """Return the images of the groups of which more than half are ``named``.

    What is usual in such a group is not known: none of its images is named.
    """
    return {p for group in groups if 2 * sum(p in named for p in group) > len(group) for p in group}


def distances(values: Mapping[str, float], middle: float) -> dict[str, float]:
    """Return how far each value is from ``middle``, the farthest being 1.

    Two images are equally far from their median but for the last digit, which differs between
    computers: rounded, they are equal, and every computer shows the same image.
    """
    away = {path: abs(value - middle) for path, value in values.items()}
    most = max(away.values()) or 1.0
    return {path: round(by / most, 9) for path, by in away.items()}


def typical_of(values: Mapping[str, float], without: Iterable[str] = ()) -> str:
    """Return the image with the middle value, one of ``without`` only when there is no other.

    The middle is that of the other images too, so that an image named does not move it.
    """
    left_out = set(without)
    middle = median([v for p, v in values.items() if p not in left_out] or values.values())
    away = distances(values, middle)
    return min(values, key=lambda path: (path in left_out, away[path], path))


def far_flags(
    grouped: Values, settings: IntensityCheckSettings, measure: str, question: str = ""
) -> list[Flag]:
    """Return a flag for each image of ``grouped`` that is far from its group.

    The one rule of every measure of single images: its spreads are never smaller than the usual
    one of the groups of its channel.
    """
    used, flags = grouped, []
    if measure in LOGGED:
        used = {g: {p: math.log(v) for p, v in vs.items() if v > 0} for g, vs in grouped.items()}
    usual = _usual_spreads(used, settings)
    for group, values in grouped.items():
        channel = group[2]
        far = far_from_others(used[group], settings, least=usual.get(channel, 0.0))
        if not far:
            continue
        typical = typical_of(values, far)
        flags += [
            Flag(
                (path,),
                channel,
                values[path],
                typical,
                values[typical],
                distance,
                measure,
                questions=(question,) if question else (),
            )
            for path, distance in far.items()
        ]
    return flags


def measured(
    inputs: PageInputs, measure: str | Callable[[ImageQc], float | None], without: Iterable[str]
) -> Values:
    """Return one measure of ``image_qc.csv`` by group; of a film, the middle of its time points.

    ``measure`` is its column, or a function of the row's values.
    """
    value_of = attrgetter(measure) if isinstance(measure, str) else measure
    left_out, planes = set(without), defaultdict(lambda: defaultdict(list))
    condition, repeat = IDENTITY.index("condition"), IDENTITY.index("biological_repeat")
    for row in inputs.qc_rows or ():
        value = value_of(row.qc)
        if value is not None and row.relative_path not in left_out:
            group = (row.identity[condition], row.identity[repeat], row.key[1])
            planes[group][row.relative_path].append(value)
    return {g: {p: median(v) for p, v in found.items()} for g, found in planes.items()}


def compared(grouped: Iterable[Mapping[str, float]], settings: IntensityCheckSettings) -> set[str]:
    """Return the images in a group large enough to compare them."""
    return {p for values in grouped if len(values) >= settings.min_images for p in values}


def few_reasons(
    images: Iterable[str], reasons: Mapping[str, str], judged: set[str], valued: set[str]
) -> dict[str, str]:
    """Return ``reasons`` with those of the images not ``judged``: too few beside it or no value."""
    others = {p: FEW if p in valued else NO_VALUE for p in images if p not in judged}
    return {**others, **reasons}


def _brightness(item: StandOut) -> Flag:
    """Return today's finding on the brightness of an image as a flag."""
    return Flag(
        (item.path,),
        item.channel,
        item.value,
        typical_score=item.reference,
        measure=item.statistic,
        questions=(BRIGHTNESS,),
    )


def unavailable(inputs: PageInputs, *codes: str) -> tuple[CheckResult, ...]:
    """Return the results of checks that cannot run without the recorded measures; () with them."""
    if inputs.findings.intensity is not None and inputs.qc_rows is not None:
        return ()
    images = [f.relative_path for f in inputs.manifest.files]
    reasons = dict.fromkeys(images, UNAVAILABLE)
    reasons |= single_images(inputs.manifest.files, inputs.manifest.image_type)
    return tuple(result_of(code, images, reasons) for code in codes)


def unlike_others(inputs: PageInputs) -> tuple[CheckResult, CheckResult]:
    """Return the images to check, and everything in which an image stands out.

    To check: an image that stands out in :data:`MANY_QUESTIONS` questions, or that is much
    brighter or dimmer (the page's list of today, :mod:`.report_page_listed`). A flag of the first
    result holds the image's largest difference and all its questions; one of the second a single
    measure. In a group :func:`alone` only the brightness makes a finding: the others are noted.
    Where more than half of a repeat would be to check, none is (:func:`no_standard`).
    """
    images = [f.relative_path for f in inputs.manifest.files]
    intensity = inputs.findings.intensity
    if intensity is None:
        return unavailable(inputs, UNLIKE, STANDS_OUT)
    settings, moving = intensity.settings, in_named_series(inputs)
    stacks = {f.relative_path for f in inputs.manifest.files if f.image_kind == VOLUME}
    stacks = dict.fromkeys(stacks - summed(inputs.run_report), STACK)
    reasons = {**dict.fromkeys(moving, FILM), **stacks}
    flags, judged, valued, lonely = [], set(), set(), set()
    for question, measures in QUESTIONS.items():
        for measure in measures:
            grouped = measured(inputs, measure, reasons)
            judged |= compared(grouped.values(), settings)
            lonely |= alone(grouped, settings)
            valued |= {path for values in grouped.values() for path in values}
            flags += far_flags(grouped, settings, measure, question)
    bright = [i for i in standing_out(intensity) if i.path not in moving]
    flags += [_brightness(item) for item in bright]
    small = [
        Flag((p,), questions=(BRIGHTNESS,)) for p in inputs.findings.smaller if p not in moving
    ]
    unsure = {f.images[0] for f in small} - _far_in_brightness(intensity, settings)
    flags += small
    if inputs.qc_rows is None:  # only the brightness could be compared
        reasons = {**dict.fromkeys(images, UNAVAILABLE), **reasons}
    else:
        few = few_reasons(images, reasons, judged, valued)
        reasons = {**dict.fromkeys(lonely, ALONE), **few}
    limit = settings.outlier_limit
    flags.sort(key=lambda f: (-abs(f.distance or 0.0), f.images, f.channel or "", f.measure))
    much = {item.path: (item.change, _brightness(item)) for item in bright}
    counted = [f for f in flags if f.measure or f.images[0] not in unsure]
    named = _to_check(counted, much)
    repeats: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for s in intensity.summaries:
        repeats[s.condition, s.biological_repeat].add(s.source_relative_path)
    unknown = no_standard(repeats.values(), {f.images[0] for f in named})
    reasons |= dict.fromkeys(unknown, NO_STANDARD)
    named, flags = ([f for f in of if f.images[0] not in unknown] for of in (named, flags))
    check = [f for f in named if f.images[0] in much or f.images[0] not in lonely]
    noted = [f for f in named if f not in check]
    return (
        replace(result_of(UNLIKE, images, reasons, check, limit, noted), loose=tuple(unknown)),
        result_of(STANDS_OUT, images, reasons, flags, limit),
    )


def _far_in_brightness(intensity: IntensityReport, settings: IntensityCheckSettings) -> set[str]:
    """Return the images whose brightness is far from their group by the rule of the measures.

    The run's own check uses the spread of the group alone. A difference it names that is small
    counts as a question only when this rule names it too.
    """
    far: set[str] = set()
    for statistic in ("median", "p_high"):
        grouped: dict[Group, dict[str, float]] = defaultdict(dict)
        for s in intensity.summaries:
            for channel, value in zip(s.channels, getattr(s, statistic), strict=True):
                if value is not None:
                    group = (s.condition, s.biological_repeat, channel)
                    grouped[group][s.source_relative_path] = value
        far |= {flag.images[0] for flag in far_flags(grouped, settings, statistic)}
    return far


def _to_check(flags: Iterable[Flag], bright: Mapping[str, tuple[float, Flag]]) -> list[Flag]:
    """Return a flag for each image to check: most questions first, then the largest difference.

    ``bright`` are the images much brighter or dimmer, with how much and their flag: the page gives
    the ratio of such an image, so its channel is that of the ratio.
    """
    by_image: dict[str, list[Flag]] = defaultdict(list)
    for flag in flags:
        by_image[flag.images[0]].append(flag)
    found = []
    for path, own in by_image.items():
        asked = {q for flag in own for q in flag.questions}
        if len(asked) >= MANY_QUESTIONS or path in bright:
            worst = bright[path][1] if path in bright else own[0]
            found.append(replace(worst, questions=tuple(q for q in QUESTIONS if q in asked)))
    return sorted(
        found,
        key=lambda f: (
            -len(f.questions),
            -bright[f.images[0]][0] if f.images[0] in bright else 0.0,
            -abs(f.distance or 0.0),
            f.images,
        ),
    )


__all__ = [
    "ALONE",
    "BRIGHTNESS",
    "LOGGED",
    "MANY_QUESTIONS",
    "NO_STANDARD",
    "QUESTIONS",
    "STANDS_OUT",
    "UNLIKE",
    "alone",
    "compared",
    "distances",
    "far_flags",
    "far_from_others",
    "few_reasons",
    "measured",
    "no_standard",
    "single_images",
    "typical_of",
    "unavailable",
    "unlike_others",
]
