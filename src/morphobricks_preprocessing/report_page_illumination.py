"""The report page's part on uneven light and fixed shadows (:mod:`.illumination`).

:func:`illumination_overview` is one card with, per biological repeat that has a finding, the
observation and the picture of the pattern; then what was assessed, in a table.
:func:`light_card` puts a finding among the first things to look at, :func:`light_text` and
:func:`light_short` say it in "What was checked" and in the line of the first card. All read the
run's own report only, so the page the mask step writes again shows the same. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from .description_rules import SINGLE
from .illumination import ASSESSED, COLOUR, FIELD, flagged
from .illumination import VOLUME as Z_STACKS
from .illumination_text import (
    EVERY,
    LIMITS,
    MEANING,
    NOT_IN_RUN,
    dark_corners,
    few_images,
    in_repeats,
    not_assessed,
    nothing,
    observations,
    weak_limits,
    what_to_do,
)
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc, table_html
from .report_page_design import named
from .report_page_model import About, Action, PageInputs
from .size_checks import role_size
from .validation import plural

KEY, TITLE = "light", "Uneven light and fixed shadows"
INTRO = (
    "The usual brightness at each place of the image, over all the images of one biological repeat "
    "and channel. The sample differs from image to image; dirt and uneven light stay. An "
    "observation: no image is corrected or left out."
)


NO_ROOM = "The picture was left out to keep the page within its size limit."


def _light(inputs: PageInputs) -> Mapping | None:
    light = None if inputs.run_report is None else inputs.run_report.get(FIELD)
    return light if isinstance(light, Mapping) else None


def has_light_pictures(inputs: PageInputs) -> bool:
    """Return whether the card has pictures to leave out."""
    light = _light(inputs)
    return light is not None and any(entry.get("picture") for entry in light["groups"])


def without_light_pictures(inputs: PageInputs) -> PageInputs:
    """Return ``inputs`` without the card's pictures, for a page with no room for them."""
    light = _light(inputs)
    if light is None:
        return inputs
    groups = [{**e, "picture": None} if "picture" in e else e for e in light["groups"]]
    return replace(inputs, run_report={**inputs.run_report, FIELD: {**light, "groups": groups}})


def _found(light: Mapping) -> tuple[list[Mapping], list[Mapping]]:
    """Return the repeats and channels with uneven light, and those with a fixed shadow."""
    entries = [entry for entry in light["groups"] if flagged(entry)]
    return [e for e in entries if e["uneven"]], [e for e in entries if e["shadow"]]


def _what(light: Mapping, counted: bool = False) -> str:
    """Return what was found, in a few words; empty without a finding.

    ``counted`` adds in how many repeats, for each: they need not be the same repeats.
    """
    names = zip(("uneven light", "a fixed shadow"), _found(light), strict=True)
    return " and ".join(
        f"{name} {_counted(_repeats(entries))}" if counted else name
        for name, entries in names
        if entries
    )


def _counted(groups: Sequence[str]) -> str:
    """Return in how many repeats, or that nobody described them."""
    return f"over {EVERY}" if groups == [SINGLE] else f"in {plural(len(groups), 'repeat')}"


def _repeats(entries: Sequence[Mapping]) -> list[str]:
    return sorted({entry["repeat_group"] for entry in entries})


def _where(entries: Sequence[Mapping]) -> str:
    """Return the repeats of ``entries``, a few by name, or that nobody described them."""
    groups = _repeats(entries)
    return f"over {EVERY}" if groups == [SINGLE] else f"in repeat {named(groups)}"


def _place(uneven: Sequence[Mapping], worst: Mapping) -> str:
    """Return which part of the image is dark, where that is the same in every repeat named.

    Only the pictured channels are known by side: without ``worst``, the channel named, among
    them, no side is said.
    """
    known = {dark_corners(entry) for entry in uneven if entry.get("picture")}
    pictured = {entry["repeat_group"] for entry in uneven if entry.get("picture")}
    if worst.get("picture") and len(known) == 1 and pictured == set(_repeats(uneven)):
        return known.pop()
    return dark_corners({})


def light_card(inputs: PageInputs) -> list[Action]:
    """Return the card on uneven light and fixed shadows; none without a finding."""
    light = _light(inputs)
    if light is None or not (what := _what(light)):
        return []
    uneven, shadows = _found(light)
    text = ""
    if uneven:
        worst = min(uneven, key=lambda entry: entry["darkest_corner"])
        text += (
            f"{_place(uneven, worst)} darker than the centre {_where(uneven)}: down to "
            f"{worst['darkest_corner']:.2f} times the centre ({worst['channel']}). "
        )
    if shadows:
        worst = max(shadows, key=lambda entry: entry["shadow_depth"])
        text += (
            f"One or more areas are always darker {_where(shadows)}: up to "
            f"{100 * worst['shadow_depth']:.0f} % darker than their surroundings "
            f"({worst['channel']}). "
        )
    text += MEANING[0]
    if any(entry["shadow"] is None for entry in uneven):
        text = " ".join([text, *few_images(light)])
    return [
        Action(
            "check",
            f"{what.capitalize()}: the sample looks dimmer at some places of the image",
            text,
            what_to_do(" of the pattern (link below)", light),
            f'<p><a href="#{KEY}">Go to the pictures and the values</a></p>',
            about=_about(inputs, [*uneven, *shadows]),
        )
    ]


def _about(inputs: PageInputs, entries: Sequence[Mapping]) -> About:
    """Return the finding as data: the conditions are those with an image in a group named.

    The groups are the check's (:func:`.illumination.illumination_data`): the images of one
    repeat and size that have the channel, Z-stacks kept in 3-D apart (never assessed).
    """
    conditions = [
        f.labels[0] for f in inputs.manifest.files if any(_is_in(inputs, f, e) for e in entries)
    ]
    channels = tuple(entry["channel"] for entry in entries)
    return About("uneven_light", channels=channels, conditions=tuple(conditions))


