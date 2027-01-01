"""How the report page draws a section, its first list, and what was not checked.

Every section of :data:`.report_page_sections.SECTIONS` is drawn by :func:`section_html`, in one
order: the question with its mark, a short answer, one figure with its legend, what to do, what the
answer assumes, then the details. :func:`first_part` and :func:`unchecked_part` are made from the
same rows, so that nothing is listed twice. Pure.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Collection, Sequence

from ._report_text import texts
from .image_channels import EXCHANGED
from .report_kit import CHIPS, chip, esc, folded, list_html, marked, note_html, table_html
from .report_page_actions import MISSING_CHANNEL
from .report_page_design import ONE_REPEAT
from .report_page_model import Action, Part
from .report_page_more import LIMITS
from .report_page_sections import (
    IMAGES,
    MASKS,
    SECTIONS,
    Row,
    assumed,
    is_note,
    looked_for,
    unchecked,
    words,
)
from .validation import plural

say = texts("card")

LINES = 3
"""Lines of "What to do" at most."""
LEADS = (ONE_REPEAT, MISSING_CHANNEL)
"""Notes that stand before the first list, in this order."""
LISTED = 8
"""Findings in the first list at most."""


def _anchor(number: int) -> str:
    return f"finding-{number}"


def _sentence(text: str) -> str:
    return text + ("" if not text or text.endswith((".", "?", ":")) else ".")


def _inside(title: str, names: Collection[str]) -> str:
    """Return a title as it is written after another: a small letter, but for a name or "DNA"."""
    first = title.split(" ")[0]
    keep = first[1:] != first[1:].lower() or not first.isalpha()  # an abbreviation, or a file
    if keep or any(re.match(rf"{re.escape(name)}\b", title) for name in names if name):
        return title
    return title[:1].lower() + title[1:]


def _why(row: Row) -> str:
    """Return why not every image was looked at, to end a sentence with; never empty."""
    return "; ".join(why.rstrip(".") for why in row.coverage.why) or say("no_reason")


def _unit(row: Row) -> str:
    """Return what the check looks at, in the number of all of them."""
    return plural(row.coverage.total, row.coverage.unit).split(" ", 1)[-1]


def _looked_at(row: Row) -> str:
    """Return in how much of the run a question without a warning was looked at, and why not all."""
    cover, unit, told = row.coverage, _unit(row), words(row.section)
    if row.mark == "none":
        return say("none", why=_why(row))
    clear = say("clear", nothing_in=say("nothing_in"), what=looked_for(row))
    if row.part.clear:
        said = _sentence(row.part.clear)
    elif cover.partly and not cover.where:
        left = looked_for(row, made=False)
        said = say("nothing_but", clear=clear, left=left, why=_why(row))
        said = said if left else say("nothing_more", clear=clear, why=_why(row))
    elif cover.partly:
        said = say("clear_where", clear=clear, where=cover.where, why=_why(row))
    elif cover.done == cover.total:
        said = say("clear_all", clear=clear, total=cover.total, unit=unit)
    else:
        done, total = cover.done, cover.total
        said = say("clear_part", clear=clear, done=done, total=total, unit=unit, why=_why(row))
    return " ".join(text for text in (said, told.get("gap", "")) if text)


def _not_all(row: Row) -> str:
    """Return in how much of the run a question with a warning was looked at, and why not all."""
    cover, unit, why = row.coverage, _unit(row), _why(row)
    if cover.partly:
        return say("not_every", why=why)
    if not cover.done:
        return say("no_check_beside", why=why)
    return say("rest", done=cover.done, total=cover.total, unit=unit, why=why)


def answer_text(row: Row) -> str:
    """Return the short answer: what was found, in how much of the run, then the section's own."""
    cover, said = row.coverage, ""
    if row.warned:
        titles = [a.title.rstrip(".") for _, a in row.warned]
        small = [_inside(title, row.names) for title in titles[1:LINES]]
        more = len(titles) - LINES
        said = _sentence(titles[0])
        if len(titles) > 1:
            left = f" {say('more_findings', n=more)}" if more > 0 else ""
            said = say("several", n=len(titles), titles="; ".join([titles[0], *small])) + left
        if cover is not None and cover.done < cover.total:
            said += f" {_not_all(row)}"
    elif cover is not None:
        said = _looked_at(row)
    unmade = " ".join(cover.unmade) if cover is not None and (cover.done or cover.partly) else ""
    on = cover.on if cover is not None else ""
    return " ".join(text for text in (said, on, unmade, _sentence(row.part.answer)) if text)


