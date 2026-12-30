"""The HTML report's first sections (``docs/developer/design/html-report.md`` sections 3 and 11).

What was read, the channel identity, the biological repeats and the images to look at, each a
:class:`Section`: its chips (findings and coverage, never one for the other), a one-line
headline for "What was checked", what it shows and means, and its markup. Pure: everything comes
from :class:`.report_page_model.PageInputs`; no value is computed but counts, and each check is
the run's own (or recomputed with the recorded settings, and said so).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from morphobricks_normalization.issues import (
    CHANNEL_WITHOUT_FINITE_PIXELS,
    IMAGE_INTENSITY_OUTLIER,
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    REPEAT_INTENSITY_SHIFT,
    REPEAT_SHIFT_NOT_ASSESSABLE,
    SATURATION_NOT_ASSESSABLE,
)

from ._damaged_images import KEY as DAMAGED_KEY
from ._report_text import texts
from .channel_identity_text import channel_identity_summary, not_compared_text
from .channel_identity_text import describe_settings as identity_limits
from .discovery_report import left_out_lines
from .intensity import IMAGE_CODES, IntensityReport, RepeatBox, describe_settings, repeat_boxes
from .report_kit import answer_html, esc, list_html, note_html, reading_html, table_html, tabs_html
from .report_page_data import (
    calibration_table,
    channels_table,
    declared_channels_html,
    dimensions_table,
    pixels_line,
    step_tables_html,
    technical_table,
    unsized,
)
from .report_page_design import (
    NOT_DESCRIBED,
    design_text,
    pairing_advice,
    pixel_size_text,
    projection_headline,
    repeat_count,
    repeats_question,
    sort_issues,
    technical_repeats,
    undescribed_repeats,
)
from .report_page_front import in_named_series, quality_gap, time_point_advice
from .report_page_listed import listed_issues, smaller_text
from .report_page_model import RECOMPUTED, UNAVAILABLE, PageInputs, scrub
from .report_page_plots import Cluster, Point, curves_figure, figure_block, strip_figure
from .report_page_pooled import pooled_panel
from .report_page_repeats import (
    HIGH,
    MEDIAN,
    TISSUE_ONLY,
    assessed,
    comparisons_table,
    found_everywhere,
    limit_text,
    measure_name,
    measures_note,
    named_repeats,
    outlier_groups,
    pixels_of,
    shared_differences,
)
from .report_page_saturation import saturation_html
from .report_page_size import data_facts, settled_codes, size_note
from .validation import plural

say = texts("sections")


IMAGE_TABLE = (*IMAGE_CODES, CHANNEL_WITHOUT_FINITE_PIXELS)
"""The warnings with a row in the table of the section on the images."""


@dataclass(frozen=True)
class Section:
    """One card: ``chips`` are kinds of :data:`.report_kit.CHIPS`."""

    key: str
    title: str
    chips: tuple[str, ...]
    headline: str
    how: str
    assumes: str
    body: str

    @property
    def content(self) -> str:
        """The answer, what shows it, then how to read it (markup)."""
        return answer_html(self.headline) + self.body + reading_html(self.how, self.assumes)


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
    note = say("points_drawn", drawn=drawn, total=total, unit=unit)
    note += say("points_flagged_left_out", left_out=left_out, unit=unit) if left_out else "."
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
    rows = [
        (
            i.code,
            getattr(i, "channel", None) or "",
            *_message(i.message, i.action, _about(i), roots),
        )
        for i in issues
    ]
    return table_html(say("warning_columns"), rows)


def _about(issue: object) -> Sequence[str]:
    """Return what an issue is about: the items of normalization's, the paths of this brick's."""
    return getattr(issue, "items", None) or getattr(issue, "paths", ())


def _message(message: str, action: str, items: Sequence, roots: Sequence[str]) -> tuple[str, str]:
    """Return the cells of a warning: what it is about, then its words."""
    named = "; ".join(str(i) for i in items[:20])
    more = say("more", n=len(items) - 20) if len(items) > 20 else ""
    return scrub(named, roots) + more, scrub(f"{message} {action or ''}".strip(), roots)


def without_answer(key: str, title: str, reason: str, reading: tuple, body: str = "") -> Section:
    """Return a section whose check was not made, saying why after ``body``."""
    body += note_html(reason)
    return Section(key, title, ("none",), say("not_available"), *reading, body)


def _source_note(inputs: PageInputs) -> str:
    """Say where the intensity and identity findings come from."""
    findings = inputs.findings
    if findings.source == RECOMPUTED:
        return note_html(say("recomputed"))
    return ""


def data_section(inputs: PageInputs) -> Section:
    """Return what was read: design, images, dimensions, calibration, channels, completeness."""
    m = inputs.manifest
    files = m.files
    units = Counter((f.labels[0], f.labels[1], f.labels[2]) for f in files)
    repeats = repeat_count(inputs)
    channel_ids = sorted({c for f in files for c in f.channel_ids})
    counts = counts_line(
        (
            ("conditions", len({f.labels[0] for f in files})),
            (
                say("biological_repeats"),
                NOT_DESCRIBED if repeats is None or undescribed_repeats(inputs) else repeats,
            ),
            (say("technical_repeats_all_conditions"), technical_repeats(files)),
            ("images", len(files)),
            (
                say("time_points_x_slices") if any(f.plane_count > 1 for f in files) else "planes",
                sum(f.plane_count for f in files),
            ),
            ("channels", len(channel_ids)),
        )
    )
    missing = pixel_size_text(inputs)
    body = counts + (f"<p><strong>{esc(missing)}</strong></p>" if missing else "")
    body += note_html(line) if (line := pixels_line(files)) else ""
    body += table_html(("", "recorded"), data_facts(inputs))
    body += f"<h3>{say('pixel_sizes')}</h3>" + calibration_table(files)
    body += "<h3>Dimensions</h3>" + dimensions_table(files)
    body += technical_table(inputs, units)
    body += _declared_counts(inputs, units)
    warnings, chips, headline = _run_warnings(inputs)
    body += warnings
    if inputs.run_report is not None and (explained := size_note(inputs)):
        body += note_html(explained)
    reading = say("data_intro"), say("data_assumes")
    return Section("data", say("data_title"), chips, headline, *reading, body)


def _run_warnings(inputs: PageInputs) -> tuple[str, tuple[str, ...], str]:
    """Return the run's recorded warnings and left-out files, the chips and the headline."""
    files = inputs.manifest.files
    report = inputs.run_report
    found = f"{plural(len(files), 'image')}; {design_text(inputs)}; "
    missing = unsized(files)
    after = say("pixel_size_missing", missing=missing) if missing else ""
    if inputs.manifest.projection:
        after += projection_headline(inputs)
    if report is None:
        body = f"<h3>{say('runs_warnings')}</h3>" + note_html(inputs.run_report_note)
        chips = findings_chips(missing, coverage="partial")
        return body, chips, say("runs_own_warnings_not", found=found, after=after)
    issues, notes = sort_issues(report.get("issues", []))
    settled = settled_codes(inputs)  # the user's own statement: nothing is asked
    notes = [*notes, *(i for i in issues if i.get("code") in settled)]
    issues = [i for i in issues if i.get("code") not in settled]
    smaller = inputs.findings.smaller
    issues = pairing_advice(listed_issues(issues, smaller))
    issues = time_point_advice(issues, in_named_series(inputs))
    errors = sum(1 for i in issues if i.get("severity") == "error")
    shown = _shown_below(inputs)
    here = [i for i in issues if i.get("message") not in shown]
    there = say("shown_below", n=len(issues) - len(here)) if len(here) < len(issues) else ""
    body = f"<h3>{say('runs_warnings')}</h3>" + (
        (_report_issues(here, inputs.roots) if here else "") + (note_html(there) if there else "")
        if issues
        else note_html(say("none_besides_notes_below") if notes else say("run_recorded_none"))
        if not smaller
        else ""
    )
    body += note_html(smaller_text(smaller, inputs.limits)) if smaller else ""
    if notes:
        body += "<h3>Notes</h3>" + note_html(say("notes_title"))
        body += _report_issues([{**i, "severity": "note"} for i in notes], inputs.roots)
    excluded = report.get("excluded", [])
    if excluded:
        body += f"<h3>{say('files_left_out')}</h3>" + table_html(
            ("file",), [(scrub(str(e), inputs.roots),) for e in excluded]
        )
    if damaged := report.get(DAMAGED_KEY, []):
        rows = [
            (scrub(str(e["relative_path"]), inputs.roots), scrub(str(e["reason"]), inputs.roots))
            for e in damaged
        ]
        body += f"<h3>{say('damaged_images_left_out')}</h3>" + table_html(("file", "why"), rows)
        body += note_html(say("damaged_note"))
    chunks = say("chunks_title"), say("chunks_no_warning")  # probably left out as empty (#739)
    body += list_html(left_out_lines(report), *chunks) + step_tables_html(report)
    headline = found + (f"{plural(len(issues), 'warning')}" if issues else say("no_warning"))
    headline += say("recorded", n=len(notes)) if notes else " recorded"
    headline += say("besides_small_differences", n=len(smaller)) if smaller else "."
    if issues:
        headline += say("warning_card_own")
    # Without a check of the images, no green: "no warnings" would be read as "good images".
    chips = findings_chips(
        len(issues) - errors + missing, errors, "partial" if quality_gap(inputs) else "full"
    )
    return body, chips, headline + after


