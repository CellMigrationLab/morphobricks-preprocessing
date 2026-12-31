"""The map of the biological repeats: each repeat against the others of its condition.

One row for each repeat, one column for each measure, one tab for each channel. A square is the
mean of the repeat's images divided by the mean of the other repeats. Only the brightness and the
sharpness have a limit (:mod:`.intensity`, :mod:`.image_focus`); the others are shown and never
flagged, as two or three repeats are too few for one. Pure.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping
from statistics import fmean

from ._report_text import texts
from .image_check_limits import REPEAT_LESS_SHARP_SHARE
from .image_checks import image_checks
from .image_focus import sharpness_by_group
from .image_groups import Values, measured
from .report_kit import legend_html, note_html, tabs_html
from .report_page_design import channel_orders, named
from .report_page_findings import recorded_value, warned_channels
from .report_page_legends import repeat_ratios
from .report_page_marks import csv_text, figure_html, number, svg_html, text_mark, tip_attribute
from .report_page_model import PageInputs
from .report_page_one_image import of_named_images, own_differences, own_shifts
from .report_page_repeats import HIGH, LOW, MEDIAN, named_repeats

say = texts("repeat_map")

MOST = 40
"""Repeats of one map at most."""
_RAMP, _FULL = 6, math.log2(3.2)  # the shades of blue, and the doublings the darkest starts near
_LETTER, _CELL, _ROW, _HEAD = 7.2, 84, 30, 36
_STRONG = _FULL * (_RAMP - 1) / _RAMP  # the doublings from which a square has the strongest blue
_BRIGHT = {"brightness": MEDIAN, "brightest": HIGH, "background": LOW}
_RECORDED = {
    "evenness": "tile_mean_cv",
    "amount": "foreground_fraction",
    "texture": "correlation_4",
}


def _values(inputs: PageInputs) -> dict[str, Values]:
    """Return each measure of the map: its value of each image, by condition, repeat, channel."""
    found: dict[str, Values] = {}
    for name, statistic in _BRIGHT.items():
        groups: dict[tuple, dict[str, float]] = defaultdict(dict)
        for s in inputs.findings.intensity.summaries:
            for channel in s.channels:
                value = recorded_value(s, channel, statistic)
                if value is not None:
                    key = s.condition, s.biological_repeat, channel
                    groups[key][s.source_relative_path] = value
        found[name] = groups
    found["focus"] = sharpness_by_group(inputs)
    return found | {name: measured(inputs, column, ()) for name, column in _RECORDED.items()}


def _ratios(values: Values) -> dict[tuple, tuple[float, float]]:
    """Return the mean of each repeat, and that over the mean of the others of its condition."""
    means, ratios = {key: fmean(v.values()) for key, v in values.items() if v}, {}
    for (condition, repeat, channel), mean in means.items():
        others = [
            m for (c, r, k), m in means.items() if (c, k) == (condition, channel) and r != repeat
        ]
        if others and mean > 0 and fmean(others) > 0:
            ratios[condition, repeat, channel] = mean, mean / fmean(others)
    return ratios


def _flagged(inputs: PageInputs) -> set[tuple[str, tuple[str, str, str]]]:
    """Return what the checks name: ``(measure, (condition, repeat, channel))``."""
    intensity, found = inputs.findings.intensity, set()
    for channel in intensity.channel_ids:
        for name in ("brightness", "brightest"):
            for place in named_repeats(intensity, channel, _BRIGHT[name]):
                found.add((name, (*place, channel)))
    labels = {f.relative_path: f.labels for f in inputs.manifest.files}
    for flag in image_checks(inputs).repeats_less_sharp.flags:
        found.add(("focus", (*labels[flag.images[0]][:2], flag.channel)))
    return found


def _shown(ratio: float) -> str:
    """Return a ratio as a square says it, never as a power of ten."""
    return say("tiny") if ratio < 0.01 else f"{ratio:.2g}×" if ratio < 100 else f"{ratio:,.0f}×"


def _key() -> str:
    """Return the colours of the map in words, above it."""
    shades = "".join(f'<i class="swatch q{i}"></i>' for i in range(1, _RAMP))
    end = say("key_end", end=2**_STRONG)
    return f'<p class="plot-key"><span>{say("key")} {shades}{end}</span></p>'


def _square(
    at: tuple[float, float], value: tuple[float, float] | None, strong: bool, tip: str
) -> list[str]:
    """Return one square with its ratio; a dash without one."""
    x, y = at
    box = f'x="{x + 1:.1f}" y="{y}" width="{_CELL - 2}" height="{_ROW - 2}" rx="4"'
    if value is None:
        return [f'<rect class="blank" {box}/>', text_mark(x + _CELL / 2, y + 19, "–", kind="soft")]
    step = min(_RAMP - 1, int(abs(math.log2(value[1])) / _FULL * _RAMP))
    kind = f"on-q{step}{' strong' * strong}"
    said = tip_attribute(tip, say("value", mean=number(value[0]), ratio=value[1]))
    return [
        f'<rect class="q{step}" {box}{said}/>',
        text_mark(x + _CELL / 2, y + 19, _shown(value[1]), kind=kind),
    ]


def _comment(
    inputs: PageInputs,
    channel: str,
    ratios: Mapping[str, Mapping],
    flagged: set,
    few: set[tuple[str, str]],
) -> str:
    """Return why the strongest squares no check names are not named; empty without any.

    ``few`` are the conditions and channels in which a repeat has too few images to judge its focus.
    """
    found: dict[tuple[str, str], list[str]] = defaultdict(list)
    for measure, of in ratios.items():
        for (condition, repeat, name), (_, ratio) in sorted(of.items()):
            key = condition, repeat, name
            if name != channel or abs(math.log2(ratio)) < _STRONG or (measure, key) in flagged:
                continue
            place = ", ".join((inputs.condition(condition), inputs.repeat(condition, repeat)))
            kind = "focus_few" if measure == "focus" and (condition, channel) in few else measure
            found[measure, kind].append(say("square", place=place, ratio=_shown(ratio)))
    columns, lines = say("columns"), []
    least = inputs.findings.intensity.settings.min_images
    reasons = say("unnamed", least=least, limit=REPEAT_LESS_SHARP_SHARE)
    for (measure, kind), places in found.items():
        why = reasons.get(kind, reasons["other"])
        lines.append(f"{columns[measure].capitalize()}: {named(places)}. {why}")
    return "".join(map(note_html, lines))


def _heads(ratios: Mapping[str, Mapping], left: float) -> list[str]:
    """Return the names of the columns, one word on a line."""
    columns, body = say("columns"), []
    for i, measure in enumerate(ratios):
        words = columns[measure].split(" ", 1)
        for line, word in enumerate(words):
            y = _HEAD - 8 - 14 * (len(words) - 1 - line)
            body.append(text_mark(left + (i + 0.5) * _CELL, y, word))
    return body


def _one_channel(
    inputs: PageInputs, channel: str, ratios: Mapping[str, Mapping], flagged: set, comment: str
) -> str:
    """Return the map of one channel with a ``comment`` below; empty without two repeats."""
    places = sorted(
        {key[:2] for of in ratios.values() for key in of if key[2] == channel},
        key=lambda place: inputs.repeat_order(*place),
    )
    if not places:
        return ""
    several = len({condition for condition, _ in places}) > 1
    names = {
        p: f"{inputs.condition(p[0])}, {inputs.repeat(*p)}" if several else inputs.repeat(*p)
        for p in places
    }
    left, columns = 12 + _LETTER * max(map(len, names.values())), say("columns")
    body = _heads(ratios, left)
    saved = [(say("condition"), say("repeat"), say("measure"), say("mean"), say("ratio"))]
    for row, place in enumerate(places):
        y = _HEAD + _ROW * row
        if row < MOST:
            body.append(text_mark(left - 8, y + 19, names[place], "end"))
        for i, (measure, of) in enumerate(ratios.items()):
            value, key = of.get((*place, channel)), (*place, channel)
            tip = f"{names[place]}: {columns[measure]}"
            if row < MOST:
                strong = (measure, key) in flagged
                body += _square((left + i * _CELL, y), value, strong, tip)
            shown = inputs.condition(place[0]), inputs.repeat(*place), columns[measure]
            saved.append((*shown, *(value or (None, None))))
    rows = min(MOST, len(places))
    plot = svg_html(left + _CELL * len(ratios) + 4, _HEAD + 4 + _ROW * rows, body, say("title"))
    if len(places) > MOST:
        plot += note_html(say("more", most=MOST, total=len(places)))
    counted = defaultdict(set)
    for condition, repeat in places:
        counted[condition].add(repeat)
    plot += comment
    legend = repeat_ratios(channel, 2**_STRONG, {c: len(r) for c, r in counted.items()})
    return figure_html(_key() + plot, legend_html(say("how"), legend), data=csv_text(saved))


def repeat_map(inputs: PageInputs) -> str:
    """Return the map of every channel, one tab each; empty without two repeats to compare."""
    values, least = _values(inputs), inputs.findings.intensity.settings.min_images
    ratios = {name: _ratios(of) for name, of in values.items()}
    few = {(c, channel) for (c, _, channel), of in values["focus"].items() if len(of) < least}
    flagged = _flagged(inputs)
    panels = [
        (channel, drawn)
        for channel in dict.fromkeys(c for order in channel_orders(inputs) for c in order)
        if (
            drawn := _one_channel(
                inputs, channel, ratios, flagged, _comment(inputs, channel, ratios, flagged, few)
            )
        )
    ]
    warned = warned_channels(inputs, inputs.findings.intensity)
    warned += sorted({place[2] for _, place in flagged})
    single = of_named_images(inputs)  # a difference that one image makes warns of that image
    own = {c.channel for c in own_differences(inputs)} | {s.channel for s in own_shifts(inputs)}
    warned = [c for c in warned if c in own or c not in {channel for _, channel, _ in single}]
    return tabs_html("repeat-map", panels, "Channels", warned) if panels else ""


__all__ = ["repeat_map"]
