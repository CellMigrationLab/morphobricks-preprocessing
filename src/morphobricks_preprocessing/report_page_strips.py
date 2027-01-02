"""Every image of each biological repeat, in every measure of the map of the repeats.

One tab for each channel, with one small plot for each measure: a point for each image, by condition
and repeat, and a line at the mean the map compares (:mod:`.report_page_repeat_map`). The same plot
draws the pooled median of each repeat, by condition. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from statistics import fmean
from string import ascii_uppercase

from ._report_text import texts
from .report_kit import folded, note_html, tabs_html
from .report_page_legends import kind_of, measured, medians, order_of, plot_legend, strips
from .report_page_marks import (
    csv_text,
    figure_html,
    file_name,
    key_html,
    number,
    rule,
    shortened,
    svg_html,
    text_mark,
    ticks,
    tip_attribute,
)
from .report_page_model import PageInputs
from .report_page_one_image import of_named_images
from .report_page_plots import MAX_POINTS, Figures, Point, allocate
from .report_page_pooled import (
    pooled_note,
    pooled_panel,
    pooled_table,
    repeats_of,
    summaries_of,
    unit_of,
)
from .report_page_repeat_map import (
    channels_of,
    differences,
    flagged_repeats,
    measures,
    ratios_of,
    warned_channels,
)
from .report_page_repeats import (
    HIGH,
    MEDIAN,
    WITH_GLASS,
    Place,
    named_repeats,
    other_repeats,
    pixels_of,
)

say = texts("strips")

MOST = 200
"""Points of one small plot at most; flagged images are drawn first."""
EACH = 40
"""The points a small plot of many conditions may draw for each of them, past :data:`MOST`."""
WIDTH = 735
"""The width of the plots of one channel: one wide, or two side by side."""
_LEFT, _GAP, _BETWEEN, _LEAST = 52, 14, 20, 12  # the axis, conditions, plots, one repeat
_TOP, _HIGH, _NEXT = 34, 110, 180  # of one plot: its name and marks, its points, the next plot
_LETTER = 7.2
Values = Mapping[str, Mapping[Place, Mapping[str, float]]]
"""Of one channel: by measure, as the page names it, and place, the value of each image."""


@dataclass(frozen=True)
class _Layout:
    """Where the small plots of one channel have each place and each condition.

    ``columns`` are the left edge and the width of each place, ``middles`` those of the conditions.
    """

    columns: Mapping[Place, tuple[float, float]]
    middles: Mapping[str, float]
    width: float


@dataclass(frozen=True)
class _Marks:
    """What the checks name: the places in each measure, and the images with the codes.

    ``mean``: whether a line is at the mean of each place.
    """

    places: Mapping[str, Collection[Place]]
    images: Mapping[str, Sequence[str]]
    mean: bool = True


def _chosen(
    room: Mapping[str, float], far: Mapping[Place, float], named: Collection[Place], least: int
) -> dict[str, float]:
    """Return the conditions there is room for, and at least ``least``, in order, with their width.

    Those with a named repeat first, then those with the largest differences between repeats.
    """
    most: dict[str, float] = defaultdict(float)
    for (condition, _), size in far.items():
        most[condition] = max(most[condition], size)
    first, left, kept = {condition for condition, _ in named}, WIDTH - _LEFT, set()
    for condition in sorted(room, key=lambda c: (c not in first, -most[c])):
        if len(kept) >= max(1, least) and room[condition] > left:
            break
        kept.add(condition)
        left -= room[condition]
    return {c: wide for c, wide in room.items() if c in kept}


def _by_condition(inputs: PageInputs, places: Collection[Place]) -> dict[str, list[Place]]:
    """Return the places of each condition, in the page's order."""
    found: dict[str, list[Place]] = {}
    for place in sorted(places, key=lambda p: inputs.repeat_order(*p)):
        found.setdefault(place[0], []).append(place)
    return found


def _arranged(
    inputs: PageInputs,
    places: Mapping[str, Sequence[Place]],
    far: Mapping[Place, float],
    named: Collection[Place] = (),
    least: int = 0,
) -> _Layout:
    """Return the layout of the conditions there is room for (:func:`_chosen`)."""
    names = shortened([inputs.condition(c) for c in places])
    room = {
        c: max(_LEAST * len(of), _LETTER * len(names[inputs.condition(c)])) + _GAP
        for c, of in places.items()
    }
    return _laid_out(_chosen(room, far, named, least), places)


