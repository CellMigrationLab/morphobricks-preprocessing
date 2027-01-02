"""The maps of the biological repeats and of the conditions: each against the others.

One row for each condition of a repeat, one column for each measure, one tab for each channel. A
square is the mean of its images divided by the mean of those it is compared with: the other
repeats of the condition (:func:`repeat_map`), or the other conditions of the repeat or its control
(:func:`condition_map`). Only between repeats do the intensity and the sharpness have a limit
(:mod:`.intensity`, :mod:`.image_focus`); all else is shown and never flagged. Pure.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import chain
from statistics import fmean

from ._report_text import texts
from .image_check_limits import REPEAT_LESS_SHARP_SHARE
from .image_checks import image_checks
from .image_focus import sharpness_by_group
from .image_groups import Values, measured
from .notebook_values import natural_key
from .report_kit import esc, note_html, table_html, tabs_html
from .report_page_design import channel_orders, named
from .report_page_findings import recorded_value
from .report_page_legends import plot_legend, ratio_map
from .report_page_marks import (
    csv_text,
    figure_html,
    number,
    svg_html,
    text_mark,
    text_width,
    tip_attribute,
)
from .report_page_model import PageInputs
from .report_page_one_image import of_named_images, own_channels
from .report_page_repeats import (
    HIGH,
    LOW,
    MEDIAN,
    Place,
    Places,
    controls,
    named_repeats,
    other_conditions,
    other_repeats,
)

say = texts("repeat_map")

MOST = 40
"""Rows of one map at most."""
_RAMP, _FULL = 6, math.log2(3.2)  # the shades of blue, and the doublings the darkest starts near
_CELL, _ROW, _HEAD = 84, 30, 36
_ALIKE = 1.05  # below this many fold, no difference is said as higher or lower
_STRONG = _FULL * (_RAMP - 1) / _RAMP  # the doublings from which a square has the strongest blue
_BRIGHT = {"brightness": MEDIAN, "brightest": HIGH, "background": LOW}
_RECORDED = {
    "evenness": "tile_mean_cv",
    "amount": "foreground_fraction",
    "texture": "correlation_4",
}
Ratios = Mapping[str, Mapping[tuple[str, str, str], tuple[float, float]]]
"""By measure, then condition, repeat and channel: the mean, and that over that of the others."""


@dataclass(frozen=True)
class Kind:
    """What one map compares: ``name`` is that of its texts, ``flagged`` what the checks name.

    ``order`` sorts the rows and ``label`` names one. With ``largest``, a map without room for all
    shows the largest differences. ``one`` and ``other`` are as in :class:`Compared`;
    ``controls`` has the name of the control of each condition.
    """

    name: str
    order: Callable[[Place], tuple]
    label: Callable[[Place], str]
    flagged: frozenset = frozenset()
    largest: bool = False
    one: str = ""
    other: str = ""
    controls: Mapping[str, str] = field(default_factory=dict)


def measures(inputs: PageInputs) -> dict[str, Values]:
    """Return each measure of the maps: its value of each image, by condition, repeat, channel."""
    if "measures" in inputs.kept:
        return inputs.kept["measures"]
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
    found |= {name: measured(inputs, column, ()) for name, column in _RECORDED.items()}
    inputs.kept["measures"] = found
    return found


def _ratios(values: Values, against: Places) -> dict[tuple, tuple[float, float]]:
    """Return the mean of each place, and that over the mean of those it is compared with."""
    means, ratios = {key: fmean(v.values()) for key, v in values.items() if v}, {}
    for (*place, channel), mean in means.items():
        beside = [(*other, channel) for other in against.get(tuple(place), ())]
        others = [means[key] for key in beside if key in means]
        if others and mean > 0 and fmean(others) > 0:
            ratios[*place, channel] = mean, mean / fmean(others)
    return ratios


def ratios_of(inputs: PageInputs, against: Places) -> Ratios:
    """Return the ratios of every measure."""
    return {name: _ratios(values, against) for name, values in measures(inputs).items()}


def without_ratio(inputs: PageInputs, against: Places) -> dict[str, list[str]]:
    """Return the measures with a dash in the map for a mean of 0 or below, with the channels."""
    if inputs.findings.intensity is None:
        return {}
    found, columns = {}, say("columns")
    for name, values in measures(inputs).items():
        ratios, channels = _ratios(values, against), set()
        for (*place, channel), images in values.items():
            others = (values.get((*other, channel)) for other in against.get(tuple(place), ()))
            if images and any(others) and (*place, channel) not in ratios:
                channels.add(channel)
        if channels:
            found[columns[name]] = [c for c in channels_of(inputs) if c in channels]
    return found


def differences(ratios: Ratios, channel: str) -> dict[Place, float]:
    """Return the largest difference of each place in any measure of ``channel``, in doublings."""
    far: dict[Place, float] = {}
    for of in ratios.values():
        for (condition, repeat, name), (_, ratio) in of.items():
            if name == channel:
                place = condition, repeat
                far[place] = max(far.get(place, 0.0), abs(math.log2(ratio)))
    return far


def flagged_repeats(inputs: PageInputs) -> set[tuple[str, tuple[str, str, str]]]:
    """Return what the checks name: ``(measure, (condition, repeat, channel))``."""
    intensity, explained, found = inputs.findings.intensity, of_named_images(inputs), set()
    for channel in intensity.channel_ids:
        for name in ("brightness", "brightest"):
            for place in named_repeats(intensity, channel, _BRIGHT[name], explained):
                found.add((name, (*place, channel)))
    labels = {f.relative_path: f.labels for f in inputs.manifest.files}
    for flag in image_checks(inputs).repeats_less_sharp.flags:
        found.add(("focus", (*labels[flag.images[0]][:2], flag.channel)))
    return found


def _shown(ratio: float) -> str:
    """Return a ratio as a square says it, never as a power of ten."""
    return say("tiny") if ratio < 0.01 else f"{ratio:.2g}×" if ratio < 99.5 else f"{ratio:,.0f}×"


def _in_words(ratio: float) -> str:
    """Return a ratio as how many fold higher or lower it is."""
    fold = max(ratio, 1 / ratio)
    if fold < _ALIKE:
        return say("fold", fold=_ALIKE)["alike"]
    shown = f"{fold:.1f}" if fold < 9.95 else f"{fold:,.0f}"
    return say("fold", fold=shown)["higher" if ratio > 1 else "lower"]


def _key(kind: Kind) -> str:
    """Return the colours of a map in words, above it."""
    shades = "".join(f'<i class="swatch q{i}"></i>' for i in range(1, _RAMP))
    end = say("key_end", end=2**_STRONG)
    said = say("key", one=esc(kind.one), other=esc(kind.other))[kind.name]
    return f'<p class="plot-key"><span>{said} {shades}{end}</span></p>'


def _square(
    at: tuple[float, float], value: tuple[float, float] | None, strong: bool, tip: Sequence[str]
) -> list[str]:
    """Return one square with its ratio and its hover text; a dash without one."""
    x, y = at
    box = f'x="{x + 1:.1f}" y="{y}" width="{_CELL - 2}" height="{_ROW - 2}" rx="4"'
    if value is None:
        return [f'<rect class="blank" {box}/>', text_mark(x + _CELL / 2, y + 19, "–", kind="soft")]
    step = min(_RAMP - 1, int(abs(math.log2(value[1])) / _FULL * _RAMP))
    kind = f"on-q{step}{' strong' * strong}"
    return [
        f'<rect class="q{step}" {box}{tip_attribute(*tip)}/>',
        text_mark(x + _CELL / 2, y + 19, _shown(value[1]), kind=kind),
    ]


def _comment(
    inputs: PageInputs,
    channel: str,
    ratios: Ratios,
    flagged: set,
    few: set[tuple[str, str]],
) -> str:
    """Return why the strongest squares no check names are not named; empty without any.

    ``few`` are the conditions and channels in which a repeat has too few images to judge its focus.
    """
    found: dict[tuple[str, str], list[str]] = defaultdict(list)
    explained = of_named_images(inputs)
    for measure, of in ratios.items():
        for (condition, repeat, name), (_, ratio) in sorted(of.items()):
            key = condition, repeat, name
            if name != channel or abs(math.log2(ratio)) < _STRONG or (measure, key) in flagged:
                continue
            place = ", ".join((inputs.condition(condition), inputs.repeat(condition, repeat)))
            kind = "focus_few" if measure == "focus" and (condition, channel) in few else measure
            if (condition, channel, _BRIGHT.get(measure)) in explained:
                kind = "by_image"
            found[measure, kind].append(say("square", place=place, ratio=_shown(ratio)))
    columns, lines = say("columns"), []
    least = inputs.findings.intensity.settings.min_images
    reasons = say("unnamed", least=least, limit=REPEAT_LESS_SHARP_SHARE)
    for (measure, kind), places in found.items():
        why = reasons.get(kind, reasons["other"])
        lines.append(f"{columns[measure].capitalize()}: {named(places)}. {why}")
    return "".join(map(note_html, lines))


def _heads(ratios: Ratios, left: float) -> list[str]:
    """Return the names of the columns, one word on a line."""
    columns, body = say("columns"), []
    for i, measure in enumerate(ratios):
        words = columns[measure].split(" ", 1)
        for line, word in enumerate(words):
            y = _HEAD - 8 - 14 * (len(words) - 1 - line)
            body.append(text_mark(left + (i + 0.5) * _CELL, y, word))
    return body


def _one_channel(inputs: PageInputs, channel: str, ratios: Ratios, kind: Kind, comment: str) -> str:
    """Return the map of one channel with a ``comment`` below; empty with nothing to compare."""
    far, one, other = differences(ratios, channel), kind.one, kind.other
    places, name = sorted(far, key=kind.order), kind.name
    if not places:
        return ""
    if kind.largest and len(places) > MOST:
        places.sort(key=lambda place: -far[place])
    names, columns = {p: kind.label(p) for p in places}, say("columns")
    left = 12 + max(map(text_width, names.values()))
    body = _heads(ratios, left)
    divided = say("ratio", one=one, other=other)[name]
    heads = [(shown, f"{shown}, {divided}") for shown in columns.values()]
    marked = bool(kind.controls)  # its control stands in the saved values, and in each hover text
    saved = [(say("condition"), say("repeat"), *["control"] * marked, *chain(*heads))]
    for row, place in enumerate(places):
        found = (of.get((*place, channel), (None, None)) for of in ratios.values())
        control = kind.controls.get(place[0], other)
        first = inputs.condition(place[0]), inputs.repeat(*place), *[control] * marked
        saved.append((*first, *chain(*found)))
        if row >= MOST:
            continue
        y = _HEAD + _ROW * row
        body.append(text_mark(left - 8, y + 19, names[place], "end"))
        for i, (measure, of) in enumerate(ratios.items()):
            value, key = of.get((*place, channel)), (*place, channel)
            tip = [f"{names[place]}: {columns[measure]}"]
            if value is not None:
                mean, ratio = number(value[0]), value[1]
                tip.append(say("value", mean=mean, ratio=ratio, other=control)[name])
            body += _square((left + i * _CELL, y), value, (measure, key) in kind.flagged, tip)
    size = left + _CELL * len(ratios) + 4, _HEAD + 4 + _ROW * min(MOST, len(places))
    plot, table = _key(kind) + svg_html(*size, body, say("title", one=one, other=other)[name]), ""
    if len(places) > MOST:
        plot += note_html(say("more", most=MOST, total=len(places))[name])
        table = _rest(inputs, channel, ratios, places[MOST:])
    counted = Counter(condition for condition, _ in places)
    most = MOST if kind.largest and table else 0
    legend = ratio_map(
        (name, one, other), channel, inputs.findings.intensity, (2**_STRONG, most), counted
    )
    how = f"{say('how', one=one, other=other)[name]} {say('columns_are')}{say('how_end')[name]}"
    return figure_html(plot + comment, plot_legend(how, legend), data=csv_text(saved)) + table


def _rest(inputs: PageInputs, channel: str, ratios: Ratios, places: Sequence[Place]) -> str:
    """Return the table of the rows a map has no room for."""
    rows = []
    for place in places:
        values = (of.get((*place, channel)) for of in ratios.values())
        cells = ("-" if value is None else _shown(value[1]) for value in values)
        rows.append((inputs.repeat(*place), inputs.condition(place[0]), *cells))
    headers = (say("repeat"), say("condition"), *(say("columns")[measure] for measure in ratios))
    return table_html(headers, rows, numeric=range(2, len(headers)), fold=say("rest"))


def channels_of(inputs: PageInputs) -> list[str]:
    """Return every channel of the run, in the order of its images."""
    return list(dict.fromkeys(c for order in channel_orders(inputs) for c in order))


def warned_channels(inputs: PageInputs, flagged: Collection[tuple[str, tuple]]) -> list[str]:
    """Return the channels in which a repeat is named, the most important first."""
    return [*own_channels(inputs), *sorted({place[2] for _, place in flagged})]


def repeat_map(inputs: PageInputs) -> str:
    """Return the map of each channel's repeats against the others of their condition, in tabs."""
    values, least = measures(inputs), inputs.findings.intensity.settings.min_images
    few = {(c, channel) for (c, _, channel), of in values["focus"].items() if len(of) < least}
    flagged, against = flagged_repeats(inputs), other_repeats(inputs)
    ratios, several = ratios_of(inputs, against), len({c for c, _ in against}) > 1

    def label(place: Place) -> str:
        repeat = inputs.repeat(*place)
        return f"{inputs.condition(place[0])}, {repeat}" if several else repeat

    kind = Kind("repeat", lambda place: inputs.repeat_order(*place), label, frozenset(flagged))
    panels = []
    for channel in channels_of(inputs):
        comment = _comment(inputs, channel, ratios, flagged, few)
        if drawn := _one_channel(inputs, channel, ratios, kind, comment):
            panels.append((channel, drawn))
    warned = warned_channels(inputs, flagged)
    return tabs_html("repeat-map", panels, "Channels", warned) if panels else ""


