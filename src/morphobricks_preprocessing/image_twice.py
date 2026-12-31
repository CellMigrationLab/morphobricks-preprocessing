"""Is the same field there twice, in two images, or a part of it? Found without reading a pixel.

A run keeps two things of each channel of an image it read (:mod:`.small_copy`), and
:func:`same_fields` uses both. All images of one pixel size are compared, whatever their condition:

1. **bright spots** (:mod:`.image_points`): two images whose spots lie on each other after a turn
   and a move show one field, or share a part of it. Two images are compared in a channel both have,
   the one with the most spots in the run;
2. **small copies**, of 64 x 64 tile means (:class:`.illumination.TileMeans`), only where one of the
   two images has too few spots. Each is divided by the usual one of its channel and image size
   (from :data:`FEWEST_FLAT` images), so that uneven light and fixed dirt, the same in every image,
   are not taken for one field; then the logarithm, without its smooth part (:data:`SMOOTH`). The
   likeness of two images is their highest correlation over a shift of :data:`SHIFT` small pixels
   each way, an eighth of the image, and that of the **least alike channel** counts. From
   :data:`ALIKE` the two are named. Spots that lie at the very same place in both images may be warm
   pixels of the camera, so the small copies must then agree too.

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
    MANY_SPOTS,
    Groups,
    Match,
    candidates,
    groups_of,
    match,
    reduction,
)

VERSION = "2"
FIELD = "images_twice"
"""The key of ``discovery_report.json``."""
SAME_FILE, SAME_PIXELS = "same_image_twice", "same_pixels_twice"
SAME_VALUES, SAME_FIELD = "same_values", "same_field_twice"
"""How a pair was found. ``same_values``: the histograms are equal, the pixels were not compared."""
ALIKE = 0.5
"""Two images are named from this likeness on (0 to 1). Different fields of three real sets reached
0.26 at most, the same field moved by a tenth of the image 0.67 at least."""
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

NOT_READ, SMALL, EMPTY = "images_not_read", "small_images", "nearly_empty"
OTHER_SIZE = "other_pixel_size"
"""Why an image is not compared (in words: ``reasons`` of ``image_findings.toml``)."""


@dataclass(frozen=True)
class Alike:
    """Two images, by path, that show the same: how much, and in which channel.

    ``score`` is the part of the spots that meet, with the ``spots`` they were found by; else the
    likeness of the small copies in the least alike channel.
    """

    first: str
    second: str
    score: float
    channel: str | None = None
    spots: Match | None = None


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
        if image.light.get(name) is not None:
            sizes.setdefault(image.size, []).append(i)
    for members in sizes.values():
        grids = np.stack([images[i].light[name] for i in members])
        usual = np.median(grids, axis=0) if len(members) >= FEWEST_FLAT else 1.0
        for start in range(0, len(members), _BLOCK):
            part = members[start : start + _BLOCK]
            found[part] = patterns(grids[start : start + _BLOCK], usual)
            number, neighbour = things(found[part])
            able = (number >= FEWEST_THINGS) & (neighbour >= LEAST_NEIGHBOUR)
            limit[part] = np.where(able, np.maximum(ALIKE, CHANCE / np.sqrt(number)), np.inf)
    return _Channel(name, found, limit)


def _coarse(found: np.ndarray) -> np.ndarray:
    """Return patterns a quarter of the size, of length 1."""
    side = GRID // _COARSE
    small = found.reshape(-1, side, _COARSE, side, _COARSE).mean((2, 4))
    return small / np.maximum(np.sqrt(np.square(small).sum((1, 2), keepdims=True)), 1e-9)


def _candidates(
    channels: Sequence[_Channel], asked: np.ndarray
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Yield the pairs worth measuring, block by block, from their first common channel.

    Two images are compared where ``asked``, ``(images, kinds)``, has no kind in common.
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
            wanted &= asked[rows] @ asked[start:].T == 0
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


def _measured(
    channels: Sequence[_Channel], first: np.ndarray, second: np.ndarray
) -> Iterator[tuple[int, int, float, str]]:
    """Yield ``(image, image, likeness, least alike channel)`` of the pairs that are alike.

    That is in every channel in which both can be compared, and in one at least.
    """
    near = np.r_[0 : SHIFT + 1, -SHIFT:0]
    for start in range(0, len(first), _BLOCK):
        a, b = first[start : start + _BLOCK], second[start : start + _BLOCK]
        least, where = np.full(len(a), np.inf), np.zeros(len(a), int)
        alike = np.ones(len(a), bool)
        for k, channel in enumerate(channels):
            at = np.flatnonzero(alike & channel.usable[a] & channel.usable[b])
            if at.size == 0:
                continue
            both = _spectrum(channel.found[a[at]]) * np.conj(_spectrum(channel.found[b[at]]))
            score = np.fft.ifft2(both).real[:, near[:, None], near].max((1, 2))
            alike[at] = score >= np.maximum(channel.limit[a[at]], channel.limit[b[at]])
            lower = score < least[at]
            least[at[lower]], where[at[lower]] = score[lower], k
        for i in np.flatnonzero(alike & np.isfinite(least)):
            yield int(a[i]), int(b[i]), float(least[i]), channels[where[i]].name


def chained(pairs: Iterable[Alike]) -> list[Alike]:
    """Return the strongest pairs that link all images alike: one fewer than the images linked."""
    group: dict[str, str] = {}

    def top(path: str) -> str:
        while group.get(path, path) != path:
            path = group[path]
        return path

    kept = []
    for pair in sorted(pairs, key=lambda p: (-p.score, p.first, p.second)):
        a, b = top(pair.first), top(pair.second)
        if a != b:
            group[b] = a
            kept.append(pair)
    return kept


class Copies(NamedTuple):
    """An image as :func:`same_fields` compares it.

    ``spots`` are its bright spots by channel; ``size_group`` is one number for all images of one
    pixel size: only those are compared.
    """

    image: LightImage
    spots: Mapping[str, np.ndarray]
    size_group: int = 0


def same_fields(images: Iterable[Copies], workers: int = 1) -> tuple[list[Alike], dict[str, str]]:
    """Return the pairs of ``images`` that show one field, and why the others were not compared.

    Give planes only: the time points of a film and the slices of a stack are expected to be alike.
    """
    scales: dict[tuple[int, int], list[Copies]] = {}
    reasons, found = {}, []
    for copies in sorted(images, key=lambda copies: copies.image.path):
        image = copies.image
        if image.light is None:
            reasons[image.path] = NOT_READ
        elif min(image.size) < 2 * GRID:
            reasons[image.path] = SMALL
        else:
            scales.setdefault((copies.size_group, reduction(image.size)), []).append(copies)
    for members in scales.values():
        if len(members) == 1 < sum(map(len, scales.values())):
            reasons[members[0].image.path] = OTHER_SIZE
            continue
        pairs, unusable = _of_one_size(members, workers)
        found += pairs
        reasons |= dict.fromkeys(unusable, EMPTY)
    return chained(found), reasons


def _of_one_size(members: Sequence[Copies], workers: int) -> tuple[list[Alike], list[str]]:
    """Return the pairs of images of one pixel size, and the images that cannot be compared."""
    images = [copies.image for copies in members]
    paths = [image.path for image in images]
    names = sorted({name for image in images for name in image.channels})
    channels = [_channel(name, images) for name in names]
    groups = _spot_groups([copies.spots for copies in members])
    spotted = np.array([[g is not None for g in of] for of in groups.values()], bool)
    spotted = spotted.reshape(len(groups), len(members)).T

    found: dict[tuple[int, int], Alike] = {}
    for name, of in groups.items():
        for a, b in candidates(of, workers):
            best = match(of[a], of[b])
            if (a, b) in found or not best.one_field:
                continue
            if best.in_place and not any(_measured(channels, np.array([a]), np.array([b]))):
                continue
            score = round(best.matched / best.shared, 2)
            found[a, b] = Alike(paths[a], paths[b], score, name, best)
    for first, second in _candidates(channels, spotted.astype(np.float32)):
        for a, b, score, name in _measured(channels, first, second):
            found[a, b] = Alike(paths[a], paths[b], round(score, 2), name)
    usable = np.any([c.usable for c in channels], axis=0) | spotted.any(1)
    return list(found.values()), [p for p, able in zip(paths, usable, strict=True) if not able]


def _spot_groups(spots: Sequence[Mapping[str, np.ndarray]]) -> dict[str, list[Groups | None]]:
    """Return the groups of four spots of every image, for the channels to compare them in.

    That with the most spots; a second one with :data:`MANY_SPOTS` in the usual image; and one more
    for images with too few spots in those.
    """
    total: dict[str, int] = {}
    for of in spots:
        for name, found in of.items():
            total[name] = total.get(name, 0) + len(found)
    chosen: dict[str, list[Groups | None]] = {}
    left = np.ones(len(spots), bool)
    for name in sorted(total, key=lambda name: (-total[name], name)):
        many = len(chosen) < 2 and total[name] >= MANY_SPOTS * len(spots)
        able = np.array([len(of.get(name, ())) >= FEWEST_SPOTS for of in spots])
        if not chosen or many or (able & left).any():
            chosen[name] = [groups_of(of[name]) if name in of else None for of in spots]
            left &= ~able
    return chosen


def pair_data(pair: Alike, found: str, how: str = "", pixels: int = 1) -> dict:
    """Return a pair as data for the run's report; ``how`` is a key of :data:`TURNS`.

    ``pixels`` is the :func:`.image_points.reduction` of the images, for the shift in pixels.
    """
    images = [pair.first, pair.second]
    data = {"images": images, "found": found, "score": pair.score, "channel": pair.channel}
    by = pair.spots
    spots = None
    if by is not None:
        spots = {"matched": by.matched, "shared": by.shared, "share": round(by.share, 2)}
        spots |= {"turn": round(by.turn, 1), "shift": round(by.move * pixels)}
        turn, start = by.onto[0], by.onto[1] * pixels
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
    "FIELD",
    "NOT_READ",
    "SAME_FIELD",
    "SAME_FILE",
    "SAME_PIXELS",
    "SAME_VALUES",
    "TURNS",
    "VERSION",
    "Alike",
    "Copies",
    "pair_data",
    "patterns",
    "same_fields",
    "same_pixels",
    "same_values",
    "things",
]
