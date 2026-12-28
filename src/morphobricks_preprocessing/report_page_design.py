"""What the report page says first about the experiment (design ``html-report.md`` section 3a).

Plain sentences from the recorded design, for "What was checked", "The data" and "Conditions": how
many biological repeats there are (the declared repeat groups, never the folders), whether the
design can show that a difference between conditions is reproducible (from
:data:`MIN_REPRODUCIBLE` biological repeats per condition on; with fewer, comparing is an
exploration), a missing pixel size, a Z
projection, and which of the run's warnings are only notes. Pure: counts of what the manifest,
the description and the run's report record; no image is judged and no condition compared.
"""

from __future__ import annotations

import base64
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence

from .description_rules import SINGLE
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc
from .report_page_data import unsized
from .report_page_front import over_time
from .report_page_model import Action, PageInputs, Picture, scrub
from .report_page_svg import number
from .validation import plural

NOTE_CODES = frozenset(
    {"hard_linked_file", "near_square_pixels", "planes_read_in_blocks", "svs_baseline_only"}
)
"""Run warnings the page shows as notes: they say how a file was read, and nothing is wrong."""
CONTROL_WORD = re.compile(
    r"(?:si|sh|sg)?(controls?|ctrl|ctl|dmso|vehicle|untreated|unstimulated|mock|scrambled?)\d*"
    r"|(wt|wildtype)"
)
"""A whole word that makes a condition's name look like the control (:func:`control_card`).

Also siCtrl or DMSO1; not WT1, which is a gene."""
NAMED_AT_MOST = 6
"""Conditions named in one sentence at most."""
LISTED = 10
"""Messages of one card shown before the rest is folded."""
MAX_LISTED = 2000
"""Messages of one card at most."""
NOT_COMPUTED = "Histograms, normalization and image quality measures are not computed for Z-stacks."


def repeats_by_condition(inputs: PageInputs) -> dict[str, set[str]]:
    """Return each condition's biological repeats by declared repeat ID; empty without them."""
    if inputs.description is None:
        return {}
    ids = inputs.repeat_names
    found: dict[str, set[str]] = defaultdict(set)
    for entry in inputs.manifest.files:
        key = (entry.labels[0], entry.labels[1])
        if key not in ids:
            return {}
        found[key[0]].add(ids[key])
    return dict(sorted(found.items()))


def repeat_count(inputs: PageInputs) -> int | None:
    """Return how many biological repeats the run has; None when none are declared."""
    found = repeats_by_condition(inputs)
    return len(set().union(*found.values())) if found else None


NOT_DESCRIBED = "not described"
"""Said in place of a number of repeats nobody described."""


def shown_repeats(inputs: PageInputs) -> dict[str, int | str]:
    """Return each condition's biological repeats, or that nobody described them."""
    found = {} if undescribed_repeats(inputs) else repeats_by_condition(inputs)
    conditions = {f.labels[0] for f in inputs.manifest.files}
    return {c: len(found.get(c, ())) or NOT_DESCRIBED for c in conditions}


def technical_repeats(files: Iterable[FileEntry]) -> int | str:
    """Return how many technical repeats the images are in, or that nobody described them.

    As ``technical_repeat_count`` of ``experiment_design.csv``: ``single`` is no repeat.
    """
    return len({f.labels[:3] for f in files if f.labels[2] != SINGLE}) or NOT_DESCRIBED


def design_text(inputs: PageInputs) -> str:
    """Return the conditions and the biological repeats in each, as counted."""
    found = repeats_by_condition(inputs)
    if not found:
        conditions = len({f.labels[0] for f in inputs.manifest.files})
        return f"{plural(conditions, 'condition')}, biological repeats not described"
    if undescribed_repeats(inputs):
        return f"{plural(len(found), 'condition')}, biological repeats not described"
    sizes = sorted({len(repeats) for repeats in found.values()})
    if len(sizes) == 1:
        each = " in each" if len(found) > 1 else ""
        return f"{plural(len(found), 'condition')}, {plural(sizes[0], 'biological repeat')}{each}"
    return (
        f"{plural(len(found), 'condition')}, {sizes[0]} to {sizes[-1]} biological repeats in each"
    )


def undescribed_repeats(inputs: PageInputs) -> bool:
    """Return True when no folder says what the biological repeats are.

    Every image is then in the one repeat called ``single``, which the description records as
    one: a count nobody made.
    """
    files = inputs.manifest.files
    return bool(files) and all(f.labels[1] == SINGLE for f in files)


