"""What the light check found, in plain words (:mod:`.illumination`).

One observation per biological repeat that has something to tell: what, in which channels, how
strong, what it does to a comparison and what to do. The run report's text and the report page
use the same sentences.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .description_rules import SINGLE
from .illumination import (
    ASSESSED,
    COLOUR,
    CORNER_LIMIT,
    FEW,
    FIELD,
    MIN_IMAGES,
    MIN_SIDE,
    NO_LIGHT,
    NO_VALUES,
    REUSED,
    SAME_SCENE,
    SHADOW_DEPTH,
    SMALL,
    VOLUME,
    ZEROS,
    flagged,
    picture_corners,
)
from .image_check_limits import LIGHT_CORNER, LIGHT_FEWEST
from .validation import plural

WHY = {
    FEW: f"fewer than {LIGHT_FEWEST} images; with so few, a sample that happens "
    "to lie in one place looks like uneven light",
    COLOUR: "colour (RGB) images are not checked",
    VOLUME: "images kept as Z-stacks are not checked",
    SMALL: f"the images are under {MIN_SIDE} pixels wide or high",
    REUSED: "images were taken over from an earlier run without reading them again. To check "
    "them, run again and recompute everything (command line: --mode full)",
    SAME_SCENE: "every image is bright at the same place, as in one position imaged many times, "
    "with a bright reflection or with a sample that always lies in the middle, so the light cannot "
    "be told from the sample. A shadow may be there: look at a few images",
    NO_LIGHT: "the usual image has nearly the same value everywhere, as with few labelled objects "
    "on an even background, in images already corrected or in saturated images, so a shadow "
    "would not show",
    NO_VALUES: "too few images can be used: in the others at least half of the image is zero, or a "
    "pixel is not a number",
    ZEROS: "the same part of the images is zero, as with a black border, dead columns of the "
    "camera or a background cut to zero, so the light cannot be measured there",
}
"""Why a group is not assessed, by reason."""
FEW_BEFORE = (
    f"fewer than {MIN_IMAGES} images: this run was made by an earlier version, which judged none "
    f"of these. With {LIGHT_FEWEST} images or more, uneven light can now be checked: run again and "
    "recompute everything (command line: --mode full)"
)
"""The same for :data:`.illumination.FEW` in a report of version 1."""

NOT_IN_RUN = "Not assessed in this run: its report holds no light check."
NOTHING = (
    "Nothing found: no fixed shadow, and no corner more than 20 % darker than the centre, in what "
    "was assessed."
)
NOTHING_SOME = "Nothing found in what was assessed."
"""The same where some repeats have too few images for all of it (:data:`FEW_IMAGES`)."""
FEW_IMAGES = (
    f"Where a repeat has {LIGHT_FEWEST} to {MIN_IMAGES - 1} images, only strong uneven light is "
    f"looked for (a corner more than {100 * (1 - LIGHT_CORNER):.0f} % darker than the centre; this "
    "limit is provisional), and no fixed shadow: with so few images, a sample that lies in one "
    "place looks like one."
)
LIMITS = (
    "Pixel values are used as stored: a camera offset (the value of an image without light) is "
    "not taken off. With an offset, shadows and dark corners look weaker than they are, and can "
    "be missed altogether.",
    "A shadow in only some images of a repeat looks weaker, or is missed.",
)
"""What the values cannot tell, said whenever something was assessed."""
MEANING = (
    "What lies at a dark place looks dimmer than it is, so part of a difference in brightness is "
    "the place in the image.",
    "Uneven lighting gives dark corners, and dirt in the light path a shadow. When only one side "
    "is dark, the light may be tilted, or the sample, which then leaves the focus or the Z-stack "
    "there. A sample with a structure of its own (fibres, tissue), one that always lies at the "
    "same place (a pattern, a spheroid, a round well), or a border added to the images can look "
    "the same.",
)
"""What a finding means, the same for every repeat."""
ONE_REPEAT = (
    "The images are grouped by biological repeat, so this shadow and the repeat cannot be told "
    "apart: a difference between repeats can come from the light."
)
EVERY_REPEAT = (
    "Every repeat has a shadow. Where the pictures show the same one, it changes the repeats "
    "alike; where they differ, a difference between repeats can come from the light."
)
_LOOK = "Look at the picture{where}, then at a few images, to see whether the pattern is real."
_ALIGN = (
    "If it is the light, not your sample: before the next acquisition, have the alignment of the "
    "lamp or laser and the field stop checked. Cleaning does not cure it. If the sample was "
    "tilted, level it next time."
)
_CLEAN = (
    "If the shadow is dirt, not your sample: clean the light path (camera window, filters, "
    "objective) before the next acquisition."
)
_CORRECT = (
    "For these images, use a flat-field (shading) correction made for this repeat and channel, "
    "from blank images or from all its images (for example BaSiC or CellProfiler), before "
    "measuring intensities. Preprocessing corrects nothing."
)
_UNTIL_THEN = (
    "Until then, do not compare the brightness in a dark area with that elsewhere in the image, "
    "also not inside one repeat."
)


def what_to_do(where: str, data: Mapping) -> tuple[str, ...]:
    """Return the steps after a finding of ``data``; ``where`` says where its picture is.

    Cleaning is for a fixed shadow only, the alignment for dark corners only.
    """
    found = [entry for entry in data["groups"] if flagged(entry)]
    causes = (("uneven", _ALIGN), ("shadow", _CLEAN))
    asked = [step for key, step in causes if any(entry[key] for entry in found)]
    return (_LOOK.format(where=where), *asked, _CORRECT, _UNTIL_THEN)


@dataclass(frozen=True)
class Observation:
    """What to tell about one biological repeat (and image size): a title and sentences."""

    group: str
    title: str
    sentences: tuple[str, ...]
    picture: Mapping | None = None
    picture_channel: str = ""


def _names(channels: Sequence[str]) -> str:
    return ", ".join(channels)


EVERY = "all images (repeats not described)"
"""Said in place of a repeat's name where nobody described the repeats."""


