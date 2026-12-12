"""The HTML report's later sections (``docs/developer/design/html-report.md`` sections 3, 5, 6, 11).

"Image QC metrics", "Masks", "Conditions", "What it cannot tell" and "Provenance and files",
each a :class:`.report_page_sections.Section`. Pure: everything comes from
:class:`.report_page_model.PageInputs`; no QC value is judged, ranked or thresholded.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence

from .image_qc import METRICS
from .image_qc_table import IDENTITY, QcRow
from .mask_text import mask_report_summary
from .report_kit import esc, table_html, tabs_html
from .report_page_model import CHECKED, NO_LONGER, NOT_CHECKED, REFUSED, PageInputs, scrub
from .report_page_plots import Cluster, Point, figure_block
from .report_page_qc import metric_info
from .report_page_sections import Figures, Section, counts_line, findings_chips
from .validation import plural

_CONDITION = IDENTITY.index("condition")
_REPEAT = IDENTITY.index("biological_repeat")
_Z, _T = IDENTITY.index("z"), IDENTITY.index("t")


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
        return Section("qc", "Image QC metrics", ("none",), "not available", intro, body)
    metrics = list(METRICS) + sorted({m for r in rows for m, _ in r.qc.reasons if m not in METRICS})
    blocks = sum(1 for r in rows if r.read_in_blocks)
    body = counts_line(
        (
            ("channel planes", len(rows)),
            ("read in blocks", blocks),
            ("metrics", len(metrics)),
        )
    )
    if blocks:
        body += _note(
            "Some planes were read in blocks: their neighbour measures leave out the pixel pairs "
            "across block edges; compare them only with planes read the same way."
        )
    panels = [(metric_info(m).name, _metric_panel(m, rows, figures)) for m in metrics]
    body += tabs_html("qc", panels, "Metrics")
    blank = sum(1 for r in rows if r.qc.reasons)
    headline = f"{plural(len(metrics), 'metric')} on {plural(len(rows), 'channel plane')}"
    headline += f"; {plural(blank, 'plane')} with blank values" if blank else ""
    return Section("qc", "Image QC metrics", (), headline, intro, body)


def _metric_panel(metric: str, rows: Sequence[QcRow], figures: Figures) -> str:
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
        point = Point(float(value), figures.name(row.relative_path), note)
        by_channel[row.key[1]].setdefault(key, []).append(point)
    if not by_channel:
        return head + _note("No plane has a value.")
    tabs = []
    for channel in sorted(by_channel):
        clusters = [
            Cluster(c, r, tuple(points)) for (c, r), points in sorted(by_channel[channel].items())
        ]
        figure_id = f"qc-{len(figures.specs)}"
        drawn, total = figures.add(figure_id, f"{info.name}, {channel}", clusters, info.log_scale)
        caption = f"One point per plane of {channel}, by condition and biological repeat."
        if info.log_scale:
            caption += " Log scale: values of 0 are not drawn."
        if drawn < total:
            caption += f" {drawn} of {total} planes drawn (an even subset of each repeat)."
        caption += " Every value is in image_qc.csv."
        tabs.append((channel, figure_block(figure_id, caption)))
    return head + tabs_html(f"qc-{metric}", tabs, "Channels")


def masks_section(inputs: PageInputs) -> Section:
    """Return "Masks": recorded masks, their validation state, refusals and relationships."""
    masks = inputs.masks
    intro = (
        "The masks the run recorded and what the mask step checked: that each file holds the "
        "declared representation (binary, instances or parent labels). This is a check of the "
        "representation and structure, not of segmentation accuracy."
    )
    if not masks.files:
        return Section("masks", "Masks", ("na",), "no mask recorded", intro, _note("No mask."))
    states = Counter(f.state for f in masks.files)
    body = counts_line([("files", len(masks.files)), *sorted(states.items())])
    body += (
        table_html(("mask", "source type", "representation"), list(masks.declared))
        if masks.declared
        else ""
    )
    body += table_html(
        ("mask", "file", "image", "state", "why"),
        [
            (f.mask_id, f.path, f.image, f.state, scrub(f.message, inputs.roots))
            for f in masks.files
        ],
    )
    if not masks.written_by_mask_step:
        body += _note(
            "Files the mask step refused are not recorded anywhere: run the mask step again to "
            "see its refusals on this page."
        )
    record = masks.record_sha256
    used = f"mask_representation.json, SHA-256 {record}." if record else "none."
    body += _note(
        f"Validation record used: {used} A mask file is checked again against its recorded "
        "fingerprint when this page is written; a label stored inside an OME-Zarr image is "
        "verified only with its image, so a change to the label alone is not seen here."
    )
    body += "<h3>Suggested relationships</h3>"
    if masks.relationships is not None:
        body += f"<pre>{esc(mask_report_summary(masks.relationships))}</pre>"
        body += _note(
            "Suggestions from overlap evidence, not established biological relationships."
        )
    else:
        body += _note(masks.relationships_note)
    refused, stale = states.get(REFUSED, 0), states.get(NO_LONGER, 0)
    unchecked = states.get(NOT_CHECKED, 0) + stale
    checked = states.get(CHECKED, 0)
    coverage = "none" if not checked and not refused else "partial" if unchecked else "full"
    chips = findings_chips(0, refused, coverage)
    headline = f"{checked} of {plural(len(masks.files), 'file')} checked"
    headline += f", {refused} refused" if refused else ""
    return Section("masks", "Masks", chips, headline, intro, body)


def conditions_section(inputs: PageInputs) -> Section:
    """Return "Conditions": a descriptive overview, the unit of each count named."""
    files = inputs.manifest.files
    reference = {}
    if inputs.description is not None:
        for condition in inputs.description.conditions.values():
            reference[condition.source_folder] = condition.reference or ""
    rows = []
    for condition in sorted({f.labels[0] for f in files}):
        mine = [f for f in files if f.labels[0] == condition]
        rows.append(
            (
                condition,
                reference.get(condition, ""),
                len({f.labels[1] for f in mine}),
                len({(f.labels[1], f.labels[2]) for f in mine}),
                len(mine),
                sum(f.plane_count for f in mine),
                ", ".join(sorted({c for f in mine for c in f.channel_ids})),
            )
        )
    body = table_html(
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
    body += _note(
        "Counts only. The biological repeat is the unit of replication: images and planes are "
        "observations within a repeat, and a condition with more images is not better "
        "replicated. The figures under Biological repeats show one point per image, grouped by "
        "repeat; no condition is compared with another and no test is made."
    )
    intro = "What each condition holds, as counts; nothing here compares conditions."
    headline = f"{plural(len(rows), 'condition')}"
    return Section("conditions", "Conditions", (), headline, intro, body)


LIMITS = (
    "A run without warnings means no warning among the comparisons actually made; the counts "
    "of checks not made are in each section.",
    "Channel identity is the consistency of intensity signatures, not proof of molecular "
    "identity; a swap made the same way everywhere is not seen.",
    "Repeat shifts and image flags are differences to inspect; they can come from the "
    "acquisition, the preparation or the biology.",
    "Image QC metrics are descriptive. The share above the Otsu threshold is not cell "
    "coverage; Otsu separation is not evidence of cells; the 10th-percentile local variance "
    "follows content coverage, not blur; tile unevenness is content or illumination.",
    "Mask validation checks the representation, not segmentation accuracy; relationships are "
    "suggestions from overlap.",
    "The condition overview counts; it tests nothing.",
    "Vignettes are selected examples, not representative images and not the cause of a warning.",
    "No focus, background or segmentation-quality judgement is made, and biological "
    "comparability is not assessed.",
    "This page is a snapshot of the generation it names; RunInputs.open checks that a dataset "
    "is still current.",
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
