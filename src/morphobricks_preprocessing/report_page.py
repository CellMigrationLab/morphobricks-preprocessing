"""The preprocessing report as one HTML page (``docs/developer/design/html-report.md``).

:func:`render_report` turns one :class:`.report_page_model.PageInputs` into ``report.html``: what
to look at before the analysis, what was checked, a card per thing to look at, the overview
plots, then the sections in the design's reading order, folded, the figures' specifications and the
plotly.js bundle MorphoCoverage vendors (``report_assets/``), all inside the page.
:func:`failure_page` is the short page written when the full one cannot be built. Pure apart
from reading the bundle once; the page holds no clock, worker count, duration or absolute path.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path

from .discovery_report import REPORT_HTML_FILENAME
from .manifest_volume import VOLUME
from .report_findings import ReportFinding, ReportFindings, findings_of, is_to_solve
from .report_kit import card, chip, esc, fold, json_island, page_html, row_html
from .report_page_actions import action_card, actions, picture_html, todo_card
from .report_page_design import comparison_text, condition_text, left_out_note
from .report_page_film_checks import dark_points
from .report_page_films import films_overview
from .report_page_findings import flagged_measures, shared_shifts, standing_out
from .report_page_front import not_checked, not_looked_text, quality_gap
from .report_page_illumination import (
    has_light_pictures,
    illumination_overview,
    light_gap,
    light_text,
    without_light_pictures,
)
from .report_page_image_checks import image_checks_html
from .report_page_listed import smaller_text
from .report_page_model import LEFT_OUT, Action, PageInputs
from .report_page_more import (
    conditions_section,
    limits_section,
    masks_section,
    provenance_section,
    qc_section,
)
from .report_page_objects import object_counts
from .report_page_outlines import not_compared
from .report_page_plots import PAGE_POINTS
from .report_page_sections import (
    Figures,
    Section,
    data_section,
    identity_section,
    images_section,
    repeats_section,
)
from .report_page_shots import channel_shots, field_shots
from .report_page_size import size_gap
from .report_page_summary import ID as SUMMARY
from .report_page_summary import channels_overview, experiment_card, flagged_images
from .report_page_svg import fold_map, image_map
from .report_page_volumes import LOOK, stacks_overview, stacks_section, without_statistics
from .validation import plural

ASSET = Path(__file__).with_name("report_assets") / "plotly-cartesian.min.js"
MAX_PAGE_BYTES = 8 * 1024 * 1024
"""The page's size at most (design section 7); past it, pictures, then the figures, are left out."""
NOTEBOOK_BYTES = 5_000_000
"""The size up to which the notebook shows the page: pictures are left out to stay within it,
unless the page is larger without any picture."""
NO_ROOM = "left out to keep the page within its size limit"
TITLE = "MorphoBricks preprocessing report"


@cache
def plotly_js() -> str:
    """Return the vendored plotly.js bundle as text for a ``<script>`` element."""
    return ASSET.read_text(encoding="utf-8").replace("</script", "<\\/script")


@dataclass(frozen=True)
class Report:
    """The page, and what is recorded beside it: the findings its list was drawn from."""

    page: str
    findings: ReportFindings


def _first(
    inputs: PageInputs, found: Sequence[Action], findings: Sequence[ReportFinding], linked: bool
) -> str:
    """Return which cards to solve before conditions are compared; empty with one condition.

    The list is drawn from ``findings``, the ones recorded beside the page: one per card to
    solve, in the order of the cards.
    """
    places = [i for i, a in enumerate(found, 1) if is_to_solve(a)]
    those = list(zip(places, findings, strict=True))
    if len({f.labels[0] for f in inputs.manifest.files}) < 2:
        return ""
    gap, every = (
        not_looked_text(inputs),
        quality_gap(inputs).startswith("Image quality not checked"),
    )
    unread = f" {gap}" if gap else ""
    if every:
        unread = " This page cannot say that nothing is wrong: see “Before you analyse” for what "
        unread += "was not checked."
    if not those:
        return (
            "<p><strong>Before you compare:</strong> the checks that were made found nothing to "
            f"solve first.{esc(unread)}</p>"
        )
    items = "".join(
        f'<li><a href="#action-{i}">{esc(finding.title)}</a></li>'
        if linked
        else f"<li>{esc(finding.title)}</li>"
        for i, finding in those
    )
    return (
        "<p><strong>Before you compare, solve these first.</strong> Each can look like a "
        f"difference between conditions, or hide one:</p><ul>{items}</ul>"
        + (f"<p>{esc(unread.strip())}</p>" if every else "")
    )