def in_repeats(groups: Sequence[str]) -> str:
    """Return ``repeat`` and the names of ``groups``, or :data:`EVERY`."""
    return EVERY if set(groups) == {SINGLE} else f"repeat {_names(groups)}"


def dark_corners(entry: Mapping) -> str:
    """Return which part of the image is darker than the centre, as the start of a sentence.

    From the picture of the pattern: the corners under :data:`.illumination.CORNER_LIMIT`. One
    channel of a repeat has a picture; for the others the place is not known.
    """
    dark = {name for name, value in picture_corners(entry).items() if value < CORNER_LIMIT}
    if not dark:
        return "At least one corner is"
    if len(dark) == 4:
        return "The corners are"
    if len(dark) == 1:
        return f"The image towards the {dark.pop()} corner is"
    sides = {side for name in dark for side in name.split() if all(side in n for n in dark)}
    if sides:
        return f"The {sides.pop()} of the image is"
    return f"The {' and '.join(sorted(dark))} corners are"


def _percent(share: float) -> str:
    return f"{100 * share:.1f} %" if share < 0.1 else f"{100 * share:.0f} %"


def few_images(data: Mapping) -> list[str]:
    """Return what was not looked for in assessed groups of few images; none without any."""
    few = any(e["status"] == ASSESSED and e["shadow"] is None for e in data["groups"])
    return [FEW_IMAGES] if few else []


def nothing(data: Mapping) -> str:
    """Return what "nothing found" means for the groups assessed."""
    return NOTHING_SOME if few_images(data) else NOTHING


def observations(data: Mapping) -> list[Observation]:
    """Return one observation per repeat with a finding, from the report's ``illumination``."""
    entries = data["groups"]
    repeats = {entry["repeat_group"] for entry in entries}
    found: dict[tuple, list[Mapping]] = {}
    for entry in entries:
        if flagged(entry):
            found.setdefault((entry["repeat_group"], *entry["size"]), []).append(entry)
    dark = {entry["repeat_group"] for entry in entries if entry.get("shadow")}
    repeat = "" if len(repeats) < 2 else EVERY_REPEAT if dark == repeats else ONE_REPEAT
    return [_observation(key[0], members, repeat) for key, members in found.items()]


