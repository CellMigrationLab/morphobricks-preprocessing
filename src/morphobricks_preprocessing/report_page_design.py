"""What the report page says first about the experiment (design ``html-report.md`` section 3a).

Plain sentences from the recorded design, for the sections on what was imaged and on the files: how
many biological repeats there are (the declared repeat groups, never the folders), the repeats a
condition lacks, a control that may not be marked, and which of the run's warnings are only notes.
Pure: counts of what the manifest, the description and the run's report record; no image is judged
and no condition compared.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence

from ._report_text import texts
from .description_rules import SINGLE
from .image_type import RGB
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc, folded, note_html
from .report_page_model import ALL_IMAGES, NO_REPEATS, About, Action, PageInputs, scrub
from .stack_sum import summed
from .validation import plural

say = texts("design")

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
_NUMBERED = re.compile(r"(?:ch|c|channel)?[ _-]?\d+", re.IGNORECASE)
"""A channel ID that says only which channel it is, not what it shows."""
NAMED_AT_MOST, CONDITIONS_AT_MOST = 6, 3
"""Conditions named in one sentence at most."""
NAMED_FILES = 6
"""Files named in one recorded message at most."""
LISTED = 10
"""Messages of one card shown before the rest is folded."""
MAX_LISTED = 2000
"""Messages of one card at most."""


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


NOT_DESCRIBED = say("not_described")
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
        return say("repeats_not_described", conditions=conditions)
    if undescribed_repeats(inputs):
        return say("found_not_described", n=len(found))
    sizes = sorted({len(repeats) for repeats in found.values()})
    if len(sizes) == 1:
        each = say("in_each") if len(found) > 1 else ""
        return (
            f"{plural(len(found), 'condition')}, {plural(sizes[0], say('biological_repeat'))}{each}"
        )
    return say("repeats_range", n=len(found), fewest=sizes[0], most=sizes[-1])


def undescribed_repeats(inputs: PageInputs) -> bool:
    """Return True when no folder says what the biological repeats are.

    Every image is then in the one repeat called ``single``, which the description records as
    one: a count nobody made.
    """
    files = inputs.manifest.files
    return bool(files) and all(f.labels[1] == SINGLE for f in files)


_PROJECTED = re.compile(r"(?i)z[-_ ]?proj|projection|(?<![a-z])max(?![a-z])")
"""Said in the name of a projection, as Fiji (``MAX_``) and others write it."""
NO_CONDITION = say("no_condition")
MIN_REPRODUCIBLE = 3
"""Biological repeats per condition from which a difference can be said to be reproducible, or
not (owner decision of 23 December 2026). With fewer, comparing is an exploration."""


def condition_text(inputs: PageInputs, condition: str) -> str:
    """Return a condition as a caption names it, also when none is described."""
    return NO_CONDITION if condition == SINGLE else inputs.condition(condition)


def sample_text(inputs: PageInputs, path: str) -> str:
    """Return the condition and the biological repeat of an image, as far as they are described."""
    labels = next((f.labels for f in inputs.manifest.files if f.relative_path == path), None)
    if labels is None:
        return ""
    return ", ".join(p for p in inputs.place(labels)[:2] if p not in (ALL_IMAGES, NO_REPEATS))


def repeats_question(inputs: PageInputs) -> str:
    """Return the question to ask when the repeats were not described; empty otherwise."""
    most = Counter(f.labels[0] for f in inputs.manifest.files).most_common(1)
    if not undescribed_repeats(inputs) or most[0][1] < 2:
        return ""
    return say("nobody_described")


def channel_orders(inputs: PageInputs) -> list[tuple[str, ...]]:
    """Return the distinct lists of channels, each in the order of the file."""
    return sorted({tuple(f.channel_ids) for f in inputs.manifest.files})


def several_channels(inputs: PageInputs) -> bool:
    """Return whether two channels could be mistaken for each other; never in a colour image."""
    return inputs.manifest.image_type != RGB and any(len(c) > 1 for c in channel_orders(inputs))


def left_out_note(inputs: PageInputs) -> str:
    """Return what the pages' statistics leave out: the run's Z-stacks; empty without one."""
    files = inputs.manifest.files
    kept = {f.relative_path for f in files if f.image_kind == VOLUME}
    stacks = len(kept - summed(inputs.run_report))
    some = say("planes_only", stacks=stacks)
    return _part_of(stacks, len(files), some, say("only_stacks"))


def _part_of(part: int, total: int, some: str, every: str) -> str:
    """Return what is said when ``part`` of the images are concerned; nothing when none is."""
    return "" if not part else every if part == total else some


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
            text = say(
                "channel_missing", channel=channel, absent=in_conditions(absent), those=those
            )
            lines.append((channel, text, lacking))
        if fewer:
            lines.append((channel, _fewer_repeats(channel, fewer, len(found)), lacking))
    return lines


def _fewer_repeats(channel: str, fewer: Mapping[str, tuple[int, int]], conditions: int) -> str:
    """Return where ``channel`` was imaged in some repeats only, and what few repeats allow."""
    if len(fewer) == conditions and len(set(fewer.values())) == 1:
        n, total = next(iter(fewer.values()))
        text = say("channel_some_repeats", channel=channel, n=n, total=total)
    else:
        where = [f"{condition} ({n} of {total})" for condition, (n, total) in fewer.items()]
        text = say("channel_not_every_repeat", channel=channel, where=in_conditions(where))
    least = min(n for n, _ in fewer.values())
    if least < MIN_REPRODUCIBLE:
        few = (
            say("a_repeat")
            if least == 1
            else say("fewer_biological_repeats", min_reproducible=MIN_REPRODUCIBLE)
        )
        text += say("channel_exploration", few=few)
    return text


def named(names: Sequence[str], most: int = NAMED_AT_MOST) -> str:
    """Return the names as a list, at most ``most`` of them."""
    shown = ", ".join(names[:most])
    left = len(names) - most
    return say("more", shown=shown, left=left) if left > 0 else shown


def in_conditions(names: Sequence[str]) -> str:
    """Return conditions as a list for a title or an answer: their names can be long."""
    return named(names, CONDITIONS_AT_MOST)


def short_names(inputs: PageInputs, paths: Iterable[str]) -> list[str]:
    """Return the file name of each image, with its folders where the run holds the name twice."""
    count = Counter(f.relative_path.rsplit("/", 1)[-1] for f in inputs.manifest.files)
    return [p if count[name := p.rsplit("/", 1)[-1]] > 1 else name for p in paths]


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
    """Return the note asking whether a condition named like a control is the control.

    Only when the description marks none. Without such a name nothing is asked: the description
    does not record that there is no control, so the page cannot tell it from a missing answer.
    """
    described = {} if inputs.description is None else inputs.description.conditions
    if len(described) < 2 or any(c.reference for c in described.values()):
        return []
    names = _like_a_control([inputs.condition(c.source_folder) for c in described.values()])
    if not names:
        return []
    which = " or ".join(names) if len(names) < 3 else say("one_of", names=named(names))
    return [Action(**say("control", which=which), about=About("no_control_marked"), compare=False)]


ONE_REPEAT = "one_repeat_per_condition"


def one_repeat_card(inputs: PageInputs) -> list[Action]:
    """Return the note that conditions have one biological repeat or one image; none without any."""
    images = Counter(f.labels[0] for f in inputs.manifest.files)
    repeats = {c: len({f.labels[1] for f in inputs.manifest.files if f.labels[0] == c})
               for c in images}  # fmt: skip
    few = sorted(c for c, n in repeats.items() if n < 2)
    if not few:
        return []
    title = say("no_repeats") if undescribed_repeats(inputs) else say("one_repeat")
    if sum(images.values()) == len(images):
        title = say("one_image")
    title = title[len(images) > 1]
    if len(few) < len(images):
        title = say("some_repeats", names=in_conditions([condition_text(inputs, c) for c in few]))
    about = About(ONE_REPEAT, conditions=tuple(few))
    return [Action(**say("few_repeats", title=title), about=about, compare=False)]


def names_card(inputs: PageInputs) -> list[Action]:
    """Return the card asking what the channels show; none when a name says it."""
    declared = {} if inputs.description is None else inputs.description.channels
    ids = list(dict.fromkeys(c for order in channel_orders(inputs) for c in order))
    unnamed = [
        c
        for c in ids
        if _NUMBERED.fullmatch(c) and not (c in declared and declared[c].display_name)
    ]
    if not unnamed:
        return []
    return [
        Action(
            **say(
                "name_channels",
                unnamed=named(unnamed),
                n=len(unnamed),
                labels=", ".join(unnamed),
            ),
            about=About("channels_without_name", channels=tuple(unnamed)),
            compare=False,
        )
    ]


def projection_text(inputs: PageInputs) -> str:
    """Return how the images were projected along Z, from the manifest; empty when they were not."""
    record = inputs.manifest.projection
    if not record:
        return ""
    method = {"max": "maximum"}.get(record["method"], record["method"])
    counts = planes_projected(inputs)
    planes = sorted({n for n in counts if n > 1})
    if not planes:
        return say("projection_one_plane")
    used = f"{planes[0]}" if len(planes) == 1 else f"{planes[0]} to {planes[-1]}"
    text = say("projection", method=method, used=used)
    single = sum(n == 1 for n in counts)
    return text + (say("projection_some_one_plane", single=single) if single else "")


def projection_headline(inputs: PageInputs) -> str:
    """Return the projection in one sentence for a headline, with a leading space, or nothing."""
    counts = planes_projected(inputs)
    projected = sum(n > 1 for n in counts)
    some = say("some_projections", projected=projected, n=len(counts))
    return _part_of(projected, len(counts), some, say("are_projections"))


def named_projections(inputs: PageInputs) -> list[str]:
    """Return the images whose file name says that they are projections along Z."""
    paths = [f.relative_path for f in inputs.manifest.files]
    return [path for path in paths if _PROJECTED.search(path.rsplit("/", 1)[-1])]


def planes_projected(inputs: PageInputs) -> list[int]:
    """Return how many planes each image was made from; empty when none is a projection."""
    images = (inputs.manifest.projection or {}).get("images", ())
    return [image["z_range"][1] - image["z_range"][0] for image in images]


def sort_issues(issues: Sequence[Mapping]) -> tuple[list[Mapping], list[Mapping]]:
    """Return the run's recorded issues as ``(to read, notes)``, each in their order.

    An error is never a note, whatever its code.
    """
    notes = [i for i in issues if i.get("code") in NOTE_CODES and i.get("severity") != "error"]
    return [i for i in issues if i not in notes], notes


UNPAIRED = "repeat_missing_conditions"
"""The code of the warning about repeats that are not in every condition."""
PAIR = say("pair")
"""When to pair folders: said of that warning, in its card and in the table of the warnings."""


def _brief(message: str) -> str:
    """Return a recorded message with 4 digits at most, and the first of a long list of files.

    The whole message is in ``discovery_report.json``.
    """

    def digits(found: re.Match) -> str:
        value = float(found[0])
        return f"{value:.4g}" if value < 1000 else f"{value:.0f}"

    message = re.sub(r"(?<![\w./-])\d+\.\d{5,}(?![\w/-]|\.\w)", digits, message)
    parts = message.split("; ")
    if len(parts) <= NAMED_FILES + 2:
        return message
    last = re.search(r"\).*$", parts[-1], re.DOTALL)
    more = say("more_files", n=len(parts) - NAMED_FILES)
    return "; ".join(parts[:NAMED_FILES]) + more + (last[0] if last else "")


_ABOUT = re.compile(
    r"Condition '([^']*)', (?:biological repeat '([^']*)', )?channel (.*)", re.DOTALL
)
_COUNTED = re.compile(r"whether \d+ of its \d+ images (?:are|is an) outliers? ")


def by_reason(inputs: PageInputs, messages: Sequence[str]) -> list[str]:
    """Return recorded messages with one line for each reason, and where it holds at its end."""
    places: dict[str, dict[str, list[str]]] = {}
    for message in messages:
        found = _ABOUT.fullmatch(message)
        condition, repeat, said = found.groups() if found else ("", "", message)
        said = _COUNTED.sub(say("whether_outliers"), said)
        repeats = places.setdefault(said, {}).setdefault(inputs.condition(condition), [])
        repeats += [inputs.repeat(condition, repeat)] if repeat else []
    return [
        said
        if list(of) == [inputs.condition("")]
        else say("where_so", said=said, where=named([*(f"{c} ({', '.join(r)})" if r else c
                                                       for c, r in of.items())]))
        for said, of in places.items()
    ]  # fmt: skip


def messages_html(messages: Sequence[str], roots: Sequence[str]) -> str:
    """Return messages as a list, those past :data:`LISTED` folded."""
    items = [f"<li>{esc(_brief(scrub(m, roots)))}</li>" for m in messages]
    body = f"<ul>{''.join(items[:LISTED])}</ul>"
    if len(items) > LISTED:
        rest = items[LISTED:MAX_LISTED]
        more = f"<ul>{''.join(rest)}</ul>"
        if len(items) > MAX_LISTED:
            more += note_html(say("first_listed", max_listed=MAX_LISTED, n=len(items)))
        body += folded(f"{len(items) - LISTED} more", more)
    return body


__all__ = [
    "MIN_REPRODUCIBLE",
    "NOTE_CODES",
    "NAMED_AT_MOST",
    "by_reason",
    "channel_orders",
    "ONE_REPEAT",
    "control_card",
    "design_text",
    "messages_html",
    "in_conditions",
    "named",
    "names_card",
    "projection_headline",
    "projection_text",
    "gaps_by_channel",
    "repeats_question",
    "undescribed_repeats",
    "shown_repeats",
    "repeats_by_condition",
    "sample_text",
    "several_channels",
    "sort_issues",
    "technical_repeats",
]