NO_CONDITION = "no condition described"
MIN_REPRODUCIBLE = 3
"""Biological repeats per condition from which a difference can be said to be reproducible, or
not (owner decision of 23 December 2026). With fewer, comparing is an exploration."""
ENOUGH = "Enough biological repeats:"
"""How the answer starts: it is about the number of repeats, never about the conditions."""
_CELLS = "You can compare cells or images between conditions, as an exploration."
_EXPLORE = f"{ENOUGH} no. {_CELLS}"
_UNKNOWN = f"{ENOUGH} not known. {_CELLS}"
_ONE = (
    "This run has one condition, so there are no conditions to compare. You can still compare its "
    "cells or images with each other, as an exploration."
)
_SHORT = "comparing conditions is an exploration"
_NEEDED = (
    f"To say that a difference is reproducible, at least {MIN_REPRODUCIBLE} biological repeats "
    "per condition are needed."
)


def condition_text(inputs: PageInputs, condition: str) -> str:
    """Return a condition as a caption names it, also when none is described."""
    return NO_CONDITION if condition == SINGLE else inputs.condition(condition)


def repeats_question(inputs: PageInputs) -> str:
    """Return the question to ask when the repeats were not described; empty otherwise."""
    most = Counter(f.labels[0] for f in inputs.manifest.files).most_common(1)
    if not undescribed_repeats(inputs) or most[0][1] < 2:
        return ""
    return (
        "Nobody described the biological repeats, so all images of a condition count as one. Are "
        "they from separate patients, animals or cultures? Then put the images of each in a "
        "folder of its own, or describe them as repeats, and run preprocessing again."
    )


def short_comparison(inputs: PageInputs) -> str:
    """Return in a few words what the design allows (:func:`comparison_text` says it whole)."""
    found = repeats_by_condition(inputs)
    if not found:
        return "the biological repeats are not known"
    if len(found) == 1:
        text = "one condition, so no conditions to compare"
    elif undescribed_repeats(inputs):
        text = f"{_SHORT}, the biological repeats are not described"
    elif not (few := [c for c, repeats in found.items() if len(repeats) < MIN_REPRODUCIBLE]):
        text = "enough biological repeats to check a difference between conditions"
    else:
        counts = {len(found[c]) for c in few}
        many = "one biological repeat" if counts == {1} else (
            f"fewer than {MIN_REPRODUCIBLE} biological repeats"
        )  # fmt: skip
        each = "each condition has" if len(few) == len(found) else "some conditions have"
        text = f"{_SHORT}, {each} {many}"
    return text


def channel_orders(inputs: PageInputs) -> list[tuple[str, ...]]:
    """Return the distinct lists of channels, each in the order of the file."""
    return sorted({tuple(f.channel_ids) for f in inputs.manifest.files})


def left_out_note(inputs: PageInputs) -> str:
    """Return what the pages' statistics leave out: the run's Z-stacks; empty without one."""
    files = inputs.manifest.files
    stacks = sum(f.image_kind == VOLUME for f in files)
    if not stacks:
        return ""
    if stacks == len(files):
        return f"{NOT_COMPUTED} Every image of this run is a Z-stack, so nothing is shown here."
    return f"Plane images only; {plural(stacks, 'Z-stack')} not included. {NOT_COMPUTED}"


TIME_POINTS = (
    "The time points of one recording belong together: they are neither repeats nor separate "
    "images, so count the recording once."
)
"""Said wherever images can be compared and some are time points."""