@dataclass(frozen=True)
class Compared:
    """How conditions are compared: what with what, and the ``name`` of the texts that say so.

    ``one`` and ``other`` are the two conditions of a ``pair``, in their fixed order; else
    ``other`` are the controls.
    """

    name: str
    against: Places
    one: str = ""
    other: str = ""


def compared(inputs: PageInputs) -> Compared:
    """Return what each condition is compared with (:func:`.report_page_repeats.other_conditions`).

    Two conditions without a marked control are one comparison, not two that say the same.
    """
    against = other_conditions(inputs)
    conditions = sorted({condition for condition, _ in against})
    if controls(inputs):
        marked = dict.fromkeys(other[0] for others in against.values() for other in others)
        return Compared("control", against, other=named([*map(inputs.condition, marked)]))
    if len(conditions) != 2:
        return Compared("condition", against)
    one = {place: others for place, others in against.items() if place[0] == conditions[0]}
    return Compared("pair", one, *map(inputs.condition, conditions))


def condition_map(inputs: PageInputs) -> str:
    """Return the map of each channel's conditions within each repeat, in tabs.

    The channel with the largest difference in intensity is open.
    """
    how = compared(inputs)
    ratios, pair = ratios_of(inputs, how.against), how.name == "pair"

    def label(place: Place) -> str:
        repeat = inputs.repeat(*place)
        return repeat if pair else f"{repeat}, {inputs.condition(place[0])}"

    kind = Kind(
        how.name,
        lambda place: (natural_key(inputs.repeat(*place)), place[0]),
        label,
        largest=True,
        one=how.one,
        other=how.other,
        controls={c: inputs.condition(control) for c, control in controls(inputs).items()},
    )
    panels = [
        (channel, drawn)
        for channel in channels_of(inputs)
        if (drawn := _one_channel(inputs, channel, ratios, kind, ""))
    ]
    most = largest_ratio(inputs)
    opened = most[0] if most else ""
    return tabs_html("condition-map", panels, "Channels", opened=opened) if panels else ""


def largest_ratio(inputs: PageInputs) -> tuple[str, str, str, str] | None:
    """Return the largest difference in intensity between conditions; None with none compared.

    As its channel, its measure, the condition and repeat, and the ratio, all in words.
    """
    how = compared(inputs)
    ratios = ratios_of(inputs, how.against)
    found = [
        (abs(math.log2(ratio)), channel, measure, (condition, repeat), ratio)
        for measure in ("brightness", "brightest")
        for (condition, repeat, channel), (_, ratio) in ratios[measure].items()
    ]
    if not found:
        return None
    _, channel, measure, place, ratio = max(found)
    what = f"{how.one} ÷ {how.other}" if how.name == "pair" else inputs.condition(place[0])
    return channel, say("columns")[measure], f"{what} in {inputs.repeat(*place)}", _in_words(ratio)


__all__ = [
    "channels_of",
    "compared",
    "condition_map",
    "differences",
    "flagged_repeats",
    "largest_ratio",
    "measures",
    "ratios_of",
    "repeat_map",
    "warned_channels",
    "without_ratio",
]
