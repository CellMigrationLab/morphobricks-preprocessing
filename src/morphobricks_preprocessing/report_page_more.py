"""The HTML report's later sections (``docs/developer/design/html-report.md`` sections 3, 5, 6, 11).

The image measures, the masks, the conditions, what the page cannot tell, and the provenance,
each a :class:`.report_page_sections.Section`. Pure: everything comes from
:class:`.report_page_model.PageInputs`; no QC value is judged, ranked or thresholded.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from statistics import median

from ._report_text import texts
from .discovery_report import missing_chunk_lines
from .image_qc import METRICS
from .image_qc_record import IMAGE_QC_FILENAME
from .image_qc_table import IDENTITY, QcRow
from .manifest_volume import VOLUME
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
from .report_kit import esc, legend_html, list_html, note_html, table_html, tabs_html
from .report_page_data import csv_link
from .report_page_design import (
    comparison_text,
    design_text,
    left_out_note,
    object_names,
    shown_repeats,
    technical_repeats,
)
from .report_page_imaging import condition_names, imaging_table
from .report_page_legends import planes, points
from .report_page_model import (
    CHECKED,
    NO_LONGER,
    NOT_CHECKED,
    REFUSED,
    MaskPage,
    PageInputs,
    scrub,
)
from .report_page_objects import NOT_YET, OTHER_MASKS, how_counted, objects_lines, percent_text
from .report_page_plots import Cluster, Figures, Point, cluster_sizes, drawn_note, figure_block
from .report_page_pooled import conditions_overview
from .report_page_qc import metric_info
from .report_page_sections import (
    Section,
    counts_line,
    findings_chips,
    without_answer,
)

say = texts("more")

_CONDITION = IDENTITY.index("condition")
_REPEAT = IDENTITY.index("biological_repeat")
_Z, _T = IDENTITY.index("z"), IDENTITY.index("t")


def qc_section(inputs: PageInputs, figures: Figures) -> Section:
    """Return the image measures: every recorded metric, one entry each, descriptive only."""
    reading = say("qc_intro"), say("qc_assumes")
    rows = inputs.qc_rows
    if rows is None:
        return without_answer("qc", say("qc_title"), inputs.qc_note, reading)
    metrics = list(METRICS) + sorted({m for r in rows for m, _ in r.qc.reasons if m not in METRICS})
    blocks = sum(1 for r in rows if r.read_in_blocks)
    body = counts_line(
        (
            (say("channel_planes"), len(rows)),
            *([(say("large_read_parts"), blocks)] if blocks else []),
            ("metrics", len(metrics)),
        )
    )
    if blocks:
        body += note_html(say("qc_blocks"))
    noted = list(zip(rows, _notes(rows), strict=True))
    panels = [(metric_info(m).name, _metric_panel(m, noted, figures, inputs)) for m in metrics]
    body += tabs_html("qc", panels, "Metrics")
    blank = sum(1 for r in rows if r.qc.reasons)
    headline = say("qc_answer", metrics=len(metrics), planes=len(rows))
    headline += say("blank_values", blank=blank) if blank else ""
    return Section("qc", say("qc_title"), (), headline, *reading, body)


def _notes(rows: Sequence[QcRow]) -> list[str]:
    """Return what the point of each row says of its plane, made once for all metrics."""
    deep = any((r.identity[_Z], r.identity[_T]) != ("0", "0") for r in rows)  # films or Z-stacks
    in_blocks, notes = say("read_blocks"), []
    for row in rows:
        z, t = int(row.identity[_Z]) + 1, int(row.identity[_T]) + 1
        note = [say("plane_place", z=z, t=t)] if deep else []
        notes.append(", ".join(note + [in_blocks] * row.read_in_blocks))
    return notes


def _metric_panel(
    metric: str, noted: Sequence[tuple[QcRow, str]], figures: Figures, inputs: PageInputs
) -> str:
    """Return one metric's panel: what it is, its blanks, one figure per channel.

    ``noted`` are the rows, each with what its point says of the plane (:func:`_notes`).
    """
    info = metric_info(metric)
    head = (
        f"<p><strong>{esc(info.name)}</strong> (<code>{esc(metric)}</code>, "
        f"{esc(info.value_range)}): {esc(info.definition)}</p>"
        f'<p class="note">{esc(info.limits)}</p>'
    )
    reasons = Counter(why for r, _ in noted for m, why in r.qc.reasons if m == metric)
    if reasons:
        head += note_html(
            say("blank_recorded_reasons")
            + ", ".join(f"{why} ({n})" for why, n in sorted(reasons.items()))
            + "."
        )
    by_channel: dict[str, dict[tuple[str, str], list[Point]]] = defaultdict(dict)
    for row, note in noted:
        value = getattr(row.qc, metric, None)
        if value is None:
            continue
        key = (row.identity[_CONDITION], row.identity[_REPEAT])
        point = Point(
            float(value), figures.name(row.relative_path), note, in_blocks=row.read_in_blocks
        )
        by_channel[row.key[1]].setdefault(key, []).append(point)
    if not by_channel:
        return head + note_html(say("no_plane_value"))
    tabs = []
    for channel in sorted(by_channel):
        found = by_channel[channel]
        clusters = [
            Cluster(inputs.condition(c), inputs.repeat(c, r), tuple(found[(c, r)]))
            for c, r in sorted(found, key=lambda key: inputs.repeat_order(*key))
        ]
        figure_id = f"qc-{len(figures.specs)}"
        drawn, total, left_out = figures.add(
            figure_id, f"{info.name}, {channel}", clusters, info.log_scale
        )
        how = say("qc_plot") + (say("qc_plot_log") if info.log_scale else say("qc_plot_linear"))
        if parts := any(p.in_blocks for k in clusters for p in k.points):
            how += say("qc_plot_squares")
        how += drawn_note(drawn, total, left_out, "planes") + say("qc_plot_file")
        marks = [m for m, seen in (("blocks", parts), ("log", info.log_scale)) if seen]
        figure = points(
            f"{info.name}, {channel}", cluster_sizes(clusters, info.log_scale), marks, ("plane", "")
        )
        named = {p.name for k in clusters for p in k.points}
        figure += planes(len(named), sum(len(k.points) for k in clusters))
        block = figure_block(figure_id, legend_html(how, figure))
        tabs.append((channel, block + _qc_table(clusters)))
    link = csv_link(inputs, IMAGE_QC_FILENAME, say("qc_all"))
    return head + tabs_html(f"qc-{metric}", tabs, "Channels") + link


def _qc_table(clusters: Sequence[Cluster]) -> str:
    """Return the figure's numbers per condition and biological repeat: count, median, range."""
    rows = []
    for cluster in clusters:
        values = sorted(p.value for p in cluster.points)
        rows.append(
            (
                cluster.condition,
                cluster.repeat,
                len(values),
                sum(1 for p in cluster.points if p.in_blocks),
                f"{median(values):.6g}",
                f"{values[0]:.6g}",
                f"{values[-1]:.6g}",
            )
        )
    headers = say("qc_columns")
    return table_html((*headers, "highest"), rows, numeric=(2, 3, 4, 5, 6), where="image_qc.csv")


