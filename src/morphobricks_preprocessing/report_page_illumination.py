"""The report page's part on uneven light and fixed shadows (:mod:`.illumination`).

:func:`illumination_overview` is one card with, per biological repeat that has a finding, the
observation and the picture of the pattern; then what was assessed, in a table. It reads the
run's own report only, so the page the mask step writes again shows the same card. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping

from .illumination import FIELD
from .illumination_text import (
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


def illumination_overview(inputs: PageInputs) -> tuple[str, str, str]:
    """Return ``(key, title, markup)`` of the card, as the page's other overview cards."""
    light = None if inputs.run_report is None else inputs.run_report.get(FIELD)
    body = _note(NOT_IN_RUN) if not isinstance(light, Mapping) else _body(light)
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


__all__ = ["KEY", "TITLE", "illumination_overview"]
