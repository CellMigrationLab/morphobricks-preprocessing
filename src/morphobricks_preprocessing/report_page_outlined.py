"""The report page's sections on what is outlined: objects and tissue. Pure."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from ._report_text import texts
from .image_checks import image_checks
from .image_type import RGB
from .intensity import TISSUE_MOSTLY_LOST
from .outline_checks import Counts
from .report_kit import folded, list_html, note_html, table_html, tabs_html
from .report_page_depth import ends_card
from .report_page_design import named, short_names
from .report_page_image_checks import noted_table
from .report_page_imaging import condition_names
from .report_page_mask_files import kind_cards
from .report_page_masks import empty_card, mask_facts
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
from .report_page_outline_figures import panels, spread, unusual
from .report_page_outlines import (
    Missing,
    empty_times_card,
    missing_outlines,
    never_checked,
    not_compared,
    row_marks,
    uncovered_line,
)
from .report_page_pair import pair_figure
from .report_page_plots import Figures
from .report_page_saturation import grey_glass
from .report_page_shots import tissue_flags, tissue_shares

say = texts("outlined")

CONDITIONS_TOLD = 4
"""Conditions whose number of outlines is told one by one at most; of more, the two ends."""
NAMED = 1
"""Images named beside the figure at most."""
MASKS_TOLD = 4
"""Masks whose number of outlines is in the answer at most."""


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
        text = say("usual", name=counts.name, values=spread([*counts.objects.values()]))
    elif len(of) <= CONDITIONS_TOLD:
        each = [f"{inputs.condition(c)} {spread(values)}" for c, values in sorted(of.items())]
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
        spreads = [spread([c.objects[p] for p in paths if p in c.objects]) for c in counts]
        name = names.get(condition) or inputs.condition(condition)
        rows.append((name, *spreads, *([marks[condition]] if marks else [])))
    headers = (say("condition"), *(say("per_image", name=c.name) for c in counts))
    table = table_html((*headers, *([say("outlines")] if marks else [])), rows, whole=True)
    table += note_html(say("spread"))
    if marks:
        table += note_html(say("outlines_only"))
        if never := named(never_checked(inputs, [c.name for c in counts])):
            table += note_html(say("never_checked", never=never))
    return folded(say("by_condition"), table)


def _warned(inputs: PageInputs) -> list[str]:
    """Return the masks a finding of this section is about, for the sign on their tabs."""
    cards = objects_card, empty_card, ends_card, kind_cards, empty_times_card
    actions = [a for card in cards for a in card(inputs) if a.about.code != "mask_hierarchy_cycle"]
    found = [mask for action in actions for mask in action.about.masks]
    return [*found, *(flag.channel for flag in image_checks(inputs).outline_number.flags)]


def _values(inputs: PageInputs, found: Sequence[Missing]) -> list[str]:
    """Return how near the named conditions are to the limit, for each mask."""
    lines = []
    for m in found:
        most = max(m.conditions, key=lambda c: m.ratios[c])
        least = min(m.ratios, key=lambda c: m.ratios[c])
        lines.append(
            say(
                "named_ratio",
                mask=m.mask,
                ratio=m.ratios[most],
                condition=inputs.condition(most),
                limit=m.named_from,
                lowest=inputs.condition(least),
                least=m.ratios[least],
            )
        )
    return lines


def objects_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return, for each mask, whether every object has an outline, and how many are whole."""
    counts = [*object_counts(inputs)[0], *stack_counts(inputs)]
    if not counts:
        return Part(details=list_html(objects_lines(inputs)))
    names, warned = [c.name for c in counts], _warned(inputs)
    drawn, missing = panels(inputs, figures, counts), missing_outlines(inputs, names)
    figure = tabs_html("outlines", drawn, "Masks", warned) if len(drawn) > 1 else ""
    figure = figure or "".join(body for _, body in drawn)
    checks = image_checks(inputs)
    usual = [_usual(inputs, c) for c in counts[:MASKS_TOLD] if len(c.objects) > 1]
    details = list_html(usual) + _by_condition(inputs, counts)
    details += noted_table(inputs, checks.outline_number, checks.outlines_cut)
    lines = list_html(objects_lines(inputs), note=how_counted(inputs))
    details += folded(say("how_counted"), lines)
    details += list_html(mask_facts(inputs))
    details += note_html(say("stacks")) * bool(stack_counts(inputs))
    if left := not_compared(inputs, names):
        details += note_html(f"{left[0].upper()}{left[1:].rstrip('.')}.")
    if uncovered := uncovered_line(inputs, names):
        details += note_html(uncovered)
    said = [
        say("unusual", image=short_names(inputs, [path])[0], mask=mask, score=score)
        for path, mask, score in unusual(inputs)[:NAMED]
    ]
    alone = [_usual(inputs, c) for c in counts if len(c.objects) == 1]  # no plot shows it
    return Part((*_values(inputs, missing), *said, *alone), figure, details=details)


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
    return Part((answer, grey_glass(inputs)), pair, "", note_html(say("tissue_share")))


__all__ = ["objects_part", "tissue_part"]