def _is_in(inputs: PageInputs, file: FileEntry, entry: Mapping) -> bool:
    """Return whether an image is one of those a group of the check was measured on."""
    known = file.shape is not None and file.roles is not None
    return (
        file.image_kind != VOLUME
        and inputs.repeat_names.get(file.labels[:2], file.labels[1]) == entry["repeat_group"]
        and entry["channel"] in file.channel_ids
        and (not known or role_size(file.shape, file.roles) == tuple(entry["size"]))
    )


def light_short(inputs: PageInputs) -> str:
    """Return the finding in a few words, for one line; empty without one."""
    light = _light(inputs)
    what = "" if light is None else _what(light, counted=True)
    return f"{what}, which can change the intensities you measure" if what else ""


def light_text(inputs: PageInputs) -> str:
    """Return what was found or not in the light, and how much of the run was assessed."""
    light = _light(inputs)
    if light is None:
        return NOT_IN_RUN
    entries = light["groups"]
    done = sum(entry["status"] == ASSESSED for entry in entries)
    if not done:
        return " ".join(not_assessed(light)) or NOT_IN_RUN
    part = "" if done == len(entries) else (
        f"Assessed in {done} of {len(entries)} channels only, counted per repeat. "
    )  # fmt: skip
    if not (short := light_short(inputs)):
        return " ".join([part + nothing(light), *few_images(light)])
    return f"{part}{short[0].upper()}{short[1:]}: see the card on it."


def light_gap(inputs: PageInputs) -> str:
    """Return the page's lines on light not assessed, or only in part; empty when all was.

    Z-stacks kept in 3-D and colour images are left to
    :func:`.report_page_front.not_looked_at`, which names them with the other checks.
    """
    if (light := _light(inputs)) is None:
        return f"{TITLE}: {NOT_IN_RUN}"
    rest = [e for e in light["groups"] if e.get("reason") not in (COLOUR, Z_STACKS)]
    lines = [*few_images({"groups": rest}), *not_assessed({"groups": rest})]
    return f"{TITLE}: {' '.join(lines)}" if lines else ""


def illumination_overview(inputs: PageInputs) -> tuple[str, str, str]:
    """Return ``(key, title, markup)`` of the card, as the page's other overview cards."""
    light = _light(inputs)
    body = _note(NOT_IN_RUN) if light is None else _body(light)
    shown = light is not None and any("shadow" in entry for entry in light["groups"])
    intro = _note(INTRO) if shown else ""  # nothing assessed: nothing to explain
    markup = f'<section class="card overview" id="{KEY}"><h2>{esc(TITLE)}</h2>{intro}{body}'
    return KEY, TITLE, markup + "</section>"


def _note(text: str) -> str:
    return f'<p class="note">{esc(text)}</p>'


def _body(light: Mapping) -> str:
    """Return the observations with their pictures, what to do, and the table of values."""
    found = observations(light)
    body = ""
    for told in found:
        body += f"<h3>{esc(told.title)}</h3>"
        if told.picture is not None:
            body += _picture(told.picture, told.group, told.picture_channel)
        elif told.picture_channel:
            body += _note(NO_ROOM)
        body += "".join(f"<p>{esc(sentence)}</p>" for sentence in told.sentences)
    if found:
        body += "".join(f"<p>{esc(sentence)}</p>" for sentence in MEANING)
        body += _note("What to do is in the card on it, among the first of this page.")
    elif any("shadow" in entry for entry in light["groups"]):
        body += _note(nothing(light))
    notes = (*few_images(light), *weak_limits(light), *not_assessed(light))
    body += "".join(_note(line) for line in notes)
    rows = [_row(entry) for entry in light["groups"] if "shadow" in entry]
    if rows:
        body += "".join(_note(sentence) for sentence in LIMITS)
        heads = ("repeat", "channel", "images", "darkest corner / centre", "shadow: darker by",
                 "shadow: share of the image")  # fmt: skip
        body += table_html(heads, rows, numeric=(2, 3, 4, 5), where="discovery_report.json")
    return body


def _row(entry: Mapping) -> tuple[object, ...]:
    """Return one assessed repeat and channel as a row of the table."""
    shadow = ("not judged" if entry["shadow"] is None else "none", "-")
    if entry["shadow"]:
        shadow = (f"{100 * entry['shadow_depth']:.0f} %", f"{100 * entry['shadow_area']:.1f} %")
    corner = f"{entry['darkest_corner']:.2f}"
    group = "all images" if entry["repeat_group"] == SINGLE else entry["repeat_group"]
    return (group, entry["channel"], entry["images_used"], corner, *shadow)


def _picture(picture: Mapping, group: str, channel: str) -> str:
    """Return the pattern's picture with what black and white stand for."""
    where = in_repeats([group])
    caption = (
        f"{where[0].upper()}{where[1:]}, {channel}: usual brightness at each place. Black is "
        f"{picture['low']:g} and white {picture['high']:g} times the centre."
    )
    return (
        f'<figure class="shown"><img src="data:image/png;base64,{esc(picture["png"])}" '
        f'alt="{esc(caption)}" style="width:320px;height:auto" loading="lazy">'
        f"<figcaption>{esc(caption)}</figcaption></figure>"
    )


__all__ = [
    "KEY",
    "TITLE",
    "has_light_pictures",
    "illumination_overview",
    "light_card",
    "light_gap",
    "light_short",
    "light_text",
    "without_light_pictures",
]
