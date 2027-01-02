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
from .channel_identity_model import ChannelFinding
from .channel_identity_text import finding_issues
from .image_checks import standing
from .image_type import RGB
from .intensity import SATURATED_SIGNAL, TISSUE_MOSTLY_LOST, IntensityReport
from .report_kit import esc, list_html, tabs_html
from .report_page_cores import core_cards
from .report_page_depth import ends_card
from .report_page_design import (
    PAIR,
    UNPAIRED,
    control_card,
    gaps_by_channel,
    in_conditions,
    messages_html,
    named,
    names_card,
    one_repeat_card,
    repeats_by_condition,
    several_channels,
    sort_issues,
)
from .report_page_film_checks import dark_points, odd_card, steady_card, varies_card
from .report_page_films import films, unseen_films
from .report_page_findings import (
    UNLIKE_OTHERS,
    SharedShift,
    beside_swaps,
    exchanged_repeats,
    explained_by,
    repeats_about,
)
from .report_page_front import in_named_series, no_interval_card, series_card, split_files
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_illumination import light_card
from .report_page_image_checks import image_cards, zero_card
from .report_page_imaging import background_card, counts_title, differs_within_only
from .report_page_marks import number
from .report_page_mask_files import kind_cards
from .report_page_masks import state_cards
from .report_page_model import About, Action, PageInputs, scrub
from .report_page_moves import moves_card, twice_card
from .report_page_objects import objects_card
from .report_page_one_image import one_image_card, own_differences, own_shifts, unexplained
from .report_page_order import order_card
from .report_page_outlines import alone_card, empty_times_card
from .report_page_repeats import (
    MEDIAN,
    apart,
    fold_text,
    limit_text,
    measure_name,
    offset_note,
    others_middle,
    repeat_value,
)
from .report_page_saturation import camera_card, saturation_card
from .report_page_shots import SHIFTS, shift_shots, shown_condition
from .report_page_size import size_card, told_codes
from .report_page_slices import slices_cards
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
    """Return differences between repeats as data, with both ends of each.

    The images it is about are those of the repeat that stands apart, else of both ends.
    """
    limit = inputs.findings.intensity.settings.repeat_fold_limit
    pairs, groups = set(), set()
    for c in found:
        ends, one = (c.lowest, c.highest), apart(c, limit)
        pairs |= {(inputs.repeat(c.condition, r), c.channel) for r in ends}
        groups |= {(c.condition, r) for r in (ends if one is None else (one,))}
    within = tuple(f.relative_path for f in inputs.manifest.files if f.labels[:2] in groups)
    return replace(repeats_about(found), pairs=tuple(sorted(pairs)), within=within)


def _apart_sizes(inputs: PageInputs, shift: SharedShift) -> tuple[str, str, str, str]:
    """Return how many times the repeat differs from the middle of the others, and the largest."""
    found = []
    for c in shift.comparisons:
        one = next(r for r in c.values if inputs.repeat(c.condition, r) == shift.repeat)
        ratio = c.values[one] / others_middle(c, one)
        found.append(
            (ratio if shift.brighter else 1 / ratio, inputs.condition(c.condition), c, one)
        )
    found.sort(key=lambda item: item[:2])
    low, high = (f"{found[i][0]:.2g}" for i in (0, -1))
    _, condition, most, one = found[-1]
    size = low if low == high else f"{low} to {high}"
    return size, condition, repeat_value(inputs, most, one), number(others_middle(most, one))


def _shift_text(inputs: PageInputs, shift: SharedShift) -> str:
    """Return the sentences on one channel of a repeat that stands apart in every condition."""
    size, condition, value, others = _apart_sizes(inputs, shift)
    said = say(
        "shift_found",
        repeat=shift.repeat,
        count=len(shift.comparisons),
        size=size,
        change=say("change")[shift.brighter],
        statistic=measure_name(shift.statistic),
        channel=shift.channel,
        condition=condition,
        value=value,
        others=others,
    )
    identity = inputs.findings.identity
    same = [f for f in identity.findings if explained_by(f, shift.comparisons)] if identity else []
    return said + (say("shift_identity", n=len(same)) if same else "")


def _shift_figure(
    inputs: PageInputs, intensity: IntensityReport, shift: SharedShift, index: int
) -> str:
    """Return the plot of one channel of a repeat that stands apart, and an image of each repeat."""
    body = repeat_strip(inputs, intensity, shift)
    if index >= SHIFTS:
        return body
    shots = shift_shots(inputs, intensity, shift, index)
    items = [Shown(inputs.pictures.get(s.key), r) for r, s in shots]
    if shown := gallery(items):
        condition = shown_condition(shift)
        total = len(next(c.values for c in shift.comparisons if c.condition == condition))
        few = say("some_repeats", n=len(shots), total=total)
        part = say("each_repeat") if len(shots) == total else few
        title = f"{inputs.condition(condition)} in {part}"
        body += f"<h3>{esc(title)}</h3>{shown}"
        body += pictures_legend(title, items, say("shift_pictures"))
    return body