def masks_section(inputs: PageInputs) -> Section:
    """Return "Masks": recorded masks, their validation state, refusals and relationships."""
    masks = inputs.masks
    reading, title = (say("masks_intro"), say("masks_assume")), say("masks_title")
    if not masks.files:
        return Section("masks", title, ("na",), say("no_mask_recorded"), *reading, "")
    states = Counter(f.state for f in masks.files)
    body = counts_line([("files", len(masks.files)), *sorted(states.items())])
    body += _completeness(masks, {f.relative_path for f in inputs.manifest.files})
    body += table_html(
        ("mask", "file", "image", "state", "why"),
        [
            (f.mask_id, f.path, f.image, f.state, scrub(f.message, inputs.roots))
            for f in masks.files
        ],
    )
    body += _missing_chunks(inputs)
    if not masks.written_by_mask_step:
        body += note_html(say("files_mask_step_refused"))
    record = masks.record_sha256
    used = say("mask_representation_json_sha", record=record) if record else "none."
    body += note_html(say("validation_record", used=used))
    body += f"<h3>{say('outlines_per_image')}</h3>"
    if masks.relationships is None:
        body += note_html(OTHER_MASKS if masks.written_by_mask_step else NOT_YET)
    elif lines := objects_lines(inputs):
        body += list_html(lines, note=how_counted(inputs))
    else:
        body += note_html(say("not_checked_experiment_description"))
    body += _relationships(masks)
    refused, stale = states.get(REFUSED, 0), states.get(NO_LONGER, 0)
    unchecked = states.get(NOT_CHECKED, 0) + stale
    checked = states.get(CHECKED, 0)
    coverage = "none" if not checked and not refused else "partial" if unchecked else "full"
    astray = len({i.path for i in inputs.follows.astray()})
    # Never green: the files' format is what was checked, not whether they fit the images.
    chips = findings_chips(astray, refused, coverage)
    if coverage == "full" and not refused:
        chips = ("check", "format") if astray else ("format",)
    headline = _checked_headline(len(masks.files), checked, refused, unchecked, astray)
    empty = mask_content_lines(masks)
    headline += f". {empty[0]}" if empty else ""
    return Section("masks", title, chips, headline, *reading, body)


