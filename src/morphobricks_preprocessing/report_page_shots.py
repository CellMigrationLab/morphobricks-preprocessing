"""Which pictures the report page shows, and why (design ``html-report.md`` section 7).

:func:`plan` is deterministic and pure. The images a check names come first, so that they are the
last left out, each check's worst beside a typical one (:mod:`.report_page_pair`); then those a mask
does not match, one image in each of its channels, one picture of the masks per condition
(:mod:`.report_page_mask_shots`); for each shared difference between repeats, the same condition in
every repeat; three time points of a few films (:mod:`.report_page_films`); more pictures of the
masks, or without masks one image per condition. :mod:`.report_page_pictures` reads them, in this
order, within the page's limits.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from statistics import median

import numpy as np
from morphobricks_normalization.summaries import ImageSummary

from ._report_text import texts
from .image_checks import closest_pair, image_checks, set_apart
from .image_checks_model import CheckResult, Flag
from .image_focus import least_sharp
from .image_groups import most_unusual
from .image_groups import typical_of as middle_of
from .image_qc_table import IDENTITY
from .image_type import RGB
from .intensity import TISSUE_MOSTLY_LOST, UNLIKE, IntensityReport
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_cores import core_shots
from .report_page_design import several_channels
from .report_page_example import nearest_first
from .report_page_film_checks import dark_points
from .report_page_films import SIDE, film_key, shown_films
from .report_page_findings import (
    SharedShift,
    beside_swaps,
    recorded_value,
    same_repeat,
)
from .report_page_front import listed_time_points
from .report_page_image_checks import scores, zero_images
from .report_page_mask_shots import FIELDS, IN_DOUBT, mask_shots
from .report_page_model import ALL_IMAGES, LARGE, NO_REPEATS, PageInputs, Shot
from .report_page_objects import percent_text
from .report_page_one_image import own_shifts, unexplained
from .report_page_outlines import alone_shots
from .report_page_pair import pair_shots
from .report_page_repeats import HIGH, MEDIAN
from .report_page_room import by_turn
from .report_page_saturation import most_saturated, saturated, share_text
from .report_page_slices import OverLimit, over_limit
from .signal_checks import FIELD
from .stack_sum import summed

say = texts("shots")

SHIFTS = 3
"""Shared differences shown with pictures at most."""
REPEATS = 4
"""Repeats shown for one shared difference at most."""
CHANNELS = 8
"""Channels of one image shown at most."""


def shown_condition(shift: SharedShift) -> str:
    """Return the condition whose repeats are shown: the one with the largest difference."""
    return max(shift.comparisons, key=lambda c: (c.fold or 0.0, c.condition)).condition


def shift_shots(
    inputs: PageInputs, intensity: IntensityReport, shift: SharedShift, index: int
) -> list[tuple[str, Shot]]:
    """Return ``(repeat ID, shot)`` of one shared difference, always with the one apart."""
    condition = shown_condition(shift)
    members: dict[str, list[tuple[str, float]]] = {}
    for s in intensity.summaries:
        value = recorded_value(s, shift.channel, shift.statistic)
        if s.condition == condition and value is not None:
            members.setdefault(s.biological_repeat, []).append((s.source_relative_path, value))
    folders = sorted(members, key=lambda r: inputs.repeat_order(condition, r))
    if len(folders) > REPEATS:
        one = next(f for f in folders if inputs.repeat(condition, f) == shift.repeat)
        folders = [f for f in folders if f == one or f in folders[: REPEATS - 1]][:REPEATS]
    return [
        (
            inputs.repeat(condition, folder),
            Shot(
                f"shift-{index}-{i}",
                middle_of(dict(members[folder])),
                (shift.channel,),
                f"shift-{index}",
                side=LARGE,
            ),
        )
        for i, folder in enumerate(folders)
    ]


def typical_of(
    intensity: IntensityReport, summary: ImageSummary, channel: str, statistic: str, named: set[str]
) -> str | None:
    """Return the image of the same repeat with the middle value; never one of ``named``.

    Without one, of the other repeats of the condition.
    """
    elsewhere = [
        s
        for s in intensity.summaries
        if s.condition == summary.condition and s.biological_repeat != summary.biological_repeat
    ]
    for group in (same_repeat(intensity, summary), elsewhere):
        others = [
            (s.source_relative_path, value)
            for s in group
            if (value := recorded_value(s, channel, statistic)) is not None
            and s.source_relative_path not in named
        ]
        if others:
            return middle_of(dict(others))
    return None


def check_flags(inputs: PageInputs, result: CheckResult) -> list[tuple[Flag, str]]:
    """Return what a check of single images names, each with a typical image and its score."""
    intensity, named, found = inputs.findings.intensity, set_apart(inputs), []
    known = {s.source_relative_path: s for s in (intensity.summaries if intensity else ())}
    for flag, score in zip(result.flags, scores(inputs, result), strict=True):
        path, of = flag.images[0], HIGH if flag.measure == HIGH else MEDIAN
        if path in known and (flag.typical is None or flag.typical in named):
            typical = typical_of(intensity, known[path], flag.channel, of, named)
            flag = replace(flag, typical=typical)
        found.append((flag, score if result.code == UNLIKE else f"{flag.channel}: {score}"))
    return found


SHARP = 4
"""Images of one channel shown at most in the section on focus."""


def sharp_flags(inputs: PageInputs) -> dict[str, list[tuple[Flag, str]]]:
    """Return, by channel, its least sharp image, then those the check names in it.

    Each with its score and a typical image. At most :data:`SHARP` of one channel.
    """
    if summed(inputs.run_report):  # a sum hides a blur
        return {}
    result, found = image_checks(inputs).less_sharp, {}
    flags = {(f.channel, f.images): f for f in (*least_sharp(inputs), *result.flags)}
    for flag, score in check_flags(inputs, replace(result, flags=tuple(flags.values()))):
        found.setdefault(flag.channel, []).append((flag, score))
    return {channel: found[channel][:SHARP] for channel in sorted(found)}


def unlike_flags(inputs: PageInputs) -> list[tuple[Flag, str]]:
    """Return the images unlike the others, else the most unusual one; each with a typical one."""
    result = image_checks(inputs).unlike
    flags = most_unusual(inputs, least=1)
    return check_flags(inputs, replace(result, flags=tuple(flags)))


def cut_flags(inputs: PageInputs) -> tuple[list[tuple[Flag, str]], float | None]:
    """Return the images whose signal is cut off, with their score, and at which value.

    Of the first kind found: saturated in the file, at the limit of a camera, or at 0; in slices of
    Z-stacks, at the highest value or at 0 (which a maximum projection does not show: no value).
    """
    intensity, value = inputs.findings.intensity, None
    if lines := saturated(inputs):
        value = float(np.iinfo(inputs.manifest.dtype).max)
        found = [
            (path, channel, say("saturated", share=share_text(*of, short=True)))
            for _, path, channel, *of in lines
        ]
    elif limits := inputs.groups.limits:
        value = float(limits[0].limit)
        found = [(f.path, f.channel, say("at_limit", n=f.pixels, limit=f.limit)) for f in limits
                 if f.limit == value]  # fmt: skip
    elif zeros := zero_images(inputs):
        value = 0.0
        found = [(z.path, z.channel, say("at_zero", share=percent_text(z.share))) for z in zeros]
    elif cut := over_limit(inputs):
        found, value = _cut_slices(inputs, cut)
    elif most := most_saturated(inputs):  # none is named: the one with most of such pixels
        value, (path, channel, *of) = float(np.iinfo(inputs.manifest.dtype).max), most
        found = [(path, channel, say("saturated", share=share_text(*of, short=True)))]
    else:
        return [], None
    known = {s.source_relative_path: s for s in (intensity.summaries if intensity else ())}
    named = {path for path, *_ in found} | set_apart(inputs)
    if len({path for path, *_ in found}) == len(inputs.manifest.files):  # one shows them all
        found = found[:1]
    return [
        (Flag((path,), channel, typical=typical_of(intensity, known[path], channel, HIGH, named)
              if path in known else None), said)
        for path, channel, said in found
    ], value  # fmt: skip


def _cut_slices(
    inputs: PageInputs, cut: Sequence[OverLimit]
) -> tuple[list[tuple[str, str, str]], float | None]:
    """Return the Z-stacks with slices cut off, of the first kind found, and at which value."""
    kind = min(c.kind for c in cut)  # "high" before "zero"
    mine = sorted((c for c in cut if c.kind == kind), key=lambda c: -c.most)
    found = [
        (c.slices.path, c.slices.channel, say("in_a_slice", share=percent_text(c.most))[kind])
        for c in mine
    ]
    entry = next(f for f in inputs.manifest.files if f.relative_path == mine[0].slices.path)
    bits = entry.significant_bits or 8 * np.dtype(inputs.manifest.dtype).itemsize
    return found, float(2**bits - 1) if kind == "high" else None


def _of_stacks(inputs: PageInputs, shots: Sequence[Shot]) -> list[Shot]:
    """Return the shots, those of a Z-stack as its maximum projection.

    At the middle time point, the one its sum is of; one cut off, where most pixels are.
    """
    stacks = {f.relative_path: f for f in inputs.manifest.files if f.image_kind == VOLUME}
    worst = {(c.slices.path, c.slices.channel): c.t for c in over_limit(inputs) if c.kind == "high"}
    found = []
    for shot in shots:
        if entry := stacks.get(shot.path):
            middle, key = entry.t_count // 2, (shot.path, shot.channels[0])
            t = worst.get(key, middle) if shot.cut is not None else middle
            shot = replace(shot, maximum=True, t=t)
        found.append(shot)
    return found


def tissue_shares(inputs: PageInputs) -> list[tuple[str, float]]:
    """Return the share of tissue of each colour image, from the run's own report."""
    tissue = ((inputs.run_report or {}).get(FIELD) or {}).get("tissue") or {"images": ()}
    return [(i["image"], i["tissue_fraction"]) for i in tissue["images"]]


