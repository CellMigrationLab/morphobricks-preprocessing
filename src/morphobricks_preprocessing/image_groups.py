"""Comparisons of an image with the others of its condition, biological repeat and channel.

:func:`unlike_others` gives the images above the limit of :mod:`.image_unlike`, and why others
have no value. The other functions are shared by the checks of single images: the measures of
``image_qc.csv`` by group (:func:`measured`), and the rule for the outlines of an image
(:func:`far_from_others`), normalization's own for one value (contract section 7.2): far from the
others when more than ``outlier_limit`` robust spreads from their middle, in a group of
``min_images`` images or more; both limits are those of the run.

The spread of a few images is badly known, and often far too small. So a group is never judged by
a spread smaller than the usual one of the run's groups (:func:`far_flags`), and a group no other
can lend its spread to is judged from :data:`.image_check_limits.FEWEST_ALONE` images on
(:func:`alone`).

An image named is something to look at, never a verdict: nothing is left out. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping
from operator import attrgetter
from statistics import median, stdev

import numpy as np
from morphobricks_normalization.checks import IntensityCheckSettings, intensity_checks
from morphobricks_normalization.issues import IMAGE_INTENSITY_OUTLIER
from morphobricks_normalization.normalization import NORMAL_CONSISTENCY
from morphobricks_normalization.summaries import ImageSummary

from .image_check_limits import FEWEST_ALONE, UNLIKE_LIMIT
from .image_checks_model import CheckResult, Flag, result_of
from .image_qc import ImageQc
from .image_qc_table import IDENTITY
from .image_type import RGB
from .image_unlike import Unlike
from .intensity import UNLIKE
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_front import in_named_series, series_of
from .report_page_model import PageInputs
from .stack_sum import summed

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


def far_flags(grouped: Values, settings: IntensityCheckSettings, measure: str) -> list[Flag]:
    """Return a flag for each image of ``grouped`` that is far from its group.

    Its spreads are never smaller than the usual one of the groups of its channel.
    """
    flags, usual = [], _usual_spreads(grouped, settings)
    for group, values in grouped.items():
        channel = group[2]
        far = far_from_others(values, settings, least=usual.get(channel, 0.0))
        if not far:
            continue
        typical = typical_of(values, far)
        flags += [
            Flag((path,), channel, values[path], typical, values[typical], distance, measure)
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


def unavailable(inputs: PageInputs, *codes: str) -> tuple[CheckResult, ...]:
    """Return the results of checks that cannot run without the recorded measures; () with them."""
    if inputs.findings.intensity is not None and inputs.qc_rows is not None:
        return ()
    images = [f.relative_path for f in inputs.manifest.files]
    reasons = dict.fromkeys(images, UNAVAILABLE)
    reasons |= single_images(inputs.manifest.files, inputs.manifest.image_type)
    return tuple(result_of(code, images, reasons) for code in codes)


def _unlike_reasons(inputs: PageInputs) -> dict[str, str]:
    """Return why the time points of films and the Z-stacks without a sum are not compared."""
    stacks = {f.relative_path for f in inputs.manifest.files if f.image_kind == VOLUME}
    films = dict.fromkeys(in_named_series(inputs), FILM)
    return films | dict.fromkeys(stacks - summed(inputs.run_report), STACK)


def unlike_judged(inputs: PageInputs) -> dict[str, Unlike]:
    """Return the value of each image that is judged, the most unusual first."""
    if unavailable(inputs, UNLIKE):
        return {}
    apart, values = _unlike_reasons(inputs), inputs.findings.intensity.unlike
    found = {p: v for p, v in values.items() if p not in apart and v.value is not None}
    return dict(sorted(found.items(), key=lambda item: (-item[1].value, item[0])))


def most_unusual(inputs: PageInputs, least: int = 0) -> list[Flag]:
    """Return the images above the limit, the largest value first; ``least`` images or more.

    A flag holds the image's value, its most unusual channel, and the image of its repeat that is
    nearest to the others in that channel.
    """
    found = unlike_judged(inputs)
    number = max(least, sum(v.named for v in found.values()))
    repeats, flags = defaultdict(list), []
    summaries = inputs.findings.intensity.summaries if found else ()
    place = {s.source_relative_path: (s.condition, s.biological_repeat) for s in summaries}
    for path in found:
        repeats[place[path]].append(path)
    for path, own in list(found.items())[:number]:
        usual = usual_of(found, repeats[place[path]], own.channel)
        flags.append(Flag((path,), own.channel, own.value, usual, measure=UNLIKE))
    return flags


def unlike_others(inputs: PageInputs) -> CheckResult:
    """Return the images named by :mod:`.image_unlike`, the largest value first."""
    images = [f.relative_path for f in inputs.manifest.files]
    if none := unavailable(inputs, UNLIKE):
        return none[0]
    valued = set(inputs.findings.intensity.unlike)
    reasons = few_reasons(images, _unlike_reasons(inputs), set(unlike_judged(inputs)), valued)
    return result_of(UNLIKE, images, reasons, most_unusual(inputs), UNLIKE_LIMIT)


def usual_of(values: Mapping[str, Unlike], paths: Iterable[str], channel: str) -> str | None:
    """Return the image of ``paths`` nearest to the others in ``channel``, none that is named."""
    known = {p: values[p] for p in paths if p in values and not values[p].named}
    near = {p: v.channels[channel] for p, v in known.items() if channel in (v.channels or {})}
    return min(near, key=lambda path: (near[path], path)) if near else None


__all__ = [
    "ALONE",
    "NO_STANDARD",
    "alone",
    "compared",
    "distances",
    "far_flags",
    "far_from_others",
    "few_reasons",
    "measured",
    "most_unusual",
    "no_standard",
    "single_images",
    "typical_of",
    "unavailable",
    "unlike_judged",
    "unlike_others",
    "usual_of",
]