def _laid_out(room: Mapping[str, float], places: Mapping[str, Sequence[Place]]) -> _Layout:
    """Return the layout of the conditions of ``room``: two plots side by side where they fit."""
    half, needed = (WIDTH - _BETWEEN) / 2, sum(room.values())
    width = half if _LEFT + needed <= half else max(WIDTH, _LEFT + needed)
    x, columns, middles = float(_LEFT), {}, {}
    for condition, least in room.items():
        wide = least * (width - _LEFT) / needed
        each = (wide - _GAP) / len(places[condition])
        for i, place in enumerate(places[condition]):
            columns[place] = x + _GAP / 2 + i * each, each
        middles[condition] = x + wide / 2
        x += wide
    return _Layout(columns, middles, width)


def _place_marks(
    inputs: PageInputs, place: Place, values: Mapping[str, float], at: tuple, looks: tuple
) -> list[str]:
    """Return the points and the mean of one place; ``at`` its column and the vertical scale.

    ``looks`` are the points to draw, whether a check names the place and whether it has a line.
    """
    (left, wide), y = at
    (drawn, hot, lined), paths = looks, [*values]
    middle, spread, body = left + wide / 2, min(wide, 44.0), []
    for rank, point in enumerate(drawn):
        across = (((rank * 7) % 11) / 10 - 0.5) * spread * 0.6 if len(drawn) > 1 else 0.0
        kind = ("hot" if hot else "calm") + " named" * point.flagged
        tip = tip_attribute(file_name(paths[point.name]), number(point.value))
        where = f'cx="{middle + across:.1f}" cy="{y(point.value):.1f}"'
        body.append(f'<circle class="{kind}" {where} r="3.2"{tip}/>')
    if not lined:
        return body
    mean = fmean(values.values())
    name = f"{inputs.condition(place[0])}, {inputs.repeat(*place)}"
    tip = tip_attribute(name, say("mean", n=len(values), mean=number(mean)))
    ends = f'x1="{middle - spread * 0.42:.1f}" x2="{middle + spread * 0.42:.1f}"'
    body.append(f'<line class="mean" {ends} y1="{y(mean):.1f}" y2="{y(mean):.1f}"{tip}/>')
    return body + ([text_mark(middle, _TOP - 6, "⚠", kind="strong")] if hot else [])


def _most(layout: _Layout) -> int:
    """Return the points one small plot draws at most."""
    return max(MOST, EACH * len(layout.middles))


def _plot(
    inputs: PageInputs,
    name: tuple[str, str],
    values: Mapping[Place, Mapping[str, float]],
    layout: _Layout,
    marks: _Marks,
) -> list[str]:
    """Return the marks of one small plot; ``name`` is its title and its measure."""
    groups = {place: values[place] for place in layout.columns if place in values}
    names, (title, measure) = shortened([inputs.condition(c) for c in layout.middles]), name
    body = [text_mark(0, 12, title, "start", "strong")]
    for condition, x in layout.middles.items():
        body.append(text_mark(x, _TOP + _HIGH + 18, names[inputs.condition(condition)]))
    every = [value for of in groups.values() for value in of.values()]
    if not every:
        return [*body, text_mark(layout.width / 2, _TOP + _HIGH / 2, say("no_value"), kind="soft")]
    low, top = min(0.0, *every), max(0.0, *every) * 1.05
    top = top if top > low else 1.0

    def y(value: float) -> float:
        return _TOP + _HIGH * (top - value) / (top - low)

    for tick in [low, *ticks(top)] if low < 0 else ticks(top):
        body.append(rule(_LEFT - 6, layout.width, y(tick), number(tick)))
    points = [
        [
            Point(value, i, flagged=path in marks.images)
            for i, (path, value) in enumerate(of.items())
        ]
        for of in groups.values()
    ]
    most = allocate(points, _most(layout))[0]
    for (place, of), drawn in zip(groups.items(), most, strict=True):
        looks = drawn, place in marks.places[measure], marks.mean
        body += _place_marks(inputs, place, of, (layout.columns[place], y), looks)
    return body