def tissue_flags(inputs: PageInputs) -> list[tuple[Flag, str]]:
    """Return the images with least tissue, with a typical one of their repeat and their score.

    Those the check names, else the one with least. From the shares of the run's own report.
    """
    intensity = inputs.findings.intensity
    share = dict(tissue_shares(inputs))
    warnings = () if intensity is None else intensity.warnings
    lost = [p for i in warnings if i.code == TISSUE_MOSTLY_LOST for p in i.items]
    known = {s.source_relative_path: s for s in (intensity.summaries if intensity else ())}
    found = []
    for path in lost or sorted(share, key=lambda p: (share[p], p))[:1]:
        others = same_repeat(intensity, known[path]) if path in known else ()
        others = [s.source_relative_path for s in others if s.source_relative_path not in lost]
        others = [(p, share[p]) for p in others if p in share]
        said = say("tissue", share=percent_text(share[path])) if path in share else ""
        flag = Flag((path,), typical=middle_of(dict(others)) if others else None)
        found.append((flag, said))
    return found


def doubt_flags(inputs: PageInputs) -> list[tuple[Flag, str]]:
    """Return an image of each well or dish whose channel is in doubt, beside one of another."""
    if not several_channels(inputs):
        return []
    findings, images, named = unexplained(inputs), {}, set_apart(inputs)
    for f in sorted(inputs.manifest.files, key=lambda f: f.relative_path in named):
        if f.image_kind != VOLUME:
            images.setdefault(f.labels, f)
    doubted, found = {f.unit for f in findings} | beside_swaps(inputs), []
    for f in sorted(findings, key=lambda f: -f.distance):
        near = sorted(images.items(), key=lambda item: (item[0][0] != f.unit[0], item[0]))
        others = [e.relative_path for unit, e in near  # one of the same condition first
                  if unit not in doubted and f.channel in e.channel_ids]  # fmt: skip
        flag = Flag(
            (images[f.unit].relative_path,), f.channel, f.distance, next(iter(others), None)
        )
        place = ", ".join(n for n in inputs.place(f.unit) if n not in (ALL_IMAGES, NO_REPEATS))
        found.append((flag, say("doubt", channel=f.channel, place=place, distance=f.distance)))
    return found


