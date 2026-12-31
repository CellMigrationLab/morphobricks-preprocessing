"""Every finding of the report page (design section 3b).

:func:`actions` turns the run's own findings into a few :class:`Action` objects: what was found,
what to do about it, and what shows it. Findings with one cause share one. Nothing recorded is
dropped: a warning without one of its own gets a general one, built from its own message and
suggested action. Where each is shown, and which are only notes, is in
:data:`.report_page_sections.SECTIONS`. No cause is stated as certain, no image is excluded and
no setting is changed here.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace

from morphobricks_normalization.issues import (
    IMAGE_INTENSITY_OUTLIER,
    REPEAT_INTENSITY_SHIFT,
    SATURATED_IMAGE,
)
from morphobricks_normalization.repeat_comparison import RepeatComparison

from ._damaged_images import DAMAGED_CODE
from ._report_text import texts
from .axis_check import AXES_NOT_NAMED
from .channel_identity_text import finding_issues
from .image_type import RGB
from .intensity import SATURATED_SIGNAL, TISSUE_MOSTLY_LOST, IntensityReport
from .report_kit import esc, list_html, note_html
from .report_page_cores import core_cards
from .report_page_depth import ends_card
from .report_page_design import (
    PAIR,
    UNPAIRED,
    control_card,
    gaps_by_channel,
    messages_html,
    named,
    names_card,
    one_repeat_card,
    repeats_by_condition,
    several_channels,
    sort_issues,
)
from .report_page_film_checks import dark_points, odd_card, steady_card
from .report_page_films import unseen_films
from .report_page_findings import (
    UNLIKE_OTHERS,
    SharedShift,
    beside_swaps,
    explained_by,
    repeats_about,
    standing_out,
    unexplained,
)
from .report_page_front import in_named_series, no_interval_card, series_card, split_files
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_illumination import light_card
from .report_page_image_checks import image_cards, zero_card
from .report_page_imaging import background_card, counts_title, differs_within_only
from .report_page_masks import state_cards
from .report_page_model import About, Action, PageInputs, scrub
from .report_page_objects import objects_card
from .report_page_one_image import one_image_card, own_differences, own_shifts
from .report_page_outlines import alone_card, empty_times_card
from .report_page_repeats import (
    MEDIAN,
    fold_text,
    limit_text,
    measure_name,
    offset_note,
    repeat_value,
)
from .report_page_saturation import camera_card, saturation_card
from .report_page_shots import SHIFTS, shift_shots, shown_condition
from .report_page_size import size_card, told_codes
from .report_page_svg import repeat_strip
from .report_page_unread import LEFT_OUT_FILES, issues_about, title_of, unread_card
from .report_page_volumes import stacks_cards
from .validation import plural

say = texts("actions")

ONE_TITLE = {TISSUE_MOSTLY_LOST: say("one_thin")}
"""The title of a check's card when it names one image, where it differs."""
ONLY_CHANNEL_UNLIKE, UNBALANCED = "only_channel_unlike_others", "unbalanced_images"
MISSING_CHANNEL = "channel_missing_from_repeats"
NAMED = 20
"""Images or folders named after one message at most."""


def _about(inputs: PageInputs, found: Sequence[RepeatComparison]) -> About:
    """Return differences between repeats as data, with the dimmest and the brightest of each."""
    pairs = {
        (inputs.repeat(c.condition, r), c.channel) for c in found for r in (c.lowest, c.highest)
    }
    return replace(repeats_about(found), pairs=tuple(sorted(pairs)))


