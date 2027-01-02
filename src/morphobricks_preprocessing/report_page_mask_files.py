"""The mask files in the details of the report page: which there are, and how they relate.

How many images each mask has, what its objects look like, the files with a problem, and the
findings on masks that cannot be right. Pure.
"""

from __future__ import annotations

from ._report_text import texts
from .discovery_report import missing_chunk_lines
from .mask_scan import MaskReport, PairRelation
from .mask_text import counted_per_plane, mask_type_rows, per_plane_note
from .report_kit import list_html, note_html, table_html
from .report_page_data import csv_link
from .report_page_design import named
from .report_page_marks import csv_text, saved_html
from .report_page_model import NO_LONGER, REFUSED, About, Action, MaskPage, PageInputs, scrub
from .report_page_objects import percent_text

say = texts("mask_files")

FILES = 200
"""Rows of the table of files with a problem at most."""
SAVED = 2000
"""Files of a run up to which the page itself holds the list of all of them, to save."""


def files_html(inputs: PageInputs) -> str:
    """Return the masks, their files with a problem, the whole list as a file, and the records."""
    masks = inputs.masks
    body = _completeness(masks, {f.relative_path for f in inputs.manifest.files})
    body += _kinds(masks) + _state_table(inputs) + _missing_chunks(inputs)
    if not masks.written_by_mask_step:
        body += note_html(say("files_mask_step_refused"))
    record = masks.record_sha256
    used = say("mask_representation_json_sha", record=record) if record else "none."
    return body + note_html(say("validation_record", used=used))


def _state_table(inputs: PageInputs) -> str:
    """Return the mask files with a problem, and links to the list of all of them.

    A file that was only not checked yet is counted in the answer, not listed here.
    """
    files, roots = inputs.masks.files, inputs.roots
    rows = [(f.mask_id, f.path, f.image, f.state, scrub(f.message, roots)) for f in files]
    odd = [
        r for r, f in zip(rows, files, strict=True) if f.state in (REFUSED, NO_LONGER) or f.message
    ]
    columns, body = say("file_columns"), ""
    if odd:
        body = f"<h3>{say('problem_files')}</h3>" + table_html(
            columns, odd[:FILES], total=len(odd), where="mask_representation.json"
        )
    if 0 < len(rows) <= SAVED:
        body += saved_html(say("every_file"), csv_text([columns, *rows]))
    return body + csv_link(inputs, "mask_representation.json", say("record_link"))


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


def _kinds(masks: MaskPage) -> str:
    """Return what the objects of each mask look like, as the mask step found them."""
    report = masks.relationships
    if report is None:
        return note_html(masks.relationships_note) if masks.relationships_note else ""
    ids = {source: mask_id for mask_id, source, _ in masks.declared}
    rows = mask_type_rows(report, ids, {source: kind for _, source, kind in masks.declared})
    body = f"<h3>{say('mask_types_suggested_kinds')}</h3>" + table_html(rows[0], rows[1:])
    body += note_html(note) if (note := per_plane_note(report, ids)) else ""
    return body + times_note(report)


def times_note(report: MaskReport) -> str:
    """Return that the numbers of a film add up its time points; empty without one."""
    film = any(len(o.planes or o.volume) > 1 for o in report.objects)
    return note_html(say("over_time")) if film else ""


def content_lines(masks: MaskPage) -> tuple[list[str], list[str]]:
    """Return the lines on parents without a child, and on children outside every parent."""
    if masks.relationships is None:
        return [], []
    ids = {source: mask_id for mask_id, source, _ in masks.declared}
    empty, outside, report = [], [], masks.relationships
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
                per_plane=in_planes(report, pair),
            )
            if across := e["split_between_parents"] + e["ambiguous_parent"]:
                text += say("cross_border_counted_none", child=child, parent=parent, across=across)
            empty.append((-none / parents, text))
        if e["outside_parents"]:
            n, of = e["outside_parents"], e["children"]
            text = say(
                "outside_every", child=child, parent=parent, n=n, of=of, share=percent_text(n / of)
            )
            outside.append((-n / of, text + in_planes(report, pair)))
    return [text for _, text in sorted(empty)], [text for _, text in sorted(outside)]


def in_planes(report: MaskReport, pair: PairRelation) -> str:
    """Return how a pair's objects are counted when their masks have depth slices."""
    deep = counted_per_plane(report)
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


__all__ = ["content_lines", "files_html", "in_planes", "kind_cards", "times_note"]
