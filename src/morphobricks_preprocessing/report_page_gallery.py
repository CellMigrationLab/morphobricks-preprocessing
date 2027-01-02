"""The report's pictures: each with its caption and scale bar, side by side, and their legend.

A card gives its pictures as :class:`Shown`; :func:`gallery` lays them out and
:func:`pictures_legend` words the panel "Legend" below them: how to read them, and the text for a
figure legend (what is shown, channels, outlines, display range, scale bar), from what was drawn.
Pure: the pictures were made by :mod:`.report_page_pictures`.
"""

from __future__ import annotations

import base64
import math
from collections.abc import Sequence
from typing import NamedTuple

from ._report_text import texts
from .inspection_display import MIX
from .preview_render import HIGH_PERCENTILE, LOW_PERCENTILE
from .report_kit import esc, folded, legend_html, list_html, note_html
from .report_page_legends import TO_FILL_IN, mixed, scale, series
from .report_page_marks import csv_text, figure_html, number
from .report_page_mask_shots import COLOURS
from .report_page_model import LEFT_OUT, Picture, Shot
from .report_page_room import media_type

say = texts("gallery")

LISTED, NAMED = 8, 24
"""Display ranges, and names, written in one legend at most; more are under the pictures only."""


class Shown(NamedTuple):
    """One picture of a card; ``hot`` frames it: the one the card is about.

    ``more`` is said after the ``note``; in a small picture, only when it is enlarged. ``edge`` are
    the corners of another image that shows a part of the same field, as shares of the width and
    height: its edge is drawn. ``said`` names it in the text for a figure legend: which sample
    it is, where the ``title`` speaks of the page.
    """

    picture: Picture | None
    title: str
    note: str = ""
    hot: bool = False
    more: str = ""
    edge: tuple[tuple[float, float], ...] = ()
    said: str = ""


def _bar(across: float | None) -> tuple[float, str]:
    """Return a scale bar's length and text for a picture ``across`` micrometres wide.

    The longest of 1, 2 or 5 times a power of ten that takes at most a quarter of the width;
    ``(0, "")`` when the width is not known.
    """
    if across is None or not 0 < across < math.inf:
        return 0.0, ""
    unit = 10.0 ** math.floor(math.log10(across / 4))
    length = max(m * unit for m in (1, 2, 5) if m * unit <= across / 4 or m == 1)
    return length, f"{length / 1000:g} mm" if length >= 1000 else f"{length:g} µm"


def _channel_names(shot: Shot) -> str:
    """Return the channels' names laid over a picture, each merged one with its colour (#718).

    With ``region``, also the colour of what a mask leaves out. A colour image, whose channels are
    its red, green and blue, is only called one.
    """
    channels, region = shot.channels, any(m.region for m in shot.masks)
    if shot.merged:
        text = " · ".join(f"{colour}: {c}" for colour, c in zip(MIX, channels, strict=False))
    else:
        text = channels[0] if len(channels) == 1 else say("colour_image")
    text += say("masked_out", colour=say("tints")[len(channels) == 3].lower()) if region else ""
    return f'<span class="channel">{esc(text)}</span>'


def _shown_range(picture: Picture) -> str:
    """Return the values drawn black and white, for the caption; empty when not known."""
    if picture.png is not None and len(picture.shot.channels) > 1:
        return say("colour_stretched_display")
    if picture.low is None or picture.high is None:
        return ""
    return say("grey_range", low=number(picture.low), high=number(picture.high))


