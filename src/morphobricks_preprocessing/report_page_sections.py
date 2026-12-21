"""The HTML report's first sections (``docs/developer/design/html-report.md`` sections 3 and 11).

"The data", "Channel identity", "Biological repeats" and "Images to check", each a
:class:`Section`: its chips (findings and coverage, never one for the other), a one-line
headline for "What was checked", what it shows and means, and its markup. Pure: everything comes
from :class:`.report_page_model.PageInputs`; no value is computed but counts, and each check is
the run's own (or recomputed with the recorded settings, and said so).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from morphobricks_normalization.issues import (
    CHANNEL_WITHOUT_FINITE_PIXELS,
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    REPEAT_INTENSITY_SHIFT,
    REPEAT_SHIFT_NOT_ASSESSABLE,
    SATURATION_NOT_ASSESSABLE,
)

from .channel_identity_text import channel_identity_summary, not_compared_text
from .channel_identity_text import describe_settings as identity_limits
from .discovery_report import left_out_lines
from .intensity import IMAGE_CODES, IntensityReport, RepeatBox, describe_settings, repeat_boxes
from .report_kit import esc, table_html, tabs_html
from .report_page_data import (
    calibrated,
    calibration_table,
    channels_table,
    dimensions_table,
    frame_interval_html,
)
from .report_page_design import (
    design_text,
    pixel_size_text,
    projection_headline,
    projection_text,
    repeat_count,
    sort_issues,
)
from .report_page_model import RECOMPUTED, UNAVAILABLE, PageInputs, scrub
from .report_page_plots import Cluster, Point, curves_figure, figure_block, strip_figure
from .report_page_pooled import pooled_panel
from .report_page_repeats import (
    HIGH,
    MEDIAN,
    assessed,
    comparisons_table,
    differences_html,
    found_everywhere,
    limit_text,
    measure_name,
    named_repeats,
)
from .report_page_size import size_note
from .validation import plural


@dataclass(frozen=True)
class Section:
    """One card: ``chips`` are kinds of :data:`.report_kit.CHIPS`."""

    key: str
    title: str
    chips: tuple[str, ...]
    headline: str
    intro: str
    body: str


@dataclass
class Figures:
    """The page's figure specifications, the image names they index and the point budget."""

    names: list[str]
    budget: int
    specs: list[dict]

    def __post_init__(self) -> None:
        self._index = {name: i for i, name in enumerate(self.names)}

    def name(self, path: str) -> int:
        """Return the index of ``path`` in :attr:`names`, adding it when new."""
        if path not in self._index:
            self._index[path] = len(self.names)
            self.names.append(path)
        return self._index[path]

    def add(
        self, figure_id: str, ylabel: str, clusters: Sequence[Cluster], log: bool = False
    ) -> tuple[int, int, int]:
        """Add a strip figure within the remaining budget.

        Returns ``(drawn, total, flagged left out)``; the budget never goes below 0, so the
        page's figures together never draw more than its budget.
        """
        spec, drawn, total = strip_figure(figure_id, ylabel, clusters, self.budget, log)
        self.budget = max(0, self.budget - drawn)
        self.specs.append(spec)
        return drawn, total, spec["flagged_left_out"]

    def add_curves(
        self,
        figure_id: str,
        xlabel: str,
        curves: Sequence[tuple[str, str, tuple[float, ...], tuple[float, ...], bool]],
    ) -> int:
        """Add a curves figure within the remaining budget; return the curves it draws."""
        spec, points, drawn = curves_figure(figure_id, xlabel, curves, self.budget)
        self.budget = max(0, self.budget - points)
        self.specs.append(spec)
        return drawn


def drawn_note(drawn: int, total: int, left_out: int, unit: str) -> str:
    """Return a figure caption's note of the points it leaves out (empty when none)."""
    if drawn >= total:
        return ""
    note = f" {drawn} of {total} {unit} drawn (the page's point limits)"
    note += f"; {left_out} flagged {unit} not drawn, listed in the tables." if left_out else "."
    return note


