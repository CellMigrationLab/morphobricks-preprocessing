"""The HTML report's generic pieces (``docs/developer/design/html-report.md`` sections 3 and 8).

Adapted from MorphoCoverage ``8019a9ca3560b205012bf63bd69a80ba2e32f32d`` (MIT,
CellMigrationLab), with its markup and class names, so the two reports look and behave alike:

- ``chip``: ``_html_render.chip`` (a coloured chip with an icon and a word, never colour alone);
- ``tabs_html``: ``_html_tabs.tabs_html`` and its searchable picker above ``TABS_AT_MOST``
  entries; every panel is in the page, the script hides the others (readable without
  JavaScript);
- ``table_html``: the sortable tables and long tables of ``_html_render`` and ``_html_script``;
- ``json_island``: ``_html_data.json_island``;
- ``page_html``: the frame of ``_html_page.page_markup`` (sidebar, cards, footer, scripts),
  without its clock: the page's date is the run's.

Pure: no file is read or written. Every text passed in is escaped here.
"""

from __future__ import annotations

import base64
import gzip
import html
import json
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

from ._report_text import texts
from .report_kit_save import SAVE_SCRIPT
from .report_kit_script import PLOTLY_SCRIPT, SCRIPT, UNPACK_SCRIPT
from .report_kit_style import CSS

say = texts("common")

# The findings and coverage words of design section 3, with MorphoCoverage's chip kinds and
# markers (``_style.Status``).
CHIPS = {
    "ok": ("ok", "✅", say("nothing_found")),
    "look": ("na", "", say("nothing_found")),
    "know": ("na", "", say("to_know")),
    "check": ("caution", "⚠️", say("please_check")),
    "problem": ("problem", "❌", "Problem"),
    "partial": ("na", "➖", say("partly_checked")),
    "none": ("na", "➖", say("not_checked")),
}
TABS_AT_MOST = 12
"""More entries than this: a list to search and pick from instead of tabs (MorphoCoverage's)."""
LONG_TABLE = 20
"""The most rows of a table that is not folded."""


LONG_TEXT = 24
"""Letters from which a cell needs a wide column."""
MAX_ROWS = 2000
"""The most rows a table of the page holds; a note says how many more are recorded elsewhere."""
_ROWS = ContextVar("rows", default=MAX_ROWS)
MANIFEST_META = "morphobricks-run-manifest-sha256"
"""The name of the ``<meta>`` element naming the SHA-256 of the run manifest the page describes."""


@contextmanager
def shorter_tables(rows: int) -> Iterator[None]:
    """Give every table made inside at most ``rows`` rows: for a page that would be too large."""
    before = _ROWS.set(rows)
    try:
        yield
    finally:
        _ROWS.reset(before)


def esc(text: object) -> str:
    """Return ``text`` escaped for HTML text and attributes."""
    return html.escape(str(text), quote=True)


def note_html(text: str) -> str:
    """Return a small paragraph that explains what is above or below it."""
    return f'<p class="note">{esc(text)}</p>'


def marked(text: str) -> str:
    """Return a text for the page: escaped, a command between backticks in a box of its own."""
    return re.sub(r"`([^`]+)`", r'<code class="line">\1</code>', esc(text))


def answer_html(lines: Sequence[str]) -> str:
    """Return the answer of a section: a list with one fact in each line; empty without any.

    The lines are markup; one that is empty is left out.
    """
    items = "".join(f"<li>{line}</li>" for line in lines if line)
    return f'<ul class="answer">{items}</ul>' if items else ""


def list_html(lines: Sequence[str], title: str = "", note: str = "", level: int = 3) -> str:
    """Return ``lines`` as a list under ``title``, then ``note``; empty without a line."""
    if not lines:
        return ""
    head = f"<h{level}>{esc(title)}</h{level}>" if title else ""
    items = "".join(f"<li>{marked(line)}</li>" for line in lines)
    return f"{head}<ul>{items}</ul>" + (note_html(note) if note else "")


def legend_html(how: str, figure: str = "", assumes: str = "") -> str:
    """Return the panel "Legend" below a figure; empty without any text.

    ``how`` says how to read the figure and ``assumes`` what it assumes; ``figure`` is the text for
    a figure legend, its title between ``**``: the line to click names the figure by it.
    """
    title, said = "", ""
    if figure:
        _, title, rest = figure.split("**", 2)
        said = f"<h4>{say('for_figure')}</h4><p><strong>{esc(title)}</strong>{esc(rest)}</p>"
        title = f"<span>: {esc(title.rstrip('.'))}</span>"
    if how or assumes:
        read = (f"<p>{esc(how)}</p>" if how else "") + _assumes(assumes)
        said = f"<h4>{say('how_to_read')[0]}</h4>{read}{said}"
    head = f"<summary>{say('legend')}{title}</summary>"
    return f'<details class="legend">{head}{said}</details>' if said else ""