def _causes_html(warned: Sequence[Action], found: Sequence[Action]) -> str:
    """Return the links to the findings these may come from, each once; empty without any."""
    causes: dict[int, dict[str, None]] = {}
    for i, names in (cause for action in warned for cause in action.causes):
        causes.setdefault(i, {}).update(dict.fromkeys(names))
    links = [
        f'<a href="#{_anchor(i)}">'
        + esc(say("cause", title=found[i - 1].title, names=", ".join(list(names)[:LINES])))
        + "</a>"
        for i, names in causes.items()
    ]
    return f'<p class="note">{esc(say("may_come_from"))} {"; ".join(links)}</p>' if links else ""


def _to_do(row: Row, found: Sequence[Action]) -> str:
    """Return what to do: the steps of one finding, or a line for each of the first ones."""
    if not row.warned:
        return ""
    if len(row.warned) == 1:
        number, action = row.warned[0]
        items = [f"<li>{marked(step)}</li>" for step in action.steps[:LINES]]
        body = f'<ul id="{_anchor(number)}">{"".join(items)}</ul>'
    else:
        items = [
            f'<li id="{_anchor(i)}"><strong>{esc(a.title)}.</strong> '
            f"{marked(next(iter(a.steps), ''))}</li>"
            for i, a in row.warned[:LINES]
        ]
        body = f"<ul>{''.join(items)}</ul>"
        if (left := len(row.warned) - LINES) > 0:
            body += note_html(say("more_findings", n=left))
    causes = _causes_html([a for _, a in row.warned], found)
    told = say("microscope")
    if lines := dict.fromkeys(told[a.about.code] for _, a in row.warned if a.about.code in told):
        first, *rest = lines
        joined = " ".join([first, *(line[0].upper() + line[1:] for line in rest)])
        body += f"<p><strong>{say('microscope_title')}</strong> {esc(joined)}</p>"
    return f'<div class="do"><h3>{say("what_to_do")}</h3>{causes}{body}</div>'


def _note_html(number: int, action: Action, found: Sequence[Action]) -> str:
    """Return a note in the details, with links to the findings it belongs to."""
    return _finding_html(number, action, False, False) + _causes_html([action], found)


def _finding_html(number: int, action: Action, told: bool, only: bool) -> str:
    """Return a finding in the details; ``told``: named above, ``only``: with its first steps."""
    steps = action.steps[LINES:] if only else action.steps[1:] if told else action.steps
    anchor = "" if told else f' id="{_anchor(number)}"'
    body = f"<h3{anchor}>{esc(action.title)}</h3>"
    body += f"<p>{esc(action.found)}</p>" if action.found else ""
    return body + list_html(steps, say("more_steps") if told else "", level=4) + action.body


def section_html(row: Row, found: Sequence[Action]) -> str:
    """Return one section of the page; ``found`` are all the page's findings, in their order."""
    part, texts_ = row.part, words(row.section)
    drawn = [a.figure for _, a in row.warned if a.figure]
    figure = "".join(drawn[:1]) or part.figure + part.legend
    aside = part.figure + part.legend if drawn else ""
    if row.section.short and not row.warned:  # nothing to see: the figure is in the details
        figure, aside = "", figure + aside
    details = "".join(
        _finding_html(i, a, at < LINES, len(row.warned) == 1)
        for at, (i, a) in enumerate(row.warned)
    )
    details += "".join(drawn[1:]) + aside
    if row.noted:
        details += f"<h3>{say('notes')}</h3>"
        details += "".join(_note_html(i, a, found) for i, a in row.noted)
    details += part.details
    body = f'<p class="answer">{esc(said)}</p>' if (said := answer_text(row)) else ""
    body += figure + _to_do(row, found)
    if assumes := assumed(row):
        body += f'<p class="assumes"><strong>{say("this_assumes")}</strong> {esc(assumes)}</p>'
    body += folded(say("details"), details) if details else ""
    mark = f" {chip(row.mark)}" if row.mark else ""
    head = f"<h2>{esc(texts_['title'])}{mark}</h2>"
    return f'<section class="card" id="{row.section.key}">{head}{body}</section>'


