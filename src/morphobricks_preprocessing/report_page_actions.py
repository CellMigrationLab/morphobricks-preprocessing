"""The report page's to-do list: what to look at before the analysis (design section 3b).

:func:`actions` turns the run's own findings into a few :class:`Action` cards: what was found,
what to do about it, and the plot or the pictures that show it. Findings with one cause share
one card. Nothing recorded is dropped: a warning without a card of its own gets a general one,
built from its own message and suggested action, and a section with a finding that no card
names is named too. No cause is stated as certain, no image is excluded and no setting is
changed here.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from morphobricks_normalization.issues import (
    IMAGE_INTENSITY_OUTLIER,
    REPEAT_INTENSITY_SHIFT,
    SATURATED_IMAGE,
)

from ._report_text import texts
from .axis_check import AXES_NOT_NAMED
from .channel_identity_text import finding_issues
from .image_type import RGB
from .intensity import SATURATED_SIGNAL, TISSUE_MOSTLY_LOST, IntensityReport
from .report_findings import is_to_solve
from .report_kit import chip, esc, list_html, note_html, row_html, table_html
from .report_page_causes import causes_first
from .report_page_cores import core_cards
from .report_page_depth import ends_card
from .report_page_design import (
    PAIR,
    UNPAIRED,
    control_card,
    gaps_by_channel,
    messages_html,
    named,
    repeats_by_condition,
    sort_issues,
)
from .report_page_film_checks import dark_points, odd_card, steady_card
from .report_page_films import unseen_films
from .report_page_findings import (
    AT_LEAST,
    AT_MOST,
    UNLIKE_OTHERS,
    SharedShift,
    StandOut,
    explained_by,
    other_differences,
    repeats_about,
    same_repeat,
    set_apart,
    shared_shifts,
    standing_out,
)
from .report_page_front import in_named_series, series_card
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_illumination import light_card
from .report_page_image_checks import twice_card, zero_card
from .report_page_imaging import background_card
from .report_page_marks import number
from .report_page_masks import mask_cards
from .report_page_model import ALL_IMAGES, NO_REPEATS, About, Action, PageInputs, scrub
from .report_page_objects import beside, object_counts, objects_card
from .report_page_outlines import alone_card, empty_times_card, spans
from .report_page_repeats import (
    MEDIAN,
    fold_text,
    limit_text,
    measure_name,
    measures_note,
    offset_note,
)
from .report_page_saturation import camera_card, saturation_card
from .report_page_sections import Section
from .report_page_shots import (
    PAIRS,
    SHIFTS,
    pair_shots,
    shift_shots,
    shown_condition,
    tissue_shots,
)
from .report_page_size import size_card, told_codes
from .report_page_summary import names_card
from .report_page_svg import STANDING_OUT, ranked_bars, ratio_text, repeat_strip
from .report_page_unread import LEFT_OUT_FILES, importance, issues_about, unread_card
from .report_page_volumes import stacks_cards
from .validation import plural

say = texts("actions")

ONE_TITLE = {TISSUE_MOSTLY_LOST: say("one_thin")}
"""The title of a check's card when it names one image, where it differs."""
MISSING_CHANNEL = "channel_missing_from_repeats"
SATURATED = {AT_MOST: say("many_saturated"), AT_LEAST: say("image_saturated")}
"""Why a ratio is only a limit."""
NAMED = 20
"""Images or folders named after one message at most."""


def _more_cells_brighter(inputs: PageInputs) -> bool:
    """Return True when more cells make an image brighter: not in colour, where a stain is dark."""
    return inputs.manifest.image_type != RGB