def _checked_card(
    inputs: PageInputs,
    sections: Sequence[Section],
    found: Sequence[Action],
    findings: Sequence[ReportFinding],
    linked: bool = True,
) -> str:
    """Return what was checked with nothing found, and what could not be checked.

    From each section's own chips: green only with complete coverage and nothing found. The
    differences between images that the page does not list are counted here.
    """
    clear = [s for s in sections if "ok" in s.chips]
    open_ = [s for s in sections if {"partial", "none", "format"} & set(s.chips)]

    def rows(found: Sequence[Section]) -> str:
        return "".join(
            row_html(
                s.key if linked else "",
                "glance-row",
                f'<span class="q">{esc(s.title)}<br>{" ".join(chip(k) for k in s.chips)}</span>'
                f'<span class="a">{esc(s.headline)}</span>',
            )
            for s in found
        )

    body = f"<p><strong>Can conditions be compared?</strong> {esc(comparison_text(inputs))}</p>"
    body += _first(inputs, found, findings, linked)
    if smaller := smaller_text(inputs.findings.smaller, inputs.limits):
        body += f"<p><strong>Small differences between images:</strong> {esc(smaller)}</p>"
    body += f"<p><strong>Uneven light and fixed shadows:</strong> {esc(light_text(inputs))}</p>"
    body += image_checks_html(inputs)
    body += (
        "<p><strong>Not judged in any image:</strong> focus, debris, bleed-through of one stain "
        "into another channel, and stitching (seams, empty tiles).</p>"
    )
    if skipped := not_compared(inputs, [c.name for c in object_counts(inputs)[0]]):
        body += f"<p><strong>Cells without an outline:</strong> {esc(skipped)}</p>"
    if clear:
        body += f"<h3>Checked, and nothing found</h3>{rows(clear)}"
    if open_:
        body += f"<h3>Not checked, or only in part</h3>{rows(open_)}"
    return f'<section class="card" id="checked"><h2>What was checked</h2>{body}</section>'


def _overview(key: str, title: str, intro: str, body: str) -> str:
    """Return one overview plot's card."""
    return (
        f'<section class="card overview" id="{key}"><h2>{esc(title)}</h2>'
        f'<p class="note">{esc(intro)}</p>{body}</section>'
    )


def _overviews(inputs: PageInputs, shown: bool) -> list[tuple[str, str, str]]:
    """Return ``(anchor, title, card)`` of the overview plots; ``shown`` when fields are."""
    found = []
    if stacks := stacks_overview(inputs):
        found.append((*stacks[:2], _overview(*stacks)))
    if films := films_overview(inputs, dark_points(inputs)):
        found.append((*films[:2], _overview(*films)))
    light_at = len(found)
    intensity = inputs.findings.intensity
    if intensity is not None and intensity.summaries:
        shifts, left_out = shared_shifts(inputs, intensity), left_out_note(inputs)
        left_out = f" {left_out}" if left_out else ""
        if folds := fold_map(inputs, intensity):
            title = "How far do the repeats differ?"
            intro = "Each square compares the biological repeats of one condition in one channel."
            intro += left_out
            found.append(("repeat-map", title, _overview("repeat-map", title, intro, folds)))
            light_at = len(found)
        measured = flagged_measures(intensity, shifts)
        title = f"Every {'plane image' if left_out else 'image'} on one map"
        intro = (
            "One square per image, coloured against the middle image of its condition. A dim or "
            "bright repeat shows as a block, a single odd image as one square. Conditions are "
            "not compared with each other." + left_out
        )
        first = shifts[0].channel if shifts else None
        squares = image_map(inputs, intensity, measured, first, flagged_images(inputs))
        found.append(("image-map", title, _overview("image-map", title, intro, squares)))
    named = set() if intensity is None else {f.path for f in standing_out(intensity)}
    named |= set(inputs.findings.smaller)
    if (channels := channels_overview(inputs, channel_shots(inputs, named)))[-1]:
        found.append((*channels[:2], _overview(*channels)))
    if not shown:  # without masks to look at, one field per condition
        shots = field_shots(inputs, named)
        fields = "".join(
            picture_html(
                inputs.pictures.get(shot.key),
                condition_text(inputs, condition),
                ", ".join(shot.channels),
            )
            for condition, shot in shots
        )
        if fields:
            title = "One image per condition"
            count = len({f.labels[0] for f in inputs.manifest.files if f.image_kind != VOLUME})
            intro = "One example of each condition, each with its own display range."
            if count > len(shots):
                intro += f" The first {len(shots)} of {count} conditions."
            body = f'<div class="pictures">{fields}</div>'
            found.append(("fields", title, _overview("fields", title, intro, body)))
    found.insert(light_at, illumination_overview(inputs))  # beside the repeats
    return found