def findings_chips(warnings: int, errors: int = 0, coverage: str = "full") -> tuple[str, ...]:
    """Return a section's chips: its findings, then its coverage when not complete.

    ``coverage`` is ``full``, ``partial``, ``none`` (not assessed) or ``na``. Green
    (``ok``) only with complete coverage and nothing found: with partial coverage and nothing
    found, only "Partly checked" is shown.
    """
    if coverage in ("none", "na"):
        return ("problem",) if errors else (coverage,)
    found = "problem" if errors else "check" if warnings else "ok"
    if coverage == "full":
        return (found,)
    return ("partial",) if found == "ok" else (found, "partial")


def counts_line(items: Iterable[tuple[str, object]]) -> str:
    """Return a line of ``label: count`` pairs."""
    parts = "".join(f"<span>{esc(label)}: <b>{esc(n)}</b></span>" for label, n in items)
    return f'<div class="counts">{parts}</div>'


def issues_table(issues: Iterable[object], roots: Sequence[str]) -> str:
    """Return a table of issues (this brick's or normalization's): code, channel, items, message."""
    rows = []
    for issue in issues:
        items = getattr(issue, "items", None) or getattr(issue, "paths", ())
        channel = getattr(issue, "channel", None) or ""
        message = scrub(str(issue.message), roots)
        action = scrub(str(getattr(issue, "action", "") or ""), roots)
        named = "; ".join(scrub(str(i), roots) for i in items[:20])
        if len(items) > 20:
            named += f"; and {len(items) - 20} more"
        rows.append((issue.code, channel, named, message + (f" {action}" if action else "")))
    return table_html(("code", "channel", "named", "message and what to do"), rows)


def _note(text: str) -> str:
    return f'<p class="note">{esc(text)}</p>'


def _source_note(inputs: PageInputs) -> str:
    """Say where the intensity and identity findings come from."""
    findings = inputs.findings
    if findings.source == RECOMPUTED and "repeat_fold_limit" in findings.defaulted:
        return _note(
            "Recomputed when this page was written, from the recorded histogram table, with the "
            "current fold-based repeat check (default limit 1.5, not recorded by this run, "
            "which used the earlier repeat-spread rule) and the run's other recorded settings. "
            "The repeat findings are not the original run's."
        )
    if findings.source == RECOMPUTED:
        return _note(
            "Recomputed when this page was written, from the recorded histogram table with the "
            "run's recorded settings and the same package versions as the run."
        )
    return ""


def data_section(inputs: PageInputs) -> Section:
    """Return "The data": design, images, dimensions, calibration, channels, completeness."""
    m = inputs.manifest
    files = m.files
    units = Counter((f.labels[0], f.labels[1], f.labels[2]) for f in files)
    repeats = repeat_count(inputs)
    axes = sorted({f.axes for f in files})
    channel_ids = sorted({c for f in files for c in f.channel_ids})
    counts = counts_line(
        (
            ("conditions", len({f.labels[0] for f in files})),
            ("biological repeats", "not declared" if repeats is None else repeats),
            ("technical repeats, all conditions", len(units)),
            ("images", len(files)),
            ("planes", sum(f.plane_count for f in files)),
            ("channels", len(channel_ids)),
        )
    )
    facts = [
        ("Pixel type", m.dtype or "mixed"),
        ("Image type", m.image_type or "fluorescence channels (no RGB declared)"),
        ("Z projection", projection_text(inputs) or "none recorded"),
        ("Stored axes", ", ".join(axes)),
        ("Channel IDs", ", ".join(channel_ids)),
        ("Pixel size of X and Y recorded", f"{calibrated(files)} of {plural(len(files), 'image')}"),
        ("Calibration file", "used" if m.calibration_sha256 else "none"),
        ("Experiment folder", _name(m.experiment_root)),
    ]
    missing = pixel_size_text(inputs)
    body = counts + (f"<p><strong>{esc(missing)}</strong></p>" if missing else "")
    body += table_html(("", "recorded"), facts)
    body += "<h3>Pixel sizes</h3>" + calibration_table(files)
    body += "<h3>Dimensions</h3>" + dimensions_table(files)
    if any(f.shape is None for f in files):  # before manifest version 7
        body += _note(
            "The run manifest records each image's axes and planes, not its plane size in pixels."
        )
    body += "<h3>Images per technical repeat</h3>" + table_html(
        ("condition", "biological repeat", "technical repeat", "images"),
        [(*key, n) for key, n in sorted(units.items())],
        numeric=(3,),
    )
    body += _declared_counts(inputs, units)
    warnings, chips, headline = _run_warnings(inputs)
    body += warnings
    if inputs.run_report is not None and (explained := size_note(inputs)):
        body += _note(explained)
    intro = (
        "What the run recorded about the images: the design, the sizes, the calibration and the "
        "channels, and the warnings the run gave. Check that the counts are the experiment you "
        "described; a missing or extra image changes every later comparison."
    )
    return Section("data", "The data", chips, headline, intro, body)