def _observation(group: str, entries: Sequence[Mapping], repeat: str) -> Observation:
    """Return the observation of one repeat from its channels with a finding.

    ``repeat`` is what a shadow does to a comparison of the repeats; empty with one repeat.
    """
    shadows = [entry for entry in entries if entry["shadow"]]
    uneven = [entry for entry in entries if entry["uneven"]]
    sentences = []
    if shadows:
        worst = max(shadows, key=lambda entry: entry["shadow_depth"])
        area = max(entry["shadow_area"] for entry in shadows)
        sentences.append(
            f"One or more dark areas are at the same place in "
            f"{EVERY if group == SINGLE else f'the images of repeat {group}'}, in "
            f"{_names([entry['channel'] for entry in shadows])}: up to "
            f"{_percent(worst['shadow_depth'])} darker than their surroundings (in "
            f"{worst['channel']}), and up to {_percent(area)} of the image in all."
        )
    if uneven:
        dark = [entry["darkest_corner"] for entry in uneven]
        span = f"{min(dark):.2f}" + (f" to {max(dark):.2f}" if max(dark) > min(dark) else "")
        text = (
            f"The light is uneven in {_names([entry['channel'] for entry in uneven])}: the "
            f"darkest corner has {span} times the brightness of the centre."
        )
        for entry in uneven:
            if corners := picture_corners(entry):
                corners[min(corners, key=corners.get)] = entry["darkest_corner"]  # as recorded
                each = _names([f"{name} {value:.2f}" for name, value in corners.items()])
                text += f" In {entry['channel']}: {each}."
        sentences.append(text)
    if shadows and repeat:
        sentences.append(repeat)
    title = "A fixed shadow in the images" if shadows else "Uneven light"
    shown = next((entry for entry in entries if "picture" in entry), None)
    return Observation(
        group,
        f"{title}: {in_repeats([group])}",
        tuple(sentences),
        None if shown is None else shown["picture"],
        "" if shown is None else shown["channel"],
    )


def not_assessed(data: Mapping) -> list[str]:
    """Return one line per reason for what was not assessed, naming the repeats and channels."""
    lines = []
    before = {FEW: FEW_BEFORE} if data["version"] == "1" else {}
    for reason, why in {**WHY, **before}.items():
        entries = [entry for entry in data["groups"] if entry.get("reason") == reason]
        if entries:
            groups = sorted({entry["repeat_group"] for entry in entries})
            where = "" if groups == [SINGLE] else f"{in_repeats(groups)}; "
            channels = _names(list(dict.fromkeys(entry["channel"] for entry in entries)))
            lines.append(f"Not assessed ({where}{channels}): {why}.")
    return lines


def weak_limits(data: Mapping) -> list[str]:
    """Return a line for the channels where only a stronger shadow than usual would show."""
    judged = [e for e in data["groups"] if e.get("shadow") is not None]
    weak = [e for e in judged if e["shadow_limit"] > SHADOW_DEPTH + 0.005]
    if not weak:
        return []
    named = _names([f"{in_repeats([e['repeat_group']])} {e['channel']}" for e in weak])
    limit = _percent(max(entry["shadow_limit"] for entry in weak))
    return [
        f"The images differ much from each other in {named}: shadows under about {limit} are "
        "missed there, and stronger ones can be. More images make the check finer."
    ]


def light_lines(data: Mapping) -> list[str]:
    """Return the lines of ``discovery_report.txt``; none for a report without the check."""
    light = data.get(FIELD)
    if light is None:
        return []
    assessed = sum(entry["status"] == ASSESSED for entry in light["groups"])
    count = len(light["groups"])
    lines = [
        f"Light (fixed shadows, uneven light): {assessed} of {plural(count, 'group')} assessed"
    ]
    told = observations(light)
    for observation in told:
        lines.append(f"  {observation.title}")
        lines.extend(f"    {sentence}" for sentence in observation.sentences)
    if told:
        lines.extend(f"  {sentence}" for sentence in MEANING)
        lines.extend(f"  To do: {step}" for step in what_to_do(" in report.html", light))
    elif assessed:
        lines.append(f"  {nothing(light)}")
    if assessed:
        lines.extend(f"  {sentence}" for sentence in LIMITS)
    notes = (*few_images(light), *weak_limits(light), *not_assessed(light))
    return lines + [f"  {line}" for line in notes]


__all__ = [
    "EVERY",
    "LIMITS",
    "MEANING",
    "NOTHING",
    "NOT_IN_RUN",
    "Observation",
    "what_to_do",
    "WHY",
    "dark_corners",
    "few_images",
    "in_repeats",
    "light_lines",
    "not_assessed",
    "nothing",
    "observations",
    "weak_limits",
]
