"""The preprocessing report as one HTML page (``docs/developer/design/html-report.md``).

:func:`render_page` turns one :class:`.report_page_model.PageInputs` into ``report.html``: what
to look at before the analysis, what was checked, a card per thing to look at, the overview
plots, then the sections in the design's reading order, folded, the figures' specifications and the
plotly.js bundle MorphoCoverage vendors (``report_assets/``), all inside the page.
:func:`failure_page` is the short page written when the full one cannot be built. Pure apart
from reading the bundle once; the page holds no clock, worker count, duration or absolute path.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache
from pathlib import Path

from .discovery_report import REPORT_HTML_FILENAME
from .report_kit import card, chip, esc, fold, json_island, page_html, row_html
from .report_page_actions import action_card, actions, picture_html, todo_card
from .report_page_design import comparison_text
from .report_page_findings import shared_shifts, standing_out
from .report_page_model import PageInputs
from .report_page_more import (
    conditions_section,
    limits_section,
    masks_section,
    provenance_section,
    qc_section,
)
from .report_page_plots import PAGE_POINTS
from .report_page_sections import (
    Figures,
    Section,
    data_section,
    identity_section,
    images_section,
    repeats_section,
)
from .report_page_shots import field_shots
from .report_page_svg import fold_map, image_map

ASSET = Path(__file__).with_name("report_assets") / "plotly-cartesian.min.js"
MAX_PAGE_BYTES = 8 * 1024 * 1024
"""The page's size at most (design section 7); past it, the figures are left out and it says so."""
TITLE = "MorphoBricks preprocessing report"


@cache
def plotly_js() -> str:
    """Return the vendored plotly.js bundle as text for a ``<script>`` element."""
    return ASSET.read_text(encoding="utf-8").replace("</script", "<\\/script")


def _checked_card(sections: Sequence[Section], comparison: str, linked: bool = True) -> str:
    """Return what was checked with nothing found, and what could not be checked.

    From each section's own chips: green only with complete coverage and nothing found.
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

    body = f"<p><strong>Can conditions be compared?</strong> {esc(comparison)}</p>"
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
    intensity = inputs.findings.intensity
    if intensity is not None and intensity.summaries:
        shifts = shared_shifts(inputs, intensity)
        if folds := fold_map(inputs, intensity):
            title = "How far do the repeats differ?"
            intro = "Each square compares the biological repeats of one condition in one channel."
            found.append(("repeat-map", title, _overview("repeat-map", title, intro, folds)))
        measured = {s.channel: s.statistic for s in reversed(shifts)}
        title = "Every image on one map"
        intro = (
            "One square per image, coloured against the middle image of its condition. A dim or "
            "bright repeat shows as a block, a single odd image as one square. Conditions are "
            "not compared with each other."
        )
        squares = image_map(inputs, intensity, measured, shifts[0].channel if shifts else None)
        found.append(("image-map", title, _overview("image-map", title, intro, squares)))
    if not shown:  # without masks to look at, one field per condition
        named = set() if intensity is None else {f.path for f in standing_out(intensity)}
        shots = field_shots(inputs, named)
        fields = "".join(
            picture_html(inputs.pictures.get(shot.key), condition, ", ".join(shot.channels))
            for condition, shot in shots
        )
        if fields:
            title = "One image per condition"
            count = len({f.labels[0] for f in inputs.manifest.files})
            intro = "One example of each condition, each with its own display range."
            if count > len(shots):
                intro += f" The first {len(shots)} of {count} conditions."
            body = f'<div class="pictures">{fields}</div>'
            found.append(("fields", title, _overview("fields", title, intro, body)))
    return found


def render_page(inputs: PageInputs, outputs: Sequence[str]) -> str:
    """Return the report page of ``inputs``; ``outputs`` are the output folder's file names."""
    names = sorted(f.relative_path for f in inputs.manifest.files)
    figures = Figures(names, PAGE_POINTS, [])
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
    found = actions(inputs, sections)
    overviews = _overviews(inputs, any(a.kind == "look" for a in found))
    cards = [todo_card(found), _checked_card(sections, comparison_text(inputs))]
    cards += [action_card(a, i, len(found)) for i, a in enumerate(found, 1)]
    cards += [markup for _, _, markup in overviews]
    cards.append('<h2 class="details-title" id="details">All the details</h2>')
    cards += [fold(s.key, s.title, s.chips, s.intro, s.body) for s in sections]
    nav = [("todo", "Before you analyse"), ("checked", "What was checked")]
    nav += [(f"action-{i}", f"{i}. {a.title}") for i, a in enumerate(found, 1)]
    nav += [(key, title) for key, title, _ in overviews]
    nav += [("details", "All the details")] + [(s.key, s.title) for s in sections]
    folder = inputs.manifest.experiment_root.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    header = (
        f"Experiment folder {folder}: what preprocessing recorded, what was checked and what "
        "to inspect before analysis.",
        f"A snapshot of the run of {inputs.manifest.written_at} (run manifest SHA-256 "
        f"{inputs.manifest_sha256}), written by {inputs.written_by}. Everything is inside "
        "this page; it makes no network request.",
    )
    island = json_island({"names": figures.names, "figures": figures.specs})
    sha = inputs.manifest_sha256
    page = page_html(TITLE, header, nav, cards, (island, plotly_js()), sha)
    if len(page.encode("utf-8")) > MAX_PAGE_BYTES:
        note = card(
            "figures-left-out",
            "Figures left out",
            ("partial",),
            "The page would pass its size limit.",
            '<p class="note">The figures were left out: with them the page would pass '
            f"{MAX_PAGE_BYTES // 1024**2} MB. Their values are in the output files.</p>",
        )
        page = page_html(TITLE, header, nav, [*cards[:2], note, *cards[2:]], ("", ""), sha)
    if len(page.encode("utf-8")) > MAX_PAGE_BYTES:  # still too large: the summary only
        note = card(
            "too-large",
            "Details left out",
            ("partial",),
            "The page would pass its size limit.",
            '<p class="note">Only the summary is shown: the sections would pass '
            f"{MAX_PAGE_BYTES // 1024**2} MB. Every value is in the output files.</p>",
        )
        first = [todo_card(found, False), _checked_card(sections, comparison_text(inputs), False)]
        page = page_html(TITLE, header, nav[:2], [*first, note], ("", ""), sha)
    return page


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
    "REPORT_HTML_FILENAME",
    "failure_page",
    "plotly_js",
    "render_page",
]
