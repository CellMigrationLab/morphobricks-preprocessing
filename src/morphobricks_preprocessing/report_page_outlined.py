"""The report page's sections on what is outlined: objects and tissue. Pure."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from ._report_text import texts
from .image_checks import image_checks
from .image_type import RGB
from .outline_checks import Counts
from .report_kit import folded, legend_html, list_html, note_html, table_html, tabs_html
from .report_page_design import named
from .report_page_image_checks import noted_table, scores
from .report_page_imaging import condition_names
from .report_page_legends import points
from .report_page_mask_files import relationships_html
from .report_page_masks import mask_facts
from .report_page_model import PageInputs, Part
from .report_page_objects import (
    count_text,
    how_counted,
    object_counts,
    objects_lines,
    stack_counts,
)
from .report_page_outlines import limit_text, never_checked, row_marks, uncovered_line
from .report_page_pair import pair_figure
from .report_page_plots import Cluster, Figures, Point, cluster_sizes, drawn_note, figure_block
from .report_page_shots import tissue_flags

say = texts("outlined")


def _strip(inputs: PageInputs, figures: Figures, counts: Counts, index: int) -> str:
    """Return the number of outlines of each image, by condition and repeat."""
    checks, places = image_checks(inputs), {}
    flagged = dict.fromkeys((*counts.few, *counts.empty), say("few"))
    for result in (checks.outline_number, checks.outlines_cut):
        for flag, score in zip(result.flags, scores(inputs, result), strict=True):
            if flag.channel == counts.name:
                flagged[flag.images[0]] = score
    for f in inputs.manifest.files:
        if f.relative_path in counts.objects:
            places.setdefault(f.labels[:2], []).append(f.relative_path)
    clusters = [
        Cluster(
            inputs.condition(condition),
            inputs.repeat(condition, repeat),
            tuple(
                Point(float(counts.objects[p]), figures.name(p), flagged.get(p, ""), p in flagged)
                for p in paths
            ),
        )
        for (condition, repeat), paths in sorted(
            places.items(), key=lambda item: inputs.repeat_order(*item[0])
        )
    ]
    title = say("strip", name=counts.name)
    drawn, total, left_out = figures.add(f"outlines-{index}", title, clusters, zero=True)
    any_flagged = any(p.flagged for c in clusters for p in c.points)
    how = say("strip_how") + (say("strip_few") if any_flagged else "")
    legend = points(title, cluster_sizes(clusters), ["few"] if any_flagged else [])
    how += drawn_note(drawn, total, left_out, "images")
    return figure_block(f"outlines-{index}", legend_html(how, legend))


def _spread(values: Sequence[float]) -> str:
    """Return ``middle (lowest to highest)`` of counts; one value alone when all are equal."""
    if not values:
        return say("no_mask")
    low, high = min(values), max(values)
    text = count_text(median(values))
    return text if low == high else f"{text} ({count_text(low)} to {count_text(high)})"


def _by_condition(inputs: PageInputs, counts: Sequence[Counts]) -> str:
    """Return the outlines per image of each condition, and what the checks say of them."""
    names, marks, rows = condition_names(inputs), row_marks(inputs, [c.name for c in counts]), []
    for condition in sorted({f.labels[0] for f in inputs.manifest.files}):
        paths = [f.relative_path for f in inputs.manifest.files if f.labels[0] == condition]
        spreads = [_spread([c.objects[p] for p in paths if p in c.objects]) for c in counts]
        name = names.get(condition) or inputs.condition(condition)
        rows.append((name, *spreads, *([marks[condition]] if marks else [])))
    headers = ("condition", *(say("per_image", name=c.name) for c in counts))
    table = table_html((*headers, *(["outlines"] if marks else [])), rows)
    table += note_html(say("spread"))
    if marks:
        table += note_html(limit_text(inputs.limits) + say("outlines_only"))
        if never := named(never_checked(inputs, [c.name for c in counts])):
            table += note_html(say("never_checked", never=never))
    return table


def objects_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the number of outlines of each image, then how whole they are and how they relate."""
    whole, deep = object_counts(inputs)[0], stack_counts(inputs)
    counts = [*whole, *deep]
    if not counts:
        return Part(details=list_html(objects_lines(inputs)) + relationships_html(inputs.masks))
    strips = [_strip(inputs, figures, c, i) for i, c in enumerate(counts)]
    checks, warned = image_checks(inputs), [c.name for c in counts if c.few or c.empty]
    warned += [f.channel for r in (checks.outline_number, checks.outlines_cut) for f in r.flags]
    others = [(c.name, strip) for c, strip in zip(counts[1:], strips[1:], strict=True)]
    several = len(others) > 1
    details = tabs_html("outlines", others, "Masks", warned) if several else "".join(strips[1:])
    details += _by_condition(inputs, counts)
    details += noted_table(inputs, checks.outline_number, checks.outlines_cut)
    lines = list_html(objects_lines(inputs), note=how_counted(inputs))
    details += folded(say("how_counted"), lines)
    details += list_html(mask_facts(inputs)) + note_html(say("stacks")) * bool(deep)
    if uncovered := uncovered_line(inputs, [c.name for c in whole]):
        details += note_html(uncovered)
    return Part("", strips[0], details=details + relationships_html(inputs.masks))


def tissue_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the image with least tissue beside a typical one."""
    if inputs.manifest.image_type != RGB or not (flags := tissue_flags(inputs)):
        return Part()
    pair = pair_figure(inputs, "tissue", flags)
    return Part("", *pair, note_html(say("tissue_share")))


__all__ = ["objects_part", "tissue_part"]
