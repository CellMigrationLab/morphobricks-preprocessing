"""The HTML report's later sections (``docs/developer/design/html-report.md`` sections 3, 5, 6, 11).

"Image QC metrics", "Masks", "Conditions", "What it cannot tell" and "Provenance and files",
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
from .image_qc_table import IDENTITY, QcRow
from .manifest_volume import VOLUME
from .mask_scan import PairRelation
from .mask_text import (
    PER_PLANE,
    counted_per_plane,
    mask_ambiguous_lines,
    mask_hierarchy_lines,
    mask_relationship_rows,
    mask_thresholds_used,
    mask_type_rows,
    per_plane_note,
)
from .report_kit import esc, note_html, table_html, tabs_html
from .report_page_design import (
    comparison_text,
    design_text,
    left_out_note,
    object_names,
    shown_repeats,
    technical_repeats,
)
from .report_page_imaging import condition_names, imaging_table
from .report_page_model import (
    CHECKED,
    NO_LONGER,
    NOT_CHECKED,
    REFUSED,
    MaskPage,
    PageInputs,
    scrub,
)
from .report_page_objects import NOT_YET, OTHER_MASKS, how_counted, objects_lines
from .report_page_plots import Cluster, Point, figure_block
from .report_page_pooled import conditions_overview
from .report_page_qc import metric_info
from .report_page_sections import Figures, Section, counts_line, drawn_note, findings_chips
from .validation import plural

say = texts("more")

_CONDITION = IDENTITY.index("condition")
_REPEAT = IDENTITY.index("biological_repeat")
_Z, _T = IDENTITY.index("z"), IDENTITY.index("t")


def qc_section(inputs: PageInputs, figures: Figures) -> Section:
    """Return "Image QC metrics": every recorded metric, one entry each, descriptive only."""
    intro = say("qc_intro")
    rows = inputs.qc_rows
    if rows is None:
        body = note_html(inputs.qc_note)
        return Section("qc", say("qc_title"), ("none",), say("not_available"), intro, body)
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
    panels = [(metric_info(m).name, _metric_panel(m, rows, figures, inputs)) for m in metrics]
    body += tabs_html("qc", panels, "Metrics")
    blank = sum(1 for r in rows if r.qc.reasons)
    headline = f"{plural(len(metrics), 'metric')} on {plural(len(rows), say('channel_plane'))}"
    headline += say("blank_values", blank=blank) if blank else ""
    return Section("qc", say("qc_title"), (), headline, intro, body)


def _metric_panel(metric: str, rows: Sequence[QcRow], figures: Figures, inputs: PageInputs) -> str:
    """Return one metric's panel: what it is, its blanks, one figure per channel."""
    info = metric_info(metric)
    head = (
        f"<p><strong>{esc(info.name)}</strong> (<code>{esc(metric)}</code>, "
        f"{esc(info.value_range)}): {esc(info.definition)}</p>"
        f'<p class="note">{esc(info.limits)}</p>'
    )
    reasons = Counter(why for r in rows for m, why in r.qc.reasons if m == metric)
    if reasons:
        head += note_html(
            say("blank_recorded_reasons")
            + ", ".join(f"{why} ({n})" for why, n in sorted(reasons.items()))
            + "."
        )
    by_channel: dict[str, dict[tuple[str, str], list[Point]]] = defaultdict(dict)
    for row in rows:
        value = getattr(row.qc, metric, None)
        if value is None:
            continue
        key = (row.identity[_CONDITION], row.identity[_REPEAT])
        note = f"Z {row.identity[_Z]}, T {row.identity[_T]}" + (
            say("read_blocks") if row.read_in_blocks else ""
        )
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
        caption = say("qc_plot", metric=info.name, channel=channel)
        if info.log_scale:
            caption += say("qc_plot_log")
        if any(p.in_blocks for k in clusters for p in k.points):
            caption += say("qc_plot_squares")
        caption += drawn_note(drawn, total, left_out, "planes")
        caption += say("qc_plot_file")
        tabs.append((channel, figure_block(figure_id, caption) + _qc_table(clusters)))
    return head + tabs_html(f"qc-{metric}", tabs, "Channels")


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
    intro = say("masks_intro")
    if not masks.files:
        return Section(
            "masks", "Masks", ("na",), say("no_mask_recorded"), intro, note_html(say("no_mask"))
        )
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
    body += _whole_objects(inputs)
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
    return Section("masks", "Masks", chips, headline, intro, body)


def _missing_chunks(inputs: PageInputs) -> str:
    """Return the OME-Zarr masks with chunks that have no file, as the run counted them (#739)."""
    lines = missing_chunk_lines((inputs.run_report or {}).get("masks", {}))
    if not lines:
        return ""
    return (
        (f"<h3>{say('chunks_title')}</h3>")
        + "<ul>"
        + "".join(f"<li>{esc(line)}</li>" for line in lines)
        + "</ul>"
        + note_html(say("chunks_note"))
    )


