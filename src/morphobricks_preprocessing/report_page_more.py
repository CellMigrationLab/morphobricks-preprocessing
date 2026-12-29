"""The HTML report's later sections (``docs/developer/design/html-report.md`` sections 3, 5, 6, 11).

"Image QC metrics", "Masks", "Conditions", "What it cannot tell" and "Provenance and files",
each a :class:`.report_page_sections.Section`. Pure: everything comes from
:class:`.report_page_model.PageInputs`; no QC value is judged, ranked or thresholded.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from statistics import median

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
from .report_kit import esc, table_html, tabs_html
from .report_page_design import (
    comparison_text,
    design_text,
    left_out_note,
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

_CONDITION = IDENTITY.index("condition")
_REPEAT = IDENTITY.index("biological_repeat")
_Z, _T = IDENTITY.index("z"), IDENTITY.index("t")

QC_TITLE = "Image measures, for image analysts"


def _note(text: str) -> str:
    return f'<p class="note">{esc(text)}</p>'


def qc_section(inputs: PageInputs, figures: Figures) -> Section:
    """Return "Image QC metrics": every recorded metric, one entry each, descriptive only."""
    intro = (
        "Measures of how each channel plane looks, recorded in image_qc.csv. They describe; "
        "no threshold, ranking or exclusion is applied. A blank value is shown as blank with "
        "the recorded reason, never as zero."
    )
    rows = inputs.qc_rows
    if rows is None:
        body = _note(inputs.qc_note)
        return Section("qc", QC_TITLE, ("none",), "not available", intro, body)
    metrics = list(METRICS) + sorted({m for r in rows for m, _ in r.qc.reasons if m not in METRICS})
    blocks = sum(1 for r in rows if r.read_in_blocks)
    body = counts_line(
        (
            ("channel planes", len(rows)),
            *([("large, read in parts", blocks)] if blocks else []),
            ("metrics", len(metrics)),
        )
    )
    if blocks:
        body += _note(
            "Some planes were read in blocks; their metrics are those of the whole plane."
        )
    panels = [(metric_info(m).name, _metric_panel(m, rows, figures, inputs)) for m in metrics]
    body += tabs_html("qc", panels, "Metrics")
    blank = sum(1 for r in rows if r.qc.reasons)
    headline = f"{plural(len(metrics), 'metric')} on {plural(len(rows), 'channel plane')}"
    headline += f"; {plural(blank, 'plane')} with blank values" if blank else ""
    return Section("qc", QC_TITLE, (), headline, intro, body)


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
        head += _note(
            "Blank, with the recorded reasons: "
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
            ", read in blocks" if row.read_in_blocks else ""
        )
        point = Point(
            float(value), figures.name(row.relative_path), note, in_blocks=row.read_in_blocks
        )
        by_channel[row.key[1]].setdefault(key, []).append(point)
    if not by_channel:
        return head + _note("No plane has a value.")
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
        caption = f"One point per plane of {channel}, by condition and biological repeat."
        if info.log_scale:
            caption += " Log scale: values of 0 are not drawn."
        if any(p.in_blocks for k in clusters for p in k.points):
            caption += (
                " Squares are planes read in blocks; their values are those of the whole plane."
            )
        caption += drawn_note(drawn, total, left_out, "planes")
        caption += " Every value is in image_qc.csv."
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
    headers = ("condition", "biological repeat", "planes", "read in blocks", "median", "lowest")
    return table_html((*headers, "highest"), rows, numeric=(2, 3, 4, 5, 6), where="image_qc.csv")


def masks_section(inputs: PageInputs) -> Section:
    """Return "Masks": recorded masks, their validation state, refusals and relationships."""
    masks = inputs.masks
    intro = (
        "The masks the run recorded and what the mask step checked: that each file opens and "
        "holds what was declared (outlines with one number per cell, tissue or not, or parts "
        "numbered by their cell). Whether the outlines fit the image is not checked."
    )
    if not masks.files:
        return Section("masks", "Masks", ("na",), "no mask recorded", intro, _note("No mask."))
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
        body += _note(
            "Files the mask step refused are not recorded anywhere: run the mask step again to "
            "see its refusals on this page."
        )
    record = masks.record_sha256
    used = f"mask_representation.json, SHA-256 {record}." if record else "none."
    body += _note(
        f"Validation record used: {used} A mask file is checked again against its recorded "
        "fingerprint when this page is written, a label stored inside an OME-Zarr image with "
        "its own fingerprint."
    )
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
        "<h3>OME-Zarr chunks not stored</h3>"
        + "<ul>"
        + "".join(f"<li>{esc(line)}</li>" for line in lines)
        + "</ul>"
        + _note(
            "Writers usually leave out empty regions: zarr reads a chunk that is not stored as "
            "the fill value, in a mask the background. An interrupted copy or download also loses "
            "chunks, and with them objects or parts of objects: if the image was copied, compare "
            "its number of files and bytes with the original's."
        )
    )


def _whole_objects(inputs: PageInputs) -> str:
    """Return the usual number of whole objects per image of each mask, or why none is known."""
    body = "<h3>Outlines per image</h3>"
    if inputs.masks.relationships is None:
        return body + _note(OTHER_MASKS if inputs.masks.written_by_mask_step else NOT_YET)
    lines = objects_lines(inputs)
    if not lines:
        return body + _note("Not checked: the experiment description declares no mask.")
    body += "<ul>" + "".join(f"<li>{esc(line)}</li>" for line in lines) + "</ul>"
    how = how_counted(inputs)
    return body + (_note(how) if how else "")


def _checked_headline(files: int, checked: int, refused: int, unchecked: int, astray: int) -> str:
    """Return how many mask files were checked, and what that check does not say."""
    if not checked and not refused:
        return f"none of {plural(files, 'file')} checked yet"
    parts = [f"{checked} of {plural(files, 'file')} can be opened and hold what was declared"]
    parts += [f"{refused} refused"] if refused else []
    parts += [f"{unchecked} not checked yet"] if unchecked else []
    text = ", ".join(parts)
    if astray:
        return text + (
            f"; in {plural(astray, 'image')} the outlines may not match. Only your eyes can tell "
            "whether outlines fit"
        )
    return text + "; whether the outlines fit the images was not checked"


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
    body = table_html(
        ("mask", "source type", "representation", "images with a file"), rows, numeric=(3,)
    )
    if any(not r[3].startswith(f"{len(images)} ") for r in rows):
        body += _note(
            "Some images have no file of a declared mask: a later analysis that needs that "
            "mask cannot use those images."
        )
    return body


def _relationships(masks: MaskPage) -> str:
    """Return the suggested relationships, bound to the recorded masks, or why none are shown."""
    body = "<h3>Suggested relationships</h3>"
    if masks.relationships is None:
        return body + _note(masks.relationships_note)
    body += _note(
        "Computed by the mask step from the mask files the run recorded: the same paths, "
        "types, images and axes, with the fingerprints bound when their headers were read. "
        f"Written to mask_relationships.json, SHA-256 {masks.relationships_sha256 or 'none'}."
    )
    body += _relationship_tables(masks)
    return body + _note(
        "Suggestions from overlap evidence, not established biological relationships."
    )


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
            text = (
                f"{parent} with no {child} inside: {none:,} of {parents:,} "
                f"({_share(none, parents)}){_in_planes(deep, pair)}"
            )
            if across := e["split_between_parents"] + e["ambiguous_parent"]:
                text += f"; {child} that cross the border of {parent}, counted in none: {across:,}"
            empty.append((-none / parents, text))
        if e["outside_parents"]:
            n, of = e["outside_parents"], e["children"]
            text = f"{child} outside every {parent}: {n:,} of {of:,} ({_share(n, of)})"
            outside.append((-n / of, text + _in_planes(deep, pair)))
    return [text for _, text in sorted(empty)], [text for _, text in sorted(outside)]


def _in_planes(deep: Sequence[str], pair: PairRelation) -> str:
    """Return how a pair's objects are counted when their masks have depth slices."""
    return f"; {PER_PLANE}" if {pair.child, pair.parent} & set(deep) else ""