def _run_warnings(inputs: PageInputs) -> tuple[str, tuple[str, ...], str]:
    """Return the run's recorded warnings and left-out files, the chips and the headline."""
    files = inputs.manifest.files
    report = inputs.run_report
    found = f"{plural(len(files), 'image')}; {design_text(inputs)}; "
    missing = len(files) - calibrated(files)
    unsized = f" Pixel size missing for {plural(missing, 'image')}." if missing else ""
    if inputs.manifest.projection:
        unsized += projection_headline(inputs)
    if report is None:
        body = "<h3>The run's warnings</h3>" + _note(inputs.run_report_note)
        chips = findings_chips(missing, coverage="partial")
        return body, chips, f"{found}the run's own warnings are not available.{unsized}"
    issues, notes = sort_issues(report.get("issues", []))
    errors = sum(1 for i in issues if i.get("severity") == "error")
    body = "<h3>The run's warnings</h3>" + (
        _report_issues(issues, inputs.roots)
        if issues
        else _note("None besides the notes below." if notes else "The run recorded none.")
    )
    if notes:
        body += "<h3>Notes</h3>" + _note(
            "How some files were read. Usually nothing has to be done."
        )
        body += _report_issues([{**i, "severity": "note"} for i in notes], inputs.roots)
    excluded = report.get("excluded", [])
    if excluded:
        body += "<h3>Files left out</h3>" + table_html(
            ("file",), [(scrub(str(e), inputs.roots),) for e in excluded]
        )
    body += _left_out(report) + frame_interval_html(report)
    headline = found + (f"{plural(len(issues), 'warning')}" if issues else "no warning")
    headline += f" and {plural(len(notes), 'note')} recorded." if notes else " recorded."
    return body, findings_chips(len(issues) - errors + missing, errors), headline + unsized


def _left_out(report: Mapping) -> str:
    """Return the OME-Zarr images' chunks probably left out as empty (pyramid rule, #739)."""
    lines = left_out_lines(report)
    if not lines:
        return ""
    return (
        "<h3>OME-Zarr chunks not stored</h3><ul>"
        + "".join(f"<li>{esc(line)}</li>" for line in lines)
        + "</ul>"
        + _note(
            "Writers usually leave out empty regions, and zarr reads them as the fill value. "
            "These are not warnings: the next pyramid level gives no sign of data there. Chunks "
            "the next level stores data for may be lost: the warning missing_zarr_chunks."
        )
    )


def _name(path: str) -> str:
    """Return the last part of a recorded folder (never the whole path)."""
    return path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] if path else "not recorded"


