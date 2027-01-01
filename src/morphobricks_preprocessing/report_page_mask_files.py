"""The mask files in the details of the report page: which there are, and how they relate.

The files with their state, how many images each mask has, and the relationships the mask step
suggests between the masks. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence

from ._report_text import texts
from .discovery_report import missing_chunk_lines
from .mask_scan import PairRelation
from .mask_text import (
    counted_per_plane,
    mask_ambiguous_lines,
    mask_hierarchy_lines,
    mask_relationship_rows,
    mask_thresholds_used,
    mask_type_rows,
    per_plane_note,
)
from .report_kit import esc, folded, list_html, note_html, table_html
from .report_page_design import named
from .report_page_model import CHECKED, About, Action, MaskPage, PageInputs, scrub
from .report_page_objects import percent_text

say = texts("mask_files")

FILES = 200
"""Rows of the table of files at most: those with something to say first."""


def files_html(inputs: PageInputs) -> str:
    """Return every mask file with its state, and the images without one."""
    masks = inputs.masks
    first = sorted(masks.files, key=lambda f: f.state == CHECKED)  # those to look at
    body = _completeness(masks, {f.relative_path for f in inputs.manifest.files})
    body += table_html(
        ("mask", "file", "image", "state", "why"),
        [
            (f.mask_id, f.path, f.image, f.state, scrub(f.message, inputs.roots))
            for f in first[:FILES]
        ],
        total=len(first),
        where="mask_representation.json",
    )
    body += _missing_chunks(inputs)
    if not masks.written_by_mask_step:
        body += note_html(say("files_mask_step_refused"))
    record = masks.record_sha256
    used = say("mask_representation_json_sha", record=record) if record else "none."
    return body + note_html(say("validation_record", used=used))


def _missing_chunks(inputs: PageInputs) -> str:
    """Return the OME-Zarr masks with chunks that have no file, as the run counted them (#739)."""
    lines = missing_chunk_lines((inputs.run_report or {}).get("masks", {}))
    return list_html(lines, say("chunks_title"), say("chunks_note"))


def _completeness(masks: MaskPage, images: set[str]) -> str:
    """Return each declared mask's table row: how many of the run's images have a file."""
    if not masks.declared:
        return note_html(say("none_declared"))
    rows = []
    for mask_id, source_type, representation in masks.declared:
        mine = {f.image for f in masks.files if f.mask_id == mask_id}
        rows.append(
            (mask_id, source_type, representation, f"{len(mine & images)} of {len(images)}")
        )
    body = table_html(say("mask_columns"), rows, numeric=(3,))
    if any(not r[3].startswith(f"{len(images)} ") for r in rows):
        body += note_html(say("some_images_no_file"))
    return body


def relationships_html(masks: MaskPage) -> str:
    """Return the suggested relationships, bound to the recorded masks, or why none are shown."""
    title = say("suggested_relationships")
    if masks.relationships is None:
        return f"<h3>{title}</h3>{note_html(masks.relationships_note)}"
    body = note_html(say("relationships_intro", sha256=masks.relationships_sha256 or "none"))
    body += _relationship_tables(masks)
    return folded(title, body + note_html(say("suggestions_overlap_evidence_not")))


def content_lines(masks: MaskPage) -> tuple[list[str], list[str]]:
    """Return the lines on parents without a child, and on children outside every parent."""
    if masks.relationships is None:
        return [], []
    ids = {source: mask_id for mask_id, source, _ in masks.declared}
    empty, outside, deep = [], [], counted_per_plane(masks.relationships)
    for pair in masks.relationships.relationships:
        if pair.relation == "same_objects" or not pair.direct:
            continue
        child, parent = ids.get(pair.child, pair.child), ids.get(pair.parent, pair.parent)
        e = pair.evidence
        none = e["parents_with_0_children"]
        parents = none + sum(
            e[f"parents_with_{n}"] for n in ("1_child", "2_children", "3_or_more_children")
        )
        if none:
            text = say(
                "no_inside",
                parent=parent,
                child=child,
                none=none,
                parents=parents,
                share=percent_text(none / parents),
                per_plane=_in_planes(deep, pair),
            )
            if across := e["split_between_parents"] + e["ambiguous_parent"]:
                text += say("cross_border_counted_none", child=child, parent=parent, across=across)
            empty.append((-none / parents, text))
        if e["outside_parents"]:
            n, of = e["outside_parents"], e["children"]
            text = say(
                "outside_every", child=child, parent=parent, n=n, of=of, share=percent_text(n / of)
            )
            outside.append((-n / of, text + _in_planes(deep, pair)))
    return [text for _, text in sorted(empty)], [text for _, text in sorted(outside)]


def _in_planes(deep: Sequence[str], pair: PairRelation) -> str:
    """Return how a pair's objects are counted when their masks have depth slices."""
    return f"; {say('per_plane')}" if {pair.child, pair.parent} & set(deep) else ""


def kind_cards(inputs: PageInputs) -> list[Action]:
    """Return the findings on the mask types: some in a circle, or objects without numbers."""
    report = inputs.masks.relationships
    if report is None:
        return []
    ids = {source: mask_id for mask_id, source, _ in inputs.masks.declared}
    kinds = {source: kind for _, source, kind in inputs.masks.declared}
    one = [
        name
        for name, seen in report.types.items()  # of one object in each image, one number is right
        if (seen.kind, kinds.get(name)) == ("one_value", "instances")
        and seen.median_pieces_per_label > 1
    ]
    found = [(cycle, "circle", "mask_hierarchy_cycle") for cycle in report.hierarchy_cycles]
    found += [(one, "one_number", "one_number_for_all")] * bool(one)
    return [
        Action(**say(key, names=named(masks)), about=About(code, masks=masks))
        for of, key, code in found
        for masks in [tuple(ids.get(name, name) for name in of)]
    ]


def _relationship_tables(masks: MaskPage) -> str:
    """Return the mask step's description as tables: types, relationships, ties, hierarchy."""
    report = masks.relationships
    ids = {source: mask_id for mask_id, source, _ in masks.declared}
    declared = {source: representation for _, source, representation in masks.declared}
    types = mask_type_rows(report, ids, declared)
    partners = sum(content_lines(masks), [])
    body = list_html(partners, say("partner_title"), say("partner_note"), level=4)
    body += f"<h4>{say('mask_types_suggested_kinds')}</h4>" + table_html(types[0], types[1:])
    body += note_html(note) if (note := per_plane_note(report, ids)) else ""
    if any(len(o.planes or o.volume) > 1 for o in report.objects):
        body += note_html(say("over_time"))
    pairs = mask_relationship_rows(report)
    body += f"<h4>{say('relationships_found')}</h4>" + (
        table_html(pairs[0], pairs[1:]) if len(pairs) > 1 else note_html(say("none_no_mask_type"))
    )
    same = [f"{first} and {second}" for first, second in report.same_objects]
    body += list_html(same, say("two_segmentations_same_objects"), level=4)
    body += list_html(mask_ambiguous_lines(report), say("objects_given_no_parent"), level=4)
    hierarchy = "\n".join(mask_hierarchy_lines(report))
    body += f"<h4>{say('hierarchy_direct_parents_only')}</h4><pre>{esc(hierarchy)}</pre>"
    return body + note_html(mask_thresholds_used(report))


__all__ = ["content_lines", "files_html", "kind_cards", "relationships_html"]
