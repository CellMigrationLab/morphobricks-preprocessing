"""The report page's plots that need no script: SVG drawn in Python (design section 8).

Four plots, each answering one question of an action card or an overview:

- :func:`repeat_strip`: how far does one repeat lie from the others? One point per image.
- :func:`ranked_bars`: which images stand out most?
- :func:`fold_map`: in which channels and conditions do repeats differ?
- :func:`image_map`: is it one image, or a whole repeat? One square per image.

Orange marks what the card is about and grey the rest. A ratio is shown on one blue ramp, a
value against its condition on blue (dimmer) to red (brighter) through grey; every map also
writes its numbers or names them on hover. Pure and deterministic: recorded values only, at
most :data:`MAX_STRIP` points and :data:`MAX_SQUARES` squares.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from statistics import fmean, median

from morphobricks_normalization.repeat_comparison import RepeatComparison

from .intensity import IntensityReport
from .report_kit import esc, tabs_html
from .report_page_findings import SharedShift, StandOut, near_zero, recorded_value
from .report_page_model import PageInputs
from .report_page_plots import Point, allocate
from .report_page_repeats import MEDIAN, fold_text, limit_text, measure_name, offset_note
from .validation import plural

MAX_TIMES = 200
"""Time points of one graph drawn as points too, each with its value; more are a line only."""
MAX_STRIP = 1500
"""Points of one strip at most; past it the points left out are said."""
MAX_SQUARES = 4000
"""Squares of all the image maps at most; past it no map is drawn and the page says so."""
WIDTH = 735
"""The width a plot aims at; one with more columns scrolls sideways."""
_RAMP = 6
_FULL = math.log2(3.2)  # the fold the darkest step starts near
_PER_ROW = 9
_REASONS = {  # normalization's reasons for a comparison without a ratio, in words
    "fewer than 2 biological repeats": "fewer than 2 repeats with a value",
    "not above 0": "the value of a repeat is 0 or below",
    "overflow": "the values are too large",
}
_LETTER = 7.2  # the width of one letter of a label


def number(value: float) -> str:
    """Return a recorded intensity for a label: whole above 100, else 3 digits."""
    return f"{value:,.0f}" if 100 <= abs(value) < 1e9 else f"{value:.3g}"


def ratio_text(item: StandOut) -> str:
    """Return how an image compares with the others of its repeat, for a label."""
    if item.near_zero:
        return f"{number(item.value)} against {number(item.reference)}, both close to zero"
    text = times(item.ratio, item.limits.image_fold_limit)
    return f"{item.bound} {text}" if item.bound and item.ratio else text


def times(ratio: float | None, limit: float) -> str:
    """Return a ratio for a label: 2 digits, 3 near 1 and whole from 100; "no ratio" for None.

    Rounding never takes it over ``limit``, the fold from which the page names a difference.
    """
    if ratio is None:
        return "no ratio: a value is 0 or below"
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
    return abs(math.log2(ratio)) >= math.log2(limit) - 1e-9  # as `is_listed`


def _tip(*lines: str) -> str:
    """Return a mark's hover text, one line per part."""
    return f' data-tip="{esc("|".join(line.replace("|", "/") for line in lines if line))}"'


def _svg(width: float, height: float, body: Sequence[str], label: str) -> str:
    return (
        f'<div class="plot"><svg viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
        f'role="img" aria-label="{esc(label)}">{"".join(body)}</svg></div>'
    )


def _text(x: float, y: float, text: str, anchor: str = "middle", kind: str = "") -> str:
    style = f' class="{kind}"' if kind else ""
    return f'<text{style} x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{esc(text)}</text>'


def _short(path: str) -> str:
    """Return an image's file name."""
    return path.rsplit("/", 1)[-1]


def _ticks(top: float) -> list[float]:
    """Return round values from 0 to ``top``, about four apart."""
    if top <= 0:
        return [0.0]
    rough = top / 4
    unit = 10.0 ** math.floor(math.log10(rough))
    step = min((1, 2, 5, 10), key=lambda m: abs(rough - m * unit)) * unit
    return [step * i for i in range(int(top / step) + 1)]


