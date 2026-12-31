"""The preprocessing report as one HTML page (``docs/developer/design/html-report.md``).

:func:`render_report` turns one :class:`.report_page_model.PageInputs` into ``report.html``: the 18
questions of :data:`.report_page_sections.SECTIONS`, drawn by :mod:`.report_page_card`, the figures'
specifications and the plotly.js bundle MorphoCoverage vendors (``report_assets/``), all inside the
page. :func:`failure_page` is the short page written when the full one cannot be built. Pure apart
from reading the bundle once; the page holds no clock, worker count, duration or absolute path.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from ._report_text import texts
from .discovery_report import REPORT_HTML_FILENAME
from .image_checks import not_looked_for
from .report_findings import ReportFindings, findings_of
from .report_kit import card, esc, json_island, note_html, page_html
from .report_page_card import (
    files_section,
    first_part,
    nav_of,
    plain_section,
    section_html,
    unchecked_part,
)
from .report_page_front import unseen
from .report_page_illumination import has_light_pictures, without_light_pictures
from .report_page_model import LEFT_OUT, PageInputs
from .report_page_more import files_part
from .report_page_plots import PAGE_POINTS, Figures
from .report_page_sections import Row, drawn, rows_of, unchecked, words

say = texts("page")

ASSET = Path(__file__).with_name("report_assets") / "plotly-cartesian.min.js"
MAX_PAGE_BYTES = 8 * 1024 * 1024
"""The page's size at most (design section 7); past it, pictures, then the figures, are left out."""
NOTEBOOK_BYTES = 5_000_000
"""The size up to which the notebook shows the page: pictures are left out to stay within it,
unless the page is larger without any picture."""
NO_ROOM = say("no_room")
TITLE = say("title")
NO_CHECK = say("no_check")
NO_SIZE = "missing_pixel_size"
"""The finding that is also something not known: whether the images show the same area."""


@dataclass(frozen=True)
class Report:
    """The page, and what is recorded beside it: the findings of its cards."""

    page: str
    findings: ReportFindings


def _compares(inputs: PageInputs) -> bool:
    """Return True when the run holds conditions to compare."""
    return len({f.labels[0] for f in inputs.manifest.files}) > 1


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


LARGE = f'<p class="note" id="page-large">{say("too_large_for_notebook")}</p>'
"""Said on a page over :data:`NOTEBOOK_BYTES`."""


