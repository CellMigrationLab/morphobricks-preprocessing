"""Which pictures the report page shows, and why (design ``html-report.md`` section 7).

:func:`plan` is deterministic and pure: for each shared difference between repeats, the same
condition in every repeat; one field per condition, with its mask outlines when masks are
recorded; and for the images that stand out most, the image beside a typical one of its repeat.
:mod:`.report_page_pictures` reads them, in this order, within the page's limits.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from .image_qc_table import IDENTITY
from .intensity import IntensityReport
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_findings import (
    SharedShift,
    StandOut,
    recorded_value,
    same_repeat,
    shared_shifts,
    standing_out,
)
from .report_page_model import CHECKED, NO_LONGER, NOT_CHECKED, DrawnMask, PageInputs, Shot

SHIFTS = 3
"""Shared differences shown with pictures at most."""
REPEATS = 4
"""Repeats shown for one shared difference at most."""
PAIRS = 6
"""Images that stand out shown at most, each beside a typical one."""
FIELDS = 12
"""Conditions shown with one field at most."""
MASKS = 2
"""Masks outlined on one field at most."""
RGB, BINARY = "rgb", "binary"
_ORDER = {"instances": 0, BINARY: 1, "parent_labels": 2}


def shown_condition(shift: SharedShift) -> str:
    """Return the condition whose repeats are shown: the one with the largest difference."""
    return max(shift.comparisons, key=lambda c: (c.fold or 0.0, c.condition)).condition


def _middle(members: Sequence[tuple[str, float]]) -> str:
    """Return the path whose value is nearest the median of all (ties to the first path)."""
    centre = median(v for _, v in members)
    return min(members, key=lambda m: (abs(m[1] - centre), m[0]))[0]


def shift_shots(
    inputs: PageInputs, intensity: IntensityReport, shift: SharedShift, index: int
) -> list[tuple[str, Shot]]:
    """Return ``(repeat ID, shot)`` of one shared difference, the dimmest repeat always in."""
    condition = shown_condition(shift)
    members: dict[str, list[tuple[str, float]]] = {}
    for s in intensity.summaries:
        value = recorded_value(s, shift.channel, shift.statistic)
        if s.condition == condition and value is not None:
            members.setdefault(s.biological_repeat, []).append((s.source_relative_path, value))
    folders = sorted(members, key=lambda r: inputs.repeat_order(condition, r))
    if len(folders) > REPEATS:
        lowest = next(c.lowest for c in shift.comparisons if c.condition == condition)
        folders = [f for f in folders if f == lowest or f in folders[: REPEATS - 1]][:REPEATS]
    return [
        (
            inputs.repeat(condition, folder),
            Shot(
                f"shift-{index}-{i}", _middle(members[folder]), (shift.channel,), f"shift-{index}"
            ),
        )
        for i, folder in enumerate(folders)
    ]


def pair_shots(
    intensity: IntensityReport, found: StandOut, named: set[str], index: int
) -> tuple[Shot, Shot | None]:
    """Return an image that stands out and a typical one of its repeat (None without any)."""
    group = f"image-{index}"
    this = Shot(f"{group}-this", found.path, (found.channel,), group)
    others = [
        (s.source_relative_path, value)
        for s in same_repeat(intensity, found.summary)
        if (value := recorded_value(s, found.channel, found.statistic)) is not None
    ]
    others = [o for o in others if o[0] not in named] or others
    if not others:
        return this, None
    return this, Shot(f"{group}-typical", _middle(others), (found.channel,), group)


def outlined_masks(inputs: PageInputs) -> tuple[str, ...]:
    """Return the masks outlined on the fields: instances first, then binary, at most two."""
    files = {mask for mask, _ in mask_files(inputs)}
    declared = [(m, kind) for m, _, kind in inputs.masks.declared if m in files]
    return tuple(m for m, kind in sorted(declared, key=lambda d: (_ORDER.get(d[1], 3), d[0])))[
        :MASKS
    ]


def _field_channel(inputs: PageInputs, masks: Sequence[str], entry: FileEntry) -> tuple[str, ...]:
    """Return the channel a field is shown in, or the three of a colour image.

    The channel its first mask was made from when that was declared; else the channel with the
    largest measured foreground, which shows most of each cell.
    """
    ids = tuple(entry.channel_ids)
    if inputs.manifest.image_type == RGB and len(ids) == 3:
        return ids
    declared = inputs.description.masks if inputs.description is not None else {}
    for mask in masks:
        for channel in (declared[mask].source_channels or ()) if mask in declared else ():
            if channel in ids:
                return (channel,)
    measured: dict[str, list[float]] = {}
    for row in inputs.qc_rows or ():
        channel, share = row.identity[IDENTITY.index("channel")], row.qc.foreground_fraction
        if channel in ids and share is not None:
            measured.setdefault(channel, []).append(share)
    if not measured:
        return ids[:1]
    return (max(sorted(measured), key=lambda c: median(measured[c])),)


def mask_files(inputs: PageInputs) -> dict[tuple[str, str], str]:
    """Return ``{(mask ID, image path): mask path}`` of the files that may be drawn.

    Never a refused file, nor one that is no longer what the run recorded.
    """
    return {
        (f.mask_id, f.image): f.path
        for f in inputs.masks.files
        if f.image
        and (f.state in (CHECKED, NOT_CHECKED) or (f.state == NO_LONGER and not f.changed))
    }


def field_shots(inputs: PageInputs, named: set[str]) -> list[tuple[str, Shot]]:
    """Return ``(condition, shot)``: one field per condition, with its masks when there are any.

    The first image by path that the outlier check does not name and that has the most of the
    masks drawn; with masks to look at, a condition without one is left out. Objects are shown
    on the middle of the plane, where single outlines can be followed; a region (a binary mask)
    on all of it.
    """
    masks, files = outlined_masks(inputs), mask_files(inputs)
    kinds = {m: kind for m, _, kind in inputs.masks.declared}
    by_condition: dict[str, list[FileEntry]] = {}
    # The Z-stacks have their own pictures (report_page_volumes).
    planes = (e for e in inputs.manifest.files if e.image_kind != VOLUME)
    for entry in sorted(planes, key=lambda e: e.relative_path):
        by_condition.setdefault(entry.labels[0], []).append(entry)
    shots: list[tuple[str, Shot]] = []
    for condition, entries in sorted(by_condition.items()):
        # The first of the best: min keeps the order.
        entry = min(
            entries,
            key=lambda e: (
                sum((m, e.relative_path) not in files for m in masks),
                e.relative_path in named,
            ),
        )
        path = entry.relative_path
        drawn = tuple(
            DrawnMask(m, files[m, path], kinds[m] == BINARY, place)
            for place, m in enumerate(masks)
            if (m, path) in files
        )
        if len(shots) == FIELDS or (masks and not drawn):
            continue
        centre = any(not m.region for m in drawn)
        shown = _field_channel(inputs, masks, entry)
        shots.append((condition, Shot(f"field-{len(shots)}", path, shown, "", drawn, centre)))
    return shots


def plan(inputs: PageInputs) -> list[Shot]:
    """Return every picture the page wants, the most useful first."""
    intensity = inputs.findings.intensity
    shots: list[Shot] = []
    found: list[StandOut] = []
    named: set[str] = set()
    if intensity is not None:
        for index, shift in enumerate(shared_shifts(inputs, intensity)[:SHIFTS]):
            shots += [shot for _, shot in shift_shots(inputs, intensity, shift, index)]
        found = standing_out(intensity)
        named = {f.path for f in found}
    shots += [shot for _, shot in field_shots(inputs, named)]
    for index, item in enumerate(found[:PAIRS]):
        shots += [s for s in pair_shots(intensity, item, named, index) if s is not None]
    return shots


__all__ = [
    "PAIRS",
    "SHIFTS",
    "field_shots",
    "mask_files",
    "outlined_masks",
    "pair_shots",
    "plan",
    "shift_shots",
    "shown_condition",
]