def _shortened(names: Sequence[str]) -> dict[str, str]:
    """Return names cut to 14 characters, when they stay different; else whole."""
    cut = {n: n if len(n) <= 14 else f"{n[:6]}…{n[-7:]}" for n in names}
    return cut if len(set(cut.values())) == len(cut) else {n: n for n in names}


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


def repeat_strip(inputs: PageInputs, intensity: IntensityReport, shift: SharedShift) -> str:
    """Return one point per image and repeat of ``shift``'s channel, its dimmest repeat marked."""
    channel, measure = shift.channel, measure_name(shift.statistic)
    clusters = _clusters(inputs, intensity, channel, shift.statistic)
    conditions = list(dict.fromkeys(inputs.condition(c) for c, _ in clusters))
    paths = [[Point(v, i) for i, (_, v) in enumerate(m)] for m in clusters.values()]
    drawn, _ = allocate(paths, MAX_STRIP)
    gap = 22 if len(conditions) < 7 else 14
    column = (WIDTH - 64 - len(conditions) * gap) / max(len(clusters), 1)
    names = _shortened(conditions)
    each = len(clusters) / max(len(conditions), 1)  # repeats per condition: room for its name
    wanted = (_LETTER * max(map(len, names.values()), default=0) - gap + 8) / max(each, 1.0)
    column = max(12.0, wanted, min(40.0, column))
    top = max((v for m in clusters.values() for _, v in m), default=0.0) * 1.05 or 1.0

    def y(value: float) -> float:
        return 216 - max(value, 0.0) / top * 200

    width = 64 + len(clusters) * column + len(conditions) * gap
    body = []
    for tick in _ticks(top):
        body.append(
            f'<line class="rule" x1="58" x2="{width:.0f}" y1="{y(tick):.1f}" y2="{y(tick):.1f}"/>'
        )
        body.append(_text(52, y(tick) + 4, number(tick) if tick else "0", "end", "soft"))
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
            tip = _tip(
                _short(path), f"{condition}, {repeat}", f"{channel} {measure}: {number(value)}"
            )
            body.append(
                f'<circle class="{kind}" cx="{middle + across:.1f}" '
                f'cy="{y(value):.1f}" r="4"{tip}/>'
            )
        if len(members) > 2:
            mean = fmean(v for _, v in members)
            tip = _tip(f"{condition}, {repeat}", f"mean of {len(members)} images: {number(mean)}")
            ends = f'x1="{middle - column * 0.42:.1f}" x2="{middle + column * 0.42:.1f}"'
            body.append(f'<line class="mean" {ends} y1="{y(mean):.1f}" y2="{y(mean):.1f}"{tip}/>')
        x += column
    body += [_text(fmean(xs), 242, names[c]) for c, xs in centres.items()]
    total, shown = sum(map(len, clusters.values())), sum(map(len, drawn))
    few = f" {shown} of {total} images drawn." if shown < total else ""
    key = (
        f'<p class="plot-key"><span><i class="dot hot"></i>{esc(shift.repeat)}</span><span>'
        '<i class="dot calm"></i>the other repeats, in their order</span></p>'
    )
    caption = (
        f"One point per image: {channel} {measure}. Line: the mean of the repeat, from three "
        f"images on.{few}"
    )
    plot = _svg(width, 252, body, f"{channel} {measure} of every image, by condition and repeat")
    return f'{key}{plot}<p class="figure-legend">{esc(caption)}</p>'