def _left_out(inputs: PageInputs) -> str:
    """Return how many planned pictures the page has no room for; empty without any."""
    count = sum(p.reason in (NO_ROOM, LEFT_OUT) for p in inputs.pictures.values())
    if not count:
        return ""
    were = "was" if count == 1 else "were"
    return (
        '<p class="note" id="pictures-left-out">'
        f"{say('pictures_left_out', count=count, n=len(inputs.pictures), were=were)}"
        "</p>"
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


def _recorded(inputs: PageInputs, rows: Sequence[Row]) -> ReportFindings:
    """Return what is recorded beside the page: its warnings, and what was not checked."""
    warned = sorted((pair for r in rows for pair in r.warned), key=lambda pair: pair[0])
    unread = [f"{words(section)['title']} {why}." for section, why in unchecked(list(rows))]
    sizes = [a for _, a in warned if a.about.code == NO_SIZE and not a.compare]
    unread += [f"{a.title}. {a.found}" for a in sizes]
    unread += [f"{NO_CHECK} {what}." for what in (not_looked_for(), *unseen(inputs))]
    return ReportFindings(findings_of(inputs, [a for _, a in warned]), tuple(unread))


def only_findings(inputs: PageInputs, outputs: Sequence[str]) -> Report:
    """Return the findings :func:`render_report` returns with the page; the page is empty."""
    return Report("", _recorded(inputs, rows_of(inputs)))


def _page(inputs: PageInputs, outputs: Sequence[str], shown: str, extra: str = "") -> Report:
    """Return the page with ``"all"`` of it, with ``"no figures"``, or its ``"summary"`` only."""
    rows = rows_of(inputs)
    names = sorted(f.relative_path for f in inputs.manifest.files)
    figures = Figures(names, PAGE_POINTS, [])
    page = _html(inputs, (rows, figures, outputs), shown, extra)
    return Report(page, _recorded(inputs, rows))


def _when(written_at: str) -> str:
    """Return a recorded time as a person writes it; as recorded when it is not a time."""
    try:
        return f"{datetime.fromisoformat(written_at).astimezone(UTC):%Y-%m-%d %H:%M} UTC"
    except ValueError:
        return written_at


def _header(inputs: PageInputs) -> list[str]:
    """Return the lines under the page's title."""
    folder = inputs.manifest.experiment_root.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    written_at = _when(inputs.manifest.written_at)
    return say("intro", folder=folder, written_at=written_at, written_by=inputs.written_by)


def _size_note(shown: str) -> str:
    """Return the card on what the page has no room for; ``shown`` as in :func:`_page`."""
    most = MAX_PAGE_BYTES // 1024**2
    if shown == "no figures":
        why = say("figures_left_out_why", max_page_bytes=most)
        return card("figures-left-out", say("figures_left_out"), ("partial",), note_html(why))
    why = say("details_left_out_why", max_page_bytes=most)
    return card("too-large", say("details_left_out"), ("partial",), note_html(why))


def _html(
    inputs: PageInputs,
    made: tuple[list[Row], Figures, Sequence[str]],
    shown: str,
    extra: str,
) -> str:
    """Return the HTML of :func:`_page`; ``made`` are its rows, its figures and the output files."""
    rows, figures, outputs = made
    found = [a for _, a in sorted((p for r in rows for p in (*r.warned, *r.noted)),
                                  key=lambda pair: pair[0])]  # fmt: skip
    summary, seen = shown == "summary", [r for r in rows if r.shown]
    first, every = first_part(rows, _compares(inputs), linked=not summary)
    left = unchecked_part(rows, (not_looked_for(), *unseen(inputs)), linked=not summary)
    sections = {
        "first": plain_section("first", first + _left_out(inputs) + extra, every),
        "unchecked": plain_section("unchecked", *left),
        "files": files_section(files_part(inputs, outputs)),
    }
    if summary:
        seen = [r for r in seen if r.section.key in ("first", "unchecked")]
    else:
        for row in drawn(rows, inputs, figures):
            if row.section.build:
                sections[row.section.key] = section_html(row, found)
    cards = [sections[r.section.key] for r in seen]
    island = ("", "")
    if shown == "all":
        plotly = ASSET.read_text(encoding="utf-8").replace("</script", "<\\/script")
        island = json_island({"names": figures.names, "figures": figures.specs}), plotly
    else:
        cards.insert(1 if summary else 2, _size_note(shown))
    return page_html(TITLE, _header(inputs), nav_of(seen), cards, island, inputs.manifest_sha256)


def failure_page(manifest_sha256: str | None, problem: str) -> str:
    """Return the short page written when the full page cannot be built (design section 9).

    ``problem`` is plain text without any path (the caller scrubs it).
    """
    reference = (
        say("failure_run", manifest_sha256=manifest_sha256)
        if manifest_sha256
        else say("failure_no_run")
    )
    body = (
        f'<p>{esc(problem)}</p><p class="note">'
        f"{say('failure_what_holds', reference=esc(reference))}</p>"
    )
    cards = [card("problem", say("failure_title"), ("problem",), body)]
    header = say("failure_chip")
    return page_html(TITLE, header, [], cards, ("", ""), manifest_sha256)


__all__ = [
    "MAX_PAGE_BYTES",
    "NOTEBOOK_BYTES",
    "REPORT_HTML_FILENAME",
    "failure_page",
    "only_findings",
    "render_report",
]