def _shown_below(inputs: PageInputs) -> set[str]:
    """Return the messages that have their row in the tables on the stains and on the images."""
    identity, intensity = inputs.findings.identity, inputs.findings.intensity
    found = [*(identity.issues if identity else ())]
    found += [i for i in (intensity.warnings if intensity else ()) if i.code in IMAGE_TABLE]
    return {i.message for i in found}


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
        return note_html(say("every_biological_repeat_number"))
    return (f"<h3>{say('not_declared_number_images')}</h3>") + table_html(
        say("count_columns"), sorted(rows), numeric=(2, 3)
    )


def _report_issues(issues: Sequence[dict], roots: Sequence[str]) -> str:
    """Return the run report's issues (as data) as a table."""
    rows = [
        (i.get("severity", ""), i.get("code", ""))
        + _message(i.get("message", ""), i.get("action", ""), i.get("paths", []), roots)
        for i in issues
    ]
    return table_html(say("message_columns"), rows)


def identity_section(inputs: PageInputs) -> Section:
    """Return "Channel identity": declared channels, header names, the consistency check."""
    body = declared_channels_html(inputs)
    body += f"<h3>{say('channels_acquisition')}</h3>" + channels_table(inputs)
    identity = inputs.findings.identity
    reading = say("identity_intro"), say("identity_assumes")
    if identity is None:
        return without_answer(
            "identity", say("identity_title"), inputs.findings.reason, reading, body
        )
    body += _source_note(inputs)
    if identity.issues:
        body += "<h3>Findings</h3>" + issues_table(identity.issues, inputs.roots)
    if identity.not_checked:
        body += f"<h3>{say('not_compared', n=len(identity.not_checked))}</h3>" + table_html(
            say("not_compared_columns"),
            [(*inputs.place(n.unit), n.channel, n.reason) for n in identity.not_checked],
        )
    other = not_compared_text(identity)
    body += note_html(other) if other else ""
    body += note_html(say("limits_used", limits=identity_limits(identity.settings)))
    coverage = "none" if not identity.compared else "partial" if identity.not_checked else "full"
    chips = findings_chips(len(identity.issues), coverage=coverage)
    return Section(
        "identity", say("identity_title"), chips, channel_identity_summary(identity), *reading, body
    )


