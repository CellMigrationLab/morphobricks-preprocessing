"""The steps between frames or planes of images, compared within and between conditions.

One rule for the time between frames (:mod:`.frame_intervals`, #749) and the distance between
the planes of Z-stacks (:mod:`.z_steps`, #750): images of one condition whose steps differ are
one warning, naming the folders (biological and technical repeats) of each step; conditions
whose images agree but that differ from each other are another. Nothing is corrected.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass

from ._report_text import texts
from .validation import ValidationIssue, told

say = texts("steps")


@dataclass(frozen=True)
class ImageStep:
    """One image's step: its path, its labels (condition first) and the step."""

    path: str
    labels: tuple[str, str, str]
    value: float


@dataclass(frozen=True)
class StepWords:
    """How a kind of step is compared and named in its warnings.

    ``code`` is the warning's, with its words in ``report_text/warnings.toml``, and ``text``
    writes one step.
    """

    code: str
    tolerance: float
    text: Callable[[float], str]


ROUNDING = 1e-9
"""Added to a tolerance, for the rounding of the steps: without it 0.99 and 1 differ by more than
1 %. It covers a step of 0.1 taken from a stage height of 10,000; no stage or clock is as exact."""


def same_step(a: float, b: float, tolerance: float) -> bool:
    """Return True when two steps differ by at most ``tolerance`` of the larger."""
    return abs(a - b) <= (tolerance + ROUNDING) * max(a, b)


def even_steps(steps: tuple[float, float, float], tolerance: float) -> bool:
    """Return True when the shortest and longest steps are within ``tolerance`` of the mean."""
    low, mean, high = steps
    limit = (tolerance + ROUNDING) * mean
    return low > 0 and mean - low <= limit and high - mean <= limit


def step_warnings(images: Iterable[ImageStep], words: StepWords) -> list[ValidationIssue]:
    """Return the warnings about steps that differ: within, then between, conditions."""
    by_condition = defaultdict(list)
    for image in images:
        by_condition[image.labels[0]].append(image)
    found, agreed = [], {}
    for condition, members in sorted(by_condition.items()):
        groups = _groups(members, words.tolerance)
        if len(groups) == 1:
            agreed[condition] = members
            continue
        parts = "; ".join(_group_text(group, words) for group in groups)
        found.append(
            told(
                words.code,
                sorted(image.path for group in groups[1:] for image in group),
                between=say("images_of_condition", condition=condition)
                if condition
                else say("images_of_folder"),
                parts=parts,
                tolerance=words.tolerance,
            )
        )
    return [*found, *_between(agreed, words)]


def _between(agreed: Mapping[str, Sequence[ImageStep]], words: StepWords) -> list[ValidationIssue]:
    """Warn when conditions whose images agree have different steps."""
    if len(agreed) < 2:
        return []
    mean = {c: sum(i.value for i in images) / len(images) for c, images in agreed.items()}
    order = sorted(agreed, key=lambda c: (mean[c], c))
    groups: list[list[str]] = []
    for condition in order:
        if groups and same_step(mean[groups[-1][0]], mean[condition], words.tolerance):
            groups[-1].append(condition)
        else:
            groups.append([condition])
    if len(groups) == 1:
        return []
    groups.sort(key=lambda group: (-len(group), mean[group[0]]))
    parts = "; ".join(
        say(
            "step_of_conditions",
            step=range_text([mean[c] for c in group], words.text),
            n=len(group),
            conditions=", ".join(group),
        )
        for group in groups
    )
    return [
        told(
            words.code,
            sorted(i.path for group in groups[1:] for c in group for i in agreed[c]),
            between=say("between_conditions"),
            parts=parts,
            tolerance=words.tolerance,
        )
    ]


def _groups(images: Sequence[ImageStep], tolerance: float) -> list[list[ImageStep]]:
    """Group images by step, the largest group first (then the shortest step).

    Sorted by step, an image joins the group whose shortest step it is the same as.
    """
    groups: list[list[ImageStep]] = []
    for image in sorted(images, key=lambda i: (i.value, i.path)):
        if groups and same_step(groups[-1][0].value, image.value, tolerance):
            groups[-1].append(image)
        else:
            groups.append([image])
    return sorted(groups, key=lambda group: (-len(group), group[0].value))


def _group_text(group: Sequence[ImageStep], words: StepWords) -> str:
    """Return a group's step and image count, with its folders below the condition."""
    step = range_text([i.value for i in group], words.text)
    names = sorted({"/".join(filter(None, image.labels[1:])) for image in group} - {""})
    if not names:
        return say("step_of_images", step=step, n=len(group))
    return say("step_of_folders", step=step, n=len(group), folders=", ".join(names))


def range_text(values: Sequence[float], text: Callable[[float], str]) -> str:
    """Return one step, or the range of a group's steps."""
    low, high = min(values), max(values)
    return text(low) if low == high else say("range", low=text(low), high=text(high))


__all__ = [
    "ImageStep",
    "StepWords",
    "even_steps",
    "range_text",
    "same_step",
    "step_warnings",
]
