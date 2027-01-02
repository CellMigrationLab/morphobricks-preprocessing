"""The preprocessing report as one HTML page (``docs/developer/design/html-report.md``).

:func:`render_report` turns one :class:`.report_page_model.PageInputs` into ``report.html``: the 19
questions of :data:`.report_page_sections.SECTIONS`, drawn by :mod:`.report_page_card`, the figures'
specifications and the plotly.js bundle MorphoCoverage vendors (``report_assets/``), all inside the
page. :func:`failure_page` is the short page written when the full one cannot be built. Pure apart
from reading the bundle once; the page holds no clock, worker count, duration or absolute path.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from ._report_text import texts
from .discovery_report import REPORT_HTML_FILENAME
from .report_findings import ReportFindings, findings_of
from .report_kit import card, esc, json_island, note_html, page_html, shorter_tables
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
from .report_page_room import STEPS, fewer, lighter, text_bytes
from .report_page_sections import Row, drawn, rows_of, unchecked, words

say = texts("page")

ASSET = Path(__file__).with_name("report_assets") / "plotly-cartesian.min.js"
MAX_PAGE_BYTES = 8 * 1024 * 1024
"""The page's size at most (design section 7); past it, pictures, then the plots, are left out."""
PICTURE_ROOM = 1_000_000
"""Without this much room beside its text, a page has shorter tables and plots before any other."""
SHORT_ROWS, SHORT_POINTS = 50, 300
"""The rows of a table and the points of a plot of such a page, at most."""
NOTEBOOK_BYTES = 5_000_000
"""The size up to which the notebook shows the page, or its copy with smaller pictures."""
TITLE = say("title")
NO_CHECK = say("no_check")
NO_SIZE = "missing_pixel_size"
"""The finding that is also something not known: whether the images show the same area."""


@dataclass(frozen=True)
class Report:
    """The page, and what is recorded beside it: the findings of its cards."""

    page: str
    findings: ReportFindings
    lacking: bool = False
    """Whether the plots of the repeats lack conditions."""


def _too_large(page: str) -> int:
    """Return the bytes of ``page`` over its limit (0 or below: it fits)."""
    return len(page.encode("utf-8")) - MAX_PAGE_BYTES


def _left_out(inputs: PageInputs) -> str:
    """Return how many planned pictures the page has no room for; empty without any."""
    count = sum(p.reason == LEFT_OUT for p in inputs.pictures.values())
    if not count:
        return ""
    return (
        '<p class="note" id="pictures-left-out">'
        f"{say('pictures_left_out', count=count, n=len(inputs.pictures))}"
        "</p>"
    )


def _with_room(
    inputs: PageInputs, report: Report, made: Callable[[PageInputs], Report], every: bool
) -> Report:
    """Return the ``report``, ``made`` of ``inputs``, its pictures made smaller, then fewer, to fit.

    The first picture of each figure stays, unless ``every`` one may go.
    """
    changes = [partial(lighter, step=step) for step in STEPS]
    changes += [partial(fewer, every=False)] + [partial(fewer, every=True)] * every
    for change in changes:
        while (excess := _too_large(report.page)) > 0:
            pictures = change(inputs.pictures, excess)
            if pictures == inputs.pictures:
                break
            kept = inputs.kept  # no picture changes what was found
            inputs = replace(inputs, pictures=pictures)
            inputs.kept.update(kept)
            report = made(inputs)
    if _too_large(report.page) > 0 and has_light_pictures(inputs):
        report = made(without_light_pictures(inputs))  # the last to go
    return report


def _room(report: Report) -> int:
    """Return the bytes for more conditions in the plots of the repeats; 0 when none lacks.

    What the text leaves beside the pictures (:data:`PICTURE_ROOM` twice at most: they can be made
    smaller); a page that the notebook can show stays so.
    """
    text = text_bytes(report.page)
    pictures = len(report.page.encode("utf-8")) - text
    small, most = NOTEBOOK_BYTES - PICTURE_ROOM, MAX_PAGE_BYTES - min(pictures, 2 * PICTURE_ROOM)
    return max(0, (small if text < small else most) - text) if report.lacking else 0


