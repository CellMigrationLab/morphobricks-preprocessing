"""The report page's plots that need no script: SVG drawn in Python (design section 8).

Three plots, each answering one question of an action card or an overview:

- :func:`repeat_strip`: how far does one repeat lie from the others? One point per image.
- :func:`films_graph`: does the brightness of a film change over time?
- :func:`fold_map`: in which channels and conditions do repeats differ?

Orange marks what the card is about and grey the rest. A ratio is shown on one blue ramp, a
value against its condition on blue (dimmer) to red (brighter) through grey; every map also
writes its numbers or names them on hover. Pure and deterministic: recorded values only, at
most :data:`MAX_STRIP` points and :data:`MAX_SQUARES` squares.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from statistics import fmean
from typing import Literal

from morphobricks_normalization.repeat_comparison import RepeatComparison

from ._report_text import texts
from .intensity import IntensityReport
from .report_kit import esc
from .report_page_findings import SharedShift, recorded_value
from .report_page_legends import folds, measured, order_of, plot_legend, strip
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
from .report_page_plots import Point, allocate
from .report_page_repeats import FOLDS, MEDIAN, fold_text, limit_text, measure_name, offset_note

say = texts("svg")

MAX_TIMES = 200
"""Time points of one graph drawn as points too, each with its value; more are a line only."""
MAX_STRIP = 1500
"""Points of one strip at most; past it the points left out are said."""
WIDTH = 735
"""The width a plot aims at; one with more columns scrolls sideways."""
_RAMP = 6
_FULL = math.log2(3.2)  # the fold the darkest step starts near
_PER_ROW = 9
_STEP = 0.5
"""Doublings of brightness between two colours of the map; the last starts at 2.5 of them."""
_REASONS = {  # normalization's reasons for a comparison without a ratio, in words
    say("fewer_2_biological_repeats"): say("fewer_2_repeats_value"),
    say("not_above_0"): say("value_repeat_0_below"),
    "overflow": say("values_too_large"),
}
_LETTER = 7.2  # the width of one letter of a label


def times(ratio: float | None, limit: float) -> str:
    """Return a ratio for a label: 2 digits, 3 near 1 and whole from 100; "no ratio" for None.

    Rounding never takes it over ``limit``, the fold from which the page names a difference.
    """
    if ratio is None:
        return say("no_ratio_value_0")
    if math.isinf(ratio):
        return "∞×"
    if ratio >= 99.5:
        return f"{ratio:,.0f}×" if ratio < 1e9 else f"{ratio:.1e}×"
    short = f"{ratio:.2f}" if 0.95 < ratio < 1.05 else f"{ratio:.2g}"
    if ratio > 0 and _reaches(float(short), limit) != _reaches(ratio, limit):
        digits = 4  # 1.99 is never written as 2: the page counts it as less
        while _reaches(float(f"{ratio:.{digits}g}"), limit) and not _reaches(ratio, limit):
            digits += 1
        short = f"{ratio:.{digits}g}"
    return f"{short}×"


def _reaches(ratio: float, limit: float) -> bool:
    return abs(math.log2(ratio)) >= math.log2(limit) - 1e-9


def _sizes(inputs: PageInputs, groups: Mapping[tuple[str, str], Sequence]) -> dict:
    """Return how many images each condition and repeat has, as the page names them."""
    found: Counter = Counter()
    for (condition, folder), members in groups.items():
        found[inputs.condition(condition), inputs.repeat(condition, folder)] += len(members)
    return dict(found)


def image_table(intensity: IntensityReport, channel: str) -> str:
    """Return the id of the table with every image's values in ``channel``."""
    return f"images-of-{list(intensity.channel_ids).index(channel)}"


def _clusters(
    inputs: PageInputs, intensity: IntensityReport, channel: str, statistic: str
) -> dict[tuple[str, str], list[tuple[str, float]]]:
    """Return each condition and repeat folder's ``(path, value)``, in the page's order."""
    found: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for s in intensity.summaries:
        value = recorded_value(s, channel, statistic)
        if value is not None:
            found.setdefault((s.condition, s.biological_repeat), []).append(
                (s.source_relative_path, value)
            )
    return dict(sorted(found.items(), key=lambda item: inputs.repeat_order(*item[0])))


def _left_out(shown: int, total: int) -> str:
    """Return how many images are drawn, when some are not."""
    return say("images_drawn", shown=shown, total=total) if shown < total else ""


