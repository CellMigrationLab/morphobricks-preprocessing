"""The preprocessing report as one HTML page (``docs/developer/design/html-report.md``).

:func:`render_page` turns one :class:`.report_page_model.PageInputs` into ``report.html``: "At
a glance", then the sections in the design's reading order, the figures' specifications and the
plotly.js bundle MorphoCoverage vendors (``report_assets/``), all inside the page.
:func:`failure_page` is the short page written when the full one cannot be built. Pure apart
from reading the bundle once; the page holds no clock, worker count, duration or absolute path.
"""

from __future__ import annotations

import base64
from collections.abc import Sequence
from functools import cache
from pathlib import Path

from .discovery_report import REPORT_HTML_FILENAME
from .report_kit import card, chip, esc, json_island, page_html
from .report_page_design import comparison_text
from .report_page_model import PageInputs, Vignettes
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

ASSET = Path(__file__).with_name("report_assets") / "plotly-cartesian.min.js"
MAX_PAGE_BYTES = 8 * 1024 * 1024
"""The page's size at most (design section 7); past it, the figures are left out and it says so."""
TITLE = "MorphoBricks preprocessing report"


@cache
def plotly_js() -> str:
    """Return the vendored plotly.js bundle as text for a ``<script>`` element."""
    return ASSET.read_text(encoding="utf-8").replace("</script", "<\\/script")


def vignettes_html(vignettes: Vignettes) -> str:
    """Return the vignettes' block: counts, the previews, and why any is not shown."""
    if not vignettes.selected:
        return ""
    head = (
        f'<h3>Vignettes</h3><p class="note">{vignettes.selected} selected, {vignettes.shown} '
        f"shown, {vignettes.omitted} left out by the limits, {vignettes.refused} not shown "
        f"(see why). {esc(vignettes.limits)} Selected examples: not representative, and not the "
        "cause of a warning.</p>"
    )
    figures, missing = [], []
    for item in vignettes.items:
        if item.png is None:
            missing.append(f"<li>{esc(item.path)}: {esc(item.reason)}</li>")
            continue
        data = base64.b64encode(item.png).decode("ascii")
        text = f"{item.path}, {item.plane}, {', '.join(item.channels)}: {item.why}"
        figures.append(
            f'<figure><img src="data:image/png;base64,{data}" alt="{esc(text)}" '
            f'loading="lazy"><figcaption>{esc(item.path)}<br>{esc(item.plane)} · '
            f"{esc(', '.join(item.channels))}<br>{esc(item.why)}</figcaption></figure>"
        )
    body = head + (f'<div class="vignettes">{"".join(figures)}</div>' if figures else "")
    if missing:
        body += f'<ul class="checked">{"".join(missing)}</ul>'
    return body


def _glance(sections: Sequence[Section], comparison: str) -> str:
    """Return the "At a glance" card: ``comparison``, then each section's chips and headline."""
    rows = []
    for section in sections:
        if not section.headline:
            continue
        marks = " ".join(chip(kind) for kind in section.chips) or (
            '<span class="note">descriptive</span>'
        )
        rows.append(
            f'<a class="glance-row" href="#{section.key}"><span class="q">{esc(section.title)}'
            f'<br>{marks}</span><span class="a">{esc(section.headline)}</span></a>'
        )
    return (
        '<section class="card" id="glance"><h2>At a glance</h2><p class="key">Two kinds of '
        "chip: what was found (no warnings, please check, problem) and how much could be "
        "checked (format checked, partly checked, not assessed). Green only when every check could be made "
        "and found nothing.</p><p><strong>Can conditions be compared?</strong> "
        f"{esc(comparison)}</p>{''.join(rows)}</section>"
    )


def render_page(inputs: PageInputs, outputs: Sequence[str]) -> str:
    """Return the report page of ``inputs``; ``outputs`` are the output folder's file names."""
    names = sorted(f.relative_path for f in inputs.manifest.files)
    figures = Figures(names, PAGE_POINTS, [])
    sections = [
        data_section(inputs),
        identity_section(inputs),
        repeats_section(inputs, figures),
        images_section(inputs, vignettes_html(inputs.vignettes)),
        qc_section(inputs, figures),
        masks_section(inputs),
        conditions_section(inputs, figures),
        limits_section(),
        provenance_section(inputs, outputs),
    ]
    cards = [_glance(sections, comparison_text(inputs))]
    cards += [card(s.key, s.title, s.chips, s.intro, s.body) for s in sections]
    nav = [("glance", "At a glance")] + [(s.key, s.title) for s in sections]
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
        page = page_html(TITLE, header, nav, [cards[0], note, *cards[1:]], ("", ""), sha)
    if len(page.encode("utf-8")) > MAX_PAGE_BYTES:  # still too large: the summary only
        note = card(
            "too-large",
            "Details left out",
            ("partial",),
            "The page would pass its size limit.",
            '<p class="note">Only the summary is shown: the sections would pass '
            f"{MAX_PAGE_BYTES // 1024**2} MB. Every value is in the output files.</p>",
        )
        page = page_html(TITLE, header, nav[:1], [cards[0], note], ("", ""), sha)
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
    "vignettes_html",
]