def _data(
    inputs: PageInputs, values: Values, places: Sequence[Place], images: Mapping[str, Sequence[str]]
) -> str:
    """Return every point of a channel as CSV: one line for each image."""
    rows = [("condition", say("biological_repeat"), "image", *values, "flagged")]
    for place in places:
        where = inputs.condition(place[0]), inputs.repeat(*place)
        of = [found.get(place, {}) for found in values.values()]
        for path in sorted(set().union(*of)):
            rows.append((*where, path, *(v.get(path) for v in of), " ".join(images.get(path, ()))))
    return csv_text(rows)


def _legend(
    inputs: PageInputs, channel: str, values: Values, layout: _Layout, marks: _Marks
) -> str:
    """Return how to read the plots of one channel, and their text for a figure legend."""
    shown = [[of.get(place, {}) for place in layout.columns] for of in values.values()]
    images = [set().union(*of) for of in zip(*shown, strict=True)]
    sizes = {
        (inputs.condition(c), inputs.repeat(c, r)): len(paths)
        for (c, r), paths in zip(layout.columns, images, strict=True)
    }
    counts = [sum(map(len, of)) for of in shown]
    lowest = min(value for of in shown for found in of for value in found.values())
    how = say(
        "how",
        order=order_of(sizes),
        start=say("starts")[lowest < 0],
        measures=texts("repeat_map")("measures"),
    )
    seen = {
        "named": any(layout.columns.keys() & places for places in marks.places.values()),
        "flagged": any(paths & marks.images.keys() for paths in images),
    }
    how += "".join(say("marks")[mark] for mark, there in seen.items() if there)
    if few := [name for name, n in zip(values, counts, strict=True) if n < sum(sizes.values())]:
        how += say("lacking", names=", ".join(few))
    if max(counts) > (most := _most(layout)):
        drawn = sum(min(n, most) for n in counts)
        how += say("thinned", drawn=drawn, total=sum(counts))
    told = [mark for mark, there in seen.items() if there]
    figure = strips(channel, inputs.findings.intensity, sizes, told, kind_of(inputs))
    return plot_legend(how, figure)


def _one_channel(
    inputs: PageInputs,
    channel: str,
    far: Mapping[Place, float],
    flagged: Collection[tuple],
    figures: Figures,
) -> tuple[str, bool]:
    """Return the plots of one channel with their key and legend, and whether conditions lack.

    Empty without a value. More conditions than one width of the page holds are drawn where the
    page has room for them (``figures.room``, shared by the channels).
    """
    columns = texts("repeat_map")("columns")
    values = {
        columns[name]: {key[:2]: v for key, v in of.items() if key[2] == channel and v}
        for name, of in measures(inputs).items()
    }
    places = _by_condition(inputs, set().union(*values.values()))
    if not places:
        return "", False
    named = {shown: set() for shown in values}
    for name, key in flagged:
        if key[2] == channel:
            named[columns[name]].add(key[:2])
    marks = _Marks(named, inputs.findings.intensity.flagged_images(channel))
    drawn = partial(_drawn, inputs, channel, values, places, marks, figures.most == MAX_POINTS)
    lay = partial(_arranged, inputs, places, far, set().union(*named.values()))
    found, low, high = drawn(layout := lay()), 0, len(places)
    first = len(found)
    room = figures.room // len(channels_of(inputs))
    while room and low < high:  # the most conditions whose plots and data fit
        middle = (low + high + 1) // 2
        more = drawn(wider := lay(middle))
        if len(more) - first <= room:
            found, layout, low = more, wider, middle
        else:
            high = middle - 1
    return found, len(layout.middles) < len(places)