def comparison_text(inputs: PageInputs) -> str:
    """Return what the design allows to be said about a difference between conditions.

    Only the number of biological repeats is read. Cells and images can always be compared, as an
    exploration; that a difference is reproducible can be shown only when every condition has
    :data:`MIN_REPRODUCIBLE` or more. Whether the conditions differ is never said.
    """
    found, together = repeats_by_condition(inputs), TIME_POINTS if over_time(inputs) else ""
    if not found:
        if len({f.labels[0] for f in inputs.manifest.files}) < 2:
            return f"{_ONE} {together}".rstrip()
        return (
            f"{_UNKNOWN} The run records no declared biological repeats, so this cannot show that "
            f"a difference is reproducible. {together}"
        ).rstrip()
    if len(found) == 1:
        return " ".join([_ONE, *filter(None, [together]), *channel_gaps(inputs, found)])
    single = [inputs.condition(c) for c, repeats in found.items() if len(repeats) == 1]
    few = any(len(repeats) < MIN_REPRODUCIBLE for repeats in found.values())
    if undescribed_repeats(inputs):
        see = " (see the question at the top)" if repeats_question(inputs) else ""
        text = (
            f"{_UNKNOWN} Nobody described the biological repeats{see}, so this cannot show that a "
            "difference is reproducible."
        )
    elif len(single) == len(found):
        text = (
            f"{_EXPLORE} Each condition has one biological repeat, so this cannot show that a "
            "difference is reproducible."
        )
    elif single:
        text = (
            f"{_EXPLORE} {named(single)} {'has' if len(single) == 1 else 'have'} one biological "
            "repeat, so this cannot show that a difference from the other conditions is "
            f"reproducible. {_NEEDED}"
        )
    elif few:
        text = f"{_EXPLORE} The design has {design_text(inputs)}. {_NEEDED}"
    else:
        text = (
            f"{ENOUGH} yes. The design has {design_text(inputs)}, so whether a difference is "
            "reproducible can be checked across repeats. You can also compare cells or images. "
            "Only the number of repeats is looked at here; this page does not compare the "
            "conditions."
        )
    return " ".join([text, *filter(None, [together]), *channel_gaps(inputs, found)])


def channel_gaps(inputs: PageInputs, found: Mapping[str, set[str]]) -> list[str]:
    """Return one sentence per channel imaged in fewer repeats than its condition has."""
    return [text for _, text, _ in gaps_by_channel(inputs, found)]


def gaps_by_channel(
    inputs: PageInputs, found: Mapping[str, set[str]]
) -> list[tuple[str, str, tuple[str, ...]]]:
    """Return the channels of :func:`channel_gaps`, each with a sentence and its conditions."""
    ids = inputs.repeat_names
    having: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for entry in inputs.manifest.files:
        for channel in entry.channel_ids:
            repeat = ids.get((entry.labels[0], entry.labels[1]), entry.labels[1])
            having[channel][entry.labels[0]].add(repeat)
    lines = []
    for channel, conditions in sorted(having.items()):
        counts = {c: (len(conditions.get(c, ())), len(repeats)) for c, repeats in found.items()}
        absent = [inputs.condition(c) for c, (n, _) in counts.items() if n == 0]
        fewer = {
            inputs.condition(c): (n, total) for c, (n, total) in counts.items() if 0 < n < total
        }
        lacking = tuple(c for c, (n, total) in counts.items() if n < total)
        if absent:
            those = "that" if len(absent) == 1 else "those"
            text = (
                f"Channel {channel} was not imaged in {named(absent)}, so it cannot be compared "
                f"between {those} and the other conditions."
            )
            lines.append((channel, text, lacking))
        if fewer:
            lines.append((channel, _fewer_repeats(channel, fewer, len(found)), lacking))
    return lines


def _fewer_repeats(channel: str, fewer: Mapping[str, tuple[int, int]], conditions: int) -> str:
    """Return where ``channel`` was imaged in some repeats only, and what few repeats allow."""
    if len(fewer) == conditions and len(set(fewer.values())) == 1:
        n, total = next(iter(fewer.values()))
        text = (
            f"Channel {channel} was imaged in only {n} of the "
            f"{plural(total, 'biological repeat')} of each condition."
        )
    else:
        where = [f"{condition} ({n} of {total})" for condition, (n, total) in fewer.items()]
        text = f"Channel {channel} was not imaged in every biological repeat of {named(where)}."
    least = min(n for n, _ in fewer.values())
    if least < MIN_REPRODUCIBLE:
        few = "one repeat" if least == 1 else f"fewer than {MIN_REPRODUCIBLE} biological repeats"
        text += (
            f" Comparing this channel is then an exploration: with {few}, it cannot show that a "
            "difference is reproducible."
        )
    return text


def named(names: Sequence[str]) -> str:
    """Return the names as a list, at most :data:`NAMED_AT_MOST` of them."""
    shown = ", ".join(names[:NAMED_AT_MOST])
    left = len(names) - NAMED_AT_MOST
    return f"{shown} and {left} more" if left > 0 else shown