def _shift_action(
    inputs: PageInputs, intensity: IntensityReport, shift: SharedShift, index: int
) -> Action:
    """Return the card of a channel whose repeats differ the same way in every condition."""
    limit = intensity.settings.repeat_fold_limit
    low, high = (fold_text(c, limit) for c in shift.ends())
    size = f"{low}-fold" if low == high else say("fold", low=low, high=high)
    count = len(shift.comparisons)
    found = say(
        "shift_found",
        repeat=shift.repeat,
        count=count,
        size=size,
        statistic=measure_name(shift.statistic),
        intensity=offset_note(intensity),
    )
    identity = inputs.findings.identity
    same = [f for f in identity.findings if explained_by(f, [shift], inputs)] if identity else []
    if same:
        found += say("shift_identity", n=len(same))
    repeats = {inputs.repeat(c.condition, r) for c in shift.comparisons for r in c.values}
    if len(repeats) == 2:
        found += say("shift_two_repeats")
    steps = say("shift_steps", channel=shift.channel)
    body = repeat_strip(inputs, intensity, shift)
    if index < SHIFTS:
        shots = shift_shots(inputs, intensity, shift, index)
        items = [Shown(inputs.pictures.get(s.key), r, "", r == shift.repeat) for r, s in shots]
        if shown := gallery(items):
            condition = shown_condition(shift)
            total = len(next(c.values for c in shift.comparisons if c.condition == condition))
            part = (
                say("each_repeat")
                if len(shots) == total
                else say("some_repeats", n=len(shots), total=total)
            )
            title = f"{inputs.condition(condition)} in {part}"
            body += f"<h3>{esc(title)}</h3>{shown}"
            body += pictures_legend(title, items, say("shift_pictures"))
    title = say("shift_every_condition", channel=shift.channel, repeat=shift.repeat)
    if count < len({s.condition for s in intensity.summaries}):
        title += " compared"
    return Action(
        "check", title, found, steps, body, ("repeats", "identity" if same else "repeats"),
        say("shift_title", repeat=shift.repeat, channel=shift.channel),
        about=repeats_about(shift.comparisons),
    )  # fmt: skip


def _other_repeats(
    inputs: PageInputs, intensity: IntensityReport, shifts: Sequence[SharedShift]
) -> list[Action]:
    """Return the card of the named differences that no shared shift covers."""
    others = other_differences(intensity, shifts)
    if not others:
        return []
    limit = intensity.settings.repeat_fold_limit
    lines: dict[tuple[str, str], list] = {}
    for c in others:
        lines.setdefault((c.channel, c.statistic), []).append(c)
    items = []
    for (channel, statistic), found in sorted(lines.items()):
        ordered = sorted(found, key=lambda c: c.fold or 0.0)
        low, high = fold_text(ordered[0], limit), fold_text(ordered[-1], limit)
        size = low if low == high else f"{low} to {high}"
        where = named([inputs.condition(c.condition) for c in found])
        items.append(
            say(
                "repeats_line",
                channel=channel,
                statistic=measure_name(statistic),
                size=size,
                where=where,
            )
        )
    channels = sorted({c.channel for c in others})
    more = named(channels)
    return [
        Action(
            "check",
            **say("repeats", shifts="also " if shifts else "", more=more),
            found=say(
                "repeats_found",
                n=len(others),
                limit=limit_text(limit),
                intensity=offset_note(intensity),
            )
            + (
                say("more_cells")
                if _more_cells_brighter(inputs) and any(c.statistic == MEDIAN for c in others)
                else ""
            ),
            body=list_html(items),
            sections=("repeats",),
            about=repeats_about(others),
        )
    ]


