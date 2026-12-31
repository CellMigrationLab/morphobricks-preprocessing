"""Images unlike the others of their condition, biological repeat and channel.

:func:`far_from_others` is the one rule: normalization's own for the brightness of an image
(contract section 7.2). A value is far from the others when it is more than ``outlier_limit``
robust spreads from their middle, in a group of ``min_images`` images or more; both limits are
those of the run. :func:`unlike_others` applies it to the measures of ``image_qc.csv`` and groups
them in :data:`QUESTIONS`, as several measures of one thing are not several findings. Focus has
its own check (:mod:`.image_focus`).

An image that stands out is something to look at, never a verdict: nothing is left out. Pure.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from statistics import median, stdev

import numpy as np
from morphobricks_normalization.checks import IntensityCheckSettings, intensity_checks
from morphobricks_normalization.issues import IMAGE_INTENSITY_OUTLIER
from morphobricks_normalization.normalization import NORMAL_CONSISTENCY
from morphobricks_normalization.summaries import ImageSummary

from .image_checks_model import CheckResult, Flag, result_of
from .image_qc_table import IDENTITY
from .image_type import RGB
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_findings import StandOut, standing_out
from .report_page_front import in_named_series, series_of
from .report_page_model import PageInputs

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
"""Why an image is not checked (in words: ``reasons`` of ``image_findings.toml``)."""

Group = tuple[str, str, str]
"""A condition, a biological repeat and a channel (or a mask)."""
Values = Mapping[Group, Mapping[str, float]]
"""One measure: its value of each image, by group and path."""


def single_images(files: Iterable[FileEntry], image_type: str) -> dict[str, str]:
    """Return why images are no single images of their own: stacks, films and colour, by path.

    A film saved as one file for each time point counts as a film.
    """
    files = list(files)
    moving = {path for paths in series_of(f.relative_path for f in files) for path in paths}
    reasons = {}
    for f in files:
        if image_type == RGB:
            reasons[f.relative_path] = COLOUR
        elif f.image_kind == VOLUME or f.z_count > 1:
            reasons[f.relative_path] = STACK
        elif f.t_count > 1 or f.relative_path in moving:
            reasons[f.relative_path] = FILM
    return reasons


def far_from_others(
    values: Mapping[str, float], settings: IntensityCheckSettings, *, logged: bool = False
) -> dict[str, float]:
    """Return the images far from the others, and how many spreads (below 0: lower).

    Empty for a group under ``min_images``, or one whose other images all have the same value.
    """
    used = {p: math.log(v) for p, v in values.items() if v > 0} if logged else dict(values)
    # Normalization's check, given this measure in place of the median brightness.
    named = {
        path
        for issue in intensity_checks([_as_summary(p, v) for p, v in used.items()], settings)
        if issue.code == IMAGE_INTENSITY_OUTLIER
        for path in issue.items
    }
    return {path: _spreads(used, path) for path in used if path in named}


def _as_summary(path: str, value: float) -> ImageSummary:
    """Return a measure of an image as the brightness check reads it."""
    one, none = (float(value),), (None,)
    dtype = np.dtype(np.float64)
    return ImageSummary(
        path, "", "", "", dtype, (1.0, 99.8), ("value",), one, none, none, none, none
    )


def _spreads(values: Mapping[str, float], path: str) -> float:
    """Return how many robust spreads of the others an image named is from their middle."""
    others = [value for other, value in values.items() if other != path]
    middle = median(others)
    spread = NORMAL_CONSISTENCY * median(abs(value - middle) for value in others)
    return (values[path] - middle) / (spread or stdev(others))


def typical_of(values: Mapping[str, float], without: Iterable[str] = ()) -> str:
    """Return the image with the middle value, one of ``without`` only when there is no other."""
    middle, left_out = median(values.values()), set(without)
    return min(values, key=lambda path: (path in left_out, abs(values[path] - middle), path))


def far_flags(
    grouped: Values, settings: IntensityCheckSettings, measure: str, question: str = ""
) -> list[Flag]:
    """Return a flag for each image of ``grouped`` that is far from its group."""
    flags = []
    for (_, _, channel), values in grouped.items():
        far = far_from_others(values, settings, logged=measure in LOGGED)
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


def measured(inputs: PageInputs, measure: str, without: Iterable[str]) -> Values:
    """Return one measure of ``image_qc.csv`` by group; of a film, the middle of its time points."""
    left_out, planes = set(without), defaultdict(lambda: defaultdict(list))
    condition, repeat = IDENTITY.index("condition"), IDENTITY.index("biological_repeat")
    for row in inputs.qc_rows or ():
        value = getattr(row.qc, measure)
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
    measure.
    """
    images = [f.relative_path for f in inputs.manifest.files]
    intensity = inputs.findings.intensity
    if intensity is None:
        return unavailable(inputs, UNLIKE, STANDS_OUT)
    settings, moving = intensity.settings, in_named_series(inputs)
    stacks = {f.relative_path: STACK for f in inputs.manifest.files if f.image_kind == VOLUME}
    reasons = {**dict.fromkeys(moving, FILM), **stacks}
    flags, judged, valued = [], set(), set()
    for question, measures in QUESTIONS.items():
        for measure in measures:
            grouped = measured(inputs, measure, reasons)
            judged |= compared(grouped.values(), settings)
            valued |= {path for values in grouped.values() for path in values}
            flags += far_flags(grouped, settings, measure, question)
    bright = [i for i in standing_out(intensity) if i.path not in moving]
    flags += [_brightness(item) for item in bright]
    flags += [
        Flag((p,), questions=(BRIGHTNESS,)) for p in inputs.findings.smaller if p not in moving
    ]
    if inputs.qc_rows is None:  # only the brightness could be compared
        reasons = {**dict.fromkeys(images, UNAVAILABLE), **reasons}
    else:
        reasons = few_reasons(images, reasons, judged, valued)
    limit = settings.outlier_limit
    flags.sort(key=lambda f: (-abs(f.distance or 0.0), f.images, f.channel or "", f.measure))
    check = _to_check(flags, {item.path: item.change for item in bright})
    return (
        result_of(UNLIKE, images, reasons, check, limit),
        result_of(STANDS_OUT, images, reasons, flags, limit),
    )


def _to_check(flags: Iterable[Flag], bright: Mapping[str, float]) -> list[Flag]:
    """Return a flag for each image to check: most questions first, then the largest difference.

    ``bright`` are the images much brighter or dimmer, with how much.
    """
    by_image: dict[str, list[Flag]] = defaultdict(list)
    for flag in flags:
        by_image[flag.images[0]].append(flag)
    found = []
    for path, own in by_image.items():
        asked = {q for flag in own for q in flag.questions}
        if len(asked) >= MANY_QUESTIONS or path in bright:
            worst = own[0]
            found.append(
                Flag(
                    (path,),
                    worst.channel,
                    worst.score,
                    worst.typical,
                    worst.typical_score,
                    worst.distance,
                    worst.measure,
                    questions=tuple(q for q in QUESTIONS if q in asked),
                )
            )
    return sorted(
        found,
        key=lambda f: (
            -len(f.questions),
            -bright.get(f.images[0], 0.0),
            -abs(f.distance or 0.0),
            f.images,
        ),
    )


__all__ = [
    "BRIGHTNESS",
    "LOGGED",
    "MANY_QUESTIONS",
    "QUESTIONS",
    "STANDS_OUT",
    "UNLIKE",
    "compared",
    "far_flags",
    "far_from_others",
    "few_reasons",
    "measured",
    "single_images",
    "typical_of",
    "unavailable",
    "unlike_others",
]
