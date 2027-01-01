"""The report page's sections on what is outlined: objects and tissue. Pure."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from ._report_text import texts
from .image_checks import image_checks
from .image_type import RGB
from .intensity import TISSUE_MOSTLY_LOST
from .outline_checks import Counts
from .report_kit import folded, legend_html, list_html, note_html, table_html, tabs_html
from .report_page_depth import ends_card
from .report_page_design import named, short_names
from .report_page_image_checks import noted_table, scores
from .report_page_imaging import condition_names
from .report_page_legends import points
from .report_page_mask_files import kind_cards, relationships_html
from .report_page_masks import mask_facts
from .report_page_model import PageInputs, Part
from .report_page_objects import (
    count_text,
    how_counted,
    object_counts,
    objects_card,
    objects_lines,
    percent_text,
    stack_counts,
)
from .report_page_outlines import (
    alone_card,
    alone_shots,
    empty_times_card,
    limit_text,
    missing_outlines,
    never_checked,
    not_compared,
    row_marks,
    uncovered_line,
)
from .report_page_pair import pair_figure
from .report_page_plots import Cluster, Figures, Point, cluster_sizes, drawn_note, figure_block
from .report_page_saturation import grey_glass
from .report_page_shots import tissue_flags, tissue_shares

say = texts("outlined")

CONDITIONS_TOLD = 4
"""Conditions whose number of outlines is told one by one at most; of more, the two ends."""
NAMED = 1
"""Images named beside the figure at most."""


def _unusual(inputs: PageInputs) -> list[tuple[str, str, str]]:
    """Return ``(image, mask, score)`` of what the checks of the outlines name."""
    checks = image_checks(inputs)
    return [
        (flag.images[0], flag.channel or "", score)
        for result in (checks.outline_number, checks.outlines_cut)
        for flag, score in zip(result.flags, scores(inputs, result), strict=True)
    ]


def _strip(inputs: PageInputs, figures: Figures, counts: Counts, index: int) -> str:
    """Return the number of outlines of each image, by condition and repeat."""
    places, told = {}, dict.fromkeys((*counts.few, *counts.empty), say("few"))
    number = image_checks(inputs).outline_number.flags  # the figure shows no share that is cut
    odd = {flag.images[0] for flag in number if flag.channel == counts.name}
    flagged = {path: score for path, _, score in _unusual(inputs) if path in odd}
    told |= flagged
    for f in inputs.manifest.files:
        if f.relative_path in counts.objects:
            places.setdefault(f.labels[:2], []).append(f.relative_path)
    clusters = [
        Cluster(
            inputs.condition(condition),
            inputs.repeat(condition, repeat),
            tuple(
                Point(float(counts.objects[p]), figures.name(p), told.get(p, ""), p in flagged)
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
    value = ("image", say("strip_value", name=counts.name))
    marks = ["few"] if any_flagged else []
    legend = points(title, cluster_sizes(clusters), marks, value, drawn < total)
    how += drawn_note(drawn, total, left_out, "images")
    if total < 2:  # one image: the sentence above says its number
        return ""
    return figure_block(f"outlines-{index}", legend_html(how, legend))


def _spread(values: Sequence[float]) -> str:
    """Return ``middle (lowest to highest)`` of counts; one value alone when all are equal."""
    if not values:
        return say("no_mask")
    low, high = min(values), max(values)
    text = count_text(median(values))
    return text if low == high else f"{text} ({count_text(low)} to {count_text(high)})"


def _usual(inputs: PageInputs, counts: Counts) -> str:
    """Return the usual number of outlines of an image, and the share the border cuts.

    By condition: conditions can differ much, and a middle of all of them is then of no image.
    """
    cut = counts.cut_share if counts.whole else None  # a Z-stack's are not counted
    of: dict[str, list[float]] = {}
    for f in inputs.manifest.files:
        if f.relative_path in counts.objects:
            of.setdefault(f.labels[0], []).append(counts.objects[f.relative_path])
    if len(counts.objects) == 1:
        (one,) = counts.objects.values()
        text = say("one", name=counts.name, n=count_text(one), count=one)
    elif len(of) == 1:
        text = say("usual", name=counts.name, values=_spread([*counts.objects.values()]))
    elif len(of) <= CONDITIONS_TOLD:
        each = [f"{inputs.condition(c)} {_spread(values)}" for c, values in sorted(of.items())]
        text = say("usual", name=counts.name, values="; ".join(each))
    else:
        middle = sorted((median(values), inputs.condition(c)) for c, values in of.items())
        ends = (f"{count_text(n)} ({name})" for n, name in (middle[0], middle[-1]))
        text = say("usual_many", name=counts.name, low=next(ends), high=next(ends))
    return text + (say("cut", share=percent_text(cut)) if cut else ".")


def _by_condition(inputs: PageInputs, counts: Sequence[Counts]) -> str:
    """Return the outlines per image of each condition, and what the checks say of them."""
    names, marks, rows = condition_names(inputs), row_marks(inputs, [c.name for c in counts]), []
    for condition in sorted({f.labels[0] for f in inputs.manifest.files}):
        paths = [f.relative_path for f in inputs.manifest.files if f.labels[0] == condition]
        spreads = [_spread([c.objects[p] for p in paths if p in c.objects]) for c in counts]
        name = names.get(condition) or inputs.condition(condition)
        rows.append((name, *spreads, *([marks[condition]] if marks else [])))
    headers = (say("condition"), *(say("per_image", name=c.name) for c in counts))
    table = table_html((*headers, *([say("outlines")] if marks else [])), rows, whole=True)
    table += note_html(say("spread"))
    if marks:
        table += note_html(limit_text(inputs.limits) + say("outlines_only"))
        if never := named(never_checked(inputs, [c.name for c in counts])):
            table += note_html(say("never_checked", never=never))
    return table


def _first(inputs: PageInputs, names: Sequence[str], unusual: Sequence[tuple]) -> str:
    """Return the mask the first finding is about: its figure is on the page itself."""
    if missing := missing_outlines(inputs, names):
        return missing[0].mask
    if alone := alone_shots(inputs):
        return alone[0].masks[0].mask_id
    return unusual[0][1] if unusual else ""


def _warned(inputs: PageInputs) -> list[str]:
    """Return the masks a finding of this section is about, for the sign on their tabs."""
    cards = objects_card, alone_card, ends_card, kind_cards, empty_times_card
    found = [mask for card in cards for action in card(inputs) for mask in action.about.masks]
    return [*found, *(flag.channel for flag in image_checks(inputs).outline_number.flags)]


def objects_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the number of outlines of each image, then how whole they are and how they relate."""
    whole, deep = object_counts(inputs)[0], stack_counts(inputs)
    unusual = _unusual(inputs)
    first = _first(inputs, [c.name for c in (*whole, *deep)], unusual)
    counts = sorted([*whole, *deep], key=lambda c: c.name != first)
    if not counts:
        return Part(details=list_html(objects_lines(inputs)) + relationships_html(inputs.masks))
    strips = [_strip(inputs, figures, c, i) for i, c in enumerate(counts)]
    checks, warned = image_checks(inputs), _warned(inputs)
    drawn = [(c.name, strip) for c, strip in zip(counts, strips, strict=True) if strip]
    figure = tabs_html("outlines", drawn, "Masks", warned) if len(drawn) > 1 else "".join(strips)
    details = _by_condition(inputs, counts)
    details += noted_table(inputs, checks.outline_number, checks.outlines_cut)
    lines = list_html(objects_lines(inputs), note=how_counted(inputs))
    details += folded(say("how_counted"), lines)
    details += list_html(mask_facts(inputs)) + note_html(say("stacks")) * bool(deep)
    if missing := not_compared(inputs, [c.name for c in counts]):
        details += note_html(f"{missing[0].upper()}{missing[1:].rstrip('.')}.")
    if uncovered := uncovered_line(inputs, [c.name for c in whole]):
        details += note_html(uncovered)
    said = [say("unusual", image=short_names(inputs, [path])[0], mask=mask, score=score)
            for path, mask, score in unusual[:NAMED]]  # fmt: skip
    usual = _usual(inputs, counts[0])
    details += note_html(usual) if said else ""
    return Part(" ".join(said) or usual, figure, details=details + relationships_html(inputs.masks))


def tissue_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the image with least tissue beside a typical one."""
    if inputs.manifest.image_type != RGB or not (flags := tissue_flags(inputs)):
        return Part()
    intensity, share = inputs.findings.intensity, [value for _, value in tissue_shares(inputs)]
    named = intensity is not None and any(i.code == TISSUE_MOSTLY_LOST for i in intensity.warnings)
    calm = "" if named else say("least_tissue")[len(share) == 1]
    pair = pair_figure(inputs, "tissue", flags, calm=calm)
    low, high = (percent_text(of(share)) if share else "" for of in (min, max))
    answer = say("tissue_range", low=low, high=high)[low == high] if share else ""
    answer = f"{answer} {grey_glass(inputs)}".strip()
    return Part(answer, *pair, note_html(say("tissue_share")))


__all__ = ["objects_part", "tissue_part"]