def repeat_strip(inputs: PageInputs, intensity: IntensityReport, shift: SharedShift) -> str:
    """Return the images of ``shift``'s channel by repeat, the repeat that stands apart marked."""
    channel, measure = shift.channel, measure_name(shift.statistic)
    clusters = _clusters(inputs, intensity, channel, shift.statistic)
    conditions = list(dict.fromkeys(inputs.condition(c) for c, _ in clusters))
    paths = [[Point(v, i) for i, (_, v) in enumerate(m)] for m in clusters.values()]
    drawn, _ = allocate(paths, MAX_STRIP)
    gap = 22 if len(conditions) < 7 else 14
    column = (WIDTH - 64 - len(conditions) * gap) / max(len(clusters), 1)
    names = shortened(conditions)
    each = len(clusters) / max(len(conditions), 1)  # repeats per condition: room for its name
    wanted = (_LETTER * max(map(len, names.values()), default=0) - gap + 8) / max(each, 1.0)
    column = max(12.0, wanted, min(40.0, column))
    top = max((v for m in clusters.values() for _, v in m), default=0.0) * 1.05 or 1.0

    def y(value: float) -> float:
        return 216 - max(value, 0.0) / top * 200

    width = 64 + len(clusters) * column + len(conditions) * gap
    body = []
    for tick in ticks(top):
        body.append(rule(58, width, y(tick), number(tick) if tick else "0"))
    x, last = 64.0, None
    centres: dict[str, list[float]] = {}
    for ((source, folder), members), points in zip(clusters.items(), drawn, strict=True):
        condition = inputs.condition(source)
        if last is not None and condition != last:
            x += gap
        last, middle = condition, x + column / 2
        centres.setdefault(condition, []).append(middle)
        repeat = inputs.repeat(source, folder)
        kind = "hot" if repeat == shift.repeat else "calm"
        for rank, point in enumerate(points):
            across = (((rank * 7) % 11) / 10 - 0.5) * column * 0.6 if len(points) > 2 else 0.0
            path, value = members[point.name]
            tip = tip_attribute(
                file_name(path), f"{condition}, {repeat}", f"{channel} {measure}: {number(value)}"
            )
            body.append(
                f'<circle class="{kind}" cx="{middle + across:.1f}" '
                f'cy="{y(value):.1f}" r="4"{tip}/>'
            )
        if len(members) > 2:
            mean = fmean(v for _, v in members)
            told = say("mean_images", n=len(members), mean=number(mean))
            ends = f'x1="{middle - column * 0.42:.1f}" x2="{middle + column * 0.42:.1f}"'
            body.append(
                f'<line class="mean" {ends} y1="{y(mean):.1f}" y2="{y(mean):.1f}"'
                f"{tip_attribute(f'{condition}, {repeat}', told)}/>"
            )
        x += column
    body += [text_mark(fmean(xs), 242, names[c]) for c, xs in centres.items()]
    few = _left_out(sum(map(len, drawn)), sum(map(len, clusters.values())))
    key = key_html(shift.repeat, say("other_repeats_order"))
    said = say("images_aria", channel=channel, measure=measure)
    plot = svg_html(width, 252, body, said, f"{channel}, {measure}")
    legend = _strip_legend(intensity, shift, _sizes(inputs, clusters), few)
    return figure_html(key + plot, legend, image_table(intensity, channel))


def _strip_legend(
    intensity: IntensityReport, shift: SharedShift, sizes: Mapping[tuple[str, str], int], few: str
) -> str:
    """Return the legend of :func:`repeat_strip`; ``few`` says how many images are drawn."""
    means = sum(n > 2 for n in sizes.values())
    line, measure = say("images_mean") if means else "", measure_name(shift.statistic)
    order = order_of(sizes)
    label = say(
        "images_label", measure=measure, repeat=shift.repeat, order=order, line=line, few=few
    )
    value = measured(intensity, shift.statistic)
    return plot_legend(label, strip(shift.channel, value, shift.repeat, means, sizes))