def _declared_counts(inputs: PageInputs, units: Counter) -> str:
    """Return the images each technical repeat was declared with against those recorded."""
    described = inputs.description
    if described is None:
        return ""
    rows = []
    for repeat in described.repeats.values():
        for condition_id, member in sorted(repeat.members.items()):
            folder = described.conditions[condition_id].source_folder
            found = sum(
                n for (c, r, _), n in units.items() if c == folder and r == member.source_repeat
            )
            if found != member.image_count:
                rows.append((folder, member.source_repeat, member.image_count, found))
    if not rows:
        return _note("Every biological repeat has the number of images the description declares.")
    return "<h3>Not the declared number of images</h3>" + table_html(
        ("condition", "biological repeat", "declared", "recorded"), sorted(rows), numeric=(2, 3)
    )


def _report_issues(issues: Sequence[dict], roots: Sequence[str]) -> str:
    """Return the run report's issues (as data) as a table."""
    rows = [
        (
            i.get("severity", ""),
            i.get("code", ""),
            "; ".join(scrub(str(p), roots) for p in i.get("paths", [])[:20]),
            scrub(f"{i.get('message', '')} {i.get('action', '')}".strip(), roots),
        )
        for i in issues
    ]
    return table_html(("severity", "code", "named", "message and what to do"), rows)


def identity_section(inputs: PageInputs) -> Section:
    """Return "Channel identity": declared channels, header names, the consistency check."""
    body = declared_channels_html(inputs)
    body += "<h3>Channels by acquisition</h3>" + channels_table(inputs.manifest.files)
    identity = inputs.findings.identity
    intro = (
        "Whether each channel of each unit (condition, biological repeat, technical repeat) "
        "looks like the same channel elsewhere, from its intensity signature. This is "
        "consistency, not proof of what was imaged: a swap made the same way in every unit "
        "is not seen. If a channel is flagged, open its images and check the acquisition."
    )
    if identity is None:
        body += _note(inputs.findings.reason)
        return Section("identity", "Channel identity", ("none",), "not available", intro, body)
    body += _source_note(inputs) + _note("Result: " + channel_identity_summary(identity))
    if identity.issues:
        body += "<h3>Findings</h3>" + issues_table(identity.issues, inputs.roots)
    if identity.not_checked:
        body += f"<h3>Not compared ({len(identity.not_checked)})</h3>" + table_html(
            ("condition", "biological repeat", "technical repeat", "channel", "why"),
            [(*n.unit, n.channel, n.reason) for n in identity.not_checked],
        )
    other = not_compared_text(identity)
    body += _note(other) if other else ""
    body += _note(f"Limits: {identity_limits(identity.settings)}.")
    coverage = "none" if not identity.compared else "partial" if identity.not_checked else "full"
    chips = findings_chips(len(identity.issues), coverage=coverage)
    return Section(
        "identity", "Channel identity", chips, channel_identity_summary(identity), intro, body
    )


def declared_channels_html(inputs: PageInputs) -> str:
    """Return the declared channels and the header names recorded for them."""
    names: dict[str, set[str]] = {}
    for f in inputs.manifest.files:
        for i, channel in enumerate(f.channel_ids):
            if i < len(f.channel_names) and f.channel_names[i]:
                names.setdefault(channel, set()).add(f.channel_names[i])
    declared = inputs.description.channels if inputs.description is not None else {}
    ids = sorted(set(declared) | {c for f in inputs.manifest.files for c in f.channel_ids})
    rows = [
        (
            channel,
            (declared[channel].display_name or "") if channel in declared else "not declared",
            ", ".join(sorted(names.get(channel, ()))) or "none in the headers",
        )
        for channel in ids
    ]
    return table_html(("channel ID", "declared name", "names in the image headers"), rows)


