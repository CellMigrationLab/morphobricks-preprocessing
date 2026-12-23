"""The report page's part on uneven light and fixed shadows (:mod:`.illumination`).

:func:`illumination_overview` is one card with, per biological repeat that has a finding, the
observation and the picture of the pattern; then what was assessed, in a table. It reads the
run's own report only, so the page the mask step writes again shows the same card. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from .illumination import FIELD
from .illumination_text import (
    LIMITS,
    MEANING,
    NOT_IN_RUN,
    NOTHING,
    WHAT_TO_DO,
    not_assessed,
    observations,
    weak_limits,
)
from .report_kit import esc, table_html
from .report_page_model import PageInputs

KEY, TITLE = "light", "Uneven light and fixed shadows"
INTRO = (
    "The usual brightness at each place of the image, over all the images of one biological repeat "
    "and channel. Cells lie elsewhere in each image; dirt and uneven light stay. An observation: "
    "no image is corrected or left out."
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


def illumination_overview(inputs: PageInputs) -> tuple[str, str, str]:
    """Return ``(key, title, markup)`` of the card, as the page's other overview cards."""
    light = _light(inputs)
    body = _note(NOT_IN_RUN) if light is None else _body(light)
    markup = f'<section class="card overview" id="{KEY}"><h2>{esc(TITLE)}</h2>{_note(INTRO)}{body}'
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
        body += "<p><strong>What to do</strong></p><ol>"
        body += "".join(f"<li>{esc(step)}</li>" for step in WHAT_TO_DO) + "</ol>"
    elif any("shadow" in entry for entry in light["groups"]):
        body += _note(NOTHING)
    body += "".join(_note(line) for line in (*weak_limits(light), *not_assessed(light)))
    rows = [_row(entry) for entry in light["groups"] if "shadow" in entry]
    if rows:
        body += "".join(_note(sentence) for sentence in LIMITS)
        heads = ("repeat", "channel", "images", "darkest corner / centre", "shadow: darker by",
                 "shadow: share of the image")  # fmt: skip
        body += table_html(heads, rows, numeric=(2, 3, 4, 5), where="discovery_report.json")
    return body


def _row(entry: Mapping) -> tuple[object, ...]:
    """Return one assessed repeat and channel as a row of the table."""
    shadow = ("none", "-")
    if entry["shadow"]:
        shadow = (f"{100 * entry['shadow_depth']:.0f} %", f"{100 * entry['shadow_area']:.1f} %")
    corner = f"{entry['darkest_corner']:.2f}"
    return (entry["repeat_group"], entry["channel"], entry["images_used"], corner, *shadow)


def _picture(picture: Mapping, group: str, channel: str) -> str:
    """Return the pattern's picture with what black and white stand for."""
    caption = (
        f"Repeat {group}, {channel}: usual brightness at each place. Black is {picture['low']:g} "
        f"and white {picture['high']:g} times the centre."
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
    "without_light_pictures",
]