def time_graph(
    channel: str,
    times: Sequence[int],
    middle: Sequence[float | None],
    high: Sequence[float | None],
    legend: str = "",
) -> str:
    """Return a channel's middle brightness and brightest pixels at each time point of a film.

    A time point without a value leaves a gap. The scale starts at 0, or below it with values
    below 0, so that a small change does not look large.
    """
    known = [v for v in (*middle, *high) if v is not None and math.isfinite(v)]
    if not known or len(times) < 2:
        return ""
    top, low, left, width = max(0.0, *known), min(0.0, *known), 64.0, 560.0
    span, first, body = (top - low) or 1.0, times[0], []

    def at(time: int, value: float) -> tuple[float, float]:
        across = (time - first) / ((times[-1] - first) or 1)
        return left + across * width, 12 + (top - value) / span * 110

    for tick in [low, *ticks(top)] if low < 0 else ticks(top):
        body.append(rule(left, left + width, at(first, tick)[1], number(tick)))
    for colour, values in (("hot", high), ("calm", middle)):
        runs: list[list[str]] = [[]]
        for time, value in zip(times, values, strict=True):
            if value is None or not math.isfinite(value):
                runs.append([])
                continue
            x, y = at(time, value)
            runs[-1].append(f"{x:.1f},{y:.1f}")
            if len(times) <= MAX_TIMES:
                name = measure_name("p_high" if colour == "hot" else MEDIAN)
                tip = tip_attribute(
                    say("time_point", time=time), f"{channel} {name}: {number(value)}"
                )
                body.append(f'<circle class="{colour}" cx="{x:.1f}" cy="{y:.1f}" r="3"{tip}/>')
        body += [
            f'<polyline points="{" ".join(run)}" style="fill:none;stroke:var(--{colour})"/>'
            for run in runs
            if len(run) > 1
        ]
    body.append(text_mark(left, 140, str(times[0]), "start", "soft"))
    body.append(text_mark(left + width, 140, say("time_point", time=times[-1]), "end", "soft"))
    key = key_html(
        measure_name("p_high"), measure_name(MEDIAN), say("over_time", channel=esc(channel))
    )
    rows = zip(times, middle, high, strict=True)
    data = csv_text([("time point", measure_name(MEDIAN), measure_name("p_high")), *rows])
    plot = svg_html(
        left + width + 10, 146, body, say("brightness_time_point", channel=channel), say("grey")
    )
    return figure_html(key + plot, legend, data=data)


MOST_LINES = 60
"""Films with a line of their own in :func:`films_graph` at most."""

NUMBERED = 3
"""Films named by a check that have a number at their line, at most."""


def films_graph(
    channel: str,
    films: Sequence[tuple[str, Sequence[int], Sequence[float], bool]],
    step: str = "",
    what: Literal["films", "stacks", "moves"] = "films",
) -> str:
    """Return the brightest pixels of ``channel`` over time, one line per film, from 0.

    ``what`` names the words of the plot, for other lines from 0: ``stacks`` (the signal of each
    slice) or ``moves`` (how far each time point lies from the first).

    ``films`` are ``(name, time points, values, named by a check)``; those named are drawn last,
    with a number at their end when they are few. ``step`` is the time between two time points.
    """
    shown = sorted(films, key=lambda f: f[3], reverse=True)[:MOST_LINES]
    some = "" if len(shown) == len(films) else say("films_drawn", shown=len(shown))
    told = say(what, channel=channel, n=len(films), drawn=some, measure=measure_name("p_high"))
    top = max(0.0, *(v for _, _, values, _ in shown for v in values)) or 1.0
    first = min(times[0] for _, times, *_ in shown)
    last = max(times[-1] for _, times, *_ in shown)
    left, width, body = 64.0, 560.0, []
    few = [name for name, _, _, named in shown if named]
    few = few if len(few) <= NUMBERED else []
    body += [rule(left, left + width, 122 - tick / top * 110, number(tick)) for tick in ticks(top)]
    for name, times, values, named in reversed(shown):
        across = [left + (t - first) / ((last - first) or 1) * width for t in times]
        up = [122 - max(v, 0) / top * 110 for v in values]
        at = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(across, up, strict=True))
        colour = "hot" if named else "calm"
        body.append(
            f'<polyline points="{at}" style="fill:none;stroke:var(--{colour});stroke-width:'
            f'{2.5 if named else 1.5}"{tip_attribute(name)}/>'
        )
        if name in few:
            body.append(text_mark(across[-1] + 5, up[-1] + 4, str(few.index(name) + 1), "start"))
    body.append(text_mark(left, 140, f"{told['point']} {first}", "start", "soft"))
    ends = f"{told['point']} {last}" + (say("time_step", step=step) if step else "")
    body.append(text_mark(left + width, 140, ends, "end", "soft"))
    key = f"<strong>{esc(told['key'])}</strong>"
    if any(named for *_, named in shown):
        hot = "; ".join(f"{i}: {name}" for i, name in enumerate(few, 1)) or told["named"]
        key = key_html(hot, told["others"], key)
    else:
        key = f'<p class="plot-key">{key}</p>'
    plot = svg_html(left + width + 18, 146, body, told["aria"], told["axis"])
    rows = [(n, t, v) for n, times, values, _ in films for t, v in zip(times, values, strict=True)]
    legend = plot_legend(told["how"], told["legend"])
    return figure_html(key + plot, legend, data=csv_text([told["columns"], *rows]))