COPIES = 5
"""Pairs of images that are there twice shown at most."""


def twice_flags(inputs: PageInputs) -> list[Flag]:
    """Return every pair of images that are there twice, in the order they are shown."""
    checks = image_checks(inputs)
    every = (*checks.same_file.flags, *checks.same_pixels.flags, *checks.same_field.flags)
    return sorted(every, key=lambda flag: flag.pair.rank)


def twice_shots(inputs: PageInputs) -> list[tuple[Flag, str, tuple[Shot, Shot]]]:
    """Return the first pairs of images that are there twice, how they were found, and pictures.

    Those across conditions first, then across repeats.
    """
    entries, checks = {e.relative_path: e for e in inputs.manifest.files}, image_checks(inputs)
    said = {}
    for result in (checks.same_file, checks.same_pixels, checks.same_field):
        said.update(zip(map(id, result.flags), scores(inputs, result), strict=True))
    found = []
    for i, flag in enumerate(twice_flags(inputs)[:COPIES]):
        score = said[id(flag)]
        channels = _field_channel(inputs, entries[flag.images[0]])
        first, second = (
            Shot(f"twice-{i}-{j}", path, channels, f"twice-{i}", side=LARGE)
            for j, path in enumerate(flag.images)
        )
        found.append((flag, score, (first, second)))
    return found


def closest_shots(inputs: PageInputs) -> list[Shot]:
    """Return the pictures of the most alike pair that is not named, in the channel compared."""
    if (flag := closest_pair(inputs)) is None:
        return []
    return [
        Shot(f"closest-{j}", path, (flag.channel,), "closest", side=LARGE, unit="closest")
        for j, path in enumerate(flag.images)
    ]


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


def _examples(inputs: PageInputs) -> list[tuple[str, FileEntry]]:
    """Return ``(condition, plane image)``: the most representative one of each condition."""
    found: dict[str, FileEntry] = {}
    for entry in nearest_first(inputs):
        if entry.image_kind != VOLUME:
            found.setdefault(entry.labels[0], entry)
    return sorted(found.items())


