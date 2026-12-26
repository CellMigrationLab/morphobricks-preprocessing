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
from collections.abc import Iterable, Mapping, Sequence

from morphobricks_normalization.issues import (
    IMAGE_INTENSITY_OUTLIER,
    REPEAT_INTENSITY_SHIFT,
    SATURATED_IMAGE,
)

from .axis_check import AXES_NOT_NAMED
from .channel_identity_text import finding_issues
from .image_type import RGB
from .intensity import SATURATED_SIGNAL, TISSUE_MOSTLY_LOST, IntensityReport
from .report_kit import chip, esc, row_html, table_html
from .report_page_cores import core_cards
from .report_page_depth import ends_card
from .report_page_design import (
    PAIR,
    UNPAIRED,
    control_card,
    gaps_by_channel,
    messages_html,
    named,
    picture_html,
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
    shared_shifts,
    standing_out,
)
from .report_page_front import in_named_series, series_card
from .report_page_illumination import light_card
from .report_page_image_checks import twice_card, zero_card
from .report_page_imaging import background_card
from .report_page_listed import LISTED_FOLD
from .report_page_masks import mask_cards
from .report_page_model import ALL_IMAGES, NO_REPEATS, About, Action, PageInputs, Picture, scrub
from .report_page_objects import beside, object_counts, objects_card
from .report_page_outlines import alone_card, empty_times_card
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
from .report_page_svg import number, ranked_bars, ratio_text, repeat_strip
from .report_page_unread import LEFT_OUT_FILES, importance, issues_about, unread_card
from .report_page_volumes import stacks_cards
from .validation import plural

MORE_CELLS = (
    " The middle brightness is that of whole images, so a repeat with more cells or fibres per "
    "image is brighter even when each is stained the same."
)
ONE_TITLE = {TISSUE_MOSTLY_LOST: "1 image with much less tissue than the others"}
"""The title of a check's card when it names one image, where it differs."""
MISSING_CHANNEL = "channel_missing_from_repeats"
SATURATED = {AT_MOST: "many of them are saturated", AT_LEAST: "this image is saturated"}
"""Why a ratio is only a limit."""
NAMED = 20
"""Images or folders named after one message at most."""


def _more_cells_brighter(inputs: PageInputs) -> bool:
    """Return True when more cells make an image brighter: not in colour, where a stain is dark."""
    return inputs.manifest.image_type != RGB


def _range(pictures: Iterable[Picture | None]) -> str:
    """Return the grey range pictures share, as text; empty without one."""
    for picture in pictures:
        if picture is not None and picture.low is not None and picture.high is not None:
            return f" ({number(picture.low)} to {number(picture.high)})"
    return ""


