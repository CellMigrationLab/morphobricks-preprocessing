"""The report page's section on the channels: does each look like itself elsewhere.

:func:`channels_part` shows the channel check (contract §14.1) as a map: of the images most like
those of a well or dish, how many carry the same channel's name; then the pictures of a channel in
doubt beside a typical one, or of one image in each channel. Pure.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping

from ._report_text import texts
from .channel_identity_model import ChannelIdentityReport
from .channel_identity_text import describe_settings
from .channel_identity_text import say as channel_words
from .report_kit import note_html, table_html
from .report_page_data import declared_channels_html
from .report_page_design import named
from .report_page_experiment import example_legend
from .report_page_gallery import Shown, pictures_figure
from .report_page_legends import kind_of, plot_legend, sample
from .report_page_marks import csv_text, figure_html, svg_html, text_mark, tip_attribute
from .report_page_model import NO_REPEATS, PageInputs, Part
from .report_page_pair import pair_figure
from .report_page_shots import doubt_flags, second_shots

say = texts("channels")

WELLS = 24
"""Wells or dishes with a row of their own in the map at most; with more, a row is a repeat."""
MOST = 40
"""Rows of the map at most."""
_LETTER, _CELL, _ROW, _HEAD, _SHADES = 7.2, 108, 30, 26, 6

Labels = tuple[str, str, str]
Having = Mapping[Labels, set[str]]
"""The channels of each well or dish."""


def _having(inputs: PageInputs) -> Having:
    found: dict[Labels, set[str]] = defaultdict(set)
    for f in inputs.manifest.files:
        found[f.labels] |= set(f.channel_ids)
    return found


def _ids(inputs: PageInputs) -> list[str]:
    return list(dict.fromkeys(c for f in inputs.manifest.files for c in f.channel_ids))


def missing_channels(inputs: PageInputs) -> tuple[str, ...]:
    """Return, for each channel that some images lack, where it is present.

    By repeat and by condition; only where it is in all of them by well or dish, else by image.
    """
    levels = say("levels")
    found = []
    for channel in _ids(inputs):
        parts = []
        for level in levels:
            places = defaultdict(bool)
            for f in inputs.manifest.files:
                condition, repeat, _ = inputs.place(f.labels)
                place = {"repeats": repeat, "conditions": condition, "wells": f.labels}
                places[place.get(level, f.relative_path)] |= channel in f.channel_ids
            there = sorted(place for place, has in places.items() if has)
            if len(there) < len(places) and not (parts and level in ("wells", "images")):
                names = f" ({named(there)})" if level in ("repeats", "conditions") else ""
                parts.append(say("of", n=len(there), total=len(places), names=names)[level])
        if parts:
            found.append(say("present", channel=channel, where=say("and").join(parts)))
    return tuple(found)


def _facts(inputs: PageInputs, identity: ChannelIdentityReport | None) -> tuple[str, ...]:
    """Return what was compared with what, and the channel least like itself when none is named."""
    if identity is None or not identity.compared:
        return ()
    compared = say("compared")[identity.against]
    if identity.findings or identity.images:
        return (compared,)
    least = min(identity.compared, key=lambda c: c.own)
    place = ", ".join(n for n in inputs.place(least.unit) if n != NO_REPEATS)
    return compared, say("least", share=least.own, channel=least.channel, place=place)


def _cell(at: tuple[float, float], share: float | None, text: str, tip: str) -> list[str]:
    """Return one square of the map: the darker, the more like itself."""
    x, y = at
    box = f'x="{x + 1:.1f}" y="{y}" width="{_CELL - 2}" height="{_ROW - 2}" rx="4"'
    step = None if share is None else min(_SHADES - 1, int(share * _SHADES))
    kind, on = ("blank", "soft") if step is None else (f"q{step}", f"on-q{step}")
    return [
        f'<rect class="{kind}" {box}{tip_attribute(tip)}/>',
        text_mark(x + _CELL / 2, y + 19, text, kind=on),
    ]


def _sizes(inputs: PageInputs) -> Counter[tuple[str, str]]:
    """Count the images of each repeat over all conditions; undescribed: of each condition."""
    places = [inputs.place(f.labels)[:2] for f in inputs.manifest.files]
    return Counter(
        (condition if repeat == NO_REPEATS else "", repeat) for condition, repeat in places
    )


def share_map(inputs: PageInputs, identity: ChannelIdentityReport) -> str:
    """Return the map: a well or dish (or repeat) in each row, a channel in each column.

    The row of a repeat shows its well or dish that is least like itself.
    """
    having, ids = _having(inputs), _ids(inputs)
    shares = {(c.unit, c.channel): c for c in identity.compared}
    doubted = {(f.unit, f.channel): f.nearest for f in identity.findings}
    each = len(having) <= WELLS
    rows: dict[tuple[str, ...], list[Labels]] = defaultdict(list)
    for labels in sorted(having, key=lambda of: (*inputs.repeat_order(*of[:2]), of[2])):
        place = inputs.place(labels)
        rows[place if each else place[1:2]].append(labels)
    names = [", ".join(n for n in row if n != NO_REPEATS) or say("all") for row in rows]
    left = 12 + _LETTER * max(map(len, names[:MOST]))
    body = [text_mark(left + (i + 0.5) * _CELL, _HEAD - 8, c) for i, c in enumerate(ids)]
    for r, (name, wells) in enumerate(zip(names[:MOST], rows.values(), strict=False)):
        y = _HEAD + _ROW * r
        body.append(text_mark(left - 8, y + 19, name, "end"))
        for i, channel in enumerate(ids):
            found = [shares[w, channel] for w in wells if (w, channel) in shares]
            there = any(channel in having[w] for w in wells)
            share, text = None, say("no_value")[there]
            tip = f"{name}, {channel}: {text}"
            if found:
                least = min(found, key=lambda c: c.own)
                share, near = least.own, doubted.get((least.unit, channel))
                text = say("cell", share=share) + (say("like", other=near) if near else "")
                carried = sorted(least.shares.items(), key=lambda item: -item[1])
                tip = f"{', '.join(inputs.place(least.unit))}, {channel}|" + ", ".join(
                    f"{c} {s:.0%}" for c, s in carried if s
                )
            body += _cell((left + i * _CELL, y), share, text, tip)
    height = _HEAD + 4 + _ROW * min(MOST, len(names))
    plot = svg_html(left + _CELL * len(ids) + 4, height, body, say("title"))
    if len(names) > MOST:
        plot += note_html(say("more", most=MOST, total=len(names)))
    row = say("rows")[each]
    k, others = identity.settings.neighbours, channel_words("others")[identity.against]
    sizes = _sizes(inputs)
    saved = [(*say("unit_columns"), say("channel"), *ids)]
    saved += [
        (*inputs.place(c.unit), c.channel, *(c.shares.get(i) for i in ids))
        for c in identity.compared
    ]
    how = say("how", k=k, row=row, others=others)
    told = say("map_legend", k=k, row=row, others=others, n=sample(sizes, kind_of(inputs)))
    return figure_html(plot, plot_legend(how, told), data=csv_text(saved))


def _numbers(inputs: PageInputs, identity: ChannelIdentityReport) -> str:
    """Return the shares of every well or dish as a table, and what was not compared."""
    ids = _ids(inputs)
    rows = [
        (*inputs.place(c.unit), c.channel, *(f"{c.shares.get(i, 0):.0%}" for i in ids))
        for c in identity.compared
    ]
    head = (*say("unit_columns"), say("channel"), *ids)
    found = table_html(head, rows, numeric=range(4, len(head)), fold=say("numbers")) if rows else ""
    if identity.not_checked:
        found += f"<h3>{say('not_compared_title', n=len(identity.not_checked))}</h3>"
        rows = [(*inputs.place(n.unit), n.channel, n.reason) for n in identity.not_checked]
        found += table_html((*say("unit_columns"), *say("why_columns")), rows)
    if identity.compared:
        found += note_html(say("limits_used", limits=describe_settings(identity.settings)))
    return found


def _pictures(inputs: PageInputs) -> tuple[str, str]:
    """Return the channel in doubt beside a typical one, else one image in each channel."""
    if flags := doubt_flags(inputs):
        return pair_figure(inputs, "doubt", flags)
    shots = second_shots(inputs)
    items = [Shown(inputs.pictures.get(s.key), s.channels[0]) for s in shots]
    return pictures_figure(items, example_legend(inputs, shots[0].path, items) if shots else ""), ""


def channels_part(inputs: PageInputs, figures: object) -> Part:
    """Return the map of the shares, the pictures, and the numbers behind them."""
    identity = inputs.findings.identity
    drawn = share_map(inputs, identity) if identity is not None and identity.compared else ""
    pictures, legend = _pictures(inputs)
    details = "" if identity is None else _numbers(inputs, identity)
    details += declared_channels_html(inputs)
    lead = (*missing_channels(inputs), *_facts(inputs, identity))
    return Part(figure=drawn + pictures, legend=legend, details=details, lead=lead)


__all__ = ["channels_part", "missing_channels", "share_map"]
