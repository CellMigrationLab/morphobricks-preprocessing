"""What the report page says of the slices of the Z-stacks (:mod:`.slices_and_time`).

Four checks, each a card: slices suddenly dark, a first or last slice with much signal, signal that
changes with depth, and slices with pixels cut off at the highest value or at 0. Provisional limits,
tried on the few sets at hand; something to look at, never a verdict. The figure is the slices of
the Z-stack with most dark ones over time, else the signal of every one through its slices. Pure.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import replace
from statistics import median
from typing import NamedTuple

import numpy as np
from morphobricks_normalization.checks import IntensityCheckSettings

from ._report_text import texts
from .image_check_limits import ZERO_SHARE
from .report_kit import esc, note_html, table_html
from .report_page_film_checks import ENDS, steady_fold
from .report_page_legends import plot_legend
from .report_page_marks import csv_text, figure_html, number, svg_html, text_mark, tip_attribute
from .report_page_model import About, Action, PageInputs
from .report_page_svg import films_graph
from .slices_and_time import Slices, series_of_report

say = texts("slices")

CODES = DARK, CUT, DEPTH, LIMITS = (
    "dark_slice",
    "stack_cut_at_end",
    "signal_changes_with_depth",
    "slice_cut_off",
)
NOT_SEEN = say("not_seen")
_HOT = "var(--hot)"
_CELL, _ROW, _WIDTH = 26.0, 18.0, 560.0


def every(inputs: PageInputs) -> tuple[Slices, ...]:
    """Return the recorded slices of every Z-stack and channel."""
    found = series_of_report(inputs.run_report)
    return found.slices if found else ()


def counted(inputs: PageInputs) -> set[str]:
    """Return the Z-stacks whose pixels at the highest value and at 0 were counted."""
    whole = inputs.manifest.dtype in ("uint8", "uint16")
    return {s.path for s in every(inputs)} if whole else set()


def runs_text(places: Sequence[int]) -> str:
    """Return places counted from 0 as numbers from 1, neighbours joined: ``1 to 3, 5``."""
    runs: list[list[int]] = []
    for place in sorted(places):
        if runs and place == runs[-1][-1] + 1:
            runs[-1].append(place)
        else:
            runs.append([place])
    return ", ".join(
        ", ".join(str(place + 1) for place in run)
        if len(run) < 3
        else say("several", first=run[0] + 1, last=run[-1] + 1)
        for run in runs
    )


def _dark(inputs: PageInputs) -> list[tuple[Slices, list[tuple[int, int, float]]]]:
    """Return the Z-stacks with slices suddenly dark, most of them first."""
    limits = inputs.limits
    found = [(s, s.dark(limits.dark_slice_limit, limits.near_zero_limit)) for s in every(inputs)]
    return sorted((f for f in found if f[1]), key=lambda f: -len(f[1]))


def _card(inputs: PageInputs, code: str, told: dict, found: Sequence[Slices], rows: list) -> Action:
    """Return the card of one check from its words, with its table and the note on its rule."""
    paths = tuple(dict.fromkeys(s.path for s in found))
    columns, note = told.pop("columns"), told.pop("note")
    numeric = [i for i, value in enumerate(rows[0]) if i > 1 and value[:1].isdigit()]
    channels = tuple(dict.fromkeys(s.channel for s in found))
    return Action(
        **told,
        body=table_html(columns, rows, numeric=numeric) + note_html(note),
        about=About(code, images=paths, channels=channels),
        compare=len(paths) < _count(every(inputs)),
    )


def _count(found: Sequence[Slices]) -> int:
    """Return the number of Z-stacks."""
    return len({s.path for s in found})


def dark_card(inputs: PageInputs) -> list[Action]:
    """Return the card on slices that are suddenly dark; none without."""
    found, rows, pairs = _dark(inputs), [], {}
    for s, places in found:
        for t in sorted({t for t, *_ in places}):
            mine = [(z, share) for time, z, share in places if time == t]
            least = min(share for _, share in mine)
            time = str(t + 1) if len(s.signal) > 1 else "-"
            rows.append((s.path, s.channel, time, runs_text([z for z, _ in mine]), _share(least)))
            pairs[s.path, t] = None
    if not rows:
        return []
    slices = len({(s.path, t, z) for s, places in found for t, z, _ in places})
    limit = 100 * inputs.limits.dark_slice_limit
    stacks, total = [s for s, _ in found], _count(every(inputs))
    times = {t for _, places in found for t, *_ in places}
    films = slices > 1 and all(len(s.signal) > 1 for s in stacks)
    when = say("all_at", t=min(times) + 1) if films and len(times) == 1 else ""
    told = say("dark_slice", slices=slices, when=when, n=_count(stacks), total=total, limit=limit)
    card = _card(inputs, DARK, told, stacks, rows)
    return [replace(card, compare=True, about=replace(card.about, pairs=tuple(pairs)))]


def _share(value: float) -> str:
    return f"{100 * value:.2g} %" if value < 0.995 else f"{100 * value:.0f} %"


def bright_ends_card(inputs: PageInputs) -> list[Action]:
    """Return the card on Z-stacks whose first or last slice still has much signal; none without."""
    limit, found = inputs.limits.stack_end_limit, []
    for s in every(inputs):
        if len(s.usual) < 3:  # of two slices, one is always the brightest
            continue
        if max(s.usual) >= inputs.limits.near_zero_limit and max(s.ends()) >= limit:
            found.append(s)
    rows = [(s.path, s.channel, *map(_share, s.ends())) for s in found]
    n, total = _count(found), _count(every(inputs))
    told = say("stack_cut_at_end", n=n, total=total, limit=100 * limit)
    return [_card(inputs, CUT, told, found, rows)] if rows else []


def depth_fold(inputs: PageInputs, slices: Slices) -> float | None:
    """Return the last slices over the first where the signal changes steadily with depth."""
    usual = slices.usual.tolist()
    if max(usual) < inputs.limits.near_zero_limit:
        return None
    fold = inputs.limits.depth_change_fold_limit
    return steady_fold(usual, replace(inputs.limits, film_change_fold_limit=fold))


def depth_card(inputs: PageInputs) -> list[Action]:
    """Return the card on Z-stacks whose signal grows or fades with depth; none without."""
    folds = [(s, fold) for s in every(inputs) if (fold := depth_fold(inputs, s)) is not None]
    rows = []
    for s, fold in folds:
        ends = median(s.usual[:ENDS]), median(s.usual[-ENDS:])
        way = say("ways")[fold > 1]
        rows.append((s.path, s.channel, *map(number, ends), f"{max(fold, 1 / fold):.2g}×", way))
    told = say(
        "signal_changes_with_depth",
        n=_count([s for s, _ in folds]),
        total=_count(every(inputs)),
        fold=inputs.limits.depth_change_fold_limit,
        trend=inputs.limits.film_trend_limit,
        ends=ENDS,
    )
    return [_card(inputs, DEPTH, told, [s for s, _ in folds], rows)] if rows else []


class OverLimit(NamedTuple):
    """A Z-stack with slices cut off (``kind``: ``high`` or ``zero``).

    ``over`` says which, by time point and slice; ``most`` is the largest share of the pixels of
    one, at time point ``t``.
    """

    slices: Slices
    kind: str
    over: np.ndarray
    most: float
    t: int


def _saturation_limit(inputs: PageInputs) -> float:
    intensity = inputs.findings.intensity
    return (intensity.settings if intensity else IntensityCheckSettings()).saturation_limit


def over_limit(inputs: PageInputs) -> list[OverLimit]:
    """Return the Z-stacks with slices that have many pixels at the highest value or at 0."""
    found = []
    for s in every(inputs):
        for kind, limit in (("high", _saturation_limit(inputs)), ("zero", ZERO_SHARE)):
            shares = getattr(s, kind)
            if shares is not None and (over := shares >= limit).any():
                t = int(np.unravel_index(np.nanargmax(shares), shares.shape)[0])
                found.append(OverLimit(s, kind, over, float(np.nanmax(shares)), t))
    return found


def limits_card(inputs: PageInputs) -> list[Action]:
    """Return the card on slices with many pixels at the highest value or at 0; none without."""
    names, found, rows = {"high": say("high"), "zero": say("zero")}, [], []
    for s, kind, over, most, _ in over_limit(inputs):
        slices = sorted({int(z) for z in over.nonzero()[1]})
        count = say("count_of", n=int(over.sum()), total=over.size)
        rows.append((s.path, s.channel, names[kind], count, runs_text(slices), _share(most)))
        found.append(s)
    n, total = _count(found), _count(every(inputs))
    high, zero = 100 * _saturation_limit(inputs), 100 * ZERO_SHARE
    told = say("slice_cut_off", n=n, total=total, high=high, zero=zero)
    return [_card(inputs, LIMITS, told, found, rows)] if rows else []


def slices_cards(inputs: PageInputs) -> list[Action]:
    """Return every card on the slices of the Z-stacks."""
    makers: tuple[Callable, ...] = dark_card, bright_ends_card, depth_card, limits_card
    return [card for make in makers for card in make(inputs)]


# The figure ----------------------------------------------------------------------------------


def slices_figure(inputs: PageInputs) -> tuple[str, str]:
    """Return the figure of the section, and one for its details; empty without a record."""
    lines = _depth_graph(inputs)
    dark = [(s, places) for s, places in _dark(inputs) if len(s.signal) > 1]
    if not dark:
        return lines, ""
    return _slice_map(*dark[0]), lines


def _depth_graph(inputs: PageInputs) -> str:
    """Return the signal through the slices of every Z-stack, in the channel named most."""
    recorded = every(inputs)
    if not recorded:
        return ""
    at_end = {(p, c) for card in bright_ends_card(inputs) for p in card.about.images
              for c in card.about.channels}  # fmt: skip
    named = {(s.path, s.channel) for s in recorded if depth_fold(inputs, s) is not None}
    named |= {(s.path, s.channel) for s in recorded if (s.path, s.channel) in at_end}
    counts = Counter(c for _, c in sorted(named)) or Counter(s.channel for s in recorded)
    channel = counts.most_common(1)[0][0]
    lines = []
    for s in recorded:  # a slice without a number has no point
        known = [(z, value) for z, value in enumerate(s.usual.tolist(), 1) if value == value]
        if s.channel == channel and known:
            lines.append((s.path, *zip(*known, strict=True), (s.path, channel) in named))
    return films_graph(channel, lines, what="stacks") if lines else ""


def _slice_map(slices: Slices, places: Sequence[tuple[int, int, float]]) -> str:
    """Return the signal of every slice at every time point, those suddenly dark framed."""
    times, depth = slices.signal.shape
    top, dark = float(np.nanmax(slices.signal)), {(t, z): share for t, z, share in places}
    cell, row = max(6.0, min(_CELL, _WIDTH / times)), max(6.0, min(_ROW, 360 / depth))
    left, body = 44.0, []
    for t in range(times):
        for z in range(depth):
            if np.isnan(slices.signal[t, z]):  # no pixel of it holds a number
                continue
            value = max(0.0, float(slices.signal[t, z]))
            step = min(5, int(6 * value / top))
            tip = say("square_at", t=t + 1, z=z + 1), say("square", value=number(value))
            more = (say("square_dark", share=_share(dark[t, z])),) if (t, z) in dark else ()
            frame = f' style="stroke:{_HOT};stroke-width:2.5"' if more else ""
            shown = tip_attribute(*tip, *more)
            body.append(
                f'<rect class="q{step}" x="{left + t * cell + 1:.1f}" y="{z * row + 1:.1f}" '
                f'width="{cell - 2:.1f}" height="{row - 2:.1f}"{frame}{shown}/>'
            )
    for z in {0, depth - 1}:
        body.append(text_mark(left - 6, (z + 0.5) * row + 4, str(z + 1), "end", "soft"))
    under = depth * row + 16
    body.append(text_mark(left, under, say("map_time", t=1), "start", "soft"))
    body.append(text_mark(left + times * cell, under, say("map_time", t=times), "end", "soft"))
    key = "".join(f'<i class="swatch q{i}"></i>' for i in range(6))
    lead = f'<p class="plot-key"><span>{say("key_low")} {key} {say("key_high")}</span></p>'
    plot = svg_html(left + max(times * cell, 180) + 4, under + 6, body, say("map"), say("map_axis"))
    rows = [(t + 1, z + 1, float(slices.signal[t, z])) for t in range(times) for z in range(depth)]
    data = csv_text([say("map_columns"), *rows])
    legend = say("map_legend", name=esc(slices.path), channel=esc(slices.channel), n=len(places))
    return figure_html(lead + plot, plot_legend(say("map_how"), legend), data=data)


__all__ = [
    "CODES",
    "NOT_SEEN",
    "OverLimit",
    "counted",
    "every",
    "over_limit",
    "runs_text",
    "slices_cards",
    "slices_figure",
]
