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
from collections.abc import Mapping, Sequence
from dataclasses import replace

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
from .report_kit import esc, list_html, note_html, table_html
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
    unexplained,
)
from .report_page_front import in_named_series, no_interval_card, series_card, split_files
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_illumination import light_card
from .report_page_image_checks import twice_card, zero_card
from .report_page_imaging import background_card
from .report_page_masks import state_cards
from .report_page_model import About, Action, PageInputs, scrub
from .report_page_objects import beside, object_counts, objects_card
from .report_page_outlines import alone_card, empty_times_card
from .report_page_repeats import (
    MEDIAN,
    fold_text,
    limit_text,
    measure_name,
    offset_note,
)
from .report_page_saturation import camera_card, saturation_card
from .report_page_shots import SHIFTS, shift_shots, shown_condition
from .report_page_size import size_card, told_codes
from .report_page_svg import ratio_text, repeat_strip
from .report_page_unread import LEFT_OUT_FILES, issues_about, title_of, unread_card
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
    return Action(title, found, steps, repeats_about(shift.comparisons), body)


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
            about=repeats_about(others),
        )
    ]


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
    """Return the finding of the images far from the others of their repeat."""
    counts = object_counts(inputs)[0]
    rows = [
        (
            i,
            f.path,
            ", ".join(f.channels),
            f"{f.channel} {measure_name(f.statistic)}",
            ratio_text(f) + (f" ({SATURATED[f.bound]})" if f.bound and f.ratio else ""),
            *([beside(inputs, counts, f.path, _others(intensity, f))] if counts else []),
        )
        for i, f in enumerate(found, 1)
    ]
    headers = say("images_columns")[: len(rows[0])]
    paths = tuple(f.path for f in found)
    return Action(
        say("images_stand_out", n=len(found)),
        _images_text(inputs, intensity, found),
        say("images_steps"),
        About(
            IMAGE_INTENSITY_OUTLIER,
            paths,
            tuple(c for f in found for c in f.channels),
            pairs=tuple((path, "repeat") for path in paths),
        ),
        table_html(headers, rows, numeric=(0,)),
    )


def _others(intensity: IntensityReport, item: StandOut) -> list[str]:
    return [s.source_relative_path for s in same_repeat(intensity, item.summary)]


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
    title = say("swapped_title") if swaps else say("unlike_title")
    return [
        Action(
            **say("identity", n=len({f.unit for f in left})),
            title=f"{title}: {named(channels)}",
            body=messages_html(
                [i.message for i in finding_issues(left, identity.settings)], inputs.roots
            ),
            about=About(
                next((f.code for f in left if f.code != UNLIKE_OTHERS), UNLIKE_OTHERS),
                channels=tuple(channels),
                conditions=tuple(f.unit[0] for f in left),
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
        if code == UNPAIRED:
            about_code, title, advice = _unpaired(inputs)
            steps, one, about = [advice], True, replace(about, code=about_code)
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
                compare=code not in ALIKE,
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
    if images := [i for i in images if i.path not in moving]:
        found.append(_images_action(inputs, intensity, images))
    return found + _other_repeats(inputs, intensity, shifts)


def actions(inputs: PageInputs) -> list[Action]:
    """Return every finding of the page, warnings and notes, in no particular order."""
    intensity, identity = inputs.findings.intensity, inputs.findings.identity
    shifts = [] if intensity is None else shared_shifts(inputs, intensity)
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
        *(*split_files(inputs), *control_card(inputs)),
        *(*unread, *size_card(inputs), *stacks, *no_interval_card(inputs)),
        *(*_identity_actions(inputs), *names_card(inputs), *gaps),
        *(*_of_intensity(inputs, shifts), *background_card(inputs), *light_card(inputs)),
        *(*saturated, *camera_card(inputs), *zero_card(inputs), *twice_card(inputs)),
        *(*odd_card(inputs), *steady_card(inputs)),
        *(*state_cards(inputs), *objects_card(inputs), *ends_card(inputs)),
        *(*alone_card(inputs), *empty_times_card(inputs), *core_cards(inputs)),
        *_general(inputs, handled),
    ]


__all__ = ["actions"]
