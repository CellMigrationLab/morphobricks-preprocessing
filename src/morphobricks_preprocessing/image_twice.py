"""Is the same field there twice, in two images, or a part of it? Found without reading a pixel.

A run keeps two things of each channel of an image it read (:mod:`.small_copy`), and
:func:`same_fields` uses both. All images of one pixel size are compared, whatever their condition:

1. **bright spots** (:mod:`.image_points`): two images whose spots lie on each other after a turn
   and a move show one field, or share a part of it. Two images are compared in a channel both have,
   the one with the best spots in the run. A crop is compared with a larger image by its strongest
   spots, as many as the larger one has in such an area. A repetitive staining or
   pattern can make different fields look alike;
2. **small copies**, of 64 x 64 tile means (:class:`.illumination.TileMeans`), only where one of two
   images of one size has too few spots. Each is divided by the usual one of its channel and size
   (from :data:`FEWEST_FLAT` images), so that uneven light and fixed dirt, the same in every image,
   are not taken for one field; then the logarithm, without its smooth part (:data:`SMOOTH`). The
   likeness of two images is their highest correlation over a shift of :data:`SHIFT` small pixels
   each way, an eighth of the image, and that of the **least alike channel** counts. From
   :data:`ALIKE` the two are named. Spots that lie at the very same place in both images may be warm
   pixels of the camera, so the small copies of their channel must then agree too; the others may
   differ, as with another stain. Where they cannot tell, the images count as not compared.

**Few things in the field.** One cell looks like any other one, so an image with a few things in it
matches many by chance. :func:`things` says of how many separate things a small copy is made: the
fewer, the more alike two images must be (:data:`CHANCE`), and under :data:`FEWEST_THINGS` a channel
is not compared, nor one that holds only noise (:data:`LEAST_NEIGHBOUR`). An image without a channel
left is not checked, and said so.

Named are the links of a chain: three images alike give two pairs. It must be fast for thousands
of images: a first look at a quarter of the size leaves few pairs to measure. Pure.
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
from scipy import ndimage

from .illumination import GRID, LightImage
from .image_points import (
    FEWEST_SPOTS,
    MOST_SPOTS,
    Groups,
    Match,
    candidates,
    groups_of,
    match,
    worth,
)

VERSION = "4"
FIELD = "images_twice"
"""The key of ``discovery_report.json``."""
SAME_FILE, SAME_PIXELS = "same_image_twice", "same_pixels_twice"
SAME_VALUES, SAME_FIELD = "same_values", "same_field_twice"
"""How a pair was found. ``same_values``: the histograms are equal, the pixels were not compared."""
ALIKE = 0.5
"""Two images are named from this likeness on (0 to 1): well above that of different fields, and
under that of one field moved by a tenth of the image."""
SHIFT = 8
FEWEST_FLAT = 10
SMOOTH = 8.0
"""The spread, in small pixels, of the smooth part taken away."""
FEWEST_THINGS = 12.0
CHANCE = 2.7
"""Two images are alike by chance up to about this over the square root of their number of things:
2.3 at most in 80,000 pairs of each of seven kinds of made-up fields."""
LEAST_NEIGHBOUR = 0.2
"""The least correlation of a small pixel with the next one: under it a channel holds only noise."""
_COARSE, _FIRST_LOOK = 2, 0.3
"""The first look: small pixels taken together along each side, and its limit."""
_BLOCK = 256
_HARDLY = 1.0
"""Up to this turn, in degrees, the small copies of two images can be compared."""

NOT_READ, SMALL, EMPTY = "images_not_read", "small_images", "nearly_empty"
OTHER_SIZE, IMAGE_SIZE = "other_pixel_size", "other_image_size"
FEW_SPOTS, IN_PLACE = "few_spots", "spots_in_place"
"""Why an image is not compared (in words: ``reasons`` of ``image_findings.toml``)."""


@dataclass(frozen=True)
class Alike:
    """Two images, by path, that show the same: how much, and in which channel.

    ``score`` is the part of the spots that meet, with the ``spots`` they were found by; else the
    likeness of the small copies in the least alike channel. ``alike`` and ``differ`` are the
    channels whose small copies agree and do not, where the images were hardly moved. ``scale`` is
    how many pixels, along a side, make one of the reduced image the spots are measured in.
    """

    first: str
    second: str
    score: float
    channel: str | None = None
    spots: Match | None = None
    alike: tuple[str, ...] = ()
    differ: tuple[str, ...] = ()
    scale: int = 1


def _spectrum(patterns: np.ndarray) -> np.ndarray:
    return np.fft.fft2(patterns).astype(np.complex64)


def patterns(grids: np.ndarray, usual: np.ndarray | float) -> np.ndarray:
    """Return small copies ``(images, GRID, GRID)`` as patterns of mean 0 and length 1."""
    log = np.log(grids.astype(np.float32) / np.maximum(usual, 1e-3) + 0.05)
    log -= ndimage.gaussian_filter(log, (0, SMOOTH, SMOOTH), mode="nearest")
    log -= log.mean((1, 2), keepdims=True)
    length = np.sqrt(np.square(log).sum((1, 2), keepdims=True))
    return log / np.maximum(length, 1e-9)


def things(found: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return of how many separate things each pattern is made, and how like its neighbours it is.

    The first is the number of small pixels that make the pattern over the size of one thing (the
    sum of its squared correlations with itself, moved): about 1 for one cell, however large.
    """
    itself = np.fft.ifft2(np.abs(np.fft.fft2(found)) ** 2).real
    pixels = 1 / np.maximum((found**4).sum((1, 2)), 1e-12)
    size = np.maximum(np.square(itself).sum((1, 2)), 1e-12)
    return pixels / size, (itself[:, 0, 1] + itself[:, 1, 0]) / 2


