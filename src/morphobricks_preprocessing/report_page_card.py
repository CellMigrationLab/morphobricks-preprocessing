"""How the report page draws a section, its first list, and what was not checked.

Every section of :data:`.report_page_sections.SECTIONS` is drawn by :func:`section_html`, in one
order: the question with its mark, its answer as a list, one figure with its legend, what to do,
what the answer assumes, then the details. :func:`first_part` and :func:`unchecked_part` are made
from the same rows, so that nothing is listed twice. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from ._report_text import texts
from .image_channels import EXCHANGED
from .report_kit import (
    CHIPS,
    answer_html,
    chip,
    esc,
    folded,
    list_html,
    marked,
    note_html,
    table_html,
)
from .report_page_actions import MISSING_CHANNEL
from .report_page_design import ONE_REPEAT
from .report_page_front import BLUR_IN_PART
from .report_page_model import Action, PageInputs, Part
from .report_page_more import LIMITS
from .report_page_scope import images_of, scope_of
from .report_page_sections import (
    IMAGES,
    MASKS,
    SECTIONS,
    Row,
    assumed,
    is_note,
    left_over,
    looked_for,
    not_assessed,
    says_gap,
    unchecked,
    unit_of,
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


def _looked_at(row: Row) -> str:
    """Return what was looked for and not found, in how many images; empty when nothing was."""
    if row.mark == "none":
        return ""
    cover, where = row.coverage, ""
    if row.part.clear:
        return _sentence(row.part.clear)
    if cover.partly:
        where = f" ({cover.where})" if cover.where else ""
    else:
        where = f" ({say('scope', done=cover.done, total=cover.total, unit=unit_of(row))})"
    return f"{say('nothing_in')} {looked_for(row)}{where}."


def answer_lines(row: Row) -> list[str]:
    """Return the answer, one fact in each line.

    First what one must know before the findings (:attr:`.Part.lead`); what was found, or looked for
    and not found; the facts; last what was not assessed.
    """
    cover = row.coverage
    lines = [*row.part.lead, *(_sentence(a.title) for _, a in row.warned[:LINES])]
    if (more := len(row.warned) - LINES) > 0:
        lines.append(say("more_findings", n=more))
    if cover is not None:
        lines += [cover.on] if row.warned else [_looked_at(row), cover.on]
    lines += [_sentence(fact) for fact in row.part.answer]
    return [line for line in (*lines, not_assessed(row, gap=True)) if line]


def _causes_html(warned: Sequence[Action], found: Sequence[Action]) -> str:
    """Return the links to the findings these may come from, each once; empty without any."""
    links = []
    for i in dict.fromkeys(i for action in warned for i, _ in action.causes):
        title, about = found[i - 1].title, found[i - 1].about
        n = len(set(about.images))
        told = n < 2 or f"{n:,} " in title or about.code.endswith("_twice")  # it counts the pairs
        said = title if told else say("cause", title=title, count=plural(n, "image"))
        links.append(f'<a href="#{_anchor(i)}">{esc(said)}</a>')
    return f'<p class="note">{esc(say("may_come_from"))} {"; ".join(links)}</p>' if links else ""


def _elsewhere_html(row: Row) -> str:
    """Return the links to the warnings of other sections that this answer rests on; maybe empty."""
    links = [f'<a href="#{_anchor(i)}">{esc(a.title)}</a>' for i, a in row.elsewhere]
    return f'<p class="note">{say("elsewhere")} {"; ".join(links)}</p>' if links else ""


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
    body = answer_html([esc(line) for line in answer_lines(row)])
    body += figure + _elsewhere_html(row) + _to_do(row, found)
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


def _beside(action: Action, inputs: PageInputs | None) -> str:
    """Return what stands beside a finding in the first list: where it is, and what may cause it."""
    causes = sorted(i for i, _ in action.causes)
    may = say("may_be_from", n=len(causes), numbers=" and ".join(map(str, causes)))
    where = scope_of(inputs, action) if inputs is not None else ""
    return "; ".join(t for t in (where, may if causes else "") if t)


def _unnamed(rows: Sequence[Row], images: int) -> str:
    """Return how many of the ``images`` a check of single images or of masks names."""
    named = {
        path
        for r in rows
        for _, a in r.warned
        if r.section.group in (IMAGES, MASKS) or a.about.code == EXCHANGED
        for path in a.about.images
    }
    said = say("named_images", n=len(named), images=plural(images, "image"))
    return esc(said["some" if 0 < len(named) < images else "all" if named else "none"])


def _not_assessed(rows: Sequence[Row], linked: bool) -> str:
    """Return what the sections of the page could not assess, and why; one line for one reason."""
    same: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        if r.shown and (left := left_over(r)):
            same[left].append(_link(r, linked))  # no capital: it may start with a channel (mCherry)
    items = "".join(f"<li>{' '.join(links)} – {esc(left)}.</li>" for left, links in same.items())
    return f"<strong>{say('not_in')}</strong><ul>{items}</ul>" if items else ""


def _leads(rows: Sequence[Row], linked: bool) -> str:
    """Return the notes to know before all that can be repaired: one repeat, a missing channel."""
    found = [(r.section.key, a.title) for code in LEADS for r in rows for _, a in r.noted
             if a.about.code == code]  # fmt: skip
    if not found:
        return ""
    titles = [f'<a href="#{key}">{esc(t)}</a>' if linked else esc(t) for key, t in found]
    return f"<strong>{say('note_first')}</strong> {'. '.join(titles)}."


def first_part(
    rows: Sequence[Row],
    compares: bool,
    images: int,
    linked: bool = True,
    inputs: PageInputs | None = None,
) -> tuple[str, str]:
    """Return the list of what to look at first, and the table of every finding, as markup.

    ``images`` is their number in the run. Without ``linked`` the page has no other section;
    without ``inputs`` no finding says where it is.
    """
    warned = sorted((pair for r in rows for pair in r.warned), key=lambda pair: pair[0])
    home = {i: r.section for r in rows for i, _ in (*r.warned, *r.noted)}
    lead = _leads(rows, linked)
    said = say("to_check", n=len(warned)) if warned else say("nothing_first")[bool(lead)]
    unread = any(r.mark in ("partial", "none") for r in rows)
    said += f" {say('only_checked')}" if not warned and unread else ""
    items = [
        (f'<li><a href="#{_anchor(i)}">{esc(a.title)}</a>' if linked else f"<li>{esc(a.title)}")
        + (f' <span class="note">({esc(more)})</span>' if (more := _beside(a, inputs)) else "")
        + "</li>"
        for i, a in warned[:LISTED]
    ]
    said += f"<ol>{''.join(items)}</ol>" if items else ""
    if (left := len(warned) - LISTED) > 0:
        said += note_html(say("more_lines", n=left))
    differs = sum(a.compare for _, a in warned)
    every = say("compare_all", n=len(warned))
    each = every if differs == len(warned) else say("compare_some", n=differs)
    compare = esc(say("compare", each=each)) if compares and differs else ""
    calm = [_link(r, linked, True) for r in rows if r.mark in ("ok", "look", "know")]
    nothing = f"<strong>{say('nothing_in')}</strong> {'; '.join(calm)}" if calm else ""
    left = _not_assessed(rows, linked)
    body = answer_html([lead, said, compare, _unnamed(rows, images), nothing, left])
    found = sorted((p for r in rows for p in (*r.warned, *r.noted)), key=lambda pair: pair[0])
    table = [
        (
            i,
            a.title + (f" ({say('note')})" if is_note(a) else ""),
            words(home[i])["title"],
            len(images_of(inputs, a.about) if inputs is not None else set(a.about.images)) or "-",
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
    """Return what no check looks for or can tell, and the questions without a section, as markup.

    A section of the page says itself what it could not assess, and what its checks never see: that
    is here only for a question without a section, or one with nothing assessed. Without
    ``linked`` the page has no section. ``unseen`` is what no check looks at in the images of
    this run in particular.
    """
    asked, same = dict(unchecked(list(rows))), defaultdict(list)
    for r in rows:
        if r.section in asked and not (linked and r.shown):
            same[asked[r.section]].append(esc(words(r.section)["title"]))
    items = [f"{' '.join(titles)} {esc(said)}" for said, titles in same.items()]
    absent = [words(r.section)["absent"] for r in rows if not (r.shown or r.coverage.total)]
    if absent:
        items.append(f"<strong>{say('absent')}:</strong> {esc(' '.join(absent))}")
    body = f"<ul>{''.join(f'<li>{item}</li>' for item in items)}</ul>" if items else ""
    told = {r.section.key for r in rows if linked and says_gap(r)}
    never = {r.section.key: words(r.section)["gap"] for r in rows if r.section.key == "channels"}
    never |= say("never_of")
    of_sections = [text for key, text in never.items() if key not in told]
    others = [what for what in unseen if "focus" not in told or what != BLUR_IN_PART]
    body += list_html([*say("never"), *of_sections, *others], say("never_title"))
    return body + list_html(LIMITS, say("limits")), ""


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
    body = answer_html([esc(line) for line in part.answer])
    return plain_section("files", body, part.details)


__all__ = [
    "answer_lines",
    "files_section",
    "first_part",
    "nav_of",
    "plain_section",
    "section_html",
    "unchecked_part",
]
