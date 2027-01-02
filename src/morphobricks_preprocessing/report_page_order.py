"""Whether the brightness of a repeat follows the order in which its images were taken.

A lamp that warms up, a stain that fades and a plate that dries change the images one after the
other. The times are those of the files' own headers (:data:`.z_steps.TIMES`). One rule for each
biological repeat and channel: the brightest pixels of the last fifth of the images against those of
the first (``imaging_order_fold_limit``), and a brightness that goes one way (:data:`TREND`).
Provisional limits. Single planes only. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from statistics import correlation, median

import numpy as np

from ._report_text import texts
from .image_groups import single_images
from .mask_follow import ranked
from .report_kit import esc, note_html, table_html
from .report_page_findings import near_zero, recorded_value
from .report_page_legends import counted, kind_of, plot_legend
from .report_page_marks import csv_text, figure_html, number, rule, svg_html, text_mark, ticks
from .report_page_marks import tip_attribute as tip
from .report_page_model import About, Action, PageInputs
from .report_page_repeats import HIGH
from .z_steps import TIMES

say = texts("order")

CODE = "brightness_follows_order"
FEWEST = 40
"""Images of a repeat with a time: of 40 JUMP ones taken in a row, 3 % are named; of 30, 5 %."""
TREND = 0.4
"""The rank correlation with the order from which the brightness follows it."""


@dataclass(frozen=True)
class InOrder:
    """One channel of a repeat: its images in the order of their time, and their brightness."""

    repeat: str
    channel: str
    times: tuple[str, ...]
    paths: tuple[str, ...]
    values: tuple[float, ...]
    low: bool

    @property
    def ends(self) -> tuple[float, float]:
        """The middle value of the first and of the last fifth of the images."""
        fifth = len(self.values) // 5
        return median(self.values[:fifth]), median(self.values[-fifth:])

    def named(self, fold: float) -> bool:
        """Return whether the brightness follows the order."""
        first, last = self.ends
        if self.low or min(first, last) <= 0 or max(first / last, last / first) < fold:
            return False
        ranks = ranked(np.asarray(self.values)).tolist()
        return abs(correlation(range(len(ranks)), ranks)) >= TREND


def in_order(inputs: PageInputs) -> list[InOrder]:
    """Return every channel of each repeat with enough images whose time is known."""
    intensity, times = inputs.findings.intensity, (inputs.run_report or {}).get(TIMES) or {}
    if intensity is None or not times:
        return []
    apart = single_images(inputs.manifest.files, inputs.manifest.image_type)
    groups: dict[tuple[str, str], list] = {}
    for s in intensity.summaries:
        path = s.source_relative_path
        if path not in times or path in apart:
            continue
        repeat = inputs.repeat(s.condition, s.biological_repeat)
        for channel in s.channels:
            if (value := recorded_value(s, channel, HIGH)) is not None:
                groups.setdefault((repeat, channel), []).append((times[path], path, value, s))
    found = []
    for (repeat, channel), images in sorted(groups.items()):
        # One time for many images (that of the plate, or a day) says no order.
        if len(images) < FEWEST or 2 * len({time for time, *_ in images}) < len(images):
            continue
        images.sort(key=lambda i: i[:2])
        when, paths, values, every = zip(*images, strict=True)
        one = InOrder(repeat, channel, when, paths, values, False)
        found.append(replace(one, low=near_zero(inputs.limits, every[0], *one.ends)))
    return found


def _named(inputs: PageInputs) -> list[InOrder]:
    fold = inputs.limits.imaging_order_fold_limit
    found = [one for one in in_order(inputs) if one.named(fold)]
    return sorted(found, key=lambda one: -abs(np.log(one.ends[1] / one.ends[0])))


def order_card(inputs: PageInputs) -> list[Action]:
    """Return the card on repeats whose brightness follows the order of imaging; none without."""
    found = _named(inputs)
    if not found:
        return []
    rows = []
    for one in found:
        first, last = one.ends
        way = f"{max(first / last, last / first):.2g}× {say('ways')[last > first]}"
        rows.append((one.repeat, one.channel, len(one.values), number(first), number(last), way))
    fold = inputs.limits.imaging_order_fold_limit
    told = say(
        "card",
        channels=", ".join(dict.fromkeys(one.channel for one in found)),
        repeats=", ".join(sorted({one.repeat for one in found})),
        fold=fold,
        fewest=FEWEST,
        trend=TREND,
    )
    columns, note = told.pop("columns"), told.pop("note")
    images = tuple(dict.fromkeys(path for one in found for path in one.paths))
    channels = tuple(dict.fromkeys(one.channel for one in found))
    table = table_html(columns, rows, numeric=(2, 3, 4)) + note_html(note)
    body = order_figure(found[0], kind_of(inputs)) + table
    return [Action(**told, body=body, about=About(CODE, images=images, channels=channels))]


def order_figure(one: InOrder, kind: str) -> str:
    """Return the brightest pixels of each image of a repeat, in the order they were taken.

    ``kind`` is what one image is called.
    """
    left, width, top = 64.0, 560.0, max(one.values) or 1.0
    body = [rule(left, left + width, 122 - t / top * 110, number(t)) for t in ticks(top)]
    for i, (time, path, value) in enumerate(zip(one.times, one.paths, one.values, strict=True)):
        x, y = left + i / (len(one.values) - 1) * width, 122 - max(value, 0) / top * 110
        said = tip(path, time.replace("T", " "), number(value))
        body.append(f'<circle class="hot" cx="{x:.1f}" cy="{y:.1f}" r="3"{said}/>')
    body.append(text_mark(left, 140, one.times[0].replace("T", " "), "start", "soft"))
    body.append(text_mark(left + width, 140, one.times[-1].replace("T", " "), "end", "soft"))
    key = f'<p class="plot-key"><strong>{esc(one.channel)}, {esc(one.repeat)}</strong></p>'
    plot = svg_html(left + width + 18, 146, body, say("aria"), say("axis"))
    each = counted([len(one.values)], kind)
    legend = say("order_legend", channel=one.channel, repeat=one.repeat, each=each)
    data = csv_text([say("columns"), *zip(one.times, one.paths, one.values, strict=True)])
    return figure_html(key + plot, plot_legend(say("how"), legend), data=data)


__all__ = ["CODE", "FEWEST", "InOrder", "in_order", "order_card"]