def repeats_section(inputs: PageInputs, figures: Figures) -> Section:
    """Return "Biological repeats": how far the repeats of each condition differ."""
    intensity = inputs.findings.intensity
    intro = (
        "The biological repeats of each condition compared with each other: the brightest divided "
        "by the dimmest. A difference is something to inspect: it can come from the acquisition, "
        "the staining or the biology, and this does not say which repeat is unusual. Conditions "
        "are never compared with each other here."
    )
    if intensity is None:
        body = _note(inputs.findings.reason)
        return Section("repeats", "Biological repeats", ("none",), "not available", intro, body)
    shifts = [i for i in intensity.warnings if i.code == REPEAT_INTENSITY_SHIFT]
    notes = [i for i in intensity.notes if i.code == REPEAT_SHIFT_NOT_ASSESSABLE]
    few = intensity.conditions_with_few_repeats()
    seen = assessed(intensity, bool(notes))  # a ratio in some measurement (ChatGPT fo F4)
    compared, unassessed, coverage = seen.compared, seen.unassessed, seen.coverage
    body = _source_note(inputs) + counts_line((*seen.counts, ("differences named", len(shifts))))
    body += _note(
        f"Each repeat's value is the mean of its images' values, for the median and for the "
        f"{measure_name(intensity, HIGH)} (the bright pixels, for a stain that covers less than "
        f"half of an image). Named from {limit_text(intensity.settings.repeat_fold_limit)}-fold "
        "(the limit set; default 1.5). The values include the camera's offset and the background."
    )
    body += seen.table
    if few:
        body += _note(
            "Not compared, with one biological repeat: "
            + ", ".join(sorted(c for c, _ in few))
            + "."
        )
    body += differences_html(inputs, intensity) + comparisons_table(inputs, intensity)
    if notes:
        body += issues_table(notes, inputs.roots)
    body += _repeat_figures(inputs, intensity, figures)
    headline = (
        f"{plural(len(shifts), 'difference')} between repeats named"
        if shifts
        else "no difference named among the conditions compared"
        if compared
        else "not compared: each condition has one biological repeat"
        if not unassessed
        else "not assessed: no ratio could be computed"
    )
    if everywhere := found_everywhere(inputs, intensity):
        headline += "; in every condition compared: " + "; ".join(everywhere)
    chips = findings_chips(len(shifts), coverage=coverage)
    return Section("repeats", "Biological repeats", chips, headline, intro, body)


def _repeat_figures(inputs: PageInputs, intensity: IntensityReport, figures: Figures) -> str:
    """Return one tab per channel: the images' values per repeat, and their table.

    The median is always drawn; the high percentile too where a difference is named in it.
    """
    panels = []
    for index, channel in enumerate(intensity.channel_ids):
        boxes = sorted(
            repeat_boxes(intensity, channel),
            key=lambda b: inputs.repeat_order(b.condition, b.biological_repeat),
        )
        body = ""
        for statistic in (MEDIAN, HIGH):
            named = named_repeats(intensity, channel, statistic)
            if statistic == MEDIAN or named:
                figure = (f"repeats-{index}" + ("" if statistic == MEDIAN else "-high"), statistic)
                name = measure_name(intensity, statistic)
                body += _repeat_figure(inputs, figures, figure, (channel, name), (boxes, named))
        rows = [
            (
                b.condition,
                inputs.repeat(b.condition, b.biological_repeat),
                path,
                f"{median:.6g}",
                f"{high:.6g}",
                ", ".join(codes),
            )
            for b in boxes
            for path, median, high, codes in zip(
                b.paths, b.medians, b.highs, b.flagged, strict=True
            )
        ]
        table = table_html(
            (
                "condition",
                "biological repeat",
                "image",
                "median",
                measure_name(intensity, HIGH),
                "warnings",
            ),
            rows[:2000],
            numeric=(3, 4),
            total=len(rows),
            where="plane_histograms.parquet",
        )
        pooled = pooled_panel(inputs, channel, index, figures, intensity.shifted_repeats(channel))
        panels.append((channel, body + table + pooled))
    return tabs_html("repeats", panels, "Channels")