def fold_map(
    inputs: PageInputs,
    intensity: IntensityReport,
    explained: Collection[tuple[str, str, str]] = (),
) -> str:
    """Return channels against conditions: how far the repeats differ; empty without a ratio.

    The comparisons of ``explained`` are not bold: a named image makes them.
    """
    limit = intensity.settings.repeat_fold_limit
    most: dict[tuple[str, str], RepeatComparison] = {}
    bold: set[tuple[str, str]] = set()
    reasons: dict[tuple[str, str], str] = {}
    for c in intensity.comparisons:
        key = (c.channel, c.condition)
        if intensity.is_named(c) and (c.condition, c.channel, c.statistic) not in explained:
            bold.add(key)
        if c.fold is None:
            reasons.setdefault(key, c.reason)
        if c.fold is not None and (key not in most or c.fold > (most[key].fold or 0)):
            most[key] = c
    if not most:
        return ""
    conditions = sorted({s.condition for s in intensity.summaries})
    called = {c: inputs.condition(c) for c in conditions}
    names, body = shortened(list(called.values())), []
    wanted = _LETTER * max(map(len, names.values())) + 8
    cell = max(58.0, wanted, min(110.0, (WIDTH - 110) / len(conditions)))
    left = 16 + 7.5 * max(len(c) for c in intensity.channel_ids)
    for i, condition in enumerate(conditions):
        body.append(text_mark(left + (i + 0.5) * cell, 14, names[called[condition]]))
    for j, channel in enumerate(intensity.channel_ids):
        y = 24 + 34 * j
        body.append(text_mark(left - 8, y + 21, channel, "end"))
        for i, condition in enumerate(conditions):
            x, found = left + i * cell, most.get((channel, condition))
            box = f'x="{x + 1:.1f}" y="{y}" width="{cell - 2:.1f}" height="32" rx="4"'
            middle = x + cell / 2
            if found is None or found.fold is None:
                why = _REASONS.get(reasons.get((channel, condition), ""), say("no_repeat_value"))
                tip = tip_attribute(f"{channel}, {called[condition]}", say("not_compared", why=why))
                body.append(f'<rect class="blank" {box}{tip}/>')
                body.append(text_mark(middle, y + 21, "–", kind="soft"))
                continue
            doublings = min(_FULL, max(0.0, math.log2(found.fold)))  # an infinite fold: the end
            step = min(_RAMP - 1, int(doublings / _FULL * _RAMP))
            ends = [
                f"{word} {inputs.repeat(condition, r)} ({number(found.values[r])})"
                for word, r in (("dimmest", found.lowest), ("brightest", found.highest))
                if r is not None
            ]
            shown = fold_text(found, limit)
            tip = tip_attribute(
                f"{channel}, {called[condition]}: {shown}-fold",
                say("in_measure", statistic=measure_name(found.statistic)),
                ", ".join(ends),
            )
            strong = " strong" if (channel, condition) in bold else ""
            body.append(f'<rect class="q{step}" {box}{tip}/>')
            body.append(text_mark(middle, y + 21, f"{shown}×", kind=f"on-q{step}{strong}"))
    plot = svg_html(
        left + cell * len(conditions) + 4, 28 + 34 * len(intensity.channel_ids), body,
        say("folds_aria"),
    )  # fmt: skip
    blank = any('class="blank"' in mark for mark in body)
    legend = _fold_legend(intensity, blank, limit_text(limit))
    return figure_html(plot, legend, FOLDS)


def _fold_legend(intensity: IntensityReport, blank: bool, limit: str) -> str:
    """Return the legend of :func:`fold_map`; ``blank`` when a square has no ratio."""
    text = say(
        "folds",
        measured="" if intensity.tissue else say("or_brightest"),
        limit=limit,
        blank=say("folds_blank") if blank else "",
        intensity=offset_note(intensity),
    )
    values = measured(intensity, MEDIAN)
    if not intensity.tissue:
        values = say("whichever", median=values, high=measured(intensity, "p_high"))
    repeats = Counter(
        c for c, _ in {(s.condition, s.biological_repeat) for s in intensity.summaries}
    )
    figure = folds(values, limit, 2 ** (_FULL * (_RAMP - 1) / _RAMP), blank, repeats)
    return plot_legend(text, figure)


__all__ = [
    "MAX_STRIP",
    "fold_map",
    "image_table",
    "time_graph",
    "times",
    "films_graph",
    "repeat_strip",
]