def picture_html(shown: Shown) -> str:
    """Return one picture with its caption, or why it is not shown; empty without a picture."""
    picture, title, note, hot, more, edge, _ = shown
    if picture is None:
        return ""
    name = picture.shot.path.rsplit("/", 1)[-1]
    length, text = _bar(picture.across)
    bar = text and (
        f'<span class="scale" style="width:{100 * length / picture.across:.2f}%">{text}</span>'
    )
    no_scale = "" if bar or picture.png is None else say("no_scale_bar_pixel")
    lines = [p for p in (name, note) if p]
    rest = [p for p in (picture.plane, more, _shown_range(picture), no_scale, picture.note) if p]
    caption = f"<strong>{esc(title)}</strong><br>{esc(' · '.join(lines))}"
    caption += f'<span class="more"> · {esc(" · ".join(rest))}</span>' if rest else ""
    if picture.png is None:
        reason = picture.reason.rstrip(".")
        return (
            f'<figure class="shown">{note_html(say("not_shown", reason=reason))}'
            f"<figcaption>{caption}</figcaption></figure>"
        )
    data = base64.b64encode(picture.png).decode("ascii")
    masks = [
        f"{m.mask_id} {say('tinted_outside') if m.region else 'outlined'}"
        for m in picture.shot.masks
    ]
    label = f"{title}: {name}, {', '.join((*picture.shot.channels, *masks))}"
    points = " ".join(f"{100 * x:.1f},{100 * y:.1f}" for x, y in edge)
    outline = (
        f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
        f'<polygon points="{points}"/></svg>'
        if edge
        else ""
    )
    numbers = "".join(
        f'<span class="number" style="left:{100 * x:.1f}%;top:{100 * y:.1f}%">{n}</span>'
        for n, x, y in picture.numbers
    )
    return (
        f'<figure class="shown{" hot" if hot else ""}"><span class="view">'
        f'<img src="data:{media_type(picture.png)};base64,{data}" alt="{esc(label)}">'
        f"{outline}{numbers}{_channel_names(picture.shot)}{bar}</span>"
        f"<figcaption>{caption}</figcaption></figure>"
    )


def gallery(items: Sequence[Shown], kind: str = "") -> str:
    """Return pictures side by side (``kind``: ``two`` or ``large``); empty without one.

    Those the page had no room for are one line, with their names folded: never empty places.
    """
    absent = [i for i in items if i.picture is not None and i.picture.reason == LEFT_OUT]
    shown = "".join(picture_html(item) for item in items if item not in absent)
    body = f'<div class="{f"pictures {kind}".strip()}">{shown}</div>' if shown else ""
    if not absent:
        return body
    names = [f"{i.title}: {i.picture.shot.path}" for i in absent if i.picture is not None]
    return body + folded(say("more_left_out", n=len(absent)), list_html(names))


def _units(units: Sequence[Sequence[Shown]]) -> str:
    """Return images that belong together in one box each: the first large, the others small.

    The box of the first holds the other images compared with the same one below it.
    """
    left = [i for unit in units for i in unit if i.picture and i.picture.reason == LEFT_OUT]
    body = ""
    for at, unit in enumerate(units):
        kept = [i for i in unit if i not in left]
        large, small = (kept[:2], kept[2:]) if at == 0 else ([], kept)
        drawn = gallery(large, "two") + gallery(small, "small")
        body += f'<div class="unit{" first" if at == 0 else ""}">{drawn}</div>' if drawn else ""
    return f'<div class="units">{body}</div>{gallery(left)}' if body else gallery(left)


def pictures_figure(
    shown: Sequence[Shown] | Sequence[Sequence[Shown]],
    legend: str,
    kind: str = "",
    units: bool = False,
) -> str:
    """Return pictures as one figure: its ``legend``, and one link of each kind to save it whole.

    ``kind`` as for :func:`gallery`. With ``units``, ``shown`` are groups of pictures that belong
    together, each in one box.
    The values to save are what each picture shows: its file, channel and display range.
    """
    items = [i for unit in shown for i in unit] if units else shown
    rows = [
        (i.title, p.shot.path, ", ".join(p.shot.channels), p.low, p.high, p.across)
        for i in items
        if (p := i.picture) is not None and p.png is not None
    ]
    drawn = _units(shown) if units else gallery(items, kind)
    return figure_html(drawn, legend, data=csv_text([say("columns"), *rows])) if rows else drawn


def names_more(text: str, names: Sequence[str]) -> str:
    """Return the names of what a check names beyond the pictures, folded under ``text``."""
    return folded(text, list_html(list(names))) if names else ""


def _outlines(pictures: Sequence[Picture]) -> str:
    """Return the sentences on the masks drawn, each with its colour, and on other marks."""
    said = ""
    drawn = dict.fromkeys((m.mask_id, m.region, m.colour) for p in pictures for m in p.shot.masks)
    for mask, region, colour in drawn:
        if region:
            tint = say("tints")[len(pictures[0].shot.channels) == 3].lower()
            said += say("tinted", colour=tint, mask=mask)
        else:
            said += say("outlined", colour=COLOURS[colour], mask=mask)
    said += say("maximum") if any(p.shot.maximum for p in pictures) else ""
    for cut in dict.fromkeys(p.shot.cut for p in pictures if p.shot.cut is not None):
        said += say("cut_at", value=number(cut)) if cut else say("cut_at_zero")
    return said


