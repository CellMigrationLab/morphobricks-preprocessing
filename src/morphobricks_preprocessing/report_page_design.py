"""What the report page says first about the experiment (design ``html-report.md`` section 3a).

Plain sentences from the recorded design, for "What was checked", "The data" and "Conditions": how
many biological repeats there are (the declared repeat groups, never the folders), whether the
design can show that a difference between conditions is reproducible, a missing pixel size, a Z
projection, and which of the run's warnings are only notes. Pure: counts of what the manifest,
the description and the run's report record; no image is judged and no condition compared.
"""

from __future__ import annotations

import base64
from collections import defaultdict
from collections.abc import Mapping, Sequence

from .manifest_volume import VOLUME
from .report_kit import esc
from .report_page_data import calibrated
from .report_page_model import PageInputs, Picture, repeat_ids
from .validation import plural

NOTE_CODES = frozenset(
    {"hard_linked_file", "near_square_pixels", "planes_read_in_blocks", "svs_baseline_only"}
)
"""Run warnings the page shows as notes: they say how a file was read, and nothing is wrong."""
NAMED_AT_MOST = 6
"""Conditions named in one sentence at most."""
NOT_COMPUTED = "Histograms, normalization and image quality measures are not computed for Z-stacks."


def repeats_by_condition(inputs: PageInputs) -> dict[str, set[str]]:
    """Return each condition's biological repeats by declared repeat ID; empty without them."""
    if inputs.description is None:
        return {}
    ids = repeat_ids(inputs.description)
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


def design_text(inputs: PageInputs) -> str:
    """Return the conditions and the biological repeats in each, as counted."""
    found = repeats_by_condition(inputs)
    if not found:
        conditions = len({f.labels[0] for f in inputs.manifest.files})
        return f"{plural(conditions, 'condition')}, biological repeats not declared"
    sizes = sorted({len(repeats) for repeats in found.values()})
    if len(sizes) == 1:
        each = " in each" if len(found) > 1 else ""
        return f"{plural(len(found), 'condition')}, {plural(sizes[0], 'biological repeat')}{each}"
    return (
        f"{plural(len(found), 'condition')}, {sizes[0]} to {sizes[-1]} biological repeats in each"
    )


def left_out_note(inputs: PageInputs) -> str:
    """Return what the pages' statistics leave out: the run's Z-stacks; empty without one."""
    files = inputs.manifest.files
    stacks = sum(f.image_kind == VOLUME for f in files)
    if not stacks:
        return ""
    if stacks == len(files):
        return f"{NOT_COMPUTED} Every image of this run is a Z-stack, so nothing is shown here."
    return f"Plane images only; {plural(stacks, 'Z-stack')} not included. {NOT_COMPUTED}"


def comparison_text(inputs: PageInputs) -> str:
    """Return what the design allows to be said about a difference between conditions.

    Only the number of biological repeats is read: with one, a difference can be described but
    not shown to be reproducible. Whether the conditions differ is never said.
    """
    found = repeats_by_condition(inputs)
    if not found:
        return "Not known: the run records no declared biological repeats."
    if len(found) == 1:
        text = "This run has one condition, so there is nothing to compare it with."
        return " ".join([text, *channel_gaps(inputs, found)])
    single = [condition for condition, repeats in found.items() if len(repeats) == 1]
    if len(single) == len(found):
        text = (
            "Describe only. Each condition has one biological repeat, so a difference between "
            "conditions cannot be shown to be reproducible."
        )
    elif single:
        text = (
            f"Not for every condition. {named(single)} {'has' if len(single) == 1 else 'have'} "
            "one biological repeat, so a difference from the other conditions cannot be shown "
            "to be reproducible."
        )
    else:
        text = (
            f"The design has {design_text(inputs)}, so whether a difference is reproducible can "
            "be checked across repeats. This page does not compare them."
        )
    return " ".join([text, *channel_gaps(inputs, found)])


def channel_gaps(inputs: PageInputs, found: Mapping[str, set[str]]) -> list[str]:
    """Return one sentence per channel imaged in fewer repeats than its condition has."""
    ids = repeat_ids(inputs.description) if inputs.description is not None else {}
    having: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for entry in inputs.manifest.files:
        for channel in entry.channel_ids:
            repeat = ids.get((entry.labels[0], entry.labels[1]), entry.labels[1])
            having[channel][entry.labels[0]].add(repeat)
    lines = []
    for channel, conditions in sorted(having.items()):
        counts = {c: (len(conditions.get(c, ())), len(repeats)) for c, repeats in found.items()}
        absent = [c for c, (n, _) in counts.items() if n == 0]
        fewer = {c: (n, total) for c, (n, total) in counts.items() if 0 < n < total}
        if absent:
            lines.append(
                f"Channel {channel} was not imaged in {named(absent)}, so it cannot be compared "
                "between that and the other conditions."
                if len(absent) == 1
                else f"Channel {channel} was not imaged in {named(absent)}, so it cannot be "
                "compared between those and the other conditions."
            )
        if fewer:
            lines.append(_fewer_repeats(channel, fewer, len(found)))
    return lines


def _fewer_repeats(channel: str, fewer: Mapping[str, tuple[int, int]], conditions: int) -> str:
    """Return where ``channel`` was imaged in some repeats only, and what one repeat allows."""
    if len(fewer) == conditions and len(set(fewer.values())) == 1:
        n, total = next(iter(fewer.values()))
        text = (
            f"Channel {channel} was imaged in only {n} of the "
            f"{plural(total, 'biological repeat')} of each condition."
        )
    else:
        where = [f"{condition} ({n} of {total})" for condition, (n, total) in fewer.items()]
        text = f"Channel {channel} was not imaged in every biological repeat of {named(where)}."
    if any(n == 1 for n, _ in fewer.values()):
        text += " With one repeat, a difference in this channel can be described only."
    return text


def named(names: Sequence[str]) -> str:
    """Return the names as a list, at most :data:`NAMED_AT_MOST` of them."""
    shown = ", ".join(names[:NAMED_AT_MOST])
    left = len(names) - NAMED_AT_MOST
    return f"{shown} and {left} more" if left > 0 else shown


def pixel_size_text(inputs: PageInputs) -> str:
    """Return what a missing pixel size means and how to give it; empty when none is missing."""
    files = inputs.manifest.files
    missing = len(files) - calibrated(files)
    if not missing:
        return ""
    return (
        f"The pixel size is missing for {missing} of {plural(len(files), 'image')}: nothing "
        "in them can be measured in micrometres. If you know it, state it with the calibrate "
        "command or the notebook's calibration step, then run preprocessing again."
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
    masks = [
        f"{m.mask_id} {'tinted outside' if m.region else 'outlined'}" for m in picture.shot.masks
    ]
    label = f"{title}: {name}, {', '.join((*picture.shot.channels, *masks))}"
    if picture.note:
        label += f" ({picture.note})"
    return (
        f'<figure class="shown{" hot" if hot else ""}"><img src="data:image/png;base64,{data}" '
        f'alt="{esc(label)}" loading="lazy"><figcaption>{caption}</figcaption></figure>'
    )


__all__ = [
    "NOTE_CODES",
    "channel_gaps",
    "comparison_text",
    "design_text",
    "named",
    "picture_html",
    "pixel_size_text",
    "projection_headline",
    "projection_text",
    "repeat_count",
    "repeats_by_condition",
    "sort_issues",
]