def _too_large(page: str, limit: int | None = None) -> int:
    """Return the bytes of ``page`` over its limit (0 or below: it fits)."""
    return len(page.encode("utf-8")) - (MAX_PAGE_BYTES if limit is None else limit)


def _fewer_pictures(inputs: PageInputs, excess: int) -> PageInputs:
    """Return ``inputs`` without the last pictures planned, at least ``excess`` bytes of them.

    The plan's order is the order of use (:func:`.report_page_shots.plan`), so the examples go
    first, then the repeats, and the images a card names last. Pictures that are compared go
    together, and the place of each says why it is empty.
    """
    pictures, freed, group = dict(inputs.pictures), 0, None
    for key, picture in reversed(inputs.pictures.items()):
        if picture.png is None:
            continue
        if freed > excess and not (picture.shot.group and picture.shot.group == group):
            break
        freed += 4 * -(-len(picture.png) // 3)
        pictures[key] = replace(picture, png=None, reason=NO_ROOM)
        group = picture.shot.group
    return replace(inputs, pictures=pictures)


LARGE = (
    '<p class="note" id="page-large">This page is larger than the notebook can show, also without '
    "pictures: open report.html in a browser.</p>"
)
"""Said on a page over :data:`NOTEBOOK_BYTES`."""


def _left_out(inputs: PageInputs) -> str:
    """Return how many planned pictures the page has no room for; empty without any."""
    count = sum(p.reason in (NO_ROOM, LEFT_OUT) for p in inputs.pictures.values())
    if not count:
        return ""
    were = "was" if count == 1 else "were"
    return (
        f'<p class="note" id="pictures-left-out">{plural(count, "picture")} of '
        f"{len(inputs.pictures)} {were} left out to keep this page within its size "
        "limit. The place of each says so.</p>"
    )


def _with_room(
    inputs: PageInputs, made: Callable[[PageInputs], Report], limit: int | None = None
) -> Report:
    """Return the page ``made`` of ``inputs``, with as many of its pictures as fit its limit."""
    report = made(inputs)
    while (excess := _too_large(report.page, limit)) > 0 and any(
        p.png for p in inputs.pictures.values()
    ):
        inputs = _fewer_pictures(inputs, excess)
        report = made(inputs)
    if _too_large(report.page, limit) > 0 and has_light_pictures(inputs):
        report = made(without_light_pictures(inputs))  # the last to go
    return report


def render_report(inputs: PageInputs, outputs: Sequence[str]) -> Report:
    """Return the page of ``inputs`` and its findings; ``outputs`` are the output files' names.

    Pictures are left out until the notebook can show the page (:data:`NOTEBOOK_BYTES`). When
    it is larger without any, :data:`MAX_PAGE_BYTES` holds: over it, pictures are left out first,
    then the figures, then the sections: a plot is worth more than a picture of one image.
    """
    shown_there = min(NOTEBOOK_BYTES, MAX_PAGE_BYTES)
    report = _with_room(inputs, lambda given: _page(given, outputs, "all"), shown_there)
    if _too_large(report.page, shown_there) <= 0:
        return report
    for shown in ("all", "no figures"):
        report = _with_room(inputs, lambda given, part=shown: _page(given, outputs, part, LARGE))
        if _too_large(report.page) <= 0:
            fits = _too_large(report.page, shown_there) <= 0
            return replace(report, page=report.page.replace(LARGE, "")) if fits else report
    return _page(inputs, outputs, "summary")


def _sections(inputs: PageInputs, outputs: Sequence[str], figures: Figures) -> list[Section]:
    """Return the detail sections in the page's order; their plots are added to ``figures``."""
    sections = [
        data_section(inputs),
        identity_section(inputs),
        repeats_section(inputs, figures),
        images_section(inputs),
        qc_section(inputs, figures),
        masks_section(inputs),
        conditions_section(inputs, figures),
        limits_section(),
        provenance_section(inputs, outputs),
    ]
    if stacks := stacks_section(inputs):
        sections = [sections[0], stacks, *without_statistics(inputs, sections[1:])]
    return sections


def _found(
    inputs: PageInputs, outputs: Sequence[str]
) -> tuple[Sequence[Section], Figures, Sequence[Action], ReportFindings]:
    """Return the page's sections with their figures, its cards, and what is recorded of them."""
    names = sorted(f.relative_path for f in inputs.manifest.files)
    figures = Figures(names, PAGE_POINTS, [])
    sections = _sections(inputs, outputs, figures)
    found = actions(inputs, sections)
    gaps = (size_gap(inputs), light_gap(inputs))
    unread = (*not_checked(inputs), *(gap for gap in gaps if gap))
    return sections, figures, found, ReportFindings(findings_of(inputs, found), unread)


def only_findings(inputs: PageInputs, outputs: Sequence[str]) -> Report:
    """Return the findings :func:`render_report` returns with the page; the page is empty."""
    return Report("", _found(inputs, outputs)[-1])


def _page(inputs: PageInputs, outputs: Sequence[str], shown: str, extra: str = "") -> Report:
    """Return the page with ``"all"`` of it, with ``"no figures"``, or its ``"summary"`` only."""
    sections, figures, found, recorded = _found(inputs, outputs)
    page = _html(inputs, (sections, figures), found, recorded.findings, shown, extra)
    return Report(page, recorded)


def _html(
    inputs: PageInputs,
    details: tuple[Sequence[Section], Figures],
    found: Sequence[Action],
    findings: Sequence[ReportFinding],
    shown: str,
    extra: str,
) -> str:
    """Return the HTML of :func:`_page`; ``details`` are its sections and their figures."""
    (sections, figures), gap = details, quality_gap(inputs)
    looks = any(a.kind == "look" and a.title != LOOK for a in found)
    overviews = _overviews(inputs, looks)
    cards = [
        experiment_card(inputs, found),
        todo_card(found, gap=gap),
        _checked_card(inputs, sections, found, findings) + _left_out(inputs) + extra,
    ]
    cards += [action_card(a, i, len(found)) for i, a in enumerate(found, 1)]
    cards += [markup for _, _, markup in overviews]
    cards.append('<h2 class="details-title" id="details">All the details</h2>')
    cards += [fold(s.key, s.title, s.chips, s.intro, s.body) for s in sections]
    nav = [
        (SUMMARY, "The experiment"),
        ("todo", "Before you analyse"),
        ("checked", "What was checked"),
    ]
    nav += [(f"action-{i}", f"{i}. {a.title}") for i, a in enumerate(found, 1)]
    nav += [(key, title) for key, title, _ in overviews]
    nav += [("details", "All the details")] + [(s.key, s.title) for s in sections]
    folder = inputs.manifest.experiment_root.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    header = (
        f"Experiment folder {folder}: what preprocessing recorded, what was checked and what "
        "to inspect before analysis.",
        f"A snapshot of the run of {inputs.manifest.written_at}, written by "
        f"{inputs.written_by}. Your images were read, not changed. This page makes no network "
        "request. The record it describes is named under Provenance and files.",
    )
    sha = inputs.manifest_sha256
    if shown == "all":
        island = json_island({"names": figures.names, "figures": figures.specs})
        return page_html(TITLE, header, nav, cards, (island, plotly_js()), sha)
    if shown == "no figures":
        note = card(
            "figures-left-out",
            "Figures left out",
            ("partial",),
            "The page would pass its size limit.",
            '<p class="note">The figures were left out: with them the page would pass '
            f"{MAX_PAGE_BYTES // 1024**2} MB. Their values are in the output files.</p>",
        )
        return page_html(TITLE, header, nav, [*cards[:3], note, *cards[3:]], ("", ""), sha)
    note = card(
        "too-large",
        "Details left out",
        ("partial",),
        "The page would pass its size limit.",
        '<p class="note">Only the summary is shown: the sections would pass '
        f"{MAX_PAGE_BYTES // 1024**2} MB. Every value is in the output files.</p>",
    )
    first = [
        cards[0],
        todo_card(found, False, gap),
        _checked_card(inputs, sections, found, findings, False),
    ]
    return page_html(TITLE, header, nav[:3], [*first, note], ("", ""), sha)


def failure_page(manifest_sha256: str | None, problem: str) -> str:
    """Return the short page written when the full page cannot be built (design section 9).

    ``problem`` is plain text without any path (the caller scrubs it).
    """
    reference = (
        f"It belongs to the run whose run manifest SHA-256 is {manifest_sha256}."
        if manifest_sha256
        else "No completed run could be verified."
    )
    body = (
        f'<p>{esc(problem)}</p><p class="note">{esc(reference)} The scientific outputs are '
        "the manifest and the files it names; this page is only a reading aid. Run "
        "preprocessing or the mask step again to write the full page.</p>"
    )
    cards = [card("problem", "The report could not be written", ("problem",), problem, body)]
    header = ("The full report is not available.", "")
    return page_html(TITLE, header, [], cards, ("", ""), manifest_sha256)


__all__ = [
    "MAX_PAGE_BYTES",
    "NOTEBOOK_BYTES",
    "REPORT_HTML_FILENAME",
    "failure_page",
    "only_findings",
    "plotly_js",
    "render_report",
]
