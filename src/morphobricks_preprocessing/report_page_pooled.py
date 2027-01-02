"""Pooled pixels of each biological repeat on the report page (review of PR #656, section 3).

Of :class:`.report_page_model.RepeatGroups`, for each channel: the percentiles and the cumulative
distribution of each repeat, one curve each, and the lowest and highest median of each condition.
The unit is the biological repeat, so a condition with more images or time points does not weigh
more; within a repeat, images with more pixels weigh more, which the note says. The plot of the
medians is in :mod:`.report_page_strips`. Pure; no test is made.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from ._report_text import texts
from .report_kit import note_html, table_html
from .report_page_design import NOT_DESCRIBED, undescribed_repeats
from .report_page_legends import curves as curves_legend
from .report_page_legends import plot_legend
from .report_page_model import PageInputs
from .report_page_plots import figure_block
from .report_page_repeats import WITH_GLASS, pixels_of

say = texts("pooled")


def glass_note(inputs: PageInputs) -> str:
    """Return why the pooled medians of stained tissue differ from those of its images."""
    intensity = inputs.findings.intensity
    if intensity is None or not intensity.tissue:
        return ""
    return say("glass")


def summaries_of(inputs: PageInputs, channel: str) -> list:
    """Return the repeats' summaries of ``channel``, in the page's repeat order."""
    found = [s for s in inputs.groups.summaries if s.channel == channel and s.median is not None]
    return sorted(found, key=lambda s: inputs.repeat_order(s.labels[0], s.labels[1]))


def _value(value: float | None) -> str:
    return "" if value is None else f"{value:.6g}"


def unit_of(inputs: PageInputs) -> str:
    """Return what one curve or point holds: a repeat, or a condition nobody described those of."""
    return say("one_unit")[undescribed_repeats(inputs)]


def repeats_of(inputs: PageInputs, held: Iterable[tuple]) -> dict[str, int]:
    """Return the repeats of each condition (the first of each of ``held``); 0 undescribed."""
    found = Counter(condition for condition, *_ in held)
    return dict.fromkeys(found, 0) if undescribed_repeats(inputs) else dict(found)


def pooled_note(inputs: PageInputs) -> str:
    """Return the note on what the pooled values of a repeat hold."""
    return note_html(say("pooled_note") + glass_note(inputs))


def pooled_table(inputs: PageInputs, channel: str) -> str:
    """Return the repeats of each condition with the lowest and the highest pooled median."""
    groups: dict[str, list] = {}
    for s in summaries_of(inputs, channel):
        groups.setdefault(s.labels[0], []).append(s)
    asked = NOT_DESCRIBED if undescribed_repeats(inputs) else ""
    rows = [
        (
            inputs.condition(condition),
            asked or len(found),
            sum(s.xyc_plane_count for s in found),
            _value(min(s.median for s in found)),
            _value(max(s.median for s in found)),
        )
        for condition, found in groups.items()
    ]
    lowest = pixels_of(say("lowest_median"), inputs.findings.intensity, WITH_GLASS)
    headers = ("condition", say("biological_repeats"), "planes", lowest, "highest")
    return table_html(headers, rows, numeric=(1, 2, 3, 4))


def pooled_panel(
    inputs: PageInputs, channel: str, index: int, figures: object, shifted: set
) -> str:
    """Return a channel's pooled table and curves, below the images of each repeat."""
    groups = inputs.groups
    body = note_html(groups.note) if groups.note else ""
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
        for s in summaries_of(inputs, channel)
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
        body += pooled_note(inputs)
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
    how = say("curves", one=unit_of(inputs)) + (say("curves_dashed") if dashed else "")
    if drawn < len(curves):
        how += say("curves_left_out", drawn=drawn, n=len(curves))
    figure = curves_legend(
        channel, max(len(x) for _, _, x, _, _ in curves), dashed, repeats_of(inputs, curves)
    )
    return body + figure_block(figure_id, plot_legend(how, figure))


__all__ = ["pooled_note", "pooled_panel", "pooled_table", "repeats_of", "summaries_of", "unit_of"]
