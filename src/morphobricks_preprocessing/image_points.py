"""Do two images show one field, or a part of it, moved or turned? Found from bright spots.

:func:`spots` takes the strongest spots of a reduced image. Each spot and three of its neighbours
make a **group of four**, whose shape stays the same when the image is moved or turned
(:func:`groups_of`). :func:`candidates` puts the groups of all images in one table and looks each
image up once: images in which several groups ask for the same turn and move may show one field.
:func:`match` then lays the spots of one image on those of the other and counts those that meet.

Images must have one pixel size, and be reduced by one number (:func:`reductions`). Pure.

The groups of four points are after NucleiSky (CellMigrationLab, MIT licence;
``nucleisky2d/matching/quad.py``), rewritten: real distances, as the pixel size is known, and votes
for a turn and a move in place of random trials.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import combinations
from statistics import median_high

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from .illumination import usual_spread

SIDE = 512
"""About how many pixels the longer side of a reduced image has; a smaller image is not reduced."""
SPOT, NOISE, MOST_SPOTS = 2.0, 5.0, 100
"""The size of a spot in reduced pixels; from how many spreads of the image on it is no noise (at 3,
an empty image had 100 spots, at 5 none); and how many of the strongest are kept."""
NEIGHBOURS = 5
"""A spot makes a group with each three of so many neighbours. With 7, 2,016 JUMP images took ten
times as long and the same pairs were found."""
RADIUS = 1.5
"""Two spots are one within this distance, in reduced pixels."""
LEAST_PART, FEWEST_MEET, FEWEST_SPOTS, MANY_SPOTS = 0.4, 12, 8, 50
"""One field: this part of the spots in the shared area meet, and 12 spots or more (different fields
of JUMP had 8 at most), or 8 where one image has under 50 spots (none of 373,248 pairs of quarters
of JUMP images, of 25 spots, had 6). So 8 is also the fewest an image is compared with."""
REGULAR = 0.5
"""A regular pattern: laid in a clearly other way, this part of the most spots meets too. In 865
pairs of one field of JUMP it was 0.48 at most."""
_AROUND = 11
_IN_PLACE = 0.5
_ALIKE, _AGREE, _VOTES, _TRIED = 12, 4, 6, 8
"""The most alike groups looked at for each one, and how many must agree to make a candidate; how
many votes a turn and move needs to be tried, and how many of them are."""
_OTHER_WAY = 6 * RADIUS
"""From so far apart on, at the edge of the spots, two ways to lay them are not the same one."""
_BLOCK = 200_000


def reduction(shape: Sequence[int]) -> int:
    """Return how many pixels of a plane, along each side, make one of its reduced image."""
    return max(1, round(max(shape) / SIDE))


def reductions(sizes: Sequence[tuple[int, int]]) -> list[int]:
    """Return the :func:`reduction` of each image of one pixel size: that of the usual image.

    A spot of one size is then looked for in all, so a crop can be compared with a whole image.
    One so much larger or smaller that too few spots of the smaller one would be left has its own.
    """
    if not sizes:
        return []
    usual, most = median_high(map(max, sizes)), (MOST_SPOTS / FEWEST_SPOTS) ** 0.5
    return [reduction((usual,) if usual / most <= max(s) <= usual * most else s) for s in sizes]


def spots(small: np.ndarray | None) -> np.ndarray:
    """Return the strongest bright spots of a reduced image: ``(row, column)``, strongest first."""
    if small is None:
        return np.zeros((0, 2), np.float32)
    near = ndimage.gaussian_filter(small.astype(np.float32), SPOT)
    # The mean of 11 x 11 of these: with the first blur, about twice the size of a spot.
    contrast = near - ndimage.uniform_filter(near, _AROUND)
    some = contrast[::4, ::4]
    least = max(NOISE * usual_spread(some), 1e-5 * float(near.max()))  # not a rounding error
    y, x = _tops(contrast, float(np.median(some)) + least)
    order = np.argsort(-contrast[y, x], kind="stable")[:MOST_SPOTS]
    return np.stack([y, x], axis=1)[order].astype(np.float32)


def _tops(values: np.ndarray, limit: float) -> tuple[np.ndarray, np.ndarray]:
    """Return the pixels over ``limit`` that are the highest within the size of a spot.

    The nearest pixels are asked first and few pixels are left after them, which is five times as
    fast as a maximum filter.
    """
    reach = int(1.5 * SPOT)
    padded = np.pad(values, reach, constant_values=-np.inf)
    row = padded.shape[1]
    flat = padded.ravel()
    at = np.flatnonzero(flat > limit)
    steps = [(y, x) for y in range(-reach, reach + 1) for x in range(-reach, reach + 1) if y or x]
    for y, x in sorted(steps, key=lambda step: step[0] ** 2 + step[1] ** 2):
        other = flat[at + y * row + x]
        at = at[(flat[at] > other) | ((flat[at] == other) & ((y, x) > (0, 0)))]
    y, x = np.divmod(at, row)
    return y - reach, x - reach


def worth(found: np.ndarray) -> float:
    """Return how good the spots of an image are to match: their number, times how far apart.

    Spots crowded in a few places, as in nuclei, say less of a part of the field.
    """
    if len(found) < 2:
        return 0.0
    return len(found) * float(cKDTree(found).query(found, k=2)[0][:, 1].mean())


@dataclass(frozen=True)
class Groups:
    """The spots of one image as complex numbers, and the groups of four they make.

    ``shapes`` holds the longest of a group's three arms, and the two others seen along it;
    ``centres`` and ``turns`` where the group is and to where its longest arm points.
    """

    points: np.ndarray
    shapes: np.ndarray
    centres: np.ndarray
    turns: np.ndarray


def groups_of(found: np.ndarray) -> Groups | None:
    """Return the groups of the spots of an image; None with too few spots to match."""
    if len(found) < FEWEST_SPOTS:
        return None
    threes = np.array(list(combinations(range(1, NEIGHBOURS + 1), 3)))
    near = cKDTree(found).query(found, k=NEIGHBOURS + 1)[1]
    points = (found[:, 0] * 1j + found[:, 1]).astype(np.complex64)
    arms = points[near[:, threes]] - points[:, None, None]
    arms = np.take_along_axis(arms, np.argsort(np.abs(arms), -1), -1).reshape(-1, 3)
    turns = arms[:, 2] / np.abs(arms[:, 2])
    first, second = arms[:, 0] / turns, arms[:, 1] / turns
    shapes = [np.abs(arms[:, 2]), first.real, first.imag, second.real, second.imag]
    return Groups(points, np.stack(shapes, axis=1), np.repeat(points, len(threes)), turns)


def candidates(images: Sequence[Groups | None], workers: int = 1) -> list[tuple[int, int]]:
    """Return the pairs of images in which several groups ask for about the same turn and move.

    The time goes with the number of images, not of pairs. ``workers`` threads look them up.
    """
    able = [i for i, groups in enumerate(images) if groups is not None]
    if len(able) < 2:
        return []
    shapes, centres, turns = (
        np.concatenate([getattr(images[i], name) for i in able])
        for name in ("shapes", "centres", "turns")
    )
    image = np.repeat(able, [len(images[i].turns) for i in able])
    centres = centres - SIDE / 2 * (
        1 + 1j
    )  # near the middle, a small error in the turn matters least
    table = cKDTree(shapes, balanced_tree=False, compact_nodes=False)
    boxes = []
    for start in range(0, len(shapes), _BLOCK):
        far, to = table.query(
            shapes[start : start + _BLOCK], _ALIKE, distance_upper_bound=RADIUS, workers=workers
        )
        a, n = np.nonzero(np.isfinite(far))
        b, a = to[a, n], a + start
        a, b = a[image[a] < image[b]], b[image[a] < image[b]]
        turn = turns[b] / turns[a]
        boxes += _boxes(image[a] * len(images) + image[b], turn, centres[b] - centres[a] * turn)
    box, votes = np.unique(np.concatenate(boxes), return_counts=True)
    pairs = np.unique(box[votes >= _AGREE] // (64 * 512 * 512))
    return [divmod(pair, len(images)) for pair in pairs.tolist()]


def _boxes(pair: np.ndarray, turn: np.ndarray, move: np.ndarray) -> list[np.ndarray]:
    """Return a number for the pair, turn and move of each two groups: equal ones agree.

    Twice: the second boxes, of 10 degrees and 15 reduced pixels, lie half over those of the first.
    """
    found = []
    for by in (0, 0.5):
        number = pair * 64 + np.floor(np.degrees(np.angle(turn)) / 10 + by).astype(int) % 64
        for part in (move.real, move.imag):
            number = number * 512 + np.floor(part / 15 + by).astype(int) % 512
        found.append(number)
    return found


@dataclass(frozen=True)
class Match:
    """How the spots of an image lie on another's: how many meet, of how many in the shared area.

    ``share`` is the part of the image's spots in that area, ``turn`` in degrees, without its
    direction, ``move`` how far the middle of the spots goes, in reduced pixels, ``needed`` how
    many must meet, and ``other`` how many meet at most when they are laid in a clearly other way.
    A point of the image is at ``onto[0]`` times it plus ``onto[1]`` in the other.
    """

    matched: int = 0
    shared: int = 0
    share: float = 0.0
    turn: float = 0.0
    move: float = 0.0
    needed: int = FEWEST_MEET
    onto: tuple[complex, complex] = (1, 0)
    other: int = 0

    @property
    def one_field(self) -> bool:
        """Whether the two images show one field, or a part of it."""
        return self.matched >= max(self.needed, LEAST_PART * self.shared)

    @property
    def regular(self) -> bool:
        """Whether the spots meet in several ways, as in a regular pattern: any field may do so."""
        return self.other > _AGREE and self.other >= REGULAR * self.matched

    @property
    def in_place(self) -> bool:
        """Whether nothing moved: warm pixels and dirt also are at one place in every image."""
        return self.move <= RADIUS and self.turn <= _IN_PLACE


def match(first: Groups, second: Groups) -> Match:
    """Return the best way to lay the spots of one image on those of another."""
    alike = cKDTree(second.shapes).query(first.shapes, 2, distance_upper_bound=1.5 * RADIUS)
    i, n = np.nonzero(np.isfinite(alike[0]))
    to, middle = alike[1][i, n], first.points.mean()
    turn = second.turns[to] / first.turns[i]
    move = second.centres[to] - (first.centres[i] - middle) * turn
    if len(i) < _VOTES:
        return Match()
    size = np.abs(first.points - middle).max()
    votes = np.concatenate([_plane(move), _plane(turn * size)], axis=1)
    tree, goal = cKDTree(votes), cKDTree(_plane(second.points))
    left = tree.query_ball_point(votes, 3 * RADIUS, return_length=True)
    laid = [(Match(), 1 + 0j, 0j)]
    for _ in range(_TRIED):
        most = int(left.argmax())
        if left[most] < _VOTES:
            break
        same = tree.query_ball_point(votes[most], 3 * RADIUS)
        left[same] = 0
        start = turn[same].mean(), complex(*np.median(votes[same, :2], axis=0))
        laid.append(_laid(first.points - middle, second.points, goal, start, middle))
    best, turned, moved = max(laid, key=lambda way: way[0].matched)
    other = max(
        (m.matched for m, t, to in laid if abs(t - turned) * size + abs(to - moved) > _OTHER_WAY),
        default=0,
    )
    few = min(len(first.points), len(second.points)) < MANY_SPOTS
    return replace(best, needed=FEWEST_SPOTS if few else FEWEST_MEET, other=other)


def _plane(points: np.ndarray) -> np.ndarray:
    return np.stack([points.real, points.imag], axis=1)


def _laid(
    points: np.ndarray,
    others: np.ndarray,
    goal: cKDTree,
    start: tuple[complex, complex],
    middle: complex,
) -> tuple[Match, complex, complex]:
    """Return how many of ``points`` meet ``others``, and the turn and move made better twice."""
    (turn, move), low, high = start, goal.mins - RADIUS, goal.maxes + RADIUS
    best = Match()
    for _ in range(3):
        turn /= abs(turn)
        at = _plane(points * turn + move)
        far, to = goal.query(at, distance_upper_bound=RADIUS)
        on = np.isfinite(far)
        matched = np.unique(to[on]).size
        if matched < 4:
            break
        shared = int(((at >= low) & (at <= high)).all(1).sum())
        degrees = abs(float(np.degrees(np.angle(turn))))
        moved, onto = float(abs(move - middle)), (complex(turn), complex(move - middle * turn))
        best = Match(matched, shared, shared / len(points), degrees, moved, onto=onto)
        a, b = points[on], others[to[on]]
        turn = np.sum(np.conj(a - a.mean()) * (b - b.mean()))
        move = b.mean() - a.mean() * turn / abs(turn)
    return best, turn / abs(turn), move


__all__ = [
    "FEWEST_SPOTS",
    "MOST_SPOTS",
    "Groups",
    "Match",
    "candidates",
    "groups_of",
    "match",
    "reduction",
    "reductions",
    "spots",
    "worth",
]