def _repeat_figure(
    inputs: PageInputs,
    figures: Figures,
    figure: tuple[str, str],
    shown: tuple[str, str],
    data: tuple[Sequence[RepeatBox], set[tuple[str, str]]],
) -> str:
    """Return one strip figure: ``figure`` its ID and statistic, ``shown`` channel and measure."""
    (figure_id, statistic), (channel, name), (boxes, named) = figure, shown, data
    clusters = [
        Cluster(
            b.condition,
            inputs.repeat(b.condition, b.biological_repeat),
            tuple(
                Point(value, figures.name(path), ", ".join(codes), bool(codes))
                for path, value, codes in zip(
                    b.paths, b.medians if statistic == MEDIAN else b.highs, b.flagged, strict=True
                )
            ),
            (b.condition, b.biological_repeat) in named,
        )
        for b in boxes
    ]
    drawn, total, left_out = figures.add(figure_id, f"{name} intensity, {channel}", clusters)
    caption = (
        f"One point per image: its {name} intensity in {channel} over all its planes. Images "
        "circled are named by a warning; ⚠ marks the dimmest and the brightest repeat of a "
        "condition where the difference is named. "
    )
    caption += drawn_note(drawn, total, left_out, "images").lstrip()
    return figure_block(figure_id, caption)


def images_section(inputs: PageInputs) -> Section:
    """Return "Images to check": the image-level warnings and their coverage."""
    intensity = inputs.findings.intensity
    intro = (
        "Images far from the other images of their condition and biological repeat, saturated "
        "images, images without intensity spread, and channels without finite pixels. A flag is "
        "a reason to open the image, not to exclude it: a rare phenotype can look like an "
        "outlier."
    )
    if intensity is None:
        body = _note(inputs.findings.reason)
        return Section("images", "Images to check", ("none",), "not available", intro, body)
    codes = (*IMAGE_CODES, CHANNEL_WITHOUT_FINITE_PIXELS)
    found = [i for i in intensity.warnings if i.code in codes]
    notes = [
        i
        for i in intensity.notes
        if i.code in (IMAGE_OUTLIER_NOT_ASSESSABLE, SATURATION_NOT_ASSESSABLE)
    ]
    groups, small = _outlier_groups(intensity)
    flagged = {item for i in found for item in i.items}
    body = _source_note(inputs) + counts_line(
        (
            ("groups (condition, repeat, channel)", groups),
            (f"with fewer than {intensity.settings.min_images} images (not compared)", small),
            ("images named by a warning", len(flagged)),
            ("notes (checks that could not be made)", len(notes)),
        )
    )
    body += _note(f"Limits: {describe_settings(intensity.settings)}.")
    if found or notes:
        body += issues_table([*found, *notes], inputs.roots)
    # Saturation and the finite-pixel checks are per image: some coverage always remains.
    coverage = "partial" if small or notes else "full"
    headline = (
        f"{plural(len(flagged), 'image')} named by a warning"
        if flagged
        else "images not compared with each other (no group has "
        f"{intensity.settings.min_images} images or more); each was checked on its own"
        if groups and small == groups
        else "no image named among the comparisons made"
    )
    chips = findings_chips(len(found), coverage=coverage)
    return Section("images", "Images to check", chips, headline, intro, body)


def _outlier_groups(intensity: IntensityReport) -> tuple[int, int]:
    """Return the groups of the image comparison and those below ``min_images``.

    Normalization compares an image only within its condition, biological repeat and channel,
    and skips a group with fewer than ``min_images`` images having a value in the channel,
    without a note (N53); counted here for the page (design section 3), never judged here.
    """
    sizes: Counter = Counter()
    for summary in intensity.summaries:
        for index, channel in enumerate(summary.channels):
            if summary.median[index] is not None:
                sizes[(summary.condition, summary.biological_repeat, channel)] += 1
    small = sum(1 for n in sizes.values() if n < intensity.settings.min_images)
    return len(sizes), small


__all__ = [
    "Figures",
    "Section",
    "UNAVAILABLE",
    "counts_line",
    "data_section",
    "drawn_note",
    "findings_chips",
    "identity_section",
    "images_section",
    "issues_table",
    "repeats_section",
]