def _shift_action(
    inputs: PageInputs, intensity: IntensityReport, shift: SharedShift, index: int
) -> Action:
    """Return the card of a channel whose repeats differ the same way in every condition."""
    limit = intensity.settings.repeat_fold_limit
    low, high = (fold_text(c, limit) for c in shift.ends())
    size = f"{low}-fold" if low == high else say("fold", low=low, high=high)
    most = shift.ends()[1]
    count = len(shift.comparisons)
    brightest = {inputs.repeat(c.condition, c.highest) for c in shift.comparisons}
    also = say("shift_brightest", repeat=brightest.pop()) if len(brightest) == 1 else ""
    found = say(
        "shift_found",
        repeat=shift.repeat,
        count=count,
        size=size,
        statistic=measure_name(shift.statistic),
        also=also,
        condition=inputs.condition(most.condition),
        lowest=repeat_value(inputs, most, most.lowest),
        highest=repeat_value(inputs, most, most.highest),
        intensity=offset_note(intensity),
    )
    identity = inputs.findings.identity
    same = [f for f in identity.findings if explained_by(f, shift.comparisons)] if identity else []
    if same:
        found += say("shift_identity", n=len(same))
    steps = say("shift_steps", channel=shift.channel)
    body = repeat_strip(inputs, intensity, shift)
    if index < SHIFTS:
        shots = shift_shots(inputs, intensity, shift, index)
        items = [Shown(inputs.pictures.get(s.key), r) for r, s in shots]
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
    title = say(
        "shift_every_condition",
        channel=shift.channel,
        repeat=shift.repeat,
        measures=" and ".join(map(measure_name, shift.statistics)),
        n=1 + (count < len({s.condition for s in intensity.summaries})),
    )
    return Action(title, found, steps, _about(inputs, shift.comparisons), body)


def _other_repeats(
    inputs: PageInputs, intensity: IntensityReport, shifts: Sequence[SharedShift]
) -> list[Action]:
    """Return the card of the named differences that no shared shift covers."""
    others = own_differences(inputs)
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
            **say(
                "repeats",
                shifts="also " if shifts else "",
                more=more,
                most=fold_text(max(others, key=lambda c: c.fold or 0.0), limit),
                where=named(sorted({inputs.condition(c.condition) for c in others})),
            ),
            found=say(
                "repeats_found",
                n=len(others),
                limit=limit_text(limit),
                intensity=offset_note(intensity),
            )
            + (
                say("more_cells")
                if inputs.manifest.image_type != RGB and any(c.statistic == MEDIAN for c in others)
                else ""
            ),
            body=list_html(items),
            about=_about(inputs, others),
        )
    ]


def _identity_actions(inputs: PageInputs) -> list[Action]:
    """Return the card of the channel-identity findings that no shared shift explains."""
    identity = inputs.findings.identity
    if identity is None:
        return []
    left = unexplained(inputs)
    if not left:
        return []
    swaps = any(f.code != UNLIKE_OTHERS for f in left)
    channels = sorted({f.channel for f in left})
    n, one = len({f.unit for f in left}), not several_channels(inputs)
    told, title = say("identity", n=n), say("swapped_title") if swaps else say("unlike_title")
    if one:
        told, title = say("only_channel", n=n), say("only_channel_title", n=n)
    if swaps and (beside := beside_swaps(inputs)):
        places = [" / ".join(inputs.place(unit)) for unit in sorted(beside)]
        first, *rest = told["steps"]
        told["steps"] = (first, say("beside_swap", n=len(places), places=named(places)), *rest)
    return [
        Action(
            **told,
            title=f"{title}: {named(channels)}",
            body=messages_html(
                [i.message for i in finding_issues(left, identity.settings)], inputs.roots
            ),
            about=About(
                ONLY_CHANNEL_UNLIKE
                if one
                else next((f.code for f in left if f.code != UNLIKE_OTHERS), UNLIKE_OTHERS),
                channels=tuple(channels),
                conditions=tuple(f.unit[0] for f in left),
                pairs=tuple((inputs.place(f.unit)[1], f.channel) for f in left),
            ),
        )
    ]


def _channels(inputs: PageInputs) -> list[Action]:
    """Return the note on the channels that some repeats lack."""
    gaps = gaps_by_channel(inputs, repeats_by_condition(inputs))
    if not gaps:
        return []
    channels = list(dict.fromkeys(channel for channel, *_ in gaps))
    title = say("missing_channel", channels=named(channels), n=len(channels))
    about = About(
        MISSING_CHANNEL,
        channels=tuple(channels),
        conditions=tuple(c for *_, conditions in gaps for c in conditions),
    )
    return [
        Action(title, " ".join(text for _, text, _ in gaps), say("missing_channel_steps"), about)
    ]


PLANE_COUNTS = "different_plane_counts"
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
    """Return the code, title and advice for repeats that are not in every condition."""
    found = repeats_by_condition(inputs).values()
    if found and sum(map(len, found)) == len(set().union(*found)):
        said = say("one_condition_each_note")
        return "repeats_in_one_condition", say("one_condition_each"), said + PAIR
    said = say("not_in_every_condition_note")
    return UNPAIRED, say("not_in_every_condition"), said + PAIR


