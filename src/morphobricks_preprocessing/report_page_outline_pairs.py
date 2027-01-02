"""The pictures of "Does every object have an outline?": what a check names beside what it compares.

For each mask with a condition or an image named for its outlines, one image of it with its outlines
and one image to compare it with: the same channel, the same part and one display range.
:func:`outline_shots` plans them and :func:`outline_pairs` says which and why. Pure.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from math import pi, prod, sqrt
from statistics import median

from .image_checks import image_checks
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .outline_checks import Counts
from .report_page_mask_shots import drawn_mask, drawn_masks, mask_channel, mask_files
from .report_page_model import PageInputs, Shot
from .report_page_objects import object_counts
from .report_page_outlines import LARGE_PLANE, Missing, outlined

MISSING, EMPTY, NUMBER = "missing", "empty", "number"
"""Why a picture is shown: outlines that may be missing in a condition, an image without any, an
image with an unusual number."""
SIDE = 600
"""The long side of a picture in pixels at most: the whole image, unless its objects are small."""
SMALL = 10
"""Pixels across a typical object on a picture of the whole image: below, its middle is shown."""


@dataclass(frozen=True)
class OutlinePair:
    """The image ``named`` of one mask, and the one ``beside`` it (None: nothing to compare)."""

    mask: str
    why: str
    named: str
    beside: str | None


def middle_image(values: Mapping[str, float]) -> str:
    """Return the image whose value is nearest to the median; of equal ones the first by path."""
    middle = median(values.values())
    return min(values, key=lambda path: (abs(values[path] - middle), path))


def _of_conditions(inputs: PageInputs, found: Missing) -> OutlinePair:
    """Return the condition with the largest ratio beside the one with the lowest."""
    condition = {f.relative_path: f.labels[0] for f in inputs.manifest.files}

    def image(of: str) -> str:
        return middle_image({p: r for p, r in found.each.items() if condition[p] == of})

    most = max(found.conditions, key=lambda c: found.ratios[c])
    least = min(found.ratios, key=lambda c: found.ratios[c])
    return OutlinePair(found.mask, MISSING, image(most), image(least))


def _typical(inputs: PageInputs, counts: Counts, path: str, odd: Collection[str]) -> str | None:
    """Return the image with the middle number of outlines: of the repeat, else the condition."""
    labels = {f.relative_path: f.labels for f in inputs.manifest.files}
    good = {p: n for p, n in counts.objects.items() if n and p not in odd}
    for depth in (2, 1, 0):
        mine = {p: n for p, n in good.items() if labels[p][:depth] == labels[path][:depth]}
        if mine:
            return middle_image(mine)
    return None


def _of_images(inputs: PageInputs, counts: Counts) -> OutlinePair | None:
    """Return the first image without an outline, else with an unusual number, and a typical one."""
    flags = [f for f in image_checks(inputs).outline_number.flags if f.channel == counts.name]
    empty = sorted(p for p, n in counts.objects.items() if not n)
    if len(empty) == len(counts.objects) or not (empty or flags):
        return None
    odd = {*empty, *(flag.images[0] for flag in flags)}
    path = empty[0] if empty else flags[0].images[0]
    return OutlinePair(
        counts.name, EMPTY if empty else NUMBER, path, _typical(inputs, counts, path, odd)
    )


def outline_pairs(inputs: PageInputs) -> dict[str, OutlinePair]:
    """Return the pictures of each mask with a condition or an image named for its outlines."""
    counts = object_counts(inputs)[0]
    found = {m.mask: _of_conditions(inputs, m) for m in outlined(inputs, [c.name for c in counts])
             if m.conditions}  # fmt: skip
    for c in counts:
        if c.name not in found and (pair := _of_images(inputs, c)):
            found[c.name] = pair
    return {name: pair for name, pair in found.items() if name in drawn_masks(inputs)}


def picture_key(mask: str, beside: bool = False) -> str:
    """Return the key of one of the pictures of a mask."""
    return f"outline-{mask}" + ("-beside" if beside else "")


def _small(inputs: PageInputs, mask: str, paths: Collection[str]) -> bool:
    """Return whether the objects would be too small to see on a picture of a whole image."""
    counted = {c.name: c.objects for c in object_counts(inputs)[0]}[mask]
    shapes = {f.relative_path: sorted(f.shape or (0,))[-2:] for f in inputs.manifest.files}
    across = [
        2 * sqrt(i.covered * prod(shapes[i.path]) / counted[i.path] / pi)
        * min(1, SIDE / max(shapes[i.path]))
        for i in inputs.follows.of(mask)
        if i.path in paths and counted.get(i.path)
    ]  # fmt: skip
    return bool(across) and min(across) < SMALL


def _shot(
    inputs: PageInputs, mask: str, entry: FileEntry, beside: bool, small: bool = False
) -> Shot:
    """Return the picture of one image: whole, or its middle for small objects or a large image."""
    channels, _ = mask_channel(inputs, mask, entry)
    unit, path = picture_key(mask), entry.relative_path
    return Shot(
        picture_key(mask, beside),
        path,
        channels,
        unit if len(channels) == 1 else "",
        (drawn_mask(inputs, mask, path),),
        centre=small or prod(sorted(entry.shape or (0,))[-2:]) > LARGE_PLANE,
        side=SIDE,
        unit=unit,
    )


def outline_shots(inputs: PageInputs) -> list[Shot]:
    """Return the pictures of :func:`outline_pairs`; none of a Z-stack or a mask not drawn."""
    entries, files, found = (
        {f.relative_path: f for f in inputs.manifest.files},
        mask_files(inputs),
        [],
    )
    for mask, pair in outline_pairs(inputs).items():
        small = _small(inputs, mask, {pair.named, pair.beside} - {None})
        for path, beside in ((pair.named, False), (pair.beside, True)):
            if path is None or (mask, path) not in files or entries[path].image_kind == VOLUME:
                continue
            found.append(_shot(inputs, mask, entries[path], beside, small))
    return found


__all__ = [
    "EMPTY",
    "MISSING",
    "NUMBER",
    "OutlinePair",
    "middle_image",
    "outline_pairs",
    "outline_shots",
    "picture_key",
]
