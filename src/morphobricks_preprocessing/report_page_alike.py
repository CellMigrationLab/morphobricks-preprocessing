"""The report page's section on the biological repeats and the conditions: imaged alike or not.

How far the repeats of each condition differ (a map), then in the details every image's value by
repeat, the pooled distributions, how each condition was imaged and how bright it is. Nothing is
said of the conditions beyond their settings and values, and no test is made. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence

from morphobricks_normalization.issues import REPEAT_SHIFT_NOT_ASSESSABLE

from ._report_text import texts
from .image_checks import image_checks, not_checked_texts
from .intensity import IntensityReport, RepeatBox, repeat_boxes
from .report_kit import folded, legend_html, list_html, note_html, table_html, tabs_html
from .report_page_design import by_reason, left_out_note, undescribed_repeats
from .report_page_imaging import background_text, condition_names, imaging_table, setting_facts
from .report_page_legends import measured, points
from .report_page_model import PageInputs, Part
from .report_page_one_image import (
    of_named_images,
    one_image_text,
    own_channels,
    own_differences,
    own_shifts,
)
from .report_page_plots import Cluster, Figures, Point, cluster_sizes, drawn_note, figure_block
from .report_page_pooled import conditions_overview, pooled_panel
from .report_page_repeat_map import repeat_map
from .report_page_repeats import (
    HIGH,
    MEDIAN,
    TISSUE_ONLY,
    comparisons_table,
    fold_text,
    limit_text,
    measure_name,
    measures_note,
    named_repeats,
    not_assessed_table,
    pixels_of,
)
from .report_page_svg import fold_map, image_table

say = texts("alike")

ABOUT_ALIKE = 1.05
"""Largest fold between repeats up to which they are called equally bright."""


def alike_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the map of the repeats, and every value behind it."""
    facts, details = " ".join(setting_facts(inputs)), ""
    if dark := background_text(inputs):
        details += note_html(dark)
    if imaging := imaging_table(inputs, condition_names(inputs)):
        details += f"<h3>{say('imaging_title')}</h3>{imaging}"
    intensity = inputs.findings.intensity
    if intensity is None or not intensity.summaries:
        return Part(facts, details=details)
    left_out = left_out_note(inputs)
    details += note_html(left_out) if left_out else ""
    limit = intensity.settings.repeat_fold_limit
    details += note_html(
        say(
            "how",
            intensity=measures_note(intensity),
            limit=limit_text(limit),
            default=type(intensity.settings)().repeat_fold_limit,
        )
    )
    if not undescribed_repeats(inputs):  # else section 1 asks what the repeats are
        few = sorted(c for c, _ in intensity.conditions_with_few_repeats())
        details += note_html(say("one_repeat", names=", ".join(few))) if few else ""
        notes = [i for i in intensity.notes if i.code == REPEAT_SHIFT_NOT_ASSESSABLE]
        if len(few) < len(
            {s.condition for s in intensity.summaries}
        ):  # else the line above says it
            details += list_html(by_reason(inputs, [i.message for i in notes]))
    if why := "; ".join(not_checked_texts(image_checks(inputs).repeats_less_sharp)):
        details += note_html(say("sharpness_not", why=why))
    details += not_assessed_table(intensity)
    explained = of_named_images(inputs)
    more = comparisons_table(inputs, intensity, explained)
    if shown := fold_map(inputs, intensity, explained=explained):
        more = f"<h3>{say('by_channel')}</h3>{shown}{more}"
    more += folded(say("every_image"), _repeat_figures(inputs, intensity, figures))
    more += folded(say("by_condition"), conditions_overview(inputs, figures))
    details += folded(say("for_analysts"), more)
    without, most_text = one_image_text(inputs), ""
    if ratios := [c for c in intensity.comparisons if c.fold is not None]:
        most = max(ratios, key=lambda c: c.fold)
        condition = inputs.condition(most.condition)
        fold = fold_text(most, limit)
        far = say("largest", fold=fold, channel=most.channel, condition=condition)
        most_text = say("with_it", fold=fold, channel=most.channel, condition=condition)
        if not without and most not in own_differences(inputs):  # else their finding says it
            facts += f" {say('about_alike')}" if most.fold < ABOUT_ALIKE else far
    sharp = image_checks(inputs).repeats_less_sharp.flags
    alone = without and not (own_shifts(inputs) or own_differences(inputs) or sharp)
    clear = f"{without} {most_text}".strip() if alone else ""  # else in the details
    details = (note_html(without) if without and not alone else "") + details
    return Part(facts.strip(), repeat_map(inputs), details=details, clear=clear)


