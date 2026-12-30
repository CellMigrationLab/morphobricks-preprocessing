"""The HTML report's generic pieces (``docs/developer/design/html-report.md`` sections 3 and 8).

Adapted from MorphoCoverage ``8019a9ca3560b205012bf63bd69a80ba2e32f32d`` (MIT,
CellMigrationLab), with its markup and class names, so the two reports look and behave alike:

- ``chip`` and ``help_icon``: ``_html_render.chip`` and ``_html_cards.help_icon`` (a coloured
  chip with an icon and a word, never colour alone; a "?" that explains a title);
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

import html
import json
from collections.abc import Sequence

from ._report_text import texts
from .report_kit_save import SAVE_SCRIPT
from .report_kit_script import PLOTLY_SCRIPT, SCRIPT
from .report_kit_style import CSS

say = texts("common")

# The findings and coverage words of design section 3, with MorphoCoverage's chip kinds and
# markers (``_style.Status``).
CHIPS = {
    "ok": ("ok", "✅", say("no_warnings")),
    "check": ("caution", "⚠️", say("please_check")),
    "problem": ("problem", "❌", "Problem"),
    "format": ("na", "➖", say("fit_not_checked")),
    "partial": ("na", "➖", say("partly_checked")),
    "none": ("na", "➖", say("not_checked")),
    "na": ("na", "➖", say("not_applicable")),
    "look": ("na", "👁️", "Look"),
    "observe": ("caution", "👁️", say("look_here_first")),
    "know": ("na", "ℹ️", say("know")),
}
TABS_AT_MOST = 12
"""More entries than this: a list to search and pick from instead of tabs (MorphoCoverage's)."""
LONG_TABLE = 20
"""The most rows of a table that is not folded."""


LONG_TEXT = 24
"""Letters from which a cell needs a wide column."""
MAX_ROWS = 2000
"""The most rows a table of the page holds; a note says how many more are recorded elsewhere."""
MANIFEST_META = "morphobricks-run-manifest-sha256"
"""The name of the ``<meta>`` element naming the SHA-256 of the run manifest the page describes."""


def esc(text: object) -> str:
    """Return ``text`` escaped for HTML text and attributes."""
    return html.escape(str(text), quote=True)


def note_html(text: str) -> str:
    """Return a small paragraph that explains what is above or below it."""
    return f'<p class="note">{esc(text)}</p>'


def list_html(lines: Sequence[str], title: str = "", note: str = "", level: int = 3) -> str:
    """Return ``lines`` as a list under ``title``, then ``note``; empty without a line."""
    if not lines:
        return ""
    head = f"<h{level}>{esc(title)}</h{level}>" if title else ""
    items = "".join(f"<li>{esc(line)}</li>" for line in lines)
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


def answer_html(text: str) -> str:
    """Return the short answer a card starts with, as a sentence; empty without a text."""
    if not text:
        return ""
    end = "" if text.endswith((".", "?")) else "."
    return f'<p class="answer">{esc(text[0].upper() + text[1:] + end)}</p>'


def reading_html(how: str, assumes: str = "", more: str = "") -> str:
    """Return the fold at the end of a card: how to read it, and what its answer assumes.

    ``more`` is markup with the rest of the explanation. Empty without any of them.
    """
    said = (note_html(how) if how else "") + more + _assumes(assumes)
    title = say("how_to_read")[bool(assumes)]
    return folded(title, said) if said else ""


def folded(summary: str, markup: str) -> str:
    """Return ``markup`` folded under the line ``summary``."""
    return f"<details><summary>{esc(summary)}</summary>{markup}</details>"


def chip(kind: str) -> str:
    """Return the chip of one of :data:`CHIPS`: its marker and word."""
    style, marker, word = CHIPS[kind]
    return f'<span class="chip {style}"><span aria-hidden="true">{marker}</span> {word}</span>'


def help_icon(text: str) -> str:
    """Return a "?" beside a title that shows ``text`` on hover, focus or a tap."""
    words = esc(text)
    return (
        f'<span class="help" tabindex="0" role="note" aria-label="{words}" '
        f'data-help="{words}">?</span>'
    )


def json_island(data: object) -> str:
    """Return ``data`` as JSON safe inside ``<script type="application/json">``.

    ``<``, ``>`` and ``&`` are written as JSON escapes, so no name can end the element; keys
    are sorted, so the same data gives the same bytes.
    """
    text = json.dumps(data, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def tabs_html(name: str, items: Sequence[tuple[str, str]], label: str) -> str:
    """Return tabs called ``name`` (an id prefix) from ``(title, markup)`` items.

    Above :data:`TABS_AT_MOST` items, a list to search and pick from. ``label`` names the
    list for a screen reader.
    """
    if len(items) > TABS_AT_MOST:
        return _picker(name, items, label)
    buttons = "".join(
        f'<button type="button" role="tab" id="{name}-tab-{i}" aria-controls="{name}-panel-{i}" '
        f'aria-selected="{str(i == 0).lower()}" tabindex="{0 if i == 0 else -1}">'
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


def _picker(name: str, items: Sequence[tuple[str, str]], label: str) -> str:
    """Return many items as a search box filtering a list, the picked item's panel shown."""
    options = "".join(
        f'<option value="{i}"{" selected" if i == 0 else ""}>{esc(text)}</option>'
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
) -> str:
    """Return a sortable table; past :data:`LONG_TABLE` rows, it is folded.

    The line to click names the rows and the columns, or is ``fold``: a table given one is
    always folded.

    ``rows`` hold plain values (escaped here). ``numeric`` are the columns aligned as numbers.
    ``total`` is the count of rows before a cap: when larger than ``len(rows)``, a note says
    how many are not shown and ``where`` they are recorded. Every table holds at most
    :data:`MAX_ROWS` rows, whatever the caller gives. ``key`` is its id, for a figure whose values
    it holds.
    """
    total = len(rows) if total is None else max(total, len(rows))
    rows = list(rows[:MAX_ROWS])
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


def card(key: str, title: str, chips: Sequence[str], intro: str, body: str) -> str:
    """Return one section's card: its title, chips and "?" help, then ``body`` (markup)."""
    marks = " ".join(chip(kind) for kind in chips)
    return (
        f'<section class="card" id="{esc(key)}"><h2>{esc(title)} {marks} {help_icon(intro)}'
        f"</h2>{body}</section>"
    )


def row_html(target: str, kind: str, markup: str) -> str:
    """Return one row of a list: a link to ``target``, or plain when that is not on the page."""
    if not target:
        return f'<div class="{kind}">{markup}</div>'
    return f'<a class="{kind}" href="#{esc(target)}">{markup}</a>'


def fold(key: str, title: str, chips: Sequence[str], body: str) -> str:
    """Return one section folded under its title: opened by a click, or by a link to it."""
    marks = " ".join(chip(kind) for kind in chips)
    return (
        f'<details class="card fold" id="{esc(key)}"><summary><h2>{esc(title)}</h2> {marks}'
        f"</summary>{body}</details>"
    )


def page_html(
    title: str,
    header: tuple[str, str],
    nav: Sequence[tuple[str, str]],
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
        f'<a href="#{esc(anchor)}"><span class="icon"></span><span>{esc(text)}</span></a>'
        for anchor, text in nav
    )
    island, plotly = figures
    scripts = f"<script>{SCRIPT}</script>"
    if island:
        scripts += (
            f'<script type="application/json" id="figure-data">{island}</script>'
            f"<script>{plotly}</script><script>{PLOTLY_SCRIPT}</script>"
        )
    scripts += f"<script>{SAVE_SCRIPT}</script>"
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
    "MANIFEST_META",
    "answer_html",
    "reading_html",
    "PENDING_MARK",
    "mark_pending",
    "CHIPS",
    "LONG_TABLE",
    "TABS_AT_MOST",
    "card",
    "chip",
    "esc",
    "fold",
    "folded",
    "row_html",
    "help_icon",
    "json_island",
    "legend_html",
    "list_html",
    "page_html",
    "table_html",
    "tabs_html",
]