def _ranges(pictures: Sequence[Picture]) -> tuple[str, str]:
    """Return what is said of the display range for a figure legend, and on how to read it.

    One for each channel of an image, one for all, one shared by each channel, or each picture its
    own: always what was drawn. The one place that says it.
    """
    images, channels = {p.shot.path for p in pictures}, {p.shot.channels for p in pictures}
    alone = len(images) == 1 and len(channels) == len(pictures) > 1
    if alone or any(len(c) > 1 for c in channels):
        black, white = LOW_PERCENTILE, HIGH_PERCENTILE
        return say("range_own", n=len(images)), say("read_own_channel", black=black, white=white)
    known = [p for p in pictures if p.low is not None and p.high is not None]
    each = [say("range", low=number(p.low), high=number(p.high)) for p in known]
    shared: dict[str, set[str]] = {}
    for p, text in zip(known, each, strict=True):
        shared.setdefault(p.shot.channels[0], set()).add(text)
    if len(set(each)) == 1:
        return say("range_same", range=each[0], n=len(pictures)), (
            say("read_shared") if len(pictures) > 1 else ""
        )
    if len(shared) < len(known) and all(len(texts_of) == 1 for texts_of in shared.values()):
        ranges = "; ".join(f"{channel}, {text}" for channel, (text,) in shared.items())
        return say("range_channel", ranges=ranges), say("read_shared")
    listed = len(known) == len(pictures) <= LISTED
    return say("range_each", ranges=f" ({'; '.join(each)})" if listed else ""), say("read_own")


def _contents(drawn: Sequence[Shown], order: str) -> str:
    """Return which channels are shown and which image is which, or ``order`` instead."""
    pictures = [i.picture for i in drawn if i.picture is not None]
    names, said = _names(drawn), ""
    channels = list(dict.fromkeys(p.shot.channels for p in pictures))
    single = [c[0] for c in channels if len(c) == 1]
    merged = next((p.shot.channels for p in pictures if p.shot.merged), ())
    if merged:
        mix = mixed(merged)
        return say("merged", mix=mix, names=series(single))[bool(single)]
    if single:
        said = say("channel", n=len(single), names=series(single))
    if order:
        said += order
    elif names != single and len(set(names)) > 1 and len(names) <= NAMED:
        joint = "; " if any(i.said for i in drawn) else ", "
        said += say("in_order", names=joint.join(names))
    planes = {p.plane for p in pictures}
    return said + "".join(say("plane", plane=p) for p in planes if p and len(planes) == 1)


def pictures_legend(
    title: str,
    items: Sequence[Shown],
    how: str = "",
    assumes: str = "",
    order: str = "",
    source: str = "",
) -> str:
    """Return the legend of pictures: ``how`` to read them, and the text for a figure legend.

    ``order`` replaces the sentence on which image is which. ``source`` ends the text:
    from which images an example was chosen; the sentence to fill in is then at its start. Empty
    when no picture was made.
    """
    drawn = [i for i in items if i.picture is not None and i.picture.png is not None]
    if not drawn:
        return ""
    pictures = [i.picture for i in drawn if i.picture is not None]
    ranges, read = _ranges(pictures)
    bars = [_bar(p.across)[1] for p in pictures]
    said = f"**{title}.**{TO_FILL_IN if source else ''}{_contents(drawn, order)}"
    said += _outlines(pictures) + ranges
    said += scale(list(dict.fromkeys(filter(None, bars))), not all(bars)) + source
    hot = say("framed") if any(i.hot for i in drawn) else ""
    return legend_html(" ".join(text for text in (how, read, hot) if text), said, assumes)


def _names(items: Sequence[Shown]) -> list[str]:
    """Return each picture's title, with its channel or masks when they are not all the same."""
    shots = [i.picture.shot for i in items if i.picture is not None]
    masks = [", ".join(m.mask_id for m in s.masks) for s in shots]
    channels = [s.channels[0] if len(s.channels) == 1 else "" for s in shots]
    kinds = [kind for kind in (channels, masks) if len(set(kind)) > 1]
    found = []
    for i, item in enumerate(items):
        title = item.said or item.title
        told = [kind[i] for kind in kinds if kind[i] and kind[i] not in title]
        found.append(f"{title} ({', '.join(told)})" if told else title)
    return found


def _titled(items: Sequence[Shown]) -> list[tuple[str, str]]:
    """Return each picture's title with its first channel."""
    return [(i.title, i.picture.shot.channels[0]) for i in items if i.picture is not None]


__all__ = ["Shown", "gallery", "names_more", "picture_html", "pictures_figure",
           "pictures_legend"]  # fmt: skip