def _drawn(
    inputs: PageInputs,
    channel: str,
    values: Values,
    places: Mapping[str, Sequence[Place]],
    marks: _Marks,
    whole: bool,
    layout: _Layout,
) -> str:
    """Return the plots of one channel in ``layout``; ``whole``: with the data of every condition.

    A page cut to its size has those of the conditions drawn only.
    """
    across, body = 2 if layout.width < WIDTH / 2 else 1, []
    for i, (measure, of) in enumerate(values.items()):
        x, y = i % across * (layout.width + _BETWEEN), i // across * _NEXT
        title = f"({ascii_uppercase[i]}) {measure[0].upper()}{measure[1:]}"
        drawn = "".join(_plot(inputs, (title, measure), of, layout, marks))
        body.append(f'<g transform="translate({x:.0f} {y})">{drawn}</g>')
    size = max(WIDTH, layout.width), -(-len(values) // across) * _NEXT
    plot = svg_html(*size, body, say("aria", channel=channel))
    if any(marks.places.values()):
        plot = key_html(say("named"), say("others")) + plot
    if len(layout.middles) < len(places):
        plot += note_html(
            say(
                "chosen",
                drawn=len(layout.middles),
                total=len(places),
                held=say("held")["all" if whole else "drawn"],
            )
        )
    within = places if whole else layout.middles
    data = _data(inputs, values, [p for c in within for p in places[c]], marks.images)
    return figure_html(plot, _legend(inputs, channel, values, layout, marks), data=data)


def repeat_strips(inputs: PageInputs, figures: Figures) -> str:
    """Return one tab for each channel: every image in each measure, then all pixels together."""
    intensity, flagged = inputs.findings.intensity, flagged_repeats(inputs)
    ratios, explained = ratios_of(inputs, other_repeats(inputs)), of_named_images(inputs)
    panels = []
    for index, channel in enumerate(channels_of(inputs)):
        far = differences(ratios, channel)
        drawn, lacking = _one_channel(inputs, channel, far, flagged, figures)
        figures.lacking |= lacking
        shifted = set().union(
            *(named_repeats(intensity, channel, s, explained) for s in (MEDIAN, HIGH))
        )
        pooled = pooled_panel(inputs, channel, index, figures, shifted)
        panels.append((channel, drawn + folded(say("all_pixels"), pooled)))
    return tabs_html("repeats", panels, "Channels", warned_channels(inputs, flagged))


def _medians(inputs: PageInputs, channel: str) -> str:
    """Return the pooled median of each repeat of one channel, by condition; empty without any."""
    found = {s.labels[:2]: s.median for s in summaries_of(inputs, channel)}
    if not found:
        return ""
    places, far = _by_condition(inputs, found), {}
    for of in places.values():
        usual = fmean(found[place] for place in of)
        far |= {place: abs(found[place] - usual) / (abs(usual) or 1.0) for place in of}
    layout, name = _arranged(inputs, places, far), say("pooled_median")
    title = pixels_of(name.capitalize(), inputs.findings.intensity, WITH_GLASS)
    values = {place: {inputs.repeat(*place): value} for place, value in found.items()}
    body = _plot(inputs, (title, name), values, layout, _Marks({name: ()}, {}, mean=False))
    plot = svg_html(max(WIDTH, layout.width), _NEXT, body, say("aria_medians", channel=channel))
    if len(layout.middles) < len(places):
        few, told = len(layout.middles), say("held")["all"]
        plot += note_html(say("chosen", drawn=few, total=len(places), held=told))
    order = order_of({(c, inputs.repeat(c, r)): 1 for c, r in layout.columns})
    start = say("starts")[min(found.values()) < 0]
    how = say("how_medians", one=unit_of(inputs), order=order, start=start)
    # all pixels: a tissue's bare glass is included here
    figure = medians(channel, measured(None, MEDIAN), repeats_of(inputs, layout.columns), order)
    rows = [
        (inputs.condition(place[0]), inputs.repeat(*place), found[place])
        for of in places.values()
        for place in of
    ]
    data = csv_text([("condition", say("biological_repeat"), name), *rows])
    return figure_html(plot, plot_legend(how, figure), data=data)


def conditions_overview(inputs: PageInputs) -> str:
    """Return one tab for each channel: each repeat's pooled median, by condition."""
    panels = [
        (channel, drawn + pooled_table(inputs, channel))
        for channel in channels_of(inputs)
        if (drawn := _medians(inputs, channel))
    ]
    if not panels:
        return note_html(inputs.groups.note)
    return tabs_html("conditions", panels, "Channels") + pooled_note(inputs)


__all__ = ["conditions_overview", "repeat_strips"]