def _pairs_html(inputs: PageInputs, intensity: IntensityReport, found: Sequence[StandOut]) -> str:
    """Return the first :data:`PAIRS` images, each beside a typical one of its repeat."""
    outliers, pairs, counts = {f.path for f in found}, [], object_counts(inputs)[0]
    items: list[Shown] = []
    each: list[str] = []
    alone = len(found) == 1  # no list below gives its folder, which --exclude needs
    for index, item in enumerate(found[:PAIRS]):
        shown_name = item.path if alone else item.path.rsplit("/", 1)[-1]
        this, typical = pair_shots(intensity, item, outliers, index)
        ratio = ratio_text(item) + ("" if item.ratio is None else say("the_others"))
        if item.bound and item.ratio and inputs.manifest.image_type != RGB:  # there: white glass
            ratio += f" ({SATURATED[item.bound]})"
        others = [c for c in item.channels if c != item.channel]
        s = item.summary
        names = (inputs.condition(s.condition), inputs.repeat(s.condition, s.biological_repeat))
        where = ", ".join(n for n in names if n not in (ALL_IMAGES, NO_REPEATS))
        text = f"{item.channel} {measure_name(item.statistic)}: {ratio}"
        text += f"; also {named(others)}" if others else ""
        same = [o.source_relative_path for o in same_repeat(intensity, s)]
        count = beside(inputs, counts, item.path, same)
        pair = [Shown(inputs.pictures.get(this.key), say("image"), item.channel, True)]
        if typical is not None:
            shown = inputs.pictures.get(typical.key)
            pair.append(Shown(shown, say("typical_one"), item.channel))
        items += pair
        if pair[0].picture is not None and pair[0].picture.low is not None:
            told = ", ".join(n for n in (where, item.channel) if n)
            low, high = number(pair[0].picture.low), number(pair[0].picture.high or 0.0)
            each.append(say("images_pair_one", i=len(each) + 1, what=told, low=low, high=high))
        pairs.append(
            f'<div class="pair"><p><strong>{esc(shown_name)}</strong><br>'
            f"{'<br>'.join(esc(line) for line in (where, text, count) if line)}</p>"
            f"{gallery(pair, 'two')}</div>"
        )
    how = say("images_pair", measures=measures_note(intensity))
    spans = say("images_pair_range", pairs="; ".join(each)) if each else ""
    legend = pictures_legend(say("images_pair_title"), items, how, spans=spans)
    return f'<div class="pairs">{"".join(pairs)}</div>{legend}'


def _images_text(inputs: PageInputs, intensity: IntensityReport, found: list[StandOut]) -> str:
    """Return how many images stand out, and in how many a saturated value hides how much."""
    unsure = sum(f.large is None for f in found)
    without = sum(f.ratio is None for f in found)
    fold, hidden = intensity.limits.image_fold_limit, intensity.limits.saturated_image_fold_limit
    least = say("limit", fold=fold)
    if unsure and hidden < fold:
        least += say("limit_hidden", hidden=hidden)
    text = say("images_found", n=len(found), summaries=len(intensity.summaries), least=least)
    if unsure:
        where = "This" if len(found) == 1 else say("images_unsure", unsure=unsure)
        text += say("images_unsure_end", where=where)
    if without:
        text += say("images_no_ratio", without=without)
    if _more_cells_brighter(inputs) and any(f.statistic == MEDIAN for f in found):
        text += say("images_more_cells")
    return say("images_by_chance", found=text)


def _images_action(inputs: PageInputs, intensity: IntensityReport, found: list[StandOut]) -> Action:
    """Return the card of the images far from the others of their repeat."""
    shown = min(PAIRS, len(found))
    rows = [
        (
            i + 1,
            f.path,
            ", ".join(f.channels),
            f"{f.channel} {measure_name(f.statistic)}",
            ratio_text(f),
        )
        for i, f in enumerate(found)
    ]
    body = ranked_bars(inputs, intensity, found, shown) + _pairs_html(inputs, intensity, found)
    if len(found) > 1:
        fold = say("images_all", n=len(found))
        body += table_html(say("images_columns"), rows, numeric=(0,), fold=fold, key=STANDING_OUT)
    title = (
        say("images_title_some", shown=shown, n=len(found))
        if len(found) > shown
        else say("images_stand_out", n=len(found), shown=shown)
    )
    text = _images_text(inputs, intensity, found)
    pairs = [p for key, p in inputs.pictures.items() if key.startswith("image-")]
    look = say("images_compare")
    if pairs and not any(p.png for p in pairs):
        look = say("images_open")
    steps = say("images_steps", look=look)
    channels = tuple(c for f in found for c in f.channels)
    paths = tuple(f.path for f in found)
    pairs = tuple((path, "repeat") for path in paths)
    about = About(IMAGE_INTENSITY_OUTLIER, paths, channels, pairs=pairs)
    return Action("check", title, text, steps, body, ("images",), about=about)