def time_graph(
    channel: str,
    times: Sequence[int],
    middle: Sequence[float | None],
    high: Sequence[float | None],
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

    for tick in [low, *_ticks(top)] if low < 0 else _ticks(top):
        y = at(first, tick)[1]
        body.append(
            f'<line class="rule" x1="{left}" x2="{left + width}" y1="{y:.1f}" y2="{y:.1f}"/>'
        )
        body.append(_text(left - 6, y + 4, number(tick), "end", "soft"))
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
                tip = _tip(f"time point {time}", f"{channel} {name}: {number(value)}")
                body.append(f'<circle class="{colour}" cx="{x:.1f}" cy="{y:.1f}" r="3"{tip}/>')
        body += [
            f'<polyline points="{" ".join(run)}" style="fill:none;stroke:var(--{colour})"/>'
            for run in runs
            if len(run) > 1
        ]
    body.append(_text(left, 140, str(times[0]), "start", "soft"))
    body.append(_text(left + width, 140, f"time point {times[-1]}", "end", "soft"))
    key = (
        f'<p class="plot-key"><strong>{esc(channel)} over time</strong><span><i class="dot hot">'
        '</i>brightest pixels</span><span><i class="dot calm"></i>middle brightness</span></p>'
    )
    return key + _svg(left + width + 10, 146, body, f"{channel}: brightness at each time point")


def ranked_bars(
    inputs: PageInputs, intensity: IntensityReport, found: Sequence[StandOut], shown: int
) -> str:
    """Return one bar per image that stands out, the strongest first; ``shown`` are pictured."""
    total, found = len(found), list(found[:200])
    finite = [f.change for f in found if math.isfinite(f.change)]
    top = max(1.2, min(5.0, max(finite, default=1.2)))
    wide = max(5.0, min(18.0, (WIDTH - 46) / max(len(found), 1)))
    width, body = max(46 + wide * len(found), 220.0), []
    for step in range(int(top) + 1):
        y = 128 - step / top * 112
        body.append(f'<line class="rule" x1="42" x2="{width:.0f}" y1="{y:.1f}" y2="{y:.1f}"/>')
        body.append(_text(36, y + 4, f"{2**step}×", "end", "soft"))
    for i, item in enumerate(found):
        tall = max(2.0, min(top, item.change) / top * 112)
        where = item.summary.condition, item.summary.biological_repeat
        tip = _tip(
            f"{i + 1}. {_short(item.path)}",
            f"{inputs.condition(where[0])}, {inputs.repeat(*where)}",
            f"{item.channel} {measure_name(item.statistic)}: {ratio_text(item)}",
            "" if item.ratio is None else "the middle of the other images",
        )
        body.append(
            f'<rect class="{"hot" if i < shown else "calm"}" x="{46 + i * wide:.1f}" '
            f'y="{128 - tall:.1f}" width="{wide - 2:.1f}" height="{tall:.1f}" rx="2"{tip}/>'
        )
    key = (
        '<p class="plot-key"><span><i class="dot hot"></i>shown below</span><span>'
        '<i class="dot calm"></i>the others</span></p>'
    )
    caption = (
        "One bar per image, the strongest first: how many times brighter or dimmer it is than "
        "the others of its repeat, in the channel where it differs most."
    )
    if any(f.ratio is not None and f.change > top for f in found):
        caption += f" The tallest bars are cut at {2**top:.2g}×."
    if without := sum(f.ratio is None for f in found):
        caption += f" {plural(without, 'image')} without a ratio: a value is 0 or below, or both "
        caption += "are close to zero."
    if total > len(found):
        caption += f" The first {len(found)} of {total} images."
    plot = _svg(width, 138, body, "How far each image is from the others of its repeat")
    return f'{key}{plot}<p class="figure-legend">{esc(caption)}</p>'


def _fold_caption(intensity: IntensityReport, limit: float) -> str:
    """Return what the map's numbers are, and from which one a repeat is flagged."""
    measured = "" if intensity.tissue else " or the brightest pixels, whichever differs more"
    return (
        f"The brightest repeat divided by the dimmest, in the middle brightness{measured}. "
        f"Bold: flagged, from {limit_text(limit)}-fold.{offset_note(intensity)}"
    )


def fold_map(inputs: PageInputs, intensity: IntensityReport) -> str:
    """Return channels against conditions: how far the repeats differ; empty without a ratio."""
    limit = intensity.settings.repeat_fold_limit
    most: dict[tuple[str, str], RepeatComparison] = {}
    reasons: dict[tuple[str, str], str] = {}
    for c in intensity.comparisons:
        key = (c.channel, c.condition)
        if c.fold is None:
            reasons.setdefault(key, c.reason)
        if c.fold is not None and (key not in most or c.fold > (most[key].fold or 0)):
            most[key] = c
    if not most:
        return ""
    conditions = sorted({s.condition for s in intensity.summaries})
    called = {c: inputs.condition(c) for c in conditions}
    names, body = _shortened(list(called.values())), []
    wanted = _LETTER * max(map(len, names.values())) + 8
    cell = max(58.0, wanted, min(110.0, (WIDTH - 110) / len(conditions)))
    left = 16 + 7.5 * max(len(c) for c in intensity.channel_ids)
    for i, condition in enumerate(conditions):
        body.append(_text(left + (i + 0.5) * cell, 14, names[called[condition]]))
    for j, channel in enumerate(intensity.channel_ids):
        y = 24 + 34 * j
        body.append(_text(left - 8, y + 21, channel, "end"))
        for i, condition in enumerate(conditions):
            x, found = left + i * cell, most.get((channel, condition))
            box = f'x="{x + 1:.1f}" y="{y}" width="{cell - 2:.1f}" height="32" rx="4"'
            middle = x + cell / 2
            if found is None or found.fold is None:
                why = _REASONS.get(reasons.get((channel, condition), ""), "no repeat has a value")
                tip = _tip(f"{channel}, {called[condition]}", f"not compared: {why}")
                body.append(f'<rect class="blank" {box}{tip}/>')
                body.append(_text(middle, y + 21, "–", kind="soft"))
                continue
            doublings = min(_FULL, max(0.0, math.log2(found.fold)))  # an infinite fold: the end
            step = min(_RAMP - 1, int(doublings / _FULL * _RAMP))
            ends = [
                f"{word} {inputs.repeat(condition, r)} ({number(found.values[r])})"
                for word, r in (("dimmest", found.lowest), ("brightest", found.highest))
                if r is not None
            ]
            shown = fold_text(found, limit)
            tip = _tip(
                f"{channel}, {called[condition]}: {shown}-fold",
                f"in the {measure_name(found.statistic)}",
                ", ".join(ends),
            )
            strong = " strong" if intensity.is_named(found) else ""
            body.append(f'<rect class="q{step}" {box}{tip}/>')
            body.append(_text(middle, y + 21, f"{shown}×", kind=f"on-q{step}{strong}"))
    plot = _svg(
        left + cell * len(conditions) + 4, 28 + 34 * len(intensity.channel_ids), body,
        "How far biological repeats differ, by channel and condition",
    )  # fmt: skip
    return f'{plot}<p class="figure-legend">{esc(_fold_caption(intensity, limit))}</p>'


def image_map(
    inputs: PageInputs,
    intensity: IntensityReport,
    measured: Mapping[str, str],
    first: str | None,
    flagged: Collection[str] = (),
) -> str:
    """Return one square per image and channel, against the middle image of its condition.

    ``measured`` gives the measurement of each channel (the median when absent), the one its
    repeats or images are flagged in; ``first`` is the channel shown first; ``flagged`` are the
    images the page counts as flagged: each is framed in the channels it is flagged in, or in
    every one when a check of the whole image named it.
    """
    channels = list(intensity.channel_ids)
    if len(channels) * len(intensity.summaries) > MAX_SQUARES:
        return (
            f'<p class="note">Not drawn: over {MAX_SQUARES:,} squares. The values are in '
            "plane_histograms.parquet.</p>"
        )
    if first in channels:
        channels = [first, *(c for c in channels if c != first)]
    scale = (
        '<p class="plot-key"><span>dimmer '
        + "".join(f'<i class="swatch d{i}"></i>' for i in range(7))
        + " brighter than the middle image of its condition (ends: 2.4× or more)</span><span>"
        '<i class="swatch d3 named"></i>flagged'
    )
    every, panels = set(flagged), []
    here = {c: every & set(intensity.flagged_images(c)) for c in channels}
    whole = every.difference(*here.values())  # named by no channel's check, such as lost tissue
    for c in channels:
        framed, own = here[c] | whole, here[c] or not whole  # lost tissue is of no channel
        some = f" in {esc(c)}" if channels[1:] and own else ""
        some += f": {plural(len(here[c] if own else whole), 'image')}"
        if own and whole:
            some += f", and {plural(len(whole), 'image')} as a whole"
        if len(framed) < len(every):
            some += f" of the {len(every)} in the table at the top"
        drawn = _one_map(inputs, intensity, (c, measured.get(c, MEDIAN)), framed)
        panels.append((c, f"{scale}{some}</span></p>{drawn}"))
    return tabs_html("image-map", panels, "Channels")


def _square(value: float | None, centre: float | None, few: bool) -> tuple[str, str]:
    """Return the class of an image's square and its text, ``{}`` in place of what was measured.

    ``centre`` is the middle value of its condition; ``few`` when both are a few grey levels.
    """
    if value is None:
        return "blank", "no value: {}"
    if value <= 0 or centre is None:
        return "blank", f"{{}} {number(value)}"
    if few:
        return "blank", f"{{}} {number(value)}: too few grey levels to compare"
    change = math.log2(value / centre)
    step = max(-3, min(3, round(change / 0.5))) + 3
    return f"d{step}", f"{{}} {number(value)}: {2**change:.2f}× its condition's middle"


def _one_map(
    inputs: PageInputs,
    intensity: IntensityReport,
    shown: tuple[str, str],
    flagged: Collection[str],
) -> str:
    """Return the map of one channel and measurement: a row per condition, a block per repeat."""
    channel, statistic = shown
    rows: dict[str, dict[str, list[tuple[str, float | None]]]] = {}
    groups: dict[tuple[str, str], list[tuple[str, float | None]]] = {}
    summaries = {s.source_relative_path: s for s in intensity.summaries}
    for s in intensity.summaries:
        groups.setdefault((s.condition, s.biological_repeat), []).append(
            (s.source_relative_path, recorded_value(s, channel, statistic))
        )
    for key in sorted(groups, key=lambda k: inputs.repeat_order(*k)):
        rows.setdefault(key[0], {}).setdefault(inputs.repeat(*key), []).extend(groups[key])
    repeats = list(dict.fromkeys(r for found in rows.values() for r in found))
    names = _shortened(repeats)
    per = min(_PER_ROW, max(len(g) for g in groups.values()))
    block = max(per * 17 + 18, 16 + _LETTER * max(map(len, names.values())))
    left = 18 + _LETTER * max(len(inputs.condition(c)) for c in rows)
    body = [_text(left + i * block, 12, names[r], "start") for i, r in enumerate(repeats)]
    measure, y, plain = measure_name(statistic), 22, 0
    for condition, found in rows.items():
        values = [v for members in found.values() for _, v in members if v is not None and v > 0]
        centre, deep = median(values) if values else None, 1
        body.append(_text(left - 10, y + 12, inputs.condition(condition), "end"))
        for repeat, members in found.items():
            start = left + repeats.index(repeat) * block
            for i, (path, value) in enumerate(members):
                deep = max(deep, i // per + 1)
                at = f'x="{start + i % per * 17:.1f}" y="{y + i // per * 17}"'
                box = f'{at} width="15" height="15" rx="3"'
                where, named = f"{inputs.condition(condition)}, {repeat}", path in flagged
                frame, why = (" named", "flagged by a check") if named else ("", "")
                few = None not in (value, centre) and near_zero(
                    inputs.limits, summaries[path], value, centre
                )
                few = few and value > 0
                kind, said = _square(value, centre, few)
                plain += few
                tip = _tip(_short(path), where, said.replace("{}", f"{channel} {measure}"), why)
                body.append(f'<rect class="{kind}{frame}" {box}{tip}/>')
        y += deep * 17 + 8
    counts = Counter(len(g) for g in groups.values())
    plot = _svg(
        left + len(repeats) * block, y, body, f"{channel}: every image against its condition"
    )
    each = f" {next(iter(counts))} per repeat." if len(counts) == 1 else ""
    if plain:
        each += (
            f" No colour for {plural(plain, 'image')}: under "
            f"{inputs.limits.near_zero_limit:g} grey levels, like the middle of the condition, a "
            "ratio says nothing."
        )
    if left + len(repeats) * block > WIDTH:
        each += " Scroll the map sideways to see all of it."
    return f'{plot}<p class="figure-legend">{esc(f"{channel}: {measure} of each image.{each}")}</p>'


__all__ = [
    "MAX_SQUARES",
    "MAX_STRIP",
    "fold_map",
    "image_map",
    "number",
    "ratio_text",
    "time_graph",
    "times",
    "ranked_bars",
    "repeat_strip",
]
