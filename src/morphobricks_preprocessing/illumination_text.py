"""What the light check found, in plain words (:mod:`.illumination`).

One observation per biological repeat that has something to tell: what, in which channels, how
strong, what it does to a comparison and what to do. The run report's text and the report page
use the same sentences.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ._report_text import texts
from .description_rules import SINGLE
from .illumination import (
    ASSESSED,
    CORNER_LIMIT,
    FIELD,
    MIN_IMAGES,
    MIN_SIDE,
    SHADOW_DEPTH,
    flagged,
    picture_corners,
)
from .image_check_limits import LIGHT_CORNER, LIGHT_FEWEST

say = texts("light")

WHY = say("why", light_fewest=LIGHT_FEWEST, min_side=MIN_SIDE)
"""Why a group is not assessed, by reason."""

NOT_IN_RUN = say("not_in_run")
NOTHING = say("nothing", percent=100 * (1 - CORNER_LIMIT))
NOTHING_SOME = say("nothing_some")
"""The same where some repeats have too few images for all of it (:data:`FEW_IMAGES`)."""
FEW_IMAGES = say(
    "few_images",
    light_fewest=LIGHT_FEWEST,
    min_images=MIN_IMAGES - 1,
    percent=100 * (1 - LIGHT_CORNER),
)
LIMITS = say("limits")
"""What the values cannot tell, said whenever something was assessed."""
MEANING = say("meaning")
"""What a finding means, the same for every repeat."""
ONE_REPEAT = say("one_repeat")
EVERY_REPEAT = say("every_repeat")


def what_to_do(where: str, data: Mapping) -> tuple[str, ...]:
    """Return the steps after a finding of ``data``; ``where`` says where its picture is.

    Cleaning is for a fixed shadow only, the alignment for dark corners only.
    """
    found = [entry for entry in data["groups"] if flagged(entry)]
    causes = (("uneven", say("align")), ("shadow", say("clean")))
    asked = [step for key, step in causes if any(entry[key] for entry in found)]
    return (say("look", where=where), *asked, say("correct"), say("until_then"))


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


EVERY = say("every")
"""Said in place of a repeat's name where nobody described the repeats."""


def in_repeats(groups: Sequence[str]) -> str:
    """Return ``repeat`` or ``repeats`` and the names of ``groups``, or :data:`EVERY`."""
    return (
        EVERY
        if set(groups) == {SINGLE}
        else f"{'repeat' if len(groups) == 1 else 'repeats'} {_names(groups)}"
    )


def dark_corners(entry: Mapping) -> str:
    """Return which part of the image is darker than the centre, as the start of a sentence.

    From the picture of the pattern: the corners under :data:`.illumination.CORNER_LIMIT`. One
    channel of a repeat has a picture; for the others the place is not known.
    """
    dark = {name for name, value in picture_corners(entry).items() if value < CORNER_LIMIT}
    if not dark:
        return say("at_least_one_corner")
    if len(dark) == 4:
        return say("corners")
    if len(dark) == 1:
        return say("towards_corner", corner=dark.pop())
    sides = {side for name in dark for side in name.split() if all(side in n for n in dark)}
    if sides:
        return say("one_side", side=sides.pop())
    return say("named_corners", dark=" and ".join(sorted(dark)))


def corner_values(entry: Mapping) -> dict[str, float]:
    """Return each corner over the centre, the darkest as recorded; empty without a picture."""
    if corners := picture_corners(entry):
        corners[min(corners, key=corners.get)] = entry["darkest_corner"]
    return corners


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
            say(
                "shadow_found",
                every=EVERY if group == SINGLE else say("repeat_images", group=group),
                entry=_names([entry["channel"] for entry in shadows]),
                worst=_percent(worst["shadow_depth"]),
                worst_channel=worst["channel"],
                area=_percent(area),
            )
        )
    if uneven:
        dark = [entry["darkest_corner"] for entry in uneven]
        span = f"{min(dark):.2f}" + (f" to {max(dark):.2f}" if max(dark) > min(dark) else "")
        text = say("uneven_found", entry=_names([entry["channel"] for entry in uneven]), span=span)
        for entry in uneven:
            if corners := corner_values(entry):
                each = _names([f"{name} {value:.2f}" for name, value in corners.items()])
                text += f" In {entry['channel']}: {each}."
        sentences.append(text)
    if shadows and repeat:
        sentences.append(repeat)
    title = say("shadow_title") if shadows else say("uneven_title")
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
    for reason, why in WHY.items():
        entries = [entry for entry in data["groups"] if entry.get("reason") == reason]
        if entries:
            groups = sorted({entry["repeat_group"] for entry in entries})
            where = "" if groups == [SINGLE] else f"{in_repeats(groups)}; "
            channels = _names(list(dict.fromkeys(entry["channel"] for entry in entries)))
            lines.append(say("not_assessed", where=where, channels=channels, why=why))
    return lines


def weak_limits(data: Mapping) -> list[str]:
    """Return a line for the channels where only a stronger shadow than usual would show."""
    judged = [e for e in data["groups"] if e.get("shadow") is not None]
    weak = [e for e in judged if e["shadow_limit"] > SHADOW_DEPTH + 0.005]
    if not weak:
        return []
    named = _names([f"{in_repeats([e['repeat_group']])} {e['channel']}" for e in weak])
    limit = _percent(max(entry["shadow_limit"] for entry in weak))
    return [say("weak", named=named, limit=limit)]


def light_lines(data: Mapping) -> list[str]:
    """Return the lines of ``discovery_report.txt``; none for a report without the check."""
    light = data.get(FIELD)
    if light is None:
        return []
    assessed = sum(entry["status"] == ASSESSED for entry in light["groups"])
    count = len(light["groups"])
    lines = [say("assessed", assessed=assessed, count=count)]
    told = observations(light)
    for observation in told:
        lines.append(f"  {observation.title}")
        lines.extend(f"    {sentence}" for sentence in observation.sentences)
    if told:
        lines.extend(f"  {sentence}" for sentence in MEANING)
        lines.extend(say("to_do", step=step) for step in what_to_do(say("report_html"), light))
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
    "corner_values",
    "dark_corners",
    "few_images",
    "in_repeats",
    "light_lines",
    "not_assessed",
    "nothing",
    "observations",
    "weak_limits",
]