def _identity_actions(inputs: PageInputs, shifts: Sequence[SharedShift]) -> list[Action]:
    """Return the card of the channel-identity findings that no shared shift explains."""
    identity = inputs.findings.identity
    if identity is None:
        return []
    left = [f for f in identity.findings if not explained_by(f, shifts, inputs)]
    if not left:
        return []
    swaps = any(f.code != UNLIKE_OTHERS for f in left)
    channels = sorted({f.channel for f in left})
    title = say("swapped_title") if swaps else say("unlike_title")
    return [
        Action(
            "check",
            **say("identity", n=len({f.unit for f in left})),
            title=f"{title}: {named(channels)}",
            body=messages_html(
                [i.message for i in finding_issues(left, identity.settings)], inputs.roots
            ),
            sections=("identity",),
            about=About(
                next((f.code for f in left if f.code != UNLIKE_OTHERS), UNLIKE_OTHERS),
                channels=tuple(channels),
                conditions=tuple(f.unit[0] for f in left),
            ),
        )
    ]


def _channels(inputs: PageInputs, codes: set[str]) -> list[Action]:
    """Return the card of the channels that some repeats lack."""
    gaps = gaps_by_channel(inputs, repeats_by_condition(inputs))
    if not gaps:
        return []
    channels = list(dict.fromkeys(channel for channel, *_ in gaps))
    title = say("missing_channel", channels=named(channels), n=len(channels))
    return [
        Action(
            "check" if MISSING_CHANNEL in codes else "know",
            title,
            " ".join(text for _, text, _ in gaps),
            say("missing_channel_steps"),
            sections=("data",),
            short=title,
            about=About(
                MISSING_CHANNEL,
                channels=tuple(channels),
                conditions=tuple(c for *_, conditions in gaps for c in conditions),
            ),
        )
    ]


ALIKE = (AXES_NOT_NAMED, "mask_outside_type_folder")
"""Warnings that cannot look like a difference between conditions: what was read is right."""


def _recorded_issues(inputs: PageInputs) -> list[dict[str, object]]:
    """Return every warning and error of the checks and of the run's report, each once."""
    found: dict[tuple, dict[str, object]] = {}
    issues: list[Mapping[str, object]] = []
    for report in (inputs.findings.intensity, inputs.findings.identity):
        for i in () if report is None else report.validation_issues():
            severity, paths = i.severity.value, list(i.paths)
            issues.append(
                {
                    "code": i.code, "severity": severity, "message": i.message, "paths": paths,
                    "action": i.action,
                }
            )  # fmt: skip
    for i in (*issues, *sort_issues((inputs.run_report or {}).get("issues", []))[0]):
        if i.get("severity") in ("warning", "error"):
            entry = {k: str(i.get(k) or "") for k in ("code", "severity", "message", "action")}
            paths = tuple(map(str, i.get("paths") or ()))
            found.setdefault((*entry.values(), paths), {**entry, "paths": paths})
    return list(found.values())


def _names(text: str, path: str) -> bool:
    """Return True when a message names this path, and not only a longer one."""
    return re.search(rf"(?<![\w./-]){re.escape(path)}(?![\w/-]|\.\w)", text) is not None


def _said(issue: Mapping, with_action: bool) -> str:
    """Return an issue's message with what it is about, and its action when asked."""
    paths = issue["paths"]
    text = str(issue["message"])
    if unsaid := [p for p in paths if not _names(text, p)]:
        text += f" ({'; '.join(unsaid[:NAMED])}"
        text += say("more", n=len(unsaid) - NAMED) if len(unsaid) > NAMED else ")"
    return f"{text} {issue['action']}".rstrip() if with_action else text


def _unpaired(inputs: PageInputs) -> tuple[str, str, str]:
    """Return the kind, title and advice for repeats that are not in every condition."""
    found = repeats_by_condition(inputs).values()
    if found and sum(map(len, found)) == len(set().union(*found)):
        title = say("one_condition_each")
        said = say("one_condition_each_note")
        return "know", title, said + PAIR
    title = say("not_in_every_condition")
    return "check", title, say("not_in_every_condition_note") + PAIR