def _share(n: int, of: int) -> str:
    """Return ``n`` of ``of`` as a whole percentage, 0 and 100 % only when exact."""
    share = 100 * n / of
    if n < of and share > 99:
        return "more than 99 %"
    return "less than 1 %" if share < 1 else f"{share:.0f} %"


def _relationship_tables(masks: MaskPage) -> str:
    """Return the mask step's description as tables: types, relationships, ties, hierarchy."""
    report = masks.relationships
    ids = {source: mask_id for mask_id, source, _ in masks.declared}
    declared = {source: representation for _, source, representation in masks.declared}
    types = mask_type_rows(report, ids, declared)
    lines = mask_content_lines(masks)
    body = ""
    if lines:
        body += "<h4>Objects without a partner</h4><ul>"
        body += "".join(f"<li>{esc(line)}</li>" for line in lines) + "</ul>"
        body += _note(
            "Some can be real; many can mean that one of the two segmentations missed objects "
            "or found false ones. Open a few images with their masks."
        )
    body += "<h4>Mask types (suggested kinds)</h4>" + table_html(types[0], types[1:])
    body += _note(note) if (note := per_plane_note(report, ids)) else ""
    pairs = mask_relationship_rows(report)
    body += "<h4>Relationships found</h4>" + (
        table_html(pairs[0], pairs[1:])
        if len(pairs) > 1
        else _note("None: no mask type is inside or grouped by another.")
    )
    if report.same_objects:
        body += (
            "<h4>Two segmentations of the same objects</h4><ul>"
            + "".join(
                f"<li>{esc(first)} and {esc(second)}</li>" for first, second in report.same_objects
            )
            + "</ul>"
        )
    ties = mask_ambiguous_lines(report)
    if ties:
        body += (
            "<h4>Objects given no parent (a tie)</h4><ul>"
            + "".join(f"<li>{esc(line)}</li>" for line in ties)
            + "</ul>"
        )
    hierarchy = "\n".join(mask_hierarchy_lines(report))
    body += f"<h4>Hierarchy (direct parents only)</h4><pre>{esc(hierarchy)}</pre>"
    return body + _note(f"Thresholds: {mask_thresholds_used(report)}.")