def _missing_chunks(inputs: PageInputs) -> str:
    """Return the OME-Zarr masks with chunks that have no file, as the run counted them (#739)."""
    lines = missing_chunk_lines((inputs.run_report or {}).get("masks", {}))
    return list_html(lines, say("chunks_title"), say("chunks_note"))


def _checked_headline(files: int, checked: int, refused: int, unchecked: int, astray: int) -> str:
    """Return how many mask files were checked, and what that check does not say."""
    if not checked and not refused:
        return say("none_checked_yet", files=files)
    parts = [say("can_opened_hold_what", checked=checked, files=files)]
    parts += [f"{refused} refused"] if refused else []
    parts += [say("not_checked_yet", unchecked=unchecked)] if unchecked else []
    text = ", ".join(parts)
    if astray:
        return text + (say("outlines_may_not_match", astray=astray))
    return text + say("whether_outlines_fit_images")


def _completeness(masks: MaskPage, images: set[str]) -> str:
    """Return each declared mask's table row: how many of the run's images have a file."""
    if not masks.declared:
        return ""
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


def _relationships(masks: MaskPage) -> str:
    """Return the suggested relationships, bound to the recorded masks, or why none are shown."""
    body = f"<h3>{say('suggested_relationships')}</h3>"
    if masks.relationships is None:
        return body + note_html(masks.relationships_note)
    body += note_html(say("relationships_intro", sha256=masks.relationships_sha256 or "none"))
    body += _relationship_tables(masks)
    return body + note_html(say("suggestions_overlap_evidence_not"))


def mask_content_lines(masks: MaskPage) -> list[str]:
    """Return, in words, how many objects of a mask hold none of another, largest share first.

    From the suggested relationships' own counts; no share is judged. A child outside every
    parent is said too, after the parents.
    """
    return [line for lines in _content_lines(masks) for line in lines]


def empty_object_lines(masks: MaskPage) -> list[str]:
    """Return the lines of :func:`mask_content_lines` on objects that hold none of another.

    With the children that lie across the parents' borders: they are in no parent's count, so a
    parent without a child is not always an empty one.
    """
    return _content_lines(masks)[0]


def _content_lines(masks: MaskPage) -> tuple[list[str], list[str]]:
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