def _link(row: Row, linked: bool, found: bool = False) -> str:
    """Return a section's question, or with ``found`` what it looked for, with a link to it.

    One that is not on the page links to the list of what was not checked.
    """
    told = words(row.section)
    title = esc(looked_for(row) if found else told["title"])
    return (
        f'<a href="#{row.section.key if row.shown else "unchecked"}">{title}</a>'
        if linked
        else title
    )


def _count(action: Action) -> str:
    """Return the number of images a finding is about, unless its title says it or names them."""
    images = {path.rsplit("/", 1)[-1] for path in action.about.images}
    n = len(set(action.about.images))
    told = all(name in action.title for name in images) or re.search(rf"\b{n:,}\b", action.title)
    return "" if told or n < 2 or action.about.code.endswith("_twice") else say("images", n=n)


def _beside(action: Action) -> str:
    """Return what stands beside a finding in the first list: its images, and what may cause it."""
    causes = sorted(i for i, _ in action.causes)
    may = say("may_be_from", n=len(causes), numbers=" and ".join(map(str, causes)))
    return "; ".join(t for t in (_count(action), may if causes else "") if t)


def _unnamed(rows: Sequence[Row], images: int) -> str:
    """Return how many of the ``images`` a check of single images or of masks names."""
    named = {
        path
        for r in rows
        for _, a in r.warned
        if r.section.group in (IMAGES, MASKS) or a.about.code == EXCHANGED
        for path in a.about.images
    }
    warned = [a for r in rows for _, a in r.warned]
    said = say("named_images", n=len(named), images=plural(images, "image"))
    text = said["some" if 0 < len(named) < images else "all" if named else "none"]
    if images > 1 and any(not named.intersection(a.about.images) for a in warned):
        text += f" {say('whole_too')}"
    asked = [r for r in rows if r.section.group == IMAGES and r.coverage and r.coverage.total]
    if len(named) < images and 2 * sum(r.mark == "none" for r in asked) > len(asked):
        text += f" {say('most_unmade')}"
    return f"<p>{esc(text)}</p>"


def _leads(rows: Sequence[Row], linked: bool) -> str:
    """Return the notes to know before all that can be repaired: one repeat, a missing channel."""
    found = [(r.section.key, a.title) for code in LEADS for r in rows for _, a in r.noted
             if a.about.code == code]  # fmt: skip
    if not found:
        return ""
    titles = [f'<a href="#{key}">{esc(t)}</a>' if linked else esc(t) for key, t in found]
    return f"<p><strong>{say('note_first')}</strong> {'. '.join(titles)}.</p>"