_UNIT = (
    "The biological repeat is the unit of replication: images and planes are observations "
    "within a repeat, and a condition with more images is not better replicated. Cells or images "
    "can still be compared between conditions, as an exploration."
)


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
                reference.get(condition, ""),
                repeats[condition],
                technical_repeats(mine),
                len(mine),
                sum(f.plane_count for f in mine),
                ", ".join(sorted({c for f in mine for c in f.channel_ids})),
            )
        )
    body = f"<p><strong>Can conditions be compared?</strong> {esc(comparison_text(inputs))}</p>"
    body += table_html(
        (
            "condition",
            "compared with",
            "biological repeats",
            "technical repeats",
            "images",
            "planes",
            "channels",
        ),
        rows,
        numeric=(2, 3, 4, 5),
    )
    body += _note(_UNIT)
    if imaging := imaging_table(inputs, names):
        body += "<h3>How each condition was imaged</h3>" + imaging
        body += _note(
            "Settings that differ between images, and the middle image's brightness. A difference "
            "between conditions can come from the microscope, the staining or the condition."
        )
    body += "<h3>Intensity of each repeat, by condition</h3>"
    left_out = left_out_note(inputs)
    body += _note(left_out) if left_out else ""
    if any(f.image_kind != VOLUME for f in files):  # else the note says why nothing is shown
        body += conditions_overview(inputs, figures)
    intro = (
        "What each condition holds, and each repeat's pooled intensity grouped by condition. "
        "Descriptive only: no condition is compared with another and no test is made."
    )
    headline = design_text(inputs)
    return Section("conditions", "Conditions", (), headline, intro, body)


LIMITS = (
    "No warning means that the checks that were made found nothing. Each section says which "
    "checks could not be made.",
    "Whether a stain is what its label says. Two channels exchanged in the same way everywhere "
    "are not seen.",
    "Why a repeat or an image differs: it can be the microscope, the preparation or the biology.",
    "Whether the conditions were imaged with the same exposure, laser or lamp power and gain: "
    "these settings are not read from the files.",
    "Whether most images of a repeat share a fault. An image is compared with the others of its "
    "condition and repeat only, so when about half of them are wrong in the same way, none is "
    "named.",
    "Whether an image is in focus. Its sharpness is only compared with the other images of its "
    "channel, condition and repeat. The image measures describe: a bright area is not always "
    "cells, a low local variance is not always blur, and uneven tiles can be the sample or the "
    "light.",
    "Whether the outlines are right. The mask files can be read; which mask lies inside which is "
    "a suggestion from their overlap.",
    "Whether the conditions differ: they are counted and described, never tested. Whether they "
    "can be compared as biology is for you to judge.",
    "What a typical image looks like: the pictures are examples chosen by a rule.",
    "Whether the files changed since: the page shows the run it names at the top.",
)


def limits_section() -> Section:
    """Return "What it cannot tell"."""
    body = '<ul class="checked">' + "".join(f"<li>{esc(t)}</li>" for t in LIMITS) + "</ul>"
    intro = "What this page cannot tell you, whatever the chips say."
    return Section("limits", "What it cannot tell", (), "", intro, body)


def provenance_section(inputs: PageInputs, outputs: Sequence[str]) -> Section:
    """Return "Provenance and files": the manifest, versions, settings and records used."""
    m = inputs.manifest
    facts = [
        ("Run manifest SHA-256", inputs.manifest_sha256),
        ("Written at (the run's time)", m.written_at),
        ("This page written by", inputs.written_by),
        ("Findings", inputs.findings.source),
    ]
    body = table_html(("", ""), facts)
    body += "<h3>Records used</h3>" + table_html(("file", "SHA-256"), list(inputs.records_used))
    body += "<h3>Versions recorded</h3>" + table_html(
        ("package", "version"), sorted(m.versions.items())
    )
    settings = [
        ("bin count", m.settings.bin_count),
        ("memory limit (bytes)", m.settings.memory_limit),
        ("verify content", m.settings.verify_content),
    ]
    body += "<h3>Settings recorded</h3>" + table_html(("setting", "value"), settings)
    body += "<h3>Output files</h3>" + table_html(("file",), [(name,) for name in outputs])
    intro = (
        "Which generation this page describes and what it was built from. The page is a "
        "snapshot: it is not recorded in the manifest, and the folder may have changed since."
    )
    return Section("provenance", "Provenance and files", (), "", intro, body)


__all__ = [
    "LIMITS",
    "conditions_section",
    "limits_section",
    "masks_section",
    "provenance_section",
    "qc_section",
]