@dataclass
class _Channel:
    """One channel of a group of images: their patterns, and the likeness each must reach.

    ``limit`` is infinite for an image that cannot be compared in this channel.
    """

    name: str
    found: np.ndarray
    limit: np.ndarray

    @property
    def usable(self) -> np.ndarray:
        """Which images can be compared."""
        return np.isfinite(self.limit)


def _channel(name: str, images: Sequence[LightImage]) -> _Channel:
    """Return the patterns of one channel; without a small copy, none."""
    found = np.zeros((len(images), GRID, GRID), np.float32)
    limit = np.full(len(images), np.inf)
    sizes: dict[tuple[int, int], list[int]] = {}
    for i, image in enumerate(images):
        if image.light is not None and image.light.get(name) is not None:
            sizes.setdefault(image.size, []).append(i)
    for members in sizes.values():
        grids = np.stack([images[i].light[name] for i in members])
        usual = np.median(grids, axis=0) if len(members) >= FEWEST_FLAT else 1.0
        for start in range(0, len(members), _BLOCK):
            part = members[start : start + _BLOCK]
            found[part] = patterns(grids[start : start + _BLOCK], usual)
            number, neighbour = things(found[part])
            # Divided by the usual one, an empty image is the usual one upside down.
            signal = things(patterns(grids[start : start + _BLOCK], 1.0))[1] >= LEAST_NEIGHBOUR
            able = signal & (number >= FEWEST_THINGS) & (neighbour >= LEAST_NEIGHBOUR)
            limit[part] = np.where(able, np.maximum(ALIKE, CHANCE / np.sqrt(number)), np.inf)
    return _Channel(name, found, limit)


def _coarse(found: np.ndarray) -> np.ndarray:
    """Return patterns a quarter of the size, of length 1."""
    side = GRID // _COARSE
    small = found.reshape(-1, side, _COARSE, side, _COARSE).mean((2, 4))
    return small / np.maximum(np.sqrt(np.square(small).sum((1, 2), keepdims=True)), 1e-9)