def _assumes(text: str) -> str:
    """Return the line on what an answer assumes; empty without one."""
    return f"<p><strong>{say('this_assumes')}</strong> {esc(text)}</p>" if text else ""


def folded(summary: str, markup: str) -> str:
    """Return ``markup`` folded under the line ``summary``."""
    return f"<details><summary>{esc(summary)}</summary>{markup}</details>"


def chip(kind: str) -> str:
    """Return the chip of one of :data:`CHIPS`: its marker and word."""
    style, marker, word = CHIPS[kind]
    return f'<span class="chip {style}"><span aria-hidden="true">{marker}</span> {word}</span>'


def json_island(data: object) -> str:
    """Return ``data`` as JSON safe inside ``<script type="application/json">``.

    ``<``, ``>`` and ``&`` are written as JSON escapes, so no name can end the element; keys
    are sorted, so the same data gives the same bytes.
    """
    text = json.dumps(data, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def tabs_html(
    name: str,
    items: Sequence[tuple[str, str]],
    label: str,
    warned: Sequence[str] = (),
    opened: str = "",
) -> str:
    """Return tabs called ``name`` (an id prefix) from ``(title, markup)`` items.

    Above :data:`TABS_AT_MOST` items, a list to search and pick from. ``label`` names the
    list for a screen reader. ``warned`` are the titles with a warning, the first one open
    unless ``opened`` names another.
    """
    titles = [text for text, _ in items]
    first = next((titles.index(text) for text in (opened, *warned) if text in titles), 0)
    marked = [f"{text} ⚠" if text in warned else text for text in titles]
    items = [(text, markup) for text, (_, markup) in zip(marked, items, strict=True)]
    if len(items) > TABS_AT_MOST:
        return _picker(name, items, label, first)
    buttons = "".join(
        f'<button type="button" role="tab" id="{name}-tab-{i}" aria-controls="{name}-panel-{i}" '
        f'aria-selected="{str(i == first).lower()}" tabindex="{0 if i == first else -1}">'
        f"{esc(text)}</button>"
        for i, (text, _) in enumerate(items)
    )
    panels = "".join(
        f'<div class="tab-panel" role="tabpanel" id="{name}-panel-{i}" '
        f'aria-labelledby="{name}-tab-{i}"><h4 class="panel-name">{esc(text)}</h4>{markup}</div>'
        for i, (text, markup) in enumerate(items)
    )
    return (
        f'<div class="feature-tabs"><div class="tabs" role="tablist" aria-label="{esc(label)}">'
        f"{buttons}</div>{panels}</div>"
    )


def _picker(name: str, items: Sequence[tuple[str, str]], label: str, first: int) -> str:
    """Return many items as a search box filtering a list, the picked item's panel shown."""
    options = "".join(
        f'<option value="{i}"{" selected" if i == first else ""}>{esc(text)}</option>'
        for i, (text, _) in enumerate(items)
    )
    panels = "".join(
        f'<div class="tab-panel" role="region" id="{name}-panel-{i}" aria-label="{esc(text)}">'
        f'<h4 class="panel-name">{esc(text)}</h4>{markup}</div>'
        for i, (text, markup) in enumerate(items)
    )
    find = say("find_one", n=len(items), lower=label.lower())
    return (
        f'<div class="feature-tabs picker"><div class="pick">'
        f'<input type="search" id="{name}-find" placeholder="{esc(find)}" '
        f'aria-label="{esc(find)}" autocomplete="off">'
        f'<select id="{name}-pick" size="8" aria-label="{esc(label)}">{options}</select>'
        f"</div>{panels}</div>"
    )


def table_html(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    *,
    numeric: Sequence[int] = (),
    total: int | None = None,
    where: str = "",
    fold: str = "",
    key: str = "",
    whole: bool = False,
) -> str:
    """Return a sortable table; past :data:`LONG_TABLE` rows, it is folded.

    The line to click names the rows and the columns, or is ``fold``: a table given one is
    always folded.

    ``rows`` hold plain values (escaped here). ``numeric`` are the columns aligned as numbers.
    ``total`` is the count of rows before a cap: when larger than ``len(rows)``, a note says
    how many are not shown and ``where`` they are recorded. Every table holds at most
    :data:`MAX_ROWS` rows (:func:`shorter_tables`: fewer), whatever the caller gives. ``key`` is its
    id, for a figure whose values it holds. ``whole`` is for the images a check names: such a
    table is not made shorter.
    """
    total = len(rows) if total is None else max(total, len(rows))
    rows = list(rows[: MAX_ROWS if whole else _ROWS.get()])
    where = where or say("output_folders_files")
    long = {i for row in rows for i, v in enumerate(row) if len(str(v)) > LONG_TEXT}
    kinds = [
        ' class="num"' if i in numeric else ' class="long"' if i in long else ""
        for i in range(len(headers))
    ]
    head = "".join(f"<th{kind}>{esc(h)}</th>" for kind, h in zip(kinds, headers, strict=True))
    body = "".join(
        "<tr>"
        + "".join(
            f"<td{kind}>{esc('none' if v == '' else v)}</td>"
            for kind, v in zip(kinds, row, strict=True)
        )
        + "</tr>"
        for row in rows
    )
    named = f' id="{esc(key)}"' if key else ""
    named += f' data-part="{len(rows)}"' if total > len(rows) else ""
    table = (
        f'<div class="table-wrap"><table class="sortable"{named}><thead><tr>{head}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )
    if fold or len(rows) > LONG_TABLE:
        columns = ", ".join(h for h in headers if h)
        table = folded(fold or say("long_table", n=len(rows), columns=columns), table)
    if total > len(rows):
        table += note_html(say("rows_shown_others", n=len(rows), total=total, where=where))
    return table


def card(key: str, title: str, chips: Sequence[str], body: str) -> str:
    """Return a card: its title and chips, then ``body`` (markup)."""
    marks = " ".join(chip(kind) for kind in chips)
    return f'<section class="card" id="{esc(key)}"><h2>{esc(title)} {marks}</h2>{body}</section>'


@lru_cache(maxsize=2)
def packed(name: str, text: str) -> str:
    """Return a part of the page that only its scripts read, compressed: gzip, then base64."""
    data = base64.b64encode(gzip.compress(text.encode("utf-8"), 9, mtime=0)).decode("ascii")
    return f'<script type="text/plain" id="{name}">{data}</script>'


def unpacked(page: str, name: str) -> str:
    """Return the text of a :func:`packed` part of ``page``."""
    data = page.split(f'<script type="text/plain" id="{name}">', 1)[1].split("</script>", 1)[0]
    return gzip.decompress(base64.b64decode(data)).decode("utf-8")


def page_html(
    title: str,
    header: tuple[str, str],
    nav: Sequence[tuple[str, str, str]],
    cards: Sequence[str],
    figures: tuple[str, str],
    manifest_sha256: str | None = None,
) -> str:
    """Return the page: head and style, sidebar, header, cards, then the scripts.

    ``header`` is the subtitle and the meta line (plain text); ``nav`` the ``(anchor,
    title)`` of each card; ``figures`` the figures' JSON island and the plotly.js bundle (both
    empty without figures). ``manifest_sha256``, when given, is named in a ``<meta>`` element
    (:data:`MANIFEST_META`), the one a test checks against the manifest's bytes.
    """
    subtitle, meta = header
    links = "".join(
        f'<a href="#{esc(anchor)}"><span class="icon">{icon}</span><span>{esc(text)}</span></a>'
        if anchor
        else f'<p class="group">{esc(text)}</p>'
        for anchor, icon, text in nav
    )
    island, plotly = figures
    scripts, save = f"<script>{SCRIPT}</script>", SAVE_SCRIPT
    if island:
        scripts += packed("figure-data", island) + packed("plotly-code", plotly)
        save = (
            f"{UNPACK_SCRIPT % json_island(say('needs_newer_browser'))}"
            f".then(function () {{{PLOTLY_SCRIPT}}}).finally(function () {{{SAVE_SCRIPT}}});"
        )
    scripts += f"<script>{save}</script>"
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        + (
            f'<meta name="{MANIFEST_META}" content="{esc(manifest_sha256)}">'
            if manifest_sha256
            else ""
        )
        + (
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body>"
            '<div class="layout"><nav class="toc" aria-label="Sections"><h2>Report'
            f'</h2>{links}</nav><main><header class="top">'
            f'<button type="button" class="theme-toggle">{say("light_dark")}'
            f'</button><h1>{esc(title)}</h1><p class="sub">{esc(subtitle)}</p>'
            f'<p class="meta">{esc(meta)}</p></header>'
        )
        + "".join(cards)
        + "</main></div>"
        + scripts
        + "</body></html>\n"
    )


PENDING_MARK = "<!-- morphobricks: mask validation in progress -->"
"""Marks a page whose mask section may no longer apply (:func:`mark_pending`)."""


def mark_pending(page: str) -> str:
    """Return ``page`` with a notice that mask validation started after it was written.

    The mask step marks the page before it writes any mask record, so a page left by an
    interrupted step never presents an earlier validation as current.
    """
    if PENDING_MARK in page or "<main>" not in page:
        return page
    notice = (
        f'{PENDING_MARK}<section class="card" role="alert">'
        f'<p class="status-line">{say("mask_validation_started_after")}</p>'
        "</section>"
    )
    return page.replace("<main>", "<main>" + notice, 1)


__all__ = [
    "answer_html",
    "MANIFEST_META",
    "PENDING_MARK",
    "mark_pending",
    "CHIPS",
    "LONG_TABLE",
    "TABS_AT_MOST",
    "card",
    "chip",
    "esc",
    "folded",
    "json_island",
    "legend_html",
    "list_html",
    "marked",
    "packed",
    "page_html",
    "table_html",
    "tabs_html",
    "unpacked",
]