def _repeat_figures(inputs: PageInputs, intensity: IntensityReport, figures: Figures) -> str:
    """Return one tab per channel: the images' values per repeat, and their table.

    The median is always drawn; the high percentile too where a difference is named in it.
    """
    panels, explained = [], of_named_images(inputs)
    for index, channel in enumerate(intensity.channel_ids):
        boxes = sorted(
            repeat_boxes(intensity, channel),
            key=lambda b: inputs.repeat_order(b.condition, b.biological_repeat),
        )
        body = ""
        for statistic in (MEDIAN, HIGH):
            named = named_repeats(intensity, channel, statistic, explained)
            if statistic == MEDIAN or named_repeats(intensity, channel, statistic):
                figure = (f"repeats-{index}" + ("" if statistic == MEDIAN else "-high"), statistic)
                body += _repeat_figure(inputs, figures, figure, channel, (boxes, named))
        rows = [
            (
                inputs.condition(b.condition),
                inputs.repeat(b.condition, b.biological_repeat),
                path,
                f"{median:.6g}",
                "-" if high is None else f"{high:.6g}",
                ", ".join(codes),
            )
            for b in boxes
            for path, median, high, codes in zip(
                b.paths, b.medians, b.highs, b.flagged, strict=True
            )
        ]
        shifted = set().union(
            *(named_repeats(intensity, channel, s, explained) for s in (MEDIAN, HIGH))
        )
        table = table_html(
            (
                "condition",
                say("biological_repeat"),
                "image",
                pixels_of(measure_name(MEDIAN), intensity, TISSUE_ONLY),
                measure_name(HIGH),
                "warnings",
            ),
            rows[:2000],
            numeric=(3, 4),
            total=len(rows),
            where="plane_histograms.parquet",
            key=image_table(intensity, channel),
        )
        pooled = pooled_panel(inputs, channel, index, figures, shifted)
        panels.append((channel, body + table + pooled))
    return tabs_html("repeats", panels, "Channels", own_channels(inputs))


def _repeat_figure(
    inputs: PageInputs,
    figures: Figures,
    figure: tuple[str, str],
    channel: str,
    data: tuple[Sequence[RepeatBox], set[tuple[str, str]]],
) -> str:
    """Return one strip figure of ``channel``; ``figure`` is its ID and statistic."""
    (figure_id, statistic), (boxes, named), intensity = figure, data, inputs.findings.intensity
    name, only = measure_name(statistic), pixels_of("", intensity, TISSUE_ONLY)
    clusters = [
        Cluster(
            inputs.condition(b.condition),
            inputs.repeat(b.condition, b.biological_repeat),
            tuple(
                Point(value, figures.name(path), ", ".join(codes), bool(codes))
                for path, value, codes in zip(
                    b.paths, b.medians if statistic == MEDIAN else b.highs, b.flagged, strict=True
                )
            ),
            (b.condition, b.biological_repeat) in named,
        )
        for b in boxes
    ]
    drawn, total, left_out = figures.add(figure_id, f"{name}{only}, {channel}", clusters, zero=True)
    flagged = any(p.flagged for k in clusters for p in k.points)
    how = say("image_plot") + (say("plot_flagged") if flagged else "")
    how += (say("plot_marked") if named else "") + drawn_note(drawn, total, left_out, "images")
    marks = [m for m, seen in (("flagged", flagged), ("marked", named)) if seen]
    title, value = (
        say("image_plot_title", channel=channel, name=name),
        measured(intensity, statistic),
    )
    figure = points(title, cluster_sizes(clusters), marks, ("image", value), drawn < total)
    return figure_block(figure_id, legend_html(how, figure))


__all__ = ["alike_part"]