def _tissue_html(inputs: PageInputs) -> str:
    """Return the pictures of the images with much less tissue, each beside a typical one."""
    items = [
        Shown(inputs.pictures.get(shot.key), what, say("colour"), what == say("image"))
        for what, shot in tissue_shots(inputs, inputs.findings.intensity)
    ]
    return gallery(items) + pictures_legend(say("one_thin"), items) + note_html(say("tissue_share"))


def _general(inputs: PageInputs, handled: set[str]) -> list[Action]:
    """Return a card per code for every recorded warning or error without one of its own."""
    found: dict[str, list[dict]] = {}
    for issue in _recorded_issues(inputs):
        if issue["code"] not in handled:
            found.setdefault(str(issue["code"]), []).append(issue)
    cards = []
    for code, issues in found.items():
        errors = sum(i["severity"] == "error" for i in issues)
        steps = list(dict.fromkeys(str(i["action"]) for i in issues if i["action"]))
        one = len(steps) == 1
        kind, title = importance(code, [p for i in issues for p in i["paths"]])
        title = ONE_TITLE.get(code, title) if len(issues) == 1 else title
        if code == UNPAIRED:
            kind, title, advice = _unpaired(inputs)
            steps, one = [advice], True
        counts = [(errors, "error"), (len(issues) - errors, "warning")]
        said = " and ".join(plural(n, word) for n, word in counts if n)
        pictures = _tissue_html(inputs) if code == TISSUE_MOSTLY_LOST else ""
        cards.append(
            Action(
                "problem" if errors else kind,
                title,
                say("of_this_kind", said=said) if len(issues) > 1 else "",
                (scrub(steps[0], inputs.roots),) if one else (say("read_messages"),),
                messages_html([_said(i, with_action=not one) for i in issues], inputs.roots)
                + pictures
                + note_html(say("in_tables", code=code)),
                ("data", "images", "identity"),
                compare=code not in ALIKE,
                about=issues_about(inputs, code, issues),
            )
        )
    return cards


def actions(inputs: PageInputs, sections: Sequence[Section]) -> list[Action]:
    """Return everything to look at before the analysis, problems first, a cause before the rest.

    ``sections`` are the page's sections: one that shows a finding which no card answers for
    gets a card pointing to it, so the list never says less than the page.
    """
    intensity, identity = inputs.findings.intensity, inputs.findings.identity
    recorded, _ = sort_issues((inputs.run_report or {}).get("issues", []))
    codes = {str(i.get("code", "")) for i in recorded}
    outlines = objects_card(inputs) + ends_card(inputs)
    # First of its kind: an image in two places, then what makes numbers or intensities wrong.
    found = twice_card(inputs) + [a for a in outlines if a.kind == "check"]
    found += odd_card(inputs) + background_card(inputs) + light_card(inputs)
    found += steady_card(inputs)
    found += alone_card(inputs) + empty_times_card(inputs) + core_cards(inputs)
    handled: set[str] = set()
    shifts: list[SharedShift] = []
    images: list[StandOut] = []
    if intensity is not None:
        shifts, images = shared_shifts(inputs, intensity), standing_out(intensity)
        found += [_shift_action(inputs, intensity, s, i) for i, s in enumerate(shifts)]
        moving = in_named_series(inputs)
        listed = [i for i in images if i.path in moving]
        unseen = named(unseen_films(inputs, dark_points(inputs)))
        found += series_card(listed, len(intensity.summaries), unseen)
        if images := [i for i in images if i.path not in moving]:
            found.append(_images_action(inputs, intensity, images))
        found += _other_repeats(inputs, intensity, shifts)
        handled |= {REPEAT_INTENSITY_SHIFT, IMAGE_INTENSITY_OUTLIER}
    found += _identity_actions(inputs, shifts)
    if identity is not None:
        handled |= {f.code for f in identity.findings}
    if saturated := saturation_card(inputs):
        found += saturated
        handled |= {SATURATED_IMAGE, SATURATED_SIGNAL}
    if unread := unread_card(inputs):
        found += unread
        handled.add(LEFT_OUT_FILES)
    found += camera_card(inputs) + zero_card(inputs) + size_card(inputs)
    stacks, stack_codes = stacks_cards(inputs)
    found += stacks
    handled |= told_codes(inputs) | stack_codes
    gaps = _channels(inputs, codes)
    handled |= {MISSING_CHANNEL} if gaps else set()
    found += _general(inputs, handled) + gaps + control_card(inputs) + names_card(inputs)
    found += [a for a in outlines if a.kind != "check"]
    found += mask_cards(inputs, set_apart(inputs))
    answered = {key for a in found for key in a.sections}
    for s in sections:
        # The first section holds the run's warnings, and each of them has a card of its own.
        if s.key not in {*answered, "data"} and {"check", "problem"} & set(s.chips):
            kind = "problem" if "problem" in s.chips else "check"
            steps = (say("open_section", title=s.title),)
            title, about = say("section_title", title=s.title), About(f"section_{s.key}")
            found.append(Action(kind, title, s.headline, steps, "", (s.key,), about=about))
    order = {"problem": 0, "observe": 1, "check": 2, "know": 3, "look": 4}
    return causes_first(sorted(found, key=lambda a: order[a.kind]))


