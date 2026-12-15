"""The report page's to-do list: what to look at before the analysis (design section 3b).

:func:`actions` turns the run's own findings into a few :class:`Action` cards: what was found,
what to do about it, and the plot or the pictures that show it. Findings with one cause share
one card. Nothing recorded is dropped: a warning without a card of its own gets a general one,
built from its own message and suggested action, and a section with a finding that no card
names is named too. No cause is stated as certain, no image is excluded and no setting is
changed here.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from morphobricks_normalization.issues import IMAGE_INTENSITY_OUTLIER, REPEAT_INTENSITY_SHIFT

from .channel_identity_text import finding_issues
from .intensity import CHECK_TITLES, IntensityReport
from .manifest_volume import AXIS_UNCALIBRATED
from .report_kit import chip, esc, row_html, table_html
from .report_page_data import calibrated
from .report_page_design import channel_gaps, named, repeats_by_condition, sort_issues
from .report_page_findings import (
    UNLIKE_OTHERS,
    SharedShift,
    StandOut,
    explained_by,
    other_differences,
    shared_shifts,
    standing_out,
)
from .report_page_model import NO_LONGER, REFUSED, PageInputs, Picture, Shot, scrub
from .report_page_more import mask_content_lines
from .report_page_repeats import fold_text, measure_name
from .report_page_sections import Section
from .report_page_shots import (
    PAIRS,
    SHIFTS,
    field_shots,
    mask_files,
    outlined_masks,
    pair_shots,
    shift_shots,
    shown_condition,
)
from .report_page_svg import number, ranked_bars, repeat_strip, times
from .validation import plural

MISSING_CHANNEL = "channel_missing_from_repeats"
LISTED = 10
"""Messages of one card shown before the rest is folded."""
NAMED = 20
"""Images or folders named after one message at most."""
MAX_LISTED = 2000
"""Messages of one card at most."""


@dataclass(frozen=True)
class Action:
    """One thing to look at: ``kind`` is a :data:`.report_kit.CHIPS` kind.

    ``found`` says what was found, ``steps`` what to do, in order (plain text), ``body`` is
    markup (plots, pictures, lists) and ``sections`` the page's sections it answers for.
    """

    kind: str
    title: str
    found: str
    steps: tuple[str, ...]
    body: str = ""
    sections: tuple[str, ...] = ()


def picture_html(picture: Picture | None, title: str, note: str = "", hot: bool = False) -> str:
    """Return one picture with its caption, or why it is not shown; empty without a picture."""
    if picture is None:
        return ""
    name = picture.shot.path.rsplit("/", 1)[-1]
    lines = [name, *(p for p in (picture.plane, note, picture.note) if p)]
    caption = f"<strong>{esc(title)}</strong><br>{esc(' · '.join(lines))}"
    if picture.png is None:
        return (
            f'<figure class="shown"><p class="note">Not shown: {esc(picture.reason)}.</p>'
            f"<figcaption>{caption}</figcaption></figure>"
        )
    data = base64.b64encode(picture.png).decode("ascii")
    label = f"{title}: {name}, {', '.join(picture.shot.channels)}"
    return (
        f'<figure class="shown{" hot" if hot else ""}"><img src="data:image/png;base64,{data}" '
        f'alt="{esc(label)}" loading="lazy"><figcaption>{caption}</figcaption></figure>'
    )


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
        f"brightest repeat is {size} brighter ({measure_name(intensity, shift.statistic)})."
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
        "If that differed: for this channel, compare conditions within each repeat, not across "
        "repeats.",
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
                f"<h3>{esc(condition)} in {part}</h3><div class="
                f'"pictures">{shown}</div><p class="figure-legend">{esc(shift.channel)}, all '
                f"with one grey range{_range(p for _, p in pictures)}. For each repeat shown: "
                "the image nearest its middle value.</p>"
            )
    title = f"{shift.channel}: {shift.repeat} is the dimmest repeat in every condition"
    if count < len({s.condition for s in intensity.summaries}):
        title += " compared"
    return Action(
        "check", title, found, steps, body, ("repeats", "identity" if same else "repeats")
    )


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
        where = named([c.condition for c in found])
        items.append(f"{channel}, {measure_name(intensity, statistic)}: {size}-fold in {where}")
    channels = sorted({c.channel for c in others})
    more = named(channels)
    return [
        Action(
            "check",
            f"Repeats {'also ' if shifts else ''}differ in {more}",
            f"{plural(len(others), 'difference')} of {limit:g}-fold or more between the repeats of "
            "the same condition.",
            (
                "See the map of repeats below: which channel, which condition?",
                "Look at the images of those repeats: fewer cells, a different focus or a "
                "different staining?",
                "If one repeat is faulty, leave it out. If not, keep it: repeats do vary.",
            ),
            "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>",
            ("repeats",),
        )
    ]


def _pairs_html(inputs: PageInputs, intensity: IntensityReport, found: Sequence[StandOut]) -> str:
    """Return the first :data:`PAIRS` images, each beside a typical one of its repeat."""
    outliers, pairs = {f.path for f in found}, []
    for index, item in enumerate(found[:PAIRS]):
        this, typical = pair_shots(intensity, item, outliers, index)
        ratio = times(item.ratio) + ("" if item.ratio is None else " the others")
        others = [c for c in item.channels if c != item.channel]
        s = item.summary
        where = f"{s.condition}, {inputs.repeat(s.condition, s.biological_repeat)}"
        text = f"{item.channel} {measure_name(intensity, item.statistic)}: {ratio}"
        text += f"; also {named(others)}" if others else ""
        pictures = picture_html(inputs.pictures.get(this.key), "this image", item.channel, True)
        if typical is not None:
            shown = inputs.pictures.get(typical.key)
            pictures += picture_html(shown, "a typical one", item.channel)
        pairs.append(
            f'<div class="pair"><p><strong>{esc(item.path.rsplit("/", 1)[-1])}</strong><br>'
            f"{esc(where)}<br>{esc(text)}</p><div class="
            f'"pictures two">{pictures}</div></div>'
        )
    return f'<div class="pairs">{"".join(pairs)}</div>'


def _images_action(inputs: PageInputs, intensity: IntensityReport, found: list[StandOut]) -> Action:
    """Return the card of the images far from the others of their repeat."""
    shown = min(PAIRS, len(found))
    strong = sum(f.ratio is not None and f.change >= 1 for f in found)
    without = sum(f.ratio is None for f in found)
    rows = [
        (
            i + 1,
            f.path,
            ", ".join(f.channels),
            f"{f.channel} {measure_name(intensity, f.statistic)}",
            times(f.ratio),
        )
        for i, f in enumerate(found)
    ]
    table = table_html(
        ("", "image", "channels", "differs most in", "of the others"), rows, numeric=(0,)
    )
    body = (
        f"{ranked_bars(inputs, intensity, found, shown)}{_pairs_html(inputs, intensity, found)}"
        '<p class="figure-legend">The two images of a pair have one grey range.</p>'
        f"<details><summary>All {plural(len(found), 'image')}, the strongest first</summary>"
        f"{table}</details>"
    )
    title = (
        f"Look at {shown} images first, of {len(found)} that stand out"
        if len(found) > shown
        else f"Look at {plural(len(found), 'image')} that {'stands' if shown == 1 else 'stand'} out"
    )
    text = (
        f"{len(found)} of {plural(len(intensity.summaries), 'image')} "
        f"{'is' if len(found) == 1 else 'are'} far from the others of the same repeat. "
        f"{'In none' if not strong else f'In {strong}'} of them the difference is 2-fold or more."
    )
    if without:
        text += f" {without} {'has' if without == 1 else 'have'} no ratio: a value is 0 or below."
    if len(found) > strong + without:
        text += " With many images, some small differences are expected by chance."
    steps = (
        "Compare the pairs below: out of focus, debris, an empty field, another exposure?",
        "If an image is faulty, leave it out (the setting Exclude) and run preprocessing again.",
        "If the difference is real, for example few cells, keep the image.",
    )
    return Action("check", title, text, steps, body, ("images",))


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
            f"In {plural(len({f.unit for f in left}), 'imaging unit')}, a channel looks "
            "different from the same channel in the other units.",
            (
                "Open an image of each unit named: is each channel the stain it is called?",
                "If two channels are exchanged, correct the channel names in the description and "
                "run preprocessing again.",
                "If they are right, look up whether the stain or the exposure differed there.",
            ),
            _messages([i.message for i in finding_issues(left, identity.settings)], inputs.roots),
            ("identity",),
        )
    ]


def _messages(messages: Sequence[str], roots: Sequence[str]) -> str:
    """Return messages as a list, those past :data:`LISTED` folded."""
    items = [f"<li>{esc(scrub(m, roots))}</li>" for m in messages]
    body = f"<ul>{''.join(items[:LISTED])}</ul>"
    if len(items) > LISTED:
        rest = items[LISTED:MAX_LISTED]
        more = f"<summary>{len(items) - LISTED} more</summary><ul>{''.join(rest)}</ul>"
        if len(items) > MAX_LISTED:
            more += f'<p class="note">The first {MAX_LISTED:,} of {len(items):,} are listed.</p>'
        body += f"<details>{more}</details>"
    return body


def _pixel_size(inputs: PageInputs) -> list[Action]:
    """Return the card asking for the pixel size of the images that have none."""
    files = inputs.manifest.files
    missing = len(files) - calibrated(files)
    if not missing:
        return []
    return [
        Action(
            "check",
            f"Give the pixel size: {missing} of {plural(len(files), 'image')} "
            f"{'has' if missing == 1 else 'have'} none",
            "Without it, nothing in these images can be measured in micrometres.",
            (
                "Find it in the microscope's settings or in the original files.",
                "State it on the notebook's pixel size card, or with the calibrate command.",
                "Run preprocessing again. No pixel value changes.",
            ),
            sections=("data",),
        )
    ]


def _channels(inputs: PageInputs, codes: set[str]) -> list[Action]:
    """Return the card of the channels that some repeats lack."""
    gaps = channel_gaps(inputs, repeats_by_condition(inputs))
    if not gaps:
        return []
    return [
        Action(
            "check" if MISSING_CHANNEL in codes else "know",
            "A channel is not in every repeat"
            if len(gaps) == 1
            else "Channels not in every repeat",
            " ".join(gaps),
            (
                "If it was imaged there, check that the files were exported with all channels.",
                "If it was not, use this channel only where it exists.",
            ),
            sections=("data",),
        )
    ]


def _drawn_masks(shots: Sequence[Shot]) -> str:
    """Return how each mask is drawn on the fields, in words (one colour on all of them)."""
    colours = ("yellow", "light blue")
    words = {
        m.mask_id: f"blue: outside {m.mask_id}"
        if m.region
        else f"{colours[m.colour]} lines: {m.mask_id}"
        for shot in shots
        for m in shot.masks
    }
    text = "; ".join(words.values())
    return text[:1].upper() + text[1:]


def _fields_shown(inputs: PageInputs, shots: Sequence[tuple[str, Shot]]) -> str:
    """Return what the fields show of each image, and which conditions are not among them."""
    centres = {s.centre for _, s in shots}
    part = "the middle of one field" if centres == {True} else "one field"
    if len(centres) > 1:
        part += " (its middle where objects are outlined)"
    text = f"Shown: {part} per condition."
    conditions = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    outlined = outlined_masks(inputs)
    masked = {conditions[p] for m, p in mask_files(inputs) if m in outlined and p in conditions}
    if lacking := sorted(set(conditions.values()) - masked):
        text += f" No picture of {named(lacking)}: none of these masks can be shown there."
    if len(masked) > len(shots):
        text += f" The first {len(shots)} of {len(masked)} conditions with masks."
    return text


_MASK_STATES = (  # state, changed, kind, title, steps
    (
        REFUSED,
        False,
        "problem",
        "{} refused",
        ("Read the reason below and correct the mask files.", "Run the mask step again."),
    ),
    (
        NO_LONGER,
        False,
        "check",
        "{} to check again",
        ("Run the mask step again: the files are the ones this run recorded.",),
    ),
    (
        NO_LONGER,
        True,
        "check",
        "{} no longer as recorded",
        (
            "If the change is right, run preprocessing again, then the mask step.",
            "If it is not, put the earlier files back.",
        ),
    ),
)


def _mask_states(inputs: PageInputs) -> list[Action]:
    """Return a card for the refused masks, those to check again and those that changed."""
    files, found = inputs.masks.files, []
    for state, changed, kind, title, steps in _MASK_STATES:
        those = [f for f in files if (f.state, f.changed) == (state, changed)]
        if those:
            found.append(
                Action(
                    kind,
                    title.format(plural(len(those), "mask file")),
                    f"{len(those)} of {plural(len(files), 'mask file')}.",
                    steps,
                    _messages([f"{f.path}: {f.message}" for f in those], inputs.roots),
                    ("masks",),
                )
            )
    return found


def _masks(inputs: PageInputs, outliers: set[str]) -> list[Action]:
    """Return the cards of the masks' states, then the one to look at the outlines."""
    found = _mask_states(inputs)
    masks = outlined_masks(inputs)
    shots = field_shots(inputs, outliers) if masks else []
    shown = "".join(
        picture_html(inputs.pictures.get(shot.key), condition, ", ".join(shot.channels))
        for condition, shot in shots
    )
    if shown:
        drawn = _drawn_masks([shot for _, shot in shots])
        lines = mask_content_lines(inputs.masks)
        counted = "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in lines) + "</ul>" if lines else ""
        found.append(
            Action(
                "look",
                "See whether the masks follow the image",
                "The format of the mask files can be checked; whether they fit the images cannot, "
                "so look at them.",
                (
                    "Look for objects that are merged, split, missed or drawn on the background.",
                    "Compare the conditions: an error in one condition only looks like an effect "
                    "of that condition. Correct the segmentation before measuring.",
                ),
                counted + f'<div class="pictures">{shown}</div><p class="figure-legend">'
                f"{esc(f'{drawn}. {_fields_shown(inputs, shots)}')} Each picture has "
                "its own display range.</p>",
                ("masks",),
            )
        )
    return found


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
        counts = [(errors, "error"), (len(issues) - errors, "warning")]
        said = " and ".join(plural(n, word) for n, word in counts if n)
        cards.append(
            Action(
                "problem" if errors else "check",
                CHECK_TITLES.get(code) or code.replace("_", " ").capitalize(),
                f"{said} of this kind ({code}).",
                (scrub(steps[0], inputs.roots),)
                if one
                else ("Read the messages below, and what each asks for.",),
                _messages([_said(i, with_action=not one) for i in issues], inputs.roots),
                ("data", "images", "identity"),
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
    found: list[Action] = []
    handled: set[str] = set()
    shifts: list[SharedShift] = []
    images: list[StandOut] = []
    if intensity is not None:
        shifts, images = shared_shifts(inputs, intensity), standing_out(intensity)
        found += [_shift_action(inputs, intensity, s, i) for i, s in enumerate(shifts)]
        if images:
            found.append(_images_action(inputs, intensity, images))
        found += _other_repeats(inputs, intensity, shifts)
        handled |= {REPEAT_INTENSITY_SHIFT, IMAGE_INTENSITY_OUTLIER}
    found += _identity_actions(inputs, shifts)
    if identity is not None:
        handled |= {f.code for f in identity.findings}
    sized = _pixel_size(inputs)  # the card of W_AXIS_UNCALIBRATED too
    handled |= {AXIS_UNCALIBRATED} if sized else set()
    found += sized
    gaps = _channels(inputs, codes)
    handled |= {MISSING_CHANNEL} if gaps else set()
    found += _general(inputs, handled) + gaps
    found += _masks(inputs, {i.path for i in images})
    answered = {key for a in found for key in a.sections}
    for s in sections:
        if s.key not in answered and {"check", "problem"} & set(s.chips):
            kind = "problem" if "problem" in s.chips else "check"
            steps = (f"Open “{s.title}” under All the details.",)
            found.append(
                Action(kind, f"{s.title}: something to check", s.headline, steps, "", (s.key,))
            )
    order = {"problem": 0, "check": 1, "know": 2, "look": 3}
    return sorted(found, key=lambda a: order[a.kind])


def action_card(action: Action, index: int, total: int) -> str:
    """Return one action's card."""
    steps = "".join(f"<li>{esc(s)}</li>" for s in action.steps)
    return (
        f'<section class="card action" id="action-{index}"><p class="note">{chip(action.kind)} '
        f"{index} of {total}</p><h2>{esc(action.title)}</h2><p>{esc(action.found)}</p>"
        f'<div class="do"><h3>What to do</h3><ol>{steps}</ol></div>{action.body}</section>'
    )


def todo_card(found: Sequence[Action], linked: bool = True) -> str:
    """Return the page's first card: the actions, each linking to its card when it is there."""
    if not found:
        return (
            '<section class="card" id="todo"><h2>Before you analyse</h2><p>No check named '
            "anything to look at. See below what was checked, and what could not be.</p></section>"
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
        f'<section class="card" id="todo"><h2>Before you analyse: {count} to look at</h2>'
        f"{rows}</section>"
    )


__all__ = ["Action", "action_card", "actions", "picture_html", "todo_card"]