def field_shots(inputs: PageInputs) -> list[tuple[str, Shot]]:
    """Return ``(condition, shot)``: one whole image per condition, for a page without masks."""
    return [
        (condition, Shot(f"field-{i}", e.relative_path, _field_channel(inputs, e), side=LARGE))
        for i, (condition, e) in enumerate(_examples(inputs)[:FIELDS])
    ]


def channel_shots(inputs: PageInputs) -> list[Shot]:
    """Return one image in all its channels together, then in each, in the order of the file.

    One picture for a colour image or one channel.
    """
    examples = _examples(inputs)
    if not examples:
        return []
    # The first condition's example, or the one with the most channels when they differ.
    entry = max((e for _, e in examples), key=lambda e: len(e.channel_ids))
    ids = tuple(entry.channel_ids)
    if inputs.manifest.image_type == RGB or len(ids) < 2:
        return [Shot("example", entry.relative_path, _field_channel(inputs, entry), side=LARGE)]
    together = [Shot("example", entry.relative_path, ids[:3], side=LARGE)]
    return together + _in_each(entry, "channel")


def _in_each(entry: FileEntry, key: str) -> list[Shot]:
    """Return one image in each of its channels."""
    return [
        Shot(f"{key}-{i}", entry.relative_path, (c,), side=LARGE)
        for i, c in enumerate(entry.channel_ids[:CHANNELS])
    ]


def second_shots(inputs: PageInputs) -> list[Shot]:
    """Return the example of the last condition in each of its channels; none in colour.

    Where :func:`channel_shots` shows that one already, the next most representative.
    """
    examples = _examples(inputs)
    if inputs.manifest.image_type == RGB or not examples or len(examples[-1][1].channel_ids) < 2:
        return []
    last, entry = examples[-1]
    shown = channel_shots(inputs)[0].path
    mine = [f for f in nearest_first(inputs) if f.labels[0] == last and f.image_kind != VOLUME]
    return _in_each(next((f for f in mine if f.relative_path != shown), entry), "second")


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


def flags_of(inputs: PageInputs) -> dict[str, tuple[list[tuple[Flag, str]], float | None]]:
    """Return the images each check names, by the name of its figure (:mod:`.report_page_pair`)."""
    checks = image_checks(inputs)
    return {
        "tissue": (tissue_flags(inputs), None),
        "doubt": (doubt_flags(inputs) + check_flags(inputs, checks.channels), None),
        **{f"focus-{i}": (of, None) for i, of in enumerate(sharp_flags(inputs).values())},
        "unlike": (unlike_flags(inputs), None),
        "bright": cut_flags(inputs),
    }


def plan(inputs: PageInputs) -> list[Shot]:
    """Return every picture the page wants, the most useful first, each figure in turn."""
    intensity = inputs.findings.intensity
    flagged: list[Shot] = []
    for key, (flags, cut) in flags_of(inputs).items():
        flagged += pair_shots(inputs, key, [flag for flag, _ in flags], cut)
    flagged += [shot for *_, pair in twice_shots(inputs) for shot in pair] or closest_shots(inputs)
    shifts: list[Shot] = []
    named = set_apart(inputs)
    if intensity is not None:
        for index, shift in enumerate(own_shifts(inputs)[:SHIFTS]):
            shifts += [shot for _, shot in shift_shots(inputs, intensity, shift, index)]
    masks = mask_shots(inputs, named)
    flagged += [m.shot for m in masks if m.why in IN_DOUBT]
    first: dict[str, Shot] = {}  # one picture per condition, before what shows a difference
    for m in masks:
        if m.why not in IN_DOUBT:
            first.setdefault(m.condition, m.shot)
    leading = [*channel_shots(inputs), *first.values()]
    examples = [m.shot for m in masks if m.why not in IN_DOUBT and m.shot not in leading]
    if not masks:
        examples = [shot for _, shot in field_shots(inputs)]
    others = [*alone_shots(inputs), *shifts, *film_shots(inputs), *second_shots(inputs)]
    stacks = summed(inputs.run_report)  # else shown in their own section only
    others = [s for s in others if s.path not in stacks]
    return by_turn(
        [*_of_stacks(inputs, flagged), *leading, *core_shots(inputs), *others, *examples]
    )


__all__ = [
    "SHIFTS",
    "channel_shots",
    "twice_flags",
    "twice_shots",
    "field_shots",
    "film_shots",
    "closest_shots",
    "flags_of",
    "plan",
    "second_shots",
    "shift_shots",
    "shown_condition",
    "tissue_flags",
    "tissue_shares",
]
