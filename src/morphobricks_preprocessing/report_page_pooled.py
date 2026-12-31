"""Pooled pixels of each biological repeat on the report page (review of PR #656, section 3).

Two views of :class:`.report_page_model.RepeatGroups`, per channel:

- under "Biological repeats", each repeat's pooled percentiles and its cumulative intensity
  distribution, one curve per repeat (the notebook's figure, now drawn by the page);
- under "Conditions", one point per biological repeat, its pooled median, grouped by
  condition. The unit is the biological repeat, so a condition with more images or time points
  does not weigh more; within a repeat, images with more pixels weigh more, which the note says.

Pure, and descriptive only: no condition is compared with another and no test is made.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from ._report_text import texts
from .report_kit import legend_html, note_html, table_html, tabs_html
from .report_page_design import NOT_DESCRIBED, undescribed_repeats
from .report_page_findings import warned_channels
from .report_page_legends import curves as curves_legend
from .report_page_legends import measured, medians
from .report_page_model import NO_REPEATS, PageInputs
from .report_page_plots import Cluster, Point, figure_block
from .report_page_repeats import MEDIAN, WITH_GLASS, pixels_of

say = texts("pooled")

POOLED_NOTE = say("pooled_note")


def glass_note(inputs: PageInputs) -> str:
    """Return why the pooled medians of stained tissue differ from those of its images."""
    intensity = inputs.findings.intensity
    if intensity is None or not intensity.tissue:
        return ""
    return say("glass")


def _summaries(inputs: PageInputs, channel: str) -> list:
    """Return the repeats' summaries of ``channel``, in the page's repeat order."""
    found = [s for s in inputs.groups.summaries if s.channel == channel and s.median is not None]
    return sorted(found, key=lambda s: inputs.repeat_order(s.labels[0], s.labels[1]))


def _label(inputs: PageInputs, summary: object) -> str:
    """Return a repeat's name in a figure: its condition and declared ID."""
    condition, folder = summary.labels[0], summary.labels[1]
    repeat = inputs.repeat(condition, folder)
    return inputs.condition(condition) + (f" · {repeat}" if repeat != NO_REPEATS else "")


def _value(value: float | None) -> str:
    return "" if value is None else f"{value:.6g}"


def _unit(inputs: PageInputs) -> str:
    """Return what one curve or point holds: a repeat, or a condition nobody described those of."""
    return say("one_unit")[undescribed_repeats(inputs)]


def _repeats(inputs: PageInputs, held: Iterable[tuple]) -> dict[str, int]:
    """Return the repeats of each condition (the first of each of ``held``); 0 undescribed."""
    found = Counter(condition for condition, *_ in held)
    return dict.fromkeys(found, 0) if undescribed_repeats(inputs) else dict(found)


def pooled_panel(
    inputs: PageInputs, channel: str, index: int, figures: object, shifted: set
) -> str:
    """Return a channel's pooled table and curves, for the "Biological repeats" tab."""
    groups = inputs.groups
    body = f"<h3>{say('title')}</h3>"
    if groups.note:
        body += note_html(groups.note)
    rows = [
        (
            inputs.condition(s.labels[0]),
            inputs.repeat(s.labels[0], s.labels[1]),
            s.xyc_plane_count,
            s.pixel_count,
            _value((s.percentiles or {}).get(1.0)),
            _value(s.median),
            _value((s.percentiles or {}).get(99.8)),
        )
        for s in _summaries(inputs, channel)
    ]
    if rows:
        middle = pixels_of("median", inputs.findings.intensity, WITH_GLASS)
        headers = (
            "condition",
            say("biological_repeat"),
            "planes",
            "pixels",
            say("1st_pct"),
            middle,
        )
        body += table_html((*headers, say("99_8th_pct")), rows, numeric=(2, 3, 4, 5, 6))
        body += note_html(POOLED_NOTE + glass_note(inputs))
    found = sorted(
        inputs.groups.curves.get(channel, ()),
        key=lambda c: inputs.repeat_order(c.condition, c.repeat),
    )
    if not found:
        return body
    curves = [
        (
            inputs.condition(c.condition),
            inputs.repeat(c.condition, c.repeat),
            c.x,
            c.y,
            (c.condition, c.repeat) in shifted,
        )
        for c in found
    ]
    figure_id = f"curves-{index}"
    drawn = figures.add_curves(figure_id, f"intensity, {channel}", curves)
    dashed = any(marked for *_, marked in curves)
    how = say("curves", one=_unit(inputs)) + (say("curves_dashed") if dashed else "")
    if drawn < len(curves):
        how += say("curves_left_out", drawn=drawn, n=len(curves))
    figure = curves_legend(
        channel, max(len(x) for _, _, x, _, _ in curves), dashed, _repeats(inputs, curves)
    )
    return body + figure_block(figure_id, legend_html(how, figure))


def conditions_overview(inputs: PageInputs, figures: object) -> str:
    """Return one tab per channel: each repeat's pooled median, grouped by condition."""
    channels = sorted({s.channel for s in inputs.groups.summaries if s.channel is not None})
    if not channels:
        return note_html(inputs.groups.note)
    panels = []
    intensity = inputs.findings.intensity
    asked = NOT_DESCRIBED if undescribed_repeats(inputs) else ""
    middle = pixels_of(say("medians_axis"), intensity, WITH_GLASS)
    for index, channel in enumerate(channels):
        summaries = _summaries(inputs, channel)
        by_condition: dict[str, list] = {}
        for s in summaries:
            by_condition.setdefault(s.labels[0], []).append(s)
        clusters = [
            Cluster(
                inputs.condition(condition),
                asked or "repeats",
                tuple(
                    Point(
                        s.median,
                        figures.name(_label(inputs, s)),
                    )
                    for s in found
                ),
            )
            for condition, found in by_condition.items()
        ]
        figure_id = f"conditions-{index}"
        figures.add(figure_id, f"{middle}, {channel}", clusters, zero=True)
        how, held = say("medians", one=_unit(inputs)), [s.labels for s in summaries]
        value = measured(None, MEDIAN)  # all pixels: a tissue's bare glass is included here
        figure = medians(channel, value, _repeats(inputs, held))
        rows = [
            (
                inputs.condition(condition),
                asked or len(found),
                sum(s.xyc_plane_count for s in found),
                _value(min(s.median for s in found)),
                _value(max(s.median for s in found)),
            )
            for condition, found in by_condition.items()
        ]
        table = table_html(
            (
                "condition",
                say("biological_repeats"),
                "planes",
                pixels_of(say("lowest_median"), intensity, WITH_GLASS),
                "highest",
            ),
            rows,
            numeric=(1, 2, 3, 4),
        )
        panels.append((channel, figure_block(figure_id, legend_html(how, figure)) + table))
    note = f"{POOLED_NOTE}{glass_note(inputs)}"
    warned = warned_channels(inputs, intensity) if intensity is not None else ()
    return tabs_html("conditions", panels, "Channels", warned) + note_html(note)


__all__ = ["POOLED_NOTE", "conditions_overview", "pooled_panel"]