def _shift_action(
    inputs: PageInputs, intensity: IntensityReport, shift: SharedShift, index: int
) -> Action:
    """Return the card of a channel whose repeats differ the same way in every condition."""
    limit = intensity.settings.repeat_fold_limit
    low, high = (fold_text(c, limit) for c in shift.ends())
    size = f"{low}-fold" if low == high else f"{low} to {high}-fold"
    count = len(shift.comparisons)
    found = (
        f"{shift.repeat} is the dimmest repeat in each of the {count} conditions compared. The "
        f"brightest repeat is {size} brighter ({measure_name(shift.statistic)})."
        f"{offset_note(intensity)}"
    )
    identity = inputs.findings.identity
    same = [f for f in identity.findings if explained_by(f, [shift], inputs)] if identity else []
    if same:
        found += (
            f" {plural(len(same), 'warning')} of the channel-identity check "
            f"{'concerns' if len(same) == 1 else 'concern'} the same channel and repeat."
        )
    repeats = {inputs.repeat(c.condition, r) for c in shift.comparisons for r in c.values}
    if len(repeats) == 2:
        found += " With two repeats, nothing says which of them is the unusual one."
    steps = (
        f"Look up how {shift.channel} was stained and imaged in each repeat: staining batch, "
        "exposure, laser or lamp power.",
        "If that differed: for this channel, compare the conditions inside each repeat, then see "
        "whether the difference between them is the same in every repeat.",
        "If it did not differ, the samples themselves may differ. Keep the images and note the "
        "difference.",
    )
    body = repeat_strip(inputs, intensity, shift)
    if index < SHIFTS:
        shots = shift_shots(inputs, intensity, shift, index)
        pictures = [(repeat, inputs.pictures.get(shot.key)) for repeat, shot in shots]
        shown = "".join(picture_html(p, r, hot=r == shift.repeat) for r, p in pictures)
        if shown:
            condition = shown_condition(shift)
            total = len(next(c.values for c in shift.comparisons if c.condition == condition))
            part = "each repeat" if len(shots) == total else f"{len(shots)} of its {total} repeats"
            body += (
                f"<h3>{esc(inputs.condition(condition))} in {part}</h3><div class="
                f'"pictures">{shown}</div><p class="figure-legend">{esc(shift.channel)}, all '
                f"with one grey range{_range(p for _, p in pictures)}. For each repeat shown: "
                "the image nearest its middle value.</p>"
            )
    title = f"{shift.channel}: {shift.repeat} is the dimmest repeat in every condition"
    if count < len({s.condition for s in intensity.summaries}):
        title += " compared"
    return Action(
        "check", title, found, steps, body, ("repeats", "identity" if same else "repeats"),
        f"{shift.repeat} is the dimmest repeat in {shift.channel}",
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
        items.append(f"{channel}, {measure_name(statistic)}: {size}-fold in {where}")
    channels = sorted({c.channel for c in others})
    more = named(channels)
    return [
        Action(
            "check",
            f"Repeats {'also ' if shifts else ''}differ in {more}",
            f"{plural(len(others), 'difference')} of {limit_text(limit)}-fold or more between "
            f"the repeats of the same condition.{offset_note(intensity)}"
            + (
                MORE_CELLS
                if _more_cells_brighter(inputs) and any(c.statistic == MEDIAN for c in others)
                else ""
            ),
            (
                "See the map of repeats below: which channel, which condition?",
                "Look at the images of those repeats: fewer cells, a different focus or a "
                "different staining?",
                "If one repeat is faulty, leave it out. If not, keep it: repeats do vary.",
            ),
            "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>",
            ("repeats",),
            f"repeats {'also ' if shifts else ''}differ in {more}",
            about=repeats_about(others),
        )
    ]


def _pairs_html(inputs: PageInputs, intensity: IntensityReport, found: Sequence[StandOut]) -> str:
    """Return the first :data:`PAIRS` images, each beside a typical one of its repeat."""
    outliers, pairs, counts = {f.path for f in found}, [], object_counts(inputs)[0]
    alone = len(found) == 1  # no list below gives its folder, which --exclude needs
    for index, item in enumerate(found[:PAIRS]):
        shown_name = item.path if alone else item.path.rsplit("/", 1)[-1]
        this, typical = pair_shots(intensity, item, outliers, index)
        ratio = ratio_text(item) + ("" if item.ratio is None else " the others")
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
        pictures = picture_html(inputs.pictures.get(this.key), "this image", item.channel, True)
        if typical is not None:
            shown = inputs.pictures.get(typical.key)
            pictures += picture_html(shown, "a typical one", item.channel)
        pairs.append(
            f'<div class="pair"><p><strong>{esc(shown_name)}</strong><br>'
            f"{'<br>'.join(esc(line) for line in (where, text, count) if line)}</p><div class="
            f'"pictures two">{pictures}</div></div>'
        )
    return f'<div class="pairs">{"".join(pairs)}</div>'


def _strongly(count: int, strong: int) -> str:
    """Return in how many of ``count`` images the difference is large, as the start of a line."""
    if count == 1:
        return f"The difference is {'' if strong else 'not '}".rstrip()
    return f"{f'In {strong}' if strong else 'In none'} of them the difference is"


def _images_text(inputs: PageInputs, intensity: IntensityReport, found: list[StandOut]) -> str:
    """Return how many images stand out, and how many of them by 2-fold or more."""
    strong = sum(f.twofold is True for f in found)
    unsure = sum(f.twofold is None for f in found)
    without = sum(f.ratio is None for f in found)
    text = (
        f"{len(found)} of {plural(len(intensity.summaries), 'image')} "
        f"{'is' if len(found) == 1 else 'are'} far from the others of the same repeat "
        f"({LISTED_FOLD:g}-fold or more, and outside the usual spread of these). "
        f"{_strongly(len(found), strong)} {'certainly ' if unsure else ''}2-fold or more."
    )
    if unsure:
        where = "It" if len(found) == 1 else f"In {unsure} it"
        text += f" {where} can be: a value is the highest the files can hold."
    if without:
        text += f" {without} {'has' if without == 1 else 'have'} no ratio: a value is 0 or below."
    if _more_cells_brighter(inputs) and any(f.statistic == MEDIAN for f in found):
        text += (
            " The middle brightness is that of the whole image: an image with more cells or "
            "fibres is brighter even when each is stained the same."
        )
    return f"{text} Some images can stand out by chance when nothing is wrong."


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
    table = table_html(
        ("", "image", "channels", "differs most in", "of the others"), rows, numeric=(0,)
    )
    body = (
        f"{ranked_bars(inputs, intensity, found, shown)}{_pairs_html(inputs, intensity, found)}"
        '<p class="figure-legend">The two images of a pair have one grey range. '
        f"{esc(measures_note(intensity))}</p>"
    )
    if len(found) > 1:
        body += (
            f"<details><summary>All {len(found)} images, the strongest first</summary>"
            f"{table}</details>"
        )
    title = (
        f"Look at {shown} images first, of {len(found)} that stand out"
        if len(found) > shown
        else f"Look at {plural(len(found), 'image')} that {'stands' if shown == 1 else 'stand'} out"
    )
    text = _images_text(inputs, intensity, found)
    pairs = [p for key, p in inputs.pictures.items() if key.startswith("image-")]
    look = "Compare the pairs below"
    if pairs and not any(p.png for p in pairs):
        look = "Open these images and a few others of their repeat (no picture could be shown)"
    steps = (
        f"{look}: out of focus, debris, an empty field, another exposure, or only more or less "
        "stained material?",
        "If an image is faulty, leave it out and run preprocessing again. In the notebook: list "
        "it under “Exclude images” on the first page. On the command line: whoever runs the "
        "program adds --exclude IMAGE to the describe, check and run commands.",
        "If the difference is real, for example little stained material, keep the image.",
    )
    channels = tuple(c for f in found for c in f.channels)
    about = About(IMAGE_INTENSITY_OUTLIER, tuple(f.path for f in found), channels)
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
    title = "Channels may be swapped" if swaps else "A channel does not look like itself"
    return [
        Action(
            "check",
            f"{title}: {named(channels)}",
            f"In {plural(len({f.unit for f in left}), 'well or dish', 'wells or dishes')}, a "
            "channel looks different from the same channel in the others.",
            (
                "Open an image of each well or dish listed: does each channel show its stain?",
                "If two channels are exchanged, correct the channel names in the description and "
                "run preprocessing again.",
                "If they are right, look up whether the stain or the exposure differed there, or "
                "whether the condition itself changes the stain.",
            ),
            messages_html(
                [i.message for i in finding_issues(left, identity.settings)], inputs.roots
            ),
            ("identity",),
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
    title = f"{named(channels)} {'is' if len(channels) == 1 else 'are'} not in every repeat"
    return [
        Action(
            "check" if MISSING_CHANNEL in codes else "know",
            title,
            " ".join(text for _, text, _ in gaps),
            (
                "If it was imaged there, check that the files were exported with all channels.",
                "If it was not, use this channel only where it exists.",
            ),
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
        text += f"; and {len(unsaid) - NAMED} more)" if len(unsaid) > NAMED else ")"
    return f"{text} {issue['action']}".rstrip() if with_action else text


def _unpaired(inputs: PageInputs) -> tuple[str, str, str]:
    """Return the kind, title and advice for repeats that are not in every condition."""
    found = repeats_by_condition(inputs).values()
    if found and sum(map(len, found)) == len(set().union(*found)):
        title = "Each biological repeat is in one condition only"
        said = "Nothing is missing when each animal, embryo or patient belongs to one group. "
        return "know", title, said + PAIR
    title = "Some biological repeats are not in every condition"
    return "check", title, "No action is needed if a repeat was not made for a condition. " + PAIR


def _tissue_html(inputs: PageInputs) -> str:
    """Return the pictures of the images with much less tissue, each beside a typical one."""
    shown = "".join(
        picture_html(inputs.pictures.get(shot.key), what, "in colour", what == "this image")
        for what, shot in tissue_shots(inputs, inputs.findings.intensity)
    )
    note = (
        "The share of tissue is measured on the image itself, not on a tissue mask, so the two "
        "can differ."
    )
    shown = f'<div class="pictures">{shown}</div>' if shown else ""
    return f'{shown}<p class="note">{note}</p>'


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
                f"{said} of this kind." if len(issues) > 1 else "",
                (scrub(steps[0], inputs.roots),)
                if one
                else ("Read the messages below, and what each asks for.",),
                messages_html([_said(i, with_action=not one) for i in issues], inputs.roots)
                + f'{pictures}<p class="note">In the tables: {esc(code)}.</p>',
                ("data", "images", "identity"),
                compare=code not in ALIKE,
                about=issues_about(inputs, code, issues),
            )
        )
    return cards


def actions(inputs: PageInputs, sections: Sequence[Section]) -> list[Action]:
    """Return everything to look at before the analysis, problems first.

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
    found += mask_cards(inputs, {i.path for i in images})
    answered = {key for a in found for key in a.sections}
    for s in sections:
        # "The data" holds the run's warnings, and each of them has a card of its own.
        if s.key not in {*answered, "data"} and {"check", "problem"} & set(s.chips):
            kind = "problem" if "problem" in s.chips else "check"
            steps = (f"Open “{s.title}” under All the details.",)
            title, about = f"{s.title}: something to check", About(f"section_{s.key}")
            found.append(Action(kind, title, s.headline, steps, "", (s.key,), about=about))
    order = {"problem": 0, "observe": 1, "check": 2, "know": 3, "look": 4}
    return sorted(found, key=lambda a: order[a.kind])


def action_card(action: Action, index: int, total: int) -> str:
    """Return one action's card."""
    steps = "".join(f"<li>{esc(s)}</li>" for s in action.steps)
    found = f"<p>{esc(action.found)}</p>" if action.found else ""
    return (
        f'<section class="card action" id="action-{index}"><p class="note">{chip(action.kind)} '
        f"{index} of {total}</p><h2>{esc(action.title)}</h2>{found}"
        f'<div class="do"><h3>What to do</h3><ol>{steps}</ol></div>{action.body}</section>'
    )


def todo_card(found: Sequence[Action], linked: bool = True, gap: str = "") -> str:
    """Return the page's first card: the actions, each linking to its card when it is there.

    ``gap`` says what had no quality check (:func:`.report_page_front.quality_gap`): the title
    names it and it is said apart from the actions, which alone are counted, so that a short or
    empty list is not read as "all is well".
    """
    said = f"<p>{chip('none')} {esc(gap)}</p>" if gap else ""
    apart = ", and what was not checked" if gap else ""
    if not found:
        return (
            f'<section class="card" id="todo"><h2>Before you analyse</h2>{said}<p>'
            + ("Nothing else was flagged by" if gap else "No check flagged anything to look at.")
            + (" the few checks that were made." if gap else "")
            + " See below what was checked, and what could not be.</p></section>"
        )
    rows = "".join(
        row_html(
            f"action-{i}" if linked else "",
            "todo-row",
            f"{chip(a.kind)}<strong>{esc(a.title)}</strong>",
        )
        for i, a in enumerate(found, 1)
    )
    count = plural(len(found), "thing")
    return (
        f'<section class="card" id="todo"><h2>Before you analyse: {count} to look at{apart}</h2>'
        f"{rows}{said}</section>"
    )


__all__ = ["Action", "action_card", "actions", "picture_html", "todo_card"]
