"""What the report page says first about the experiment (design ``html-report.md`` section 3a).

Plain sentences from the recorded design, for "At a glance", "The data" and "Conditions": how
many biological repeats there are (the declared repeat groups, never the folders), whether the
design can show that a difference between conditions is reproducible, a missing pixel size, a Z
projection, and which of the run's warnings are only notes. Pure: counts of what the manifest,
the description and the run's report record; no image is judged and no condition compared.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence

from .report_page_data import calibrated
from .report_page_model import PageInputs, repeat_ids
from .validation import plural

NOTE_CODES = frozenset(
    {"hard_linked_file", "near_square_pixels", "planes_read_in_blocks", "svs_baseline_only"}
)
"""Run warnings the page shows as notes: they say how a file was read, and nothing is wrong."""
NAMED_AT_MOST = 6
"""Conditions named in one sentence at most."""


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


def comparison_text(inputs: PageInputs) -> str:
    """Return what the design allows to be said about a difference between conditions.

    Only the number of biological repeats is read: with one, a difference can be described but
    not shown to be reproducible. Whether the conditions differ is never said.
    """
    found = repeats_by_condition(inputs)
    if not found:
        return "Not known: the run records no declared biological repeats."
    if len(found) == 1:
        return "This run has one condition, so there is nothing to compare it with."
    single = [condition for condition, repeats in found.items() if len(repeats) == 1]
    if len(single) == len(found):
        text = (
            "Describe only. Each condition has one biological repeat, so a difference between "
            "conditions cannot be shown to be reproducible."
        )
    elif single:
        text = (
            f"Not for every condition. {_named(single)} {'has' if len(single) == 1 else 'have'} "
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
        gaps = {
            condition: (len(conditions.get(condition, ())), len(repeats))
            for condition, repeats in found.items()
            if len(conditions.get(condition, ())) < len(repeats)
        }
        if not gaps:
            continue
        if len(gaps) == len(found) and len(set(gaps.values())) == 1:
            n, total = next(iter(gaps.values()))
            lines.append(
                f"Channel {channel} was imaged in only {n} of the "
                f"{plural(total, 'biological repeat')} of each condition."
            )
        else:
            where = [f"{condition} ({n} of {total})" for condition, (n, total) in gaps.items()]
            lines.append(
                f"Channel {channel} was not imaged in every biological repeat of {_named(where)}."
            )
    return lines


def _named(names: Sequence[str]) -> str:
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
    planes = sorted({i["z_range"][1] - i["z_range"][0] for i in record["images"]})
    used = f"{planes[0]}" if len(planes) == 1 else f"{planes[0]} to {planes[-1]}"
    return (
        f"{method} projections along Z, each made from {used} planes before this run; the "
        "stacks themselves were not analysed"
    )


def sort_issues(issues: Sequence[Mapping]) -> tuple[list[Mapping], list[Mapping]]:
    """Return the run's recorded issues as ``(to read, notes)``, each in their order.

    An error is never a note, whatever its code.
    """
    notes = [i for i in issues if i.get("code") in NOTE_CODES and i.get("severity") != "error"]
    return [i for i in issues if i not in notes], notes


__all__ = [
    "NOTE_CODES",
    "channel_gaps",
    "comparison_text",
    "design_text",
    "pixel_size_text",
    "projection_text",
    "repeat_count",
    "repeats_by_condition",
    "sort_issues",
]