def action_card(action: Action, index: int, found: Sequence[Action]) -> str:
    """Return the card of an action of ``found``, with links to those it may come from."""
    steps = "".join(f"<li>{esc(s)}</li>" for s in action.steps)
    links = "".join(
        f'<li><a href="#action-{i}">{i}. {esc(found[i - 1].title)}</a> ({esc(named(both))})</li>'
        for i, both in action.causes
    )
    cause = f"<p>{say('may_come_from')}</p><ul>{links}</ul>" if links else ""
    said = f"<p>{esc(action.found)}</p>" if action.found else ""
    return (
        f'<section class="card action" id="action-{index}"><p class="note">'
        f"{chip(action.kind)} {index} of {len(found)}</p><h2>{esc(action.title)}"
        f'</h2>{cause}{said}<div class="do"><h3>{say("what_do")}</h3><ol>{steps}</ol>'
        f"</div>{action.body}</section>"
    )


def _from(action: Action) -> str:
    """Return the places of the cards that ``action`` may come from, for its line in the list."""
    cards = named([str(i) for i, _ in action.causes])
    return f'<br><span class="note">{say("from", cards=cards)}</span>' if cards else ""


def todo_card(
    found: Sequence[Action], linked: bool = True, gap: str = "", compares: bool = False
) -> str:
    """Return the page's first card: the actions, each linking to its card when it is there.

    ``gap`` says what had no quality check (:func:`.report_page_front.quality_gap`): the title
    names it and it is said apart from the actions, which alone are counted, so that a short or
    empty list is not read as "all is well". With ``compares``, the run holds conditions to compare:
    the list says which cards to solve before that (:func:`.report_findings.is_to_solve`).
    """
    said = f"<p>{chip('none')} {esc(gap)}</p>" if gap else ""
    apart = say("what_not_checked") if gap else ""
    if not found:
        return (
            (f'<section class="card" id="todo"><h2>{say("before_you_analyse")}</h2>{said}<p>')
            + (say("nothing_else") if gap else say("nothing_flagged"))
            + (say("few_checks") if gap else "")
            + f" {say('see_below')}</p></section>"
        )
    rows = "".join(
        row_html(
            f"action-{i}" if linked else "",
            "todo-row",
            f"{chip(a.kind)}<span><strong>{i}. {esc(a.title)}</strong>{_from(a)}</span>",
        )
        for i, a in enumerate(found, 1)
    )
    if first := [i for i, a in enumerate(found, 1) if compares and is_to_solve(a)]:
        rows += f"<p>{esc(say('before_comparing', n=len(first), those=spans(first)))}</p>"
    count = plural(len(found), "thing")
    return (
        '<section class="card" id="todo"><h2>'
        f"{say('title', count=count, apart=apart)}</h2>{rows}{said}</section>"
    )


__all__ = ["Action", "action_card", "actions", "todo_card"]
