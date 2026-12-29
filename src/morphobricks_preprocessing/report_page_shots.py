"""Which pictures the report page shows, and why (design ``html-report.md`` section 7).

:func:`plan` is deterministic and pure. The images a card names come first, so that they are the
last left out: those that stand out most, each beside a typical one of its repeat; those with much
less tissue and those less sharp than the others, likewise; those a mask does not match. Then one
picture of the masks per condition (:mod:`.report_page_mask_shots`); for each shared difference
between repeats, the same condition in every repeat; three time points of a few films
(:mod:`.report_page_films`); one image in each of its channels; more pictures of the masks, or
without masks one image per condition. :mod:`.report_page_pictures` reads them, in this order,
within the page's limits.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from .image_qc_table import IDENTITY
from .image_type import RGB
from .intensity import TISSUE_MOSTLY_LOST, IntensityReport
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_cores import core_shots
from .report_page_film_checks import dark_points
from .report_page_films import SIDE, film_key, shown_films
from .report_page_findings import (
    SharedShift,
    StandOut,
    recorded_value,
    same_repeat,
    shared_shifts,
    standing_out,
)
from .report_page_front import in_named_series, listed_time_points
from .report_page_mask_shots import FIELDS, IN_DOUBT, mask_shots
from .report_page_model import PageInputs, Shot
from .report_page_outlines import alone_shots
from .report_page_sharpness import compared
from .signal_checks import FIELD

SHIFTS = 3
"""Shared differences shown with pictures at most."""
REPEATS = 4
"""Repeats shown for one shared difference at most."""
PAIRS = 6
"""Images that stand out shown at most, each beside a typical one."""
CHANNELS = 8
"""Channels of one image shown at most."""
CHANNEL_SIDE = 360
"""Pixels on the long side of such a picture at most: it shows the stain, not the detail."""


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


def sharpness_shots(inputs: PageInputs) -> list[Shot]:
    """Return the first images less sharp than their group, each before a typical one.

    The middle of a large image, so that a blur is not lost when the picture is made smaller. The
    typical one has the middle sharpness of the group's images that are not named.
    """
    found = []
    for index, item in enumerate(compared(inputs)[0][:PAIRS]):
        group, channels = f"sharp-{index}", (item.shares[0][0],)
        found.append(Shot(f"{group}-this", item.path, channels, group, centre=True))
        if item.others:
            typical = _middle(item.others)
            found.append(Shot(f"{group}-typical", typical, channels, group, centre=True))
    return found


def tissue_shots(inputs: PageInputs, intensity: IntensityReport) -> list[tuple[str, Shot]]:
    """Return ``(what, shot)`` of the images with much less tissue, each before a typical one.

    The typical one has the middle share of tissue of its repeat's other images, as recorded in
    the run's report; only the image itself when that report is gone.
    """
    lost = [p for i in intensity.warnings if i.code == TISSUE_MOSTLY_LOST for p in i.items]
    tissue = ((inputs.run_report or {}).get(FIELD) or {}).get("tissue") or {"images": ()}
    share = {i["image"]: i["tissue_fraction"] for i in tissue["images"]}
    summaries, found = {s.source_relative_path: s for s in intensity.summaries}, []
    for index, path in enumerate(lost[:PAIRS]):
        channels = tuple(c for f in inputs.manifest.files if f.relative_path == path
                         for c in f.channel_ids)  # fmt: skip
        others = [s.source_relative_path for s in same_repeat(intensity, summaries[path])]
        others = [(p, share[p]) for p in others if p in share and p not in lost]
        found.append(("this image", Shot(f"tissue-{index}-this", path, channels)))
        if others:
            shot = Shot(f"tissue-{index}-typical", _middle(others), channels)
            found.append(("a typical one", shot))
    return found


def _field_channel(inputs: PageInputs, entry: FileEntry) -> tuple[str, ...]:
    """Return the channel a field is shown in, or the three of a colour image.

    The channel with the largest measured foreground, which shows most of each cell.
    """
    ids = tuple(entry.channel_ids)
    if inputs.manifest.image_type == RGB and len(ids) == 3:
        return ids
    measured: dict[str, list[float]] = {}
    for row in inputs.qc_rows or ():
        channel, share = row.identity[IDENTITY.index("channel")], row.qc.foreground_fraction
        if channel in ids and share is not None:
            measured.setdefault(channel, []).append(share)
    if not measured:
        return ids[:1]
    return (max(sorted(measured), key=lambda c: median(measured[c])),)


def _examples(inputs: PageInputs, named: set[str]) -> list[tuple[str, FileEntry]]:
    """Return ``(condition, plane image)``: the first by path that ``named`` does not hold."""
    found: dict[str, FileEntry] = {}
    planes = (e for e in inputs.manifest.files if e.image_kind != VOLUME)
    for entry in sorted(planes, key=lambda e: (e.relative_path in named, e.relative_path)):
        found.setdefault(entry.labels[0], entry)
    return sorted(found.items())


def field_shots(inputs: PageInputs, named: set[str]) -> list[tuple[str, Shot]]:
    """Return ``(condition, shot)``: one whole image per condition, for a page without masks."""
    return [
        (condition, Shot(f"field-{i}", e.relative_path, _field_channel(inputs, e)))
        for i, (condition, e) in enumerate(_examples(inputs, named)[:FIELDS])
    ]


def channel_shots(inputs: PageInputs, named: set[str]) -> list[Shot]:
    """Return one image in each of its channels, in the order of the file.

    None for a colour image or one channel: the page's other pictures show those.
    """
    examples = _examples(inputs, named)
    if inputs.manifest.image_type == RGB or not examples:
        return []
    # The first condition's example, or the one with the most channels when they differ.
    entry = max((e for _, e in examples), key=lambda e: len(e.channel_ids))
    if len(entry.channel_ids) < 2:
        return []
    return [
        Shot(f"channel-{i}", entry.relative_path, (c,), side=CHANNEL_SIDE)
        for i, c in enumerate(entry.channel_ids[:CHANNELS])
    ]


def film_shots(inputs: PageInputs) -> list[Shot]:
    """Return the time points of the films the page shows: three of each (:attr:`.Film.shown`)."""
    entries, found = {e.relative_path: e for e in inputs.manifest.files}, []
    shown = shown_films(inputs.manifest.files, listed_time_points(inputs), dark_points(inputs))
    for index, film in enumerate(shown):
        channels = _field_channel(inputs, entries[film.points[0][0]])
        if film.dark is not None and inputs.manifest.image_type != RGB:
            channels = (film.dark[1],)
        for place, (path, t) in enumerate(film.points[i] for i in film.shown):
            key, group = film_key(index, place), f"film-{index}"
            found.append(Shot(key, path, channels, group, side=SIDE, t=t))
    return found


def plan(inputs: PageInputs) -> list[Shot]:
    """Return every picture the page wants, the most useful first."""
    intensity = inputs.findings.intensity
    flagged: list[Shot] = []
    shifts: list[Shot] = []
    named: set[str] = set()
    if intensity is not None:
        for index, shift in enumerate(shared_shifts(inputs, intensity)[:SHIFTS]):
            shifts += [shot for _, shot in shift_shots(inputs, intensity, shift, index)]
        found = standing_out(intensity)
        named = {f.path for f in found} | set(inputs.findings.smaller)
        moving = in_named_series(inputs)  # time points: no pair of pictures is shown for them
        for index, item in enumerate([f for f in found if f.path not in moving][:PAIRS]):
            flagged += [s for s in pair_shots(intensity, item, named, index) if s is not None]
        flagged += [shot for _, shot in tissue_shots(inputs, intensity)]
    flagged += sharpness_shots(inputs)
    masks = mask_shots(inputs, named)
    flagged += [m.shot for m in masks if m.why in IN_DOUBT]
    first: dict[str, Shot] = {}  # one picture per condition, before what shows a difference
    for m in masks:
        if m.why not in IN_DOUBT:
            first.setdefault(m.condition, m.shot)
    leading = list(first.values())
    examples = [m.shot for m in masks if m.why not in IN_DOUBT and m.shot not in leading]
    if not masks:
        examples = [shot for _, shot in field_shots(inputs, named)]
    others = [*alone_shots(inputs), *shifts, *film_shots(inputs), *channel_shots(inputs, named)]
    return [*flagged, *leading, *core_shots(inputs), *others, *examples]


__all__ = [
    "PAIRS",
    "SHIFTS",
    "channel_shots",
    "field_shots",
    "film_shots",
    "pair_shots",
    "plan",
    "sharpness_shots",
    "shift_shots",
    "shown_condition",
    "tissue_shots",
]