def _shift_actions(
    inputs: PageInputs, intensity: IntensityReport, shifts: Sequence[SharedShift]
) -> list[Action]:
    """Return one card for each repeat that stands apart in every condition, with its channels."""
    groups: dict[tuple[str, bool], list[tuple[int, SharedShift]]] = {}
    for index, shift in enumerate(shifts):
        groups.setdefault((shift.repeat, shift.brighter), []).append((index, shift))
    found = []
    for (repeat, brighter), members in groups.items():
        channels = named([s.channel for _, s in members])
        compared = [c for _, s in members for c in s.comparisons]
        count = len({c.condition for c in compared})
        title = say(
            "shift_every_condition",
            repeat=repeat,
            change=say("change")[brighter],
            channels=channels,
            n=1 + (count < len({s.condition for s in intensity.summaries})),
        )
        said = "".join(_shift_text(inputs, s) for _, s in members)
        said += say("shift_cause") + offset_note(intensity)
        drawn = [(s.channel, _shift_figure(inputs, intensity, s, i)) for i, s in members]
        body = (
            drawn[0][1] if len(drawn) == 1 else tabs_html(f"shift-{len(found)}", drawn, "Channels")
        )
        steps = say("shift_steps", channels=channels, n=len(members), repeat=repeat)
        found.append(Action(title, said, steps, _about(inputs, compared), body))
    return found


