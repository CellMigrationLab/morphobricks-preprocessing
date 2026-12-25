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

from .report_kit import esc, table_html, tabs_html
from .report_page_model import NO_REPEATS, PageInputs
from .report_page_plots import Cluster, Point, figure_block
from .report_page_repeats import WITH_GLASS, pixels_of

POOLED_NOTE = (
    "All pixels of each repeat are taken together, over all its images and planes, so within a "
    "repeat an image with more pixels or more planes (time points, Z) weighs more."
)


def glass_note(inputs: PageInputs) -> str:
    """Return why the pooled medians of stained tissue differ from those of its images."""
    intensity = inputs.findings.intensity
    if intensity is None or not intensity.tissue:
        return ""
    return (
        " The bare glass is included here, and left out of the middle brightness of each image: "
        "the two values of one image differ."
    )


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


def pooled_panel(
    inputs: PageInputs, channel: str, index: int, figures: object, shifted: set
) -> str:
    """Return a channel's pooled table and curves, for the "Biological repeats" tab."""
    groups = inputs.groups
    body = "<h3>All pixels of each repeat together</h3>"
    if groups.note:
        body += f'<p class="note">{esc(groups.note)}</p>'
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
        headers = ("condition", "biological repeat", "planes", "pixels", "1st pct", middle)
        body += table_html((*headers, "99.8th pct"), rows, numeric=(2, 3, 4, 5, 6))
        body += f'<p class="note">{esc(POOLED_NOTE + glass_note(inputs))}</p>'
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
    caption = (
        f"One curve per biological repeat: the share of its pooled pixels in {channel} at or below "
        "each intensity, between the 0.1th and 99.9th percentiles. Curves of one condition share a "
        "colour; a dashed curve is the dimmest or the brightest "
        "repeat where a difference is flagged. Curves far apart are a difference to "
        "inspect, not a test."
    )
    if drawn < len(curves):
        caption += f" {drawn} of {len(curves)} curves drawn (the page's point limits)."
    return body + figure_block(figure_id, caption)


def conditions_overview(inputs: PageInputs, figures: object) -> str:
    """Return one tab per channel: each repeat's pooled median, grouped by condition."""
    channels = sorted({s.channel for s in inputs.groups.summaries if s.channel is not None})
    if not channels:
        return f'<p class="note">{esc(inputs.groups.note)}</p>'
    panels = []
    intensity = inputs.findings.intensity
    middle = pixels_of("pooled median of each repeat", intensity, WITH_GLASS)
    for index, channel in enumerate(channels):
        summaries = _summaries(inputs, channel)
        by_condition: dict[str, list] = {}
        for s in summaries:
            by_condition.setdefault(s.labels[0], []).append(s)
        clusters = [
            Cluster(
                inputs.condition(condition),
                "repeats",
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
        figures.add(figure_id, f"{middle}, {channel}", clusters)
        caption = (
            f"One point per biological repeat: the median of its pooled pixels in {channel}. "
            "The unit is the biological repeat, so a condition with more images or time points "
            "does not weigh more. Descriptive only: no condition is compared with another."
        )
        rows = [
            (
                condition,
                len(found),
                sum(s.xyc_plane_count for s in found),
                _value(min(s.median for s in found)),
                _value(max(s.median for s in found)),
            )
            for condition, found in by_condition.items()
        ]
        table = table_html(
            (
                "condition",
                "biological repeats",
                "planes",
                pixels_of("lowest repeat median", intensity, WITH_GLASS),
                "highest",
            ),
            rows,
            numeric=(1, 2, 3, 4),
        )
        panels.append((channel, figure_block(figure_id, caption) + table))
    note = f"{POOLED_NOTE}{glass_note(inputs)}"
    return tabs_html("conditions", panels, "Channels") + f'<p class="note">{esc(note)}</p>'


__all__ = ["POOLED_NOTE", "conditions_overview", "pooled_panel"]