def _relationship_tables(masks: MaskPage) -> str:
    """Return the mask step's description as tables: types, relationships, ties, hierarchy."""
    report = masks.relationships
    ids = {source: mask_id for mask_id, source, _ in masks.declared}
    declared = {source: representation for _, source, representation in masks.declared}
    types = mask_type_rows(report, ids, declared)
    partners = mask_content_lines(masks)
    body = list_html(partners, say("partner_title"), say("partner_note"), level=4)
    body += f"<h4>{say('mask_types_suggested_kinds')}</h4>" + table_html(types[0], types[1:])
    body += note_html(note) if (note := per_plane_note(report, ids)) else ""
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


def conditions_section(inputs: PageInputs, figures: object) -> Section:
    """Return "Conditions": a descriptive overview, the unit of each count named."""
    files = inputs.manifest.files
    reference, names, repeats = {}, condition_names(inputs), shown_repeats(inputs)
    if inputs.description is not None:
        described = inputs.description.conditions
        for condition in described.values():
            other = described.get(condition.reference or "")
            reference[condition.source_folder] = (
                condition.reference or ""
                if other is None
                else names.get(other.source_folder, other.source_folder)
            )
    rows = []
    for condition in sorted({f.labels[0] for f in files}):
        mine = [f for f in files if f.labels[0] == condition]
        rows.append(
            (
                names.get(condition) or inputs.condition(condition),
                reference.get(condition) or "none",
                repeats[condition],
                technical_repeats(mine),
                len(mine),
                sum(f.plane_count for f in mine),
                ", ".join(sorted({c for f in mine for c in f.channel_ids})),
            )
        )
    body = f"<p>{say('compare_answer', comparison_text=esc(comparison_text(inputs)))}</p>"
    body += table_html(
        say("condition_columns"),
        rows,
        numeric=(2, 3, 4, 5),
    )
    body += note_html(say("unit", objects=object_names(inputs)))
    if imaging := imaging_table(inputs, names):
        body += f"<h3>{say('imaging_title')}</h3>" + imaging
        body += note_html(say("imaging_note"))
    body += f"<h3>{say('intensity_repeat_condition')}</h3>"
    left_out = left_out_note(inputs)
    body += note_html(left_out) if left_out else ""
    if any(f.image_kind != VOLUME for f in files):  # else the note says why nothing is shown
        body += conditions_overview(inputs, figures)
    reading = say("conditions_intro"), say("conditions_assume")
    return Section("conditions", say("conditions_title"), (), design_text(inputs), *reading, body)


LIMITS = say("limits")


def limits_section() -> Section:
    """Return "What can this page not tell?"."""
    body = '<ul class="checked">' + "".join(f"<li>{esc(t)}</li>" for t in LIMITS) + "</ul>"
    return Section("limits", say("limits_title"), (), say("limits_intro"), "", "", body)


def provenance_section(inputs: PageInputs, outputs: Sequence[str]) -> Section:
    """Return the provenance: the manifest, versions, settings and records used."""
    m = inputs.manifest
    facts = [
        (say("run_manifest_sha_256"), inputs.manifest_sha256),
        (say("written_runs_time"), m.written_at),
        (say("page_written"), inputs.written_by),
        ("Findings", inputs.findings.source),
    ]
    body = table_html(("", ""), facts)
    body += f"<h3>{say('records_used')}</h3>" + table_html(
        ("file", "SHA-256"), list(inputs.records_used)
    )
    body += f"<h3>{say('versions_recorded')}</h3>" + table_html(
        ("package", "version"), sorted(m.versions.items())
    )
    settings = [
        (say("bin_count"), m.settings.bin_count),
        (say("memory_limit_bytes"), m.settings.memory_limit),
        (say("verify_content"), m.settings.verify_content),
    ]
    body += f"<h3>{say('settings_recorded')}</h3>" + table_html(("setting", "value"), settings)
    body += f"<h3>{say('output_files')}</h3>" + table_html(("file",), [(name,) for name in outputs])
    how, title = say("provenance_intro"), say("provenance_title")
    return Section("provenance", title, (), say("provenance_answer"), how, "", body)


__all__ = [
    "LIMITS",
    "conditions_section",
    "limits_section",
    "masks_section",
    "provenance_section",
    "qc_section",
]