def _unbalanced(inputs: PageInputs, issues: Sequence[Mapping]) -> str:
    """Return the title that says which repeats have fewer or more images, and how many."""
    count = Counter("/".join(f.labels[:2]) for f in inputs.manifest.files)
    place = {"/".join(f.labels[:2]): inputs.place(f.labels)[:2] for f in inputs.manifest.files}
    alone = len(set(place.values())) == len({condition for condition, _ in place.values()})
    named_here = [p for p in dict.fromkeys(p for i in issues for p in i["paths"]) if p in place]
    names = {p: place[p][0] if alone else ", ".join(place[p]) for p in named_here}
    each = [f"{count[p]:,} in {name}" for p, name in names.items()]
    return say("unbalanced", each=named(each)) if each else ""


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
        one, about = len(steps) == 1, issues_about(inputs, code, issues)
        title = title_of(code)
        title = ONE_TITLE.get(code, title) if len(issues) == 1 else title
        if code == DAMAGED_CODE:
            files = [path.rsplit("/", 1)[-1] for i in issues for path in i["paths"]]
            title = say("damaged", n=len(files), names=named(files))
        if code == UNBALANCED:
            title = _unbalanced(inputs, issues) or title
        if code == UNPAIRED:
            about_code, title, advice = _unpaired(inputs)
            steps, one, about = [advice], True, replace(about, code=about_code)
        if code == PLANE_COUNTS:
            title = counts_title(inputs) or title
        counts = [(errors, "error"), (len(issues) - errors, "warning")]
        said = " and ".join(plural(n, word) for n, word in counts if n)
        cards.append(
            Action(
                title,
                say("of_this_kind", said=said) if len(issues) > 1 else "",
                (scrub(steps[0], inputs.roots),) if one else (say("read_messages"),),
                about,
                messages_html([_said(i, with_action=not one) for i in issues], inputs.roots)
                + note_html(say("in_tables", code=code)),
                compare=code not in ALIKE and not differs_within_only(inputs, code),
                error=errors > 0,
            )
        )
    return cards


def _of_intensity(inputs: PageInputs, shifts: Sequence[SharedShift]) -> list[Action]:
    """Return the findings of the checks of brightness between images and between repeats."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return []
    found = [_shift_action(inputs, intensity, s, i) for i, s in enumerate(shifts)]
    images, moving = standing_out(intensity), in_named_series(inputs)
    unseen = named(unseen_films(inputs, dark_points(inputs)))
    found += series_card([i for i in images if i.path in moving], len(intensity.summaries), unseen)
    return found + _other_repeats(inputs, intensity, shifts) + one_image_card(inputs)


def actions(inputs: PageInputs) -> list[Action]:
    """Return every finding of the page, warnings and notes, in no particular order."""
    intensity, identity = inputs.findings.intensity, inputs.findings.identity
    shifts = own_shifts(inputs)
    stacks, handled = stacks_cards(inputs)
    handled |= told_codes(inputs)
    if intensity is not None:
        handled |= {REPEAT_INTENSITY_SHIFT, IMAGE_INTENSITY_OUTLIER}
    if identity is not None:
        handled |= {f.code for f in identity.findings}
    if saturated := saturation_card(inputs):
        handled |= {SATURATED_IMAGE, SATURATED_SIGNAL}
    if unread := unread_card(inputs):
        handled.add(LEFT_OUT_FILES)
    if gaps := _channels(inputs):
        handled.add(MISSING_CHANNEL)
    return [
        *(*split_files(inputs), *one_repeat_card(inputs), *control_card(inputs)),
        *(*unread, *size_card(inputs), *stacks, *no_interval_card(inputs)),
        *(*_identity_actions(inputs), *names_card(inputs), *gaps),
        *(*_of_intensity(inputs, shifts), *background_card(inputs), *light_card(inputs)),
        *(*saturated, *camera_card(inputs), *zero_card(inputs), *image_cards(inputs)),
        *(*odd_card(inputs), *steady_card(inputs)),
        *(*state_cards(inputs), *objects_card(inputs), *ends_card(inputs)),
        *(*alone_card(inputs), *empty_times_card(inputs), *core_cards(inputs)),
        *_general(inputs, handled),
    ]


__all__ = ["MISSING_CHANNEL", "ONLY_CHANNEL_UNLIKE", "UNBALANCED", "actions"]