def _like_a_control(names: Sequence[str]) -> list[str]:
    """Return the names holding a :data:`CONTROL_WORD` that not every name holds."""
    words = [
        re.split(r"[\W_]+", re.sub(r"wild[\W_]+type", "wildtype", n.casefold())) for n in names
    ]
    held = [{m[1] or m[2] for w in of if (m := CONTROL_WORD.fullmatch(w))} for of in words]
    shared = set.intersection(*held)
    return [
        name
        for name, of, found in zip(names, words, held, strict=True)
        if found - shared and not {"positive", "pos"} & set(of)
    ]


def control_card(inputs: PageInputs) -> list[Action]:
    """Return the question whether a condition named like a control is the control.

    Only when the description marks none. Without such a name nothing is asked: the description
    does not record that there is no control, so the page cannot tell it from a missing answer.
    """
    described = {} if inputs.description is None else inputs.description.conditions
    if len(described) < 2 or any(c.reference for c in described.values()):
        return []
    names = _like_a_control([inputs.condition(c.source_folder) for c in described.values()])
    if not names:
        return []
    which = " or ".join(names) if len(names) < 3 else f"one of {named(names)}"
    return [
        Action(
            "check",
            f"No control is marked. Is {which} the control?",
            "The description does not say what each condition is compared with, so later steps "
            "cannot know which one is the control. Nothing on this page depends on it.",
            (
                "If one is the control: in the notebook, open this experiment again and choose it "
                "under “What is each condition compared against?” (step 1), then run "
                "preprocessing again. The command line has no option for this.",
                "If there is no control, nothing needs to be done.",
            ),
            "",
            ("conditions",),
            "no control is marked",
            compare=False,
        )
    ]


def pixel_size_text(inputs: PageInputs) -> str:
    """Return what a missing pixel size means and how to give it; empty when none is unknown."""
    files = inputs.manifest.files
    missing = unsized(files)
    if not missing:
        return ""
    return (
        f"The pixel size is missing for {missing} of {plural(len(files), 'image')}: nothing "
        "in them can be measured in micrometres. If you know it, state it on the notebook's "
        "pixel size card, or type: morphobricks-preprocessing calibrate FOLDER --size . XY 0.5 um "
        "(with your folder and number). Then run preprocessing again."
    )


def projection_text(inputs: PageInputs) -> str:
    """Return how the images were projected along Z, from the manifest; empty when they were not."""
    record = inputs.manifest.projection
    if not record:
        return ""
    method = {"max": "maximum"}.get(record["method"], record["method"])
    counts = _planes_projected(record)
    planes = sorted({n for n in counts if n > 1})
    if not planes:
        return "every image had one plane, so none was projected"
    used = f"{planes[0]}" if len(planes) == 1 else f"{planes[0]} to {planes[-1]}"
    text = (
        f"{method} projections along Z, each made from {used} planes before this run; the "
        "stacks themselves were not analysed"
    )
    single = sum(n == 1 for n in counts)
    return text + (f". {plural(single, 'image')} had one plane" if single else "")


def projection_headline(inputs: PageInputs) -> str:
    """Return the projection in one sentence for a headline, with a leading space, or nothing."""
    counts = _planes_projected(inputs.manifest.projection or {"images": []})
    projected = sum(n > 1 for n in counts)
    if not projected:
        return ""
    if projected == len(counts):
        return " The images are Z projections."
    return f" {projected} of {plural(len(counts), 'image')} are Z projections."


def _planes_projected(record: Mapping) -> list[int]:
    """Return how many planes each image of the projection record was made from."""
    return [image["z_range"][1] - image["z_range"][0] for image in record["images"]]


def sort_issues(issues: Sequence[Mapping]) -> tuple[list[Mapping], list[Mapping]]:
    """Return the run's recorded issues as ``(to read, notes)``, each in their order.

    An error is never a note, whatever its code.
    """
    notes = [i for i in issues if i.get("code") in NOTE_CODES and i.get("severity") != "error"]
    return [i for i in issues if i not in notes], notes


UNPAIRED = "repeat_missing_conditions"
"""The code of the warning about repeats that are not in every condition."""
PAIR = (
    "If the same animal, culture or day has another folder name in another condition (similar "
    "names do not show that), pair the folders on the notebook's Replicates page and save the "
    "description again."
)
"""When to pair folders: said of that warning, in its card and in the table of the warnings."""