def render_report(inputs: PageInputs, outputs: Sequence[str]) -> Report:
    """Return the page of ``inputs`` and its findings; ``outputs`` are the output files' names.

    :data:`MAX_PAGE_BYTES` holds. Over it, the pictures are made smaller, then left out but for
    the first of each figure, then the plots are left out, then all pictures, then the sections.
    A page whose text leaves no room (:data:`PICTURE_ROOM`) for them, or for more conditions in the
    plots of the repeats, has ``"fewer rows"`` in its tables before that; where that is not enough
    it is ``"short"``: each repeat of a large plot is a summary too. The plots of the repeats then
    take the room that is left (:func:`_room`). The notebook has its own limit
    (:func:`.report_page_room.in_notebook`).
    """
    for first in ("all", "fewer rows", "short"):
        report = _page(inputs, outputs, first)
        room = _room(report)
        fits = text_bytes(report.page) <= MAX_PAGE_BYTES - PICTURE_ROOM
        if fits and (first != "all" or not report.lacking or room >= PICTURE_ROOM):
            break
    report = _page(inputs, outputs, first, room) if room else report
    for shown in (first, "no figures"):
        report = report if shown != "no figures" else _page(inputs, outputs, shown)
        report = _with_room(
            inputs,
            report,
            lambda given, part=shown: _page(given, outputs, part, room),
            shown == "no figures",
        )
        if _too_large(report.page) <= 0:
            return report
    return _page(inputs, outputs, "summary")


def _recorded(inputs: PageInputs, rows: Sequence[Row]) -> ReportFindings:
    """Return what is recorded beside the page: all its findings, and what was not checked.

    First those to solve before conditions are compared: the warnings that ``compare``.
    """
    warned, noted = (
        [a for _, a in sorted((p for r in rows for p in getattr(r, kind)), key=lambda p: p[0])]
        for kind in ("warned", "noted")
    )
    unread = [f"{words(section)['title']} {why}" for section, why in unchecked(list(rows))]
    sizes = [a for a in warned if a.about.code == NO_SIZE and not a.compare]
    unread += [f"{a.title}. {a.found}" for a in sizes]
    unread += [f"{NO_CHECK} {what}." for what in unseen(inputs)]
    first = [a for a in warned if a.compare]
    others = [*(a for a in warned if not a.compare), *noted]
    return ReportFindings(findings_of(inputs, first), tuple(unread), findings_of(inputs, others))


def only_findings(inputs: PageInputs, outputs: Sequence[str]) -> Report:
    """Return the findings :func:`render_report` returns with the page; the page is empty."""
    return Report("", _recorded(inputs, rows_of(inputs)))


def _page(inputs: PageInputs, outputs: Sequence[str], shown: str, room: int = 0) -> Report:
    """Return the page with ``shown``: ``"all"``, or less (:func:`render_report`), or a summary."""
    if shown != "all":
        with shorter_tables(SHORT_ROWS):
            return _made(inputs, outputs, shown, room)
    return _made(inputs, outputs, shown, room)


def _made(inputs: PageInputs, outputs: Sequence[str], shown: str, room: int) -> Report:
    rows = rows_of(inputs)
    names = sorted(f.relative_path for f in inputs.manifest.files)
    figures = Figures(names, PAGE_POINTS, [], room=room)
    figures.most = SHORT_POINTS if shown == "short" else figures.most
    page = _html(inputs, (rows, figures, outputs), shown)
    return Report(page, _recorded(inputs, rows), figures.lacking)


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
) -> str:
    """Return the HTML of :func:`_page`; ``made`` are its rows, its figures and the output files."""
    rows, figures, outputs = made
    found = [a for _, a in sorted((p for r in rows for p in (*r.warned, *r.noted)),
                                  key=lambda pair: pair[0])]  # fmt: skip
    summary, seen = shown == "summary", [r for r in rows if r.shown]
    names = inputs.manifest.files
    compares = len({f.labels[0] for f in names}) > 1
    first, every = first_part(rows, compares, len(names), not summary, inputs)
    left = unchecked_part(rows, unseen(inputs), linked=not summary)
    sections = {
        "first": plain_section("first", first + _left_out(inputs), every),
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
    if shown in ("all", "fewer rows", "short"):
        data = json_island({"names": figures.names, "figures": figures.specs})
        island = data, ASSET.read_text(encoding="utf-8")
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