def first_part(
    rows: Sequence[Row], compares: bool, images: int, linked: bool = True
) -> tuple[str, str]:
    """Return the list of what to look at first, and the table of every finding, as markup.

    ``images`` is their number in the run. Without ``linked`` the page has no other section.
    """
    warned = sorted((pair for r in rows for pair in r.warned), key=lambda pair: pair[0])
    home = {i: r.section for r in rows for i, _ in (*r.warned, *r.noted)}
    lead = _leads(rows, linked)
    said = say("to_check", n=len(warned)) if warned else say("nothing_first")[bool(lead)]
    unread = any(r.mark in ("partial", "none") for r in rows)
    said += f" {say('only_checked')}" if not warned and unread else ""
    body = f'{lead}<p class="answer">{said}</p>'
    items = [
        (f'<li><a href="#{_anchor(i)}">{esc(a.title)}</a>' if linked else f"<li>{esc(a.title)}")
        + (f' <span class="note">({esc(more)})</span>' if (more := _beside(a)) else "")
        + "</li>"
        for i, a in warned[:LISTED]
    ]
    body += f"<ol>{''.join(items)}</ol>" if items else ""
    if (left := len(warned) - LISTED) > 0:
        body += note_html(say("more_lines", n=left))
    differs = sum(a.compare for _, a in warned)
    every = say("compare_all", n=len(warned))
    each = every if differs == len(warned) else say("compare_some", n=differs)
    body += f"<p>{esc(say('compare', each=each))}</p>" if compares and differs else ""
    body += _unnamed(rows, images)
    lines = (
        (say("nothing_in"), True, [r for r in rows if r.mark in ("ok", "look")]),
        (say("not_in"), False, [r for r in rows if r.mark in ("partial", "none")]),
    )
    for said, found, those in lines:
        if those:
            links = "; ".join(_link(r, linked, found) for r in those)
            body += f"<p><strong>{said}</strong> {links}</p>"
    found = sorted((p for r in rows for p in (*r.warned, *r.noted)), key=lambda pair: pair[0])
    table = [
        (
            i,
            a.title + (f" ({say('note')})" if is_note(a) else ""),
            words(home[i])["title"],
            len(set(a.about.images)) or "-",
            say("yes_no")[a.compare],
        )
        for i, a in found
    ]
    details = table_html(say("table_columns"), table, numeric=(0, 3)) if table else ""
    return body, details + (
        note_html(say("notes_too")) if any(is_note(a) for _, a in found) else ""
    )


def unchecked_part(
    rows: Sequence[Row], unseen: Sequence[str], linked: bool = True
) -> tuple[str, str]:
    """Return the questions that have no section here, and what no check can tell, as markup.

    A section of the page says itself what it could not check. Without ``linked`` there is none, so
    that every question not looked at in every image is listed. ``unseen`` is what no
    check looks at in the images of this run in particular.
    """
    asked, same = dict(unchecked(list(rows))), defaultdict(list)
    for r in rows:
        if r.section in asked and not (linked and r.shown):
            cover, why = r.coverage, asked[r.section]
            said = say("not_every", why=why) if cover.partly else say("none", why=why)
            if cover.done:
                said = say("partly", done=cover.done, total=cover.total, unit=_unit(r), why=why)
            same[said].append(esc(words(r.section)["title"]))
    items = [f"<li>{' '.join(titles)} {esc(said)}</li>" for said, titles in same.items()]
    body = f"<ul>{''.join(items)}</ul>" if items else ""
    if not asked:
        body = f"<p>{say('all_done')}</p>"
    elif linked and any(r.shown and r.section in asked for r in rows):
        body += f"<p>{say('in_sections')}</p>"
    absent = [words(r.section)["absent"] for r in rows if not (r.shown or r.coverage.total)]
    if absent:
        body += f"<p><strong>{say('absent')}:</strong> {esc(' '.join(absent))}</p>"
    never = say("never", unseen="".join(f"; {what}" for what in unseen))
    body += f"<p><strong>{say('never_title')}</strong> {esc(never)}</p>"
    return body, list_html(LIMITS, say("limits"))


def nav_of(rows: Sequence[Row]) -> list[tuple[str, str, str]]:
    """Return the side menu: ``(anchor, mark, title)``, a group's line without an anchor."""
    found, group = [], ""
    names = texts("sections")("groups")  # empty for the first
    for r in rows:
        if r.section.group != group:
            group = r.section.group
            if names[group]:
                found.append(("", "", names[group]))
        icon = CHIPS[r.mark][1] if r.mark else ""
        found.append((r.section.key, icon, words(r.section)["title"]))
    return found


def plain_section(key: str, body: str, details: str = "") -> str:
    """Return a section without a mark, of markup made here."""
    title = words(next(s for s in SECTIONS if s.key == key))["title"]
    body += folded(say("details"), details) if details else ""
    return f'<section class="card" id="{key}"><h2>{esc(title)}</h2>{body}</section>'


def files_section(part: Part) -> str:
    """Return the last section."""
    body = f'<p class="answer">{esc(part.answer)}</p>' if part.answer else ""
    return plain_section("files", body, part.details)


__all__ = [
    "answer_text",
    "files_section",
    "first_part",
    "nav_of",
    "plain_section",
    "section_html",
    "unchecked_part",
]
