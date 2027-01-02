"""The section "How do the masks fit together?": which objects lie in which, from their overlap.

In this order: the relationships, the objects without a partner, the hierarchy as a small diagram,
and the objects given no parent; every number is in the details. The mask step measured all of it
(:mod:`.mask_scan`). Pure.
"""

from __future__ import annotations

from ._report_text import texts
from .mask_scan import MaskReport
from .mask_text import (
    mask_ambiguous_lines,
    mask_hierarchy_lines,
    mask_relationship_rows,
    mask_thresholds_used,
)
from .report_kit import esc, folded, list_html, note_html, table_html
from .report_page_mask_files import content_lines, in_planes, times_note
from .report_page_model import PageInputs, Part
from .report_page_outlines import alone_figure

say = texts("together")


def _relations(report: MaskReport, names: dict[str, str]) -> list[str]:
    """Return one line for each pair of masks that belong together, direct ones only."""
    lines = []
    for pair in report.relationships:
        if pair.relation == "same_objects" or not pair.direct:
            continue
        e = pair.evidence
        line = say(
            "related",
            child=names.get(pair.child, pair.child),
            relation=texts("mask_text")("relations")[pair.relation],
            parent=names.get(pair.parent, pair.parent),
            inside=e["inside"],
            children=e["children"],
        )
        lines.append(line + in_planes(report, pair))
    lines += [
        say("same", first=names.get(one, one), second=names.get(other, other))
        for one, other in report.same_objects
    ]
    return lines or [say("none")]


def _tables(inputs: PageInputs, report: MaskReport) -> str:
    """Return every number the mask step measured of two masks, and with which limits."""
    pairs, sha256 = mask_relationship_rows(report), inputs.masks.relationships_sha256 or "none"
    body = table_html(pairs[0], pairs[1:]) if len(pairs) > 1 else note_html(say("none"))
    body += times_note(report)
    body += note_html(mask_thresholds_used(report)) + note_html(say("source", sha256=sha256))
    return folded(say("numbers"), body)


def together_part(inputs: PageInputs, figures: object = None) -> Part:
    """Return how the masks of a run relate, and the numbers behind it."""
    report = inputs.masks.relationships
    if report is None:
        return Part(details=note_html(inputs.masks.relationships_note))
    names = {source: mask for mask, source, _ in inputs.masks.declared}
    body = list_html(_relations(report, names), say("relations_title"))
    partners = sum(content_lines(inputs.masks), [])
    body += list_html(partners, say("partner_title"), say("partner_note")) + alone_figure(inputs)
    if any(report.hierarchy.values()):
        lines = mask_hierarchy_lines(report)  # masks in a circle are a warning of their own
        tree = esc("\n".join(line[4:] for line in lines if line.startswith("    ")))
        body += f'<h3>{say("hierarchy")}</h3><pre class="tree">{tree}</pre>'
        body += note_html(say("hierarchy_note"))
    body += list_html(mask_ambiguous_lines(report), say("no_parent"))
    return Part(figure=body, details=_tables(inputs, report))


__all__ = ["together_part"]