def repeats_section(inputs: PageInputs, figures: Figures) -> Section:
    """Return "Biological repeats": how far the repeats of each condition differ."""
    intensity = inputs.findings.intensity
    reading = say("repeats_intro"), say("repeats_assume")
    if intensity is None:
        return without_answer("repeats", say("repeats_title"), inputs.findings.reason, reading)
    shifts = [i for i in intensity.warnings if i.code == REPEAT_INTENSITY_SHIFT]
    notes = [i for i in intensity.notes if i.code == REPEAT_SHIFT_NOT_ASSESSABLE]
    few = intensity.conditions_with_few_repeats()
    seen = assessed(intensity, bool(notes))  # a ratio in some measurement (ChatGPT fo F4)
    compared, unassessed, coverage = seen.compared, seen.unassessed, seen.coverage
    body = _source_note(inputs) + counts_line(
        (*seen.counts, (say("differences_flagged"), len(shifts)))
    )
    how = say(
        "repeats_how",
        intensity=measures_note(intensity),
        limit=limit_text(intensity.settings.repeat_fold_limit),
        default=type(intensity.settings)().repeat_fold_limit,
    )
    reading = f"{reading[0]} {how}", reading[1]
    body += seen.table
    if asked := undescribed_repeats(inputs):
        see = say("see_question") if repeats_question(inputs) else ""
        body += note_html(say("not_compared_nobody_described", see=see))
    elif few:
        names = ", ".join(sorted(c for c, _ in few))
        body += note_html(say("not_compared_one_biological", names=names))
    body += list_html(shared_differences(inputs, intensity)) + comparisons_table(inputs, intensity)
    if notes and not asked:  # else each says "one repeat", and that nothing has to be done
        body += issues_table(notes, inputs.roots)
    body += _repeat_figures(inputs, intensity, figures)
    headline = (
        say("between_repeats_flagged", n=len(shifts))
        if shifts
        else say("no_difference_flagged_among")
        if compared
        else say("short_nobody_described")
        if asked
        else say("not_compared_condition_one")
        if not unassessed
        else say("not_assessed_no_ratio")
    )
    if everywhere := found_everywhere(inputs, intensity):
        headline += say("every_condition_compared") + "; ".join(everywhere)
    chips = findings_chips(len(shifts), coverage=coverage)
    return Section("repeats", say("repeats_title"), chips, headline, *reading, body)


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
                body += _repeat_figure(inputs, figures, figure, channel, (boxes, named))
        rows = [
            (
                inputs.condition(b.condition),
                inputs.repeat(b.condition, b.biological_repeat),
                path,
                f"{median:.6g}",
                "-" if high is None else f"{high:.6g}",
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
                say("biological_repeat"),
                "image",
                pixels_of(measure_name(MEDIAN), intensity, TISSUE_ONLY),
                measure_name(HIGH),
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
    channel: str,
    data: tuple[Sequence[RepeatBox], set[tuple[str, str]]],
) -> str:
    """Return one strip figure of ``channel``; ``figure`` is its ID and statistic."""
    (figure_id, statistic), (boxes, named), intensity = figure, data, inputs.findings.intensity
    name, only = measure_name(statistic), pixels_of("", intensity, TISSUE_ONLY)
    clusters = [
        Cluster(
            inputs.condition(b.condition),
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
    drawn, total, left_out = figures.add(figure_id, f"{name}{only}, {channel}", clusters)
    caption = say("image_plot", name=name, only=only, channel=channel)
    caption += drawn_note(drawn, total, left_out, "images").lstrip()
    return figure_block(figure_id, caption)


def images_section(inputs: PageInputs) -> Section:
    """Return "Which images need a look?": the image-level warnings and their coverage."""
    intensity = inputs.findings.intensity
    reading = say("images_intro"), say("images_assumes")
    if intensity is None:
        return without_answer("images", say("images_title"), inputs.findings.reason, reading)
    found = [i for i in intensity.warnings if i.code in IMAGE_TABLE]
    notes = [
        i
        for i in intensity.notes
        if i.code in (IMAGE_OUTLIER_NOT_ASSESSABLE, SATURATION_NOT_ASSESSABLE)
    ]
    groups, small = outlier_groups(intensity)
    # As on the first card: time points saved as files of their own have a note, no flag.
    series = in_named_series(inputs)
    flagged = {
        item
        for i in found
        for item in i.items
        if i.code != IMAGE_INTENSITY_OUTLIER or item not in series
    }
    moving = {item for i in found for item in i.items} - flagged
    smaller = inputs.findings.smaller
    body = _source_note(inputs) + counts_line(
        (
            (say("groups_condition_repeat_channel"), groups),
            (say("fewer_images_not_compared", min_images=intensity.settings.min_images), small),
            (say("images_flagged"), len(flagged)),
            *([(say("time_points_unlike_others"), len(moving))] if moving else []),
            *([(say("small_difference_not_listed"), len(smaller))] if smaller else []),
            (say("notes_checks_could_not"), len(notes)),
        )
    )
    body += note_html(say("limits_used", limits=describe_settings(intensity.settings)))
    body += note_html(smaller_text(smaller, inputs.limits)) if smaller else ""
    if found or notes:
        body += issues_table([*time_point_advice(found, series), *notes], inputs.roots)
    body += saturation_html(inputs)
    # Saturation and the finite-pixel checks are per image: some coverage always remains.
    coverage = "partial" if small or notes else "full"
    headline = (
        f"{plural(len(flagged), 'image')} flagged"
        if flagged
        else say("images_each_on_its_own", min_images=intensity.settings.min_images)
        if groups and small == groups
        else say("no_image_flagged_among")
    )
    if moving:
        headline += say("unlike_rest_repeat", n=len(moving))
    marked = [i for i in found if not i.items or not moving.issuperset(i.items)]
    chips = findings_chips(len(marked), coverage=coverage)
    return Section("images", say("images_title"), chips, headline, *reading, body)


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
    "without_answer",
]