def _candidates(
    channels: Sequence[_Channel], asked: np.ndarray, size: np.ndarray
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Yield the pairs worth measuring, block by block, from their first common channel.

    Two images are compared where ``asked``, ``(images, kinds)``, has no kind in common, and their
    ``size``, a number for each, is the same.
    """
    usable = np.stack([c.usable for c in channels], axis=1).astype(np.float32)
    count, reach = len(usable), SHIFT // _COARSE
    for k, channel in enumerate(channels):
        small = _coarse(channel.found)
        flat = small.reshape(count, -1)
        for start in range(0, count, _BLOCK):
            rows = slice(start, start + _BLOCK)
            wanted = (channel.usable[rows, None] & channel.usable[None, start:]) & (
                usable[rows, :k] @ usable[start:, :k].T == 0
            )
            wanted &= (asked[rows] @ asked[start:].T == 0) & (size[rows, None] == size[start:])
            wanted = np.triu(wanted, 1)
            if not wanted.any():
                continue
            best = np.zeros(wanted.shape, np.float32)
            for y in range(-reach, reach + 1):
                for x in range(-reach, reach + 1):
                    moved = np.roll(small[rows], (y, x), (1, 2)).reshape(best.shape[0], -1)
                    np.maximum(best, moved @ flat[start:].T, out=best)
            first, second = np.nonzero(wanted & (best >= _FIRST_LOOK))
            yield first + start, second + start


def _likeness(channel: _Channel, first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """Return how alike pairs of images are in one channel: the best over all shifts."""
    near = np.r_[0 : SHIFT + 1, -SHIFT:0]
    both = _spectrum(channel.found[first]) * np.conj(_spectrum(channel.found[second]))
    return np.fft.ifft2(both).real[:, near[:, None], near].max((1, 2))


def _measured(
    channels: Sequence[_Channel], first: np.ndarray, second: np.ndarray
) -> Iterator[tuple[int, int, float, str]]:
    """Yield ``(image, image, likeness, least alike channel)`` of the pairs that are alike.

    That is in every channel in which both can be compared, and in one at least.
    """
    for start in range(0, len(first), _BLOCK):
        a, b = first[start : start + _BLOCK], second[start : start + _BLOCK]
        least, where = np.full(len(a), np.inf), np.zeros(len(a), int)
        alike = np.ones(len(a), bool)
        for k, channel in enumerate(channels):
            at = np.flatnonzero(alike & channel.usable[a] & channel.usable[b])
            if at.size == 0:
                continue
            score = _likeness(channel, a[at], b[at])
            alike[at] = score >= np.maximum(channel.limit[a[at]], channel.limit[b[at]])
            lower = score < least[at]
            least[at[lower]], where[at[lower]] = score[lower], k
        for i in np.flatnonzero(alike & np.isfinite(least)):
            yield int(a[i]), int(b[i]), float(least[i]), channels[where[i]].name


def _agreement(channels: Sequence[_Channel], a: int, b: int) -> dict[str, bool]:
    """Return the channels in which two images are alike (true) or not; not those in doubt."""
    found = {}
    for channel in channels:
        if channel.usable[a] and channel.usable[b]:
            score = _likeness(channel, np.array([a]), np.array([b]))[0]
            alike = score >= max(channel.limit[a], channel.limit[b])
            if alike or score < ALIKE:
                found[channel.name] = bool(alike)
    return found


def chained(pairs: Iterable[Alike], known: Iterable[Sequence[str]] = ()) -> list[Alike]:
    """Return the strongest pairs that link all images alike: one fewer than the images linked.

    ``known`` are images, two by two, that are linked already.
    """
    group: dict[str, str] = {}

    def top(path: str) -> str:
        while group.get(path, path) != path:
            path = group[path]
        return path

    for first, second in known:
        group[top(second)] = top(first)
    kept = []
    for pair in sorted(pairs, key=lambda p: (-p.score, p.first, p.second)):
        a, b = top(pair.first), top(pair.second)
        if a != b:
            group[b] = a
            kept.append(pair)
    return kept


class Copies(NamedTuple):
    """An image as :func:`same_fields` compares it.

    ``spots`` are its bright spots by channel, ``by`` how much it was reduced for them. Only images
    with one ``size_group``, a number for their pixel size, are compared. An image taken over from
    the earlier run has no ``light``.
    """

    image: LightImage
    spots: Mapping[str, np.ndarray]
    size_group: int = 0
    by: int = 1


class Fields(NamedTuple):
    """What :func:`same_fields` found: the ``pairs`` that show one field.

    ``reasons`` says why an image was not compared. ``compared`` is the number of pairs looked at,
    and ``closest`` the one with most of the spots it needs, of those that are not named.
    """

    pairs: list[Alike]
    reasons: dict[str, str]
    compared: int
    closest: Alike | None


def same_fields(
    images: Iterable[Copies], workers: int = 1, known: Iterable[Sequence[str]] = ()
) -> Fields:
    """Return the pairs of ``images`` that show one field, and what was compared.

    ``known`` are the pairs, by path, the earlier run found among images taken over from it. Give
    planes only: the time points of a film and the slices of a stack are expected to be alike.
    """
    scales: dict[int, list[Copies]] = {}
    reasons, found, compared, near = {}, [], 0, []
    for copies in sorted(images, key=lambda copies: copies.image.path):
        if min(copies.image.size) < 2 * GRID:
            reasons[copies.image.path] = SMALL
        else:
            scales.setdefault(copies.size_group, []).append(copies)
    most = max(scales.values(), key=len, default=())
    for members in scales.values():
        pairs, why, number, closest = _of_one_pixel_size(members, workers)
        found, compared = found + pairs, compared + number
        near += [closest] if closest else []
        apart = [] if members is most else [copies.image.path for copies in members]
        reasons |= {**dict.fromkeys(apart, OTHER_SIZE), **why}
    named = {path for pair in found for path in (pair.first, pair.second)}
    reasons = {p: why for p, why in reasons.items() if p not in named}
    return Fields(chained(found, known), reasons, compared, max(near, key=_part, default=None))


def _part(pair: Alike) -> tuple[float, str, str]:
    """Return how many of the spots it needs meet in a pair, then its images: the order of pairs."""
    return pair.spots.matched / pair.spots.least, pair.second, pair.first


def _of_one_pixel_size(members: Sequence[Copies], workers: int) -> Fields:
    """Return the pairs of images of one pixel size, and what was compared."""
    images = [copies.image for copies in members]
    names = sorted({name for image in images for name in image.channels})
    channels = [_channel(name, images) for name in names]
    sizes = np.array([image.size for image in images])
    found: dict[tuple[int, int], Alike] = {}
    unsure: dict[str, str] = {}
    spotted, missed, near, both = [], np.zeros(len(images), bool), [], []
    for table in _tables(members, sizes):
        able = [[g is not None for g in of] for of in table.groups.values()]
        spotted += [np.array(of) & table.own for of in able]
        missed |= table.seen & ~np.any([*able, np.zeros(len(images), bool)], axis=0)
        both.append((np.array(able, bool).reshape(-1, len(images)).T, table.own))
        near.append(_by_spots(images, channels, table, workers, (found, unsure)))
    kinds = np.array(spotted, bool).reshape(-1, len(images)).T
    size = np.unique(sizes, axis=0, return_inverse=True)[1].ravel()
    for first, second in _candidates(channels, kinds.astype(np.float32), size):
        for a, b, score, name in _measured(channels, first, second):
            found[a, b] = Alike(images[a].path, images[b].path, round(score, 2), name)
    by = np.array([copies.by for copies in members])
    missed |= by != np.bincount(by).argmax()
    mixed = size.any() or np.ptp(by) > 0
    usable = np.any([c.usable for c in channels], axis=0)
    few = ~kinds.any(axis=1)
    for i, image in enumerate(images):
        if few[i] and not usable[i]:
            unsure[image.path] = NOT_READ if image.light is None else EMPTY
        elif missed[i] and mixed:
            unsure[image.path] = IMAGE_SIZE
        elif few[i] and not few.all():
            unsure[image.path] = FEW_SPOTS
    usable = np.stack([c.usable for c in channels], axis=1) if channels else kinds[:, :0]
    compared = _number(both, usable, size)
    return Fields(
        list(found.values()), unsure, compared, max(filter(None, near), key=_part, default=None)
    )


def _number(
    spotted: Sequence[tuple[np.ndarray, np.ndarray]], usable: np.ndarray, size: np.ndarray
) -> int:
    """Return how many pairs of images were compared, by their spots or their small copies.

    ``spotted`` has for each table which images have spots in which channel, and its own images;
    ``usable`` the channels in which the small copy of an image can be compared with one of the
    same ``size``.
    """
    number, copies = 0, usable.astype(np.float32)
    for start in range(0, len(usable), _BLOCK):
        rows = slice(start, start + _BLOCK)
        seen = (copies[rows] @ copies[start:].T > 0) & (size[rows, None] == size[start:])
        for able, own in spotted:
            spots = able.astype(np.float32)
            together = spots[rows] @ spots[start:].T > 0
            seen |= together & (own[rows, None] | own[start:])
        number += int(np.triu(seen, 1).sum())
    return number


class _Table(NamedTuple):
    """Images whose spots are compared at once: all reduced by ``by``.

    ``groups`` are those of every image by channel. ``own`` are the images over half the size of the
    largest, ``seen`` these and all smaller ones; pairs of two smaller ones are in a later table.
    """

    groups: dict[str, list[Groups | None]]
    own: np.ndarray
    seen: np.ndarray
    by: int


def _tables(members: Sequence[Copies], sizes: np.ndarray) -> Iterator[_Table]:
    """Yield the tables that together hold every pair of images once, the largest images first.

    A small image has its 100 spots closer together than a large one has in the same place: of a
    smaller image, as many of the strongest are taken as its part of the largest one's area.
    """
    area, by = sizes.prod(axis=1), np.array([copies.by for copies in members])
    left = np.ones(len(members), bool)
    while left.any():
        top = int(np.argmax(area * left))
        same = by == by[top]
        own, seen = left & same & (area > area[top] / 2), same & (area <= area[top])
        number = np.where(own, MOST_SPOTS, np.ceil(MOST_SPOTS * area / area[top])).astype(int)
        spots = [
            {name: found[: number[i]] for name, found in copies.spots.items()} if seen[i] else {}
            for i, copies in enumerate(members)
        ]
        yield _Table(_spot_groups(spots), own, seen, int(by[top]))
        left &= ~own


def _by_spots(
    images: Sequence[LightImage],
    channels: Sequence[_Channel],
    table: _Table,
    workers: int,
    result: tuple[dict[tuple[int, int], Alike], dict[str, str]],
) -> Alike | None:
    """Add the pairs of a table whose spots meet to ``result``, and the images it cannot tell of.

    Returns the pair with most of the spots it needs, of those that are not one field.
    """
    (found, unsure), under = result, []
    for name, of in table.groups.items():
        pairs, weak = candidates(of, workers)
        for a, b in pairs:
            if (a, b) in found or not (table.own[a] or table.own[b]):
                continue
            first, second = images[a], images[b]
            larger = np.prod(first.size) >= np.prod(second.size)
            best = match(of[a], of[b]) if larger else match(of[b], of[a])
            if not best.one_field:
                under += _under(first, second, name, best, table.by)
                continue
            agree = {}
            reach = min(first.size) * SHIFT / GRID / table.by
            near = best.turn <= _HARDLY and best.move <= reach
            if near and first.size == second.size:
                agree = _agreement(channels, a, b)
            if best.in_place and first.size == second.size and not agree.get(name):
                if name not in agree and (first.light or second.light):
                    unsure |= dict.fromkeys((first.path, second.path), IN_PLACE)
                continue
            score = round(best.matched / best.shared, 2)
            told = [tuple(n for n, same in agree.items() if same == want) for want in (True, False)]
            found[a, b] = Alike(first.path, second.path, score, name, best, *told, table.by)
        for a, b in weak:
            if (table.own[a] or table.own[b]) and (a, b) not in found:
                best = match(of[a], of[b], weak=True)
                under += _under(images[a], images[b], name, best, table.by)
    return max(under, key=_part, default=None)


def _under(first: LightImage, second: LightImage, name: str, best: Match, by: int) -> list[Alike]:
    """Return two images that are not one field as a pair; none when no spots meet."""
    if not best.matched or best.one_field:
        return []
    score = round(best.matched / best.shared, 2)
    return [Alike(first.path, second.path, score, name, best, scale=by)]


def _spot_groups(spots: Sequence[Mapping[str, np.ndarray]]) -> dict[str, list[Groups | None]]:
    """Return the groups of four spots of every image, for the channels to compare them in.

    That with the best spots, and one more for images with too few spots in those before it.
    """
    total: dict[str, float] = {}
    for of in spots:
        for name, found in of.items():
            total[name] = total.get(name, 0) + worth(found)
    chosen: dict[str, list[Groups | None]] = {}
    left = np.ones(len(spots), bool)
    for name in sorted(total, key=lambda name: (-total[name], name)):
        able = np.array([len(of.get(name, ())) >= FEWEST_SPOTS for of in spots])
        if (able & left).any():
            chosen[name] = [groups_of(of[name]) if name in of else None for of in spots]
            left &= ~able
    return chosen


def pair_data(pair: Alike, found: str, how: str = "") -> dict:
    """Return a pair as data for the run's report; ``how`` is a key of :data:`TURNS`."""
    images = [pair.first, pair.second]
    data = {"images": images, "found": found, "score": pair.score, "channel": pair.channel}
    by = pair.spots
    spots = None
    if by is not None:
        spots = {"matched": by.matched, "shared": by.shared, "share": round(by.share, 2)}
        spots |= {"turn": round(by.turn, 1), "shift": round(by.move * pair.scale)}
        spots |= {"alike": [*pair.alike], "differ": [*pair.differ]}
        turn, start = by.onto[0], by.onto[1] * pair.scale
        spots["onto"] = [round(math.degrees(cmath.phase(turn)), 2), start.real, start.imag]
    return {**data, "how": how, "spots": spots}


def same_values(keys: Mapping[str, object]) -> list[list[str]]:
    """Return the images, by path, whose ``keys`` are equal, together and in order."""
    same: dict[object, list[str]] = {}
    for path, key in sorted(keys.items()):
        if key is not None:
            same.setdefault(key, []).append(path)
    return [paths for paths in same.values() if len(paths) > 1]


TURNS = {
    "same": lambda a: a,
    "turned_180": lambda a: a[::-1, ::-1],
    "mirrored": lambda a: a[:, ::-1],
    "mirrored_180": lambda a: a[::-1],
    "turned_90": lambda a: np.rot90(a),
    "turned_270": lambda a: np.rot90(a, 3),
    "mirrored_90": lambda a: a.T,
    "mirrored_270": lambda a: np.rot90(a, 2).T,
}
"""How an image can be a copy of another one, each with what turns the copy back."""


def same_pixels(first: Sequence[np.ndarray], second: Sequence[np.ndarray]) -> str | None:
    """Return the :data:`TURNS` that makes all channels of two images equal; None without one."""
    for name, turn in TURNS.items():
        if all(np.array_equal(a, turn(b)) for a, b in zip(first, second, strict=True)):
            return name
    return None


__all__ = [
    "ALIKE",
    "EMPTY",
    "FEW_SPOTS",
    "FIELD",
    "IN_PLACE",
    "NOT_READ",
    "SAME_FIELD",
    "SAME_FILE",
    "SAME_PIXELS",
    "SAME_VALUES",
    "TURNS",
    "VERSION",
    "Alike",
    "Copies",
    "Fields",
    "pair_data",
    "patterns",
    "same_fields",
    "same_pixels",
    "same_values",
    "things",
]