def _whole_objects(inputs: PageInputs) -> str:
    """Return the usual number of whole objects per image of each mask, or why none is known."""
    body = f"<h3>{say('outlines_per_image')}</h3>"
    if inputs.masks.relationships is None:
        return body + note_html(OTHER_MASKS if inputs.masks.written_by_mask_step else NOT_YET)
    lines = objects_lines(inputs)
    if not lines:
        return body + note_html(say("not_checked_experiment_description"))
    body += "<ul>" + "".join(f"<li>{esc(line)}</li>" for line in lines) + "</ul>"
    how = how_counted(inputs)
    return body + (note_html(how) if how else "")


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
                share=_share(none, parents),
                per_plane=_in_planes(deep, pair),
            )
            if across := e["split_between_parents"] + e["ambiguous_parent"]:
                text += say("cross_border_counted_none", child=child, parent=parent, across=across)
            empty.append((-none / parents, text))
        if e["outside_parents"]:
            n, of = e["outside_parents"], e["children"]
            text = say("outside_every", child=child, parent=parent, n=n, of=of, share=_share(n, of))
            outside.append((-n / of, text + _in_planes(deep, pair)))
    return [text for _, text in sorted(empty)], [text for _, text in sorted(outside)]


def _in_planes(deep: Sequence[str], pair: PairRelation) -> str:
    """Return how a pair's objects are counted when their masks have depth slices."""
    return f"; {PER_PLANE}" if {pair.child, pair.parent} & set(deep) else ""


def _share(n: int, of: int) -> str:
    """Return ``n`` of ``of`` as a whole percentage, 0 and 100 % only when exact."""
    share = 100 * n / of
    if n < of and share > 99:
        return say("more_99")
    return say("less_1") if share < 1 else f"{share:.0f} %"


def _relationship_tables(masks: MaskPage) -> str:
    """Return the mask step's description as tables: types, relationships, ties, hierarchy."""
    report = masks.relationships
    ids = {source: mask_id for mask_id, source, _ in masks.declared}
    declared = {source: representation for _, source, representation in masks.declared}
    types = mask_type_rows(report, ids, declared)
    lines = mask_content_lines(masks)
    body = ""
    if lines:
        body += f"<h4>{say('partner_title')}</h4><ul>"
        body += "".join(f"<li>{esc(line)}</li>" for line in lines) + "</ul>"
        body += note_html(say("partner_note"))
    body += f"<h4>{say('mask_types_suggested_kinds')}</h4>" + table_html(types[0], types[1:])
    body += note_html(note) if (note := per_plane_note(report, ids)) else ""
    pairs = mask_relationship_rows(report)
    body += f"<h4>{say('relationships_found')}</h4>" + (
        table_html(pairs[0], pairs[1:]) if len(pairs) > 1 else note_html(say("none_no_mask_type"))
    )
    if report.same_objects:
        body += (
            (f"<h4>{say('two_segmentations_same_objects')}</h4><ul>")
            + "".join(
                f"<li>{esc(first)} and {esc(second)}</li>" for first, second in report.same_objects
            )
            + "</ul>"
        )
    ties = mask_ambiguous_lines(report)
    if ties:
        body += (
            (f"<h4>{say('objects_given_no_parent')}</h4><ul>")
            + "".join(f"<li>{esc(line)}</li>" for line in ties)
            + "</ul>"
        )
    hierarchy = "\n".join(mask_hierarchy_lines(report))
    body += f"<h4>{say('hierarchy_direct_parents_only')}</h4><pre>{esc(hierarchy)}</pre>"
    return body + note_html(f"Thresholds: {mask_thresholds_used(report)}.")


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
    body = f"<p>{say('can_conditions_compared', comparison_text=esc(comparison_text(inputs)))}</p>"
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
    intro = say("conditions_intro")
    headline = design_text(inputs)
    return Section("conditions", "Conditions", (), headline, intro, body)


LIMITS = say("limits")


def limits_section() -> Section:
    """Return "What it cannot tell"."""
    body = '<ul class="checked">' + "".join(f"<li>{esc(t)}</li>" for t in LIMITS) + "</ul>"
    intro = say("limits_intro")
    return Section("limits", say("limits_title"), (), "", intro, body)


def provenance_section(inputs: PageInputs, outputs: Sequence[str]) -> Section:
    """Return "Provenance and files": the manifest, versions, settings and records used."""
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
    intro = say("provenance_intro")
    return Section("provenance", say("provenance_title"), (), "", intro, body)


__all__ = [
    "LIMITS",
    "conditions_section",
    "limits_section",
    "masks_section",
    "provenance_section",
    "qc_section",
]