def pairing_advice(issues: Iterable[Mapping]) -> list[Mapping]:
    """Return recorded ``issues``, the one on repeats that lack a condition with :data:`PAIR`."""
    advice = f"No action is needed if a repeat was not made for a condition. {PAIR}"
    return [{**i, "action": advice} if i.get("code") == UNPAIRED else i for i in issues]


def messages_html(messages: Sequence[str], roots: Sequence[str]) -> str:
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


def _scale_bar(across: float | None) -> str:
    """Return a scale bar laid over a picture ``across`` micrometres wide; empty when unknown.

    The longest of 1, 2 or 5 times a power of ten that takes at most a quarter of the width.
    """
    if across is None or not 0 < across < math.inf:
        return ""
    unit = 10.0 ** math.floor(math.log10(across / 4))
    length = max(m * unit for m in (1, 2, 5) if m * unit <= across / 4 or m == 1)
    text = f"{length / 1000:g} mm" if length >= 1000 else f"{length:g} µm"
    return f'<span class="scale" style="width:{100 * length / across:.2f}%">{text}</span>'


def _channel_names(channels: Sequence[str]) -> str:
    """Return the channels' names laid over a picture, each colour in words (#718).

    A colour image, whose channels are its red, green and blue, is only called one. The names take
    one line, cut with "..." when longer than the picture is wide; hovering shows them whole.
    """
    if len(channels) != 3:
        text = ", ".join(channels)
    elif tuple(channels) == ("R", "G", "B"):
        text = "colour image"
    else:
        red, green, blue = channels
        text = f"red: {red} · green: {green} · blue: {blue}"
    return f'<span class="channel" title="{esc(text)}">{esc(text)}</span>'


def _shown_range(picture: Picture) -> str:
    """Return the values drawn black and white, for the caption; empty when not known."""
    if picture.png is not None and len(picture.shot.channels) == 3:
        return "each colour stretched for display"
    if picture.low is None or picture.high is None:
        return ""
    return f"grey range {number(picture.low)} to {number(picture.high)}"


def picture_html(picture: Picture | None, title: str, note: str = "", hot: bool = False) -> str:
    """Return one picture with its caption, or why it is not shown; empty without a picture."""
    if picture is None:
        return ""
    name = picture.shot.path.rsplit("/", 1)[-1]
    scale = _scale_bar(picture.across)
    no_scale = "" if scale or picture.png is None else "no scale bar: pixel size not known"
    told = (picture.plane, note, _shown_range(picture), no_scale, picture.note)
    lines = [name, *(p for p in told if p)]
    caption = f"<strong>{esc(title)}</strong><br>{esc(' · '.join(lines))}"
    if picture.png is None:
        return (
            f'<figure class="shown"><p class="note">Not shown: {esc(picture.reason)}.</p>'
            f"<figcaption>{caption}</figcaption></figure>"
        )
    data = base64.b64encode(picture.png).decode("ascii")
    masks = [
        f"{m.mask_id} {'tinted outside' if m.region else 'outlined'}" for m in picture.shot.masks
    ]
    label = f"{title}: {name}, {', '.join((*picture.shot.channels, *masks))}"
    if picture.note:
        label += f" ({picture.note})"
    numbers = "".join(
        f'<span class="number" style="left:{100 * x:.1f}%;top:{100 * y:.1f}%">{n}</span>'
        for n, x, y in picture.numbers
    )
    return (
        f'<figure class="shown{" hot" if hot else ""}"><span class="view">'
        f'<img src="data:image/png;base64,{data}" alt="{esc(label)}" loading="lazy">'
        f"{numbers}{_channel_names(picture.shot.channels)}{scale}</span>"
        f"<figcaption>{caption}</figcaption></figure>"
    )


__all__ = [
    "MIN_REPRODUCIBLE",
    "NOTE_CODES",
    "NAMED_AT_MOST",
    "channel_gaps",
    "channel_orders",
    "comparison_text",
    "control_card",
    "design_text",
    "messages_html",
    "named",
    "picture_html",
    "pixel_size_text",
    "projection_headline",
    "projection_text",
    "repeat_count",
    "gaps_by_channel",
    "pairing_advice",
    "repeats_question",
    "undescribed_repeats",
    "short_comparison",
    "shown_repeats",
    "repeats_by_condition",
    "sort_issues",
    "technical_repeats",
]