def _which(inputs: PageInputs, found: RepeatComparison, limit: float) -> str:
    """Return the repeat that stands apart in one comparison, else both ends, in brackets."""
    if (one := apart(found, limit)) is None:
        low, high = (inputs.repeat(found.condition, r) for r in (found.lowest, found.highest))
        return say("both_ends", low=low, high=high)
    brighter = found.values[one] > others_middle(found, one)
    return f" ({inputs.repeat(found.condition, one)} {say('change')[brighter]})"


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
        where = named([inputs.condition(c.condition) + _which(inputs, c, limit) for c in found])
        items.append(
            say(
                "repeats_line",
                channel=channel,
                statistic=measure_name(statistic),
                size=size,
                where=where,
            )
        )
    channels = [c for c in intensity.channel_ids if c in {o.channel for o in others}]
    more, largest = named(channels), sorted(others, key=lambda c: -(c.fold or 0.0))
    return [
        Action(
            **say(
                "repeats",
                shifts="also " if shifts else "",
                more=more,
                most=fold_text(largest[0], limit),
                where=in_conditions(
                    list(dict.fromkeys(inputs.condition(c.condition) for c in largest))
                ),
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
    """Return the cards of the channel-identity findings that no shared shift explains."""
    identity = inputs.findings.identity
    if identity is None:
        return []
    left = unexplained(inputs)
    if not left:
        return []
    kinds = (
        [f for f in left if f.code != UNLIKE_OTHERS],
        [f for f in left if f.code == UNLIKE_OTHERS],
    )
    return [
        _identity_card(inputs, found, exchanged)
        for found, exchanged in zip(kinds, (True, False), strict=True)
        if found
    ]


def _exchanged_text(inputs: PageInputs, found: Sequence[ChannelFinding]) -> str:
    """Return which channels look like which, and in how many of the wells or dishes."""
    units: dict[tuple, dict[str, set]] = {}
    for f in found:
        unit = units.setdefault(f.unit, {"pair": set(), "like": set(), "one_of": set()})
        if f.alternatives:
            unit["one_of"].add(f.channel)
        elif f.mutual:
            unit["pair"].add(tuple(sorted((f.channel, f.nearest))))
        else:
            unit["like"].add((f.channel, f.nearest))
    count: Counter[str] = Counter()
    for unit in units.values():
        count.update(say("exchanged_pair", a=a, b=b) for a, b in unit["pair"])
        count.update(say("exchanged_like", a=a, b=b) for a, b in unit["like"])
        if unit["one_of"]:
            count[say("exchanged_one_of", channels=", ".join(sorted(unit["one_of"])))] += 1
    total = len({f.labels for f in inputs.manifest.files})
    return in_conditions(
        [say("in_wells", said=said, n=n, total=total) for said, n in count.most_common()]
    )


def _unlike_text(inputs: PageInputs, found: Sequence[ChannelFinding]) -> str:
    """Return the channels unlike themselves, in how many wells or dishes, and mostly where."""
    channels, units = sorted({f.channel for f in found}), {f.unit for f in found}
    (repeat, most), *_ = Counter(inputs.place(u)[1] for u in units).most_common(1)
    every = {inputs.place(f.labels)[1] for f in inputs.manifest.files}
    mostly = len(units) > 1 and len(every) > 1 and 2 * most > len(units)
    said = say("unlike_title", channels=named(channels), n=len(channels))
    total = len({f.labels for f in inputs.manifest.files})
    said = say("in_wells", said=said, n=len(units), total=total)
    return said + (say("mostly", all=most == len(units), repeat=repeat) if mostly else "")


def _identity_card(inputs: PageInputs, found: Sequence[ChannelFinding], exchanged: bool) -> Action:
    """Return the card on the channels that look exchanged, or on those only unlike themselves."""
    channels, units = sorted({f.channel for f in found}), {f.unit for f in found}
    n, one = len(units), not several_channels(inputs)
    code, pairs = UNLIKE_OTHERS, ()
    if exchanged:
        told, title = say("exchanged", n=n), _exchanged_text(inputs, found)
        code, whole = found[0].code, exchanged_repeats(inputs)
        places = [(inputs.place(f.unit)[1], f.channel) for f in found]
        pairs = tuple(place for place in places if place[0] in whole)
        if beside := beside_swaps(inputs):
            near = [" / ".join(inputs.place(unit)) for unit in sorted(beside)]
            first, *rest = told["steps"]
            said = say("beside_swap", n=len(near), places=in_conditions(near))
            told["steps"] = (first, said, *rest)
    elif one:
        told, code = say("only_channel", n=n), ONLY_CHANNEL_UNLIKE
        title = f"{say('only_channel_title', n=n)}: {named(channels)}"
    else:
        told, title = say("unlike", n=n), _unlike_text(inputs, found)
    issues = finding_issues(found, inputs.findings.identity.settings)
    return Action(
        **told,
        title=title,
        body=messages_html([i.message for i in issues], inputs.roots),
        about=About(
            code,
            channels=tuple(channels),
            conditions=tuple(f.unit[0] for f in found),
            pairs=pairs,
            within=tuple(f.relative_path for f in inputs.manifest.files if f.labels in units),
        ),
    )


def lacking_card(inputs: PageInputs) -> list[Action]:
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
    """Return the title that says how many images the repeats have, and which have fewest."""
    count = Counter(f.labels[:2] for f in inputs.manifest.files)
    place = {f.labels[:2]: inputs.place(f.labels)[:2] for f in inputs.manifest.files}
    alone = len(set(place.values())) == len({condition for condition, _ in place.values()})
    under = [inputs.labels_under(p) for p in dict.fromkeys(p for i in issues for p in i["paths"])]
    named_here = [key for labels in under if len(labels) == 1 for key in labels]
    names = {key: place[key][0] if alone else ", ".join(place[key]) for key in named_here}
    if not names:
        return ""
    low, high = min(count.values()), max(count.values())
    fewest = in_conditions([names[p] for p in names if count[p] == low])
    what = say("unbalanced_of")[alone]
    if not fewest:
        most = in_conditions([names[p] for p in names if count[p] == high])
        return say("unbalanced_most", low=low, high=high, of=what, names=most)
    return say("unbalanced", low=low, high=high, of=what, names=fewest)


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
                messages_html([_said(i, with_action=not one) for i in issues], inputs.roots),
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
    found = _shift_actions(inputs, intensity, shifts)
    images, moving = standing(inputs), in_named_series(inputs)
    unseen = named(unseen_films(inputs, dark_points(inputs)))
    odd, drawn = [i for i in images if i.path in moving], bool(films(inputs.manifest.files))
    found += series_card(odd, len(intensity.summaries), unseen, drawn)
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
    if gaps := lacking_card(inputs):
        handled.add(MISSING_CHANNEL)
    return [
        *(*split_files(inputs), *one_repeat_card(inputs), *control_card(inputs)),
        *(*unread, *size_card(inputs), *stacks, *no_interval_card(inputs)),
        *(*_identity_actions(inputs), *names_card(inputs), *gaps),
        *(*_of_intensity(inputs, shifts), *background_card(inputs), *light_card(inputs)),
        *(*saturated, *camera_card(inputs), *zero_card(inputs), *image_cards(inputs)),
        *(*odd_card(inputs), *steady_card(inputs), *varies_card(inputs)),
        *(*moves_card(inputs), *twice_card(inputs), *slices_cards(inputs), *order_card(inputs)),
        *(*state_cards(inputs), *objects_card(inputs), *ends_card(inputs)),
        *(*kind_cards(inputs), *alone_card(inputs), *empty_times_card(inputs), *core_cards(inputs)),
        *_general(inputs, handled),
    ]


__all__ = ["MISSING_CHANNEL", "ONLY_CHANNEL_UNLIKE", "UNBALANCED", "actions", "lacking_card"]
