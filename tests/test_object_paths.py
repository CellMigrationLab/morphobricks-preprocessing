"""Path lengths inside objects (contract §16) against an independent slow search, bit for bit.

The reference is Dijkstra's algorithm with a heap, one object at a time, written here only.
"""

from __future__ import annotations

import heapq
import inspect
import math

import numpy as np
import pytest

import morphobricks_preprocessing as package
from morphobricks_preprocessing.object_paths import path_lengths

SPACINGS = ((1.0, 1.0), (0.325, 0.325), (0.7, 1.3), (3.0, 0.05), (0.001, 1.0))


def _reference(objects: np.ndarray, starts: np.ndarray, spacing=(1.0, 1.0)) -> np.ndarray:
    """Return the least sum of steps from any start, by Dijkstra's algorithm."""
    dy, dx = spacing
    # A square beyond the float range is infinite: that step is never taken (contract §16).
    squares = {(1, 0): dy * dy, (0, 1): dx * dx, (1, 1): dy * dy + dx * dx}
    steps = {move: math.sqrt(square) for move, square in squares.items()}
    lengths = np.full(objects.shape, np.inf)
    lengths[starts] = 0.0
    waiting = [(0.0, int(y), int(x)) for y, x in np.argwhere(starts)]
    while waiting:
        length, y, x = heapq.heappop(waiting)
        if length > lengths[y, x]:
            continue
        for y2 in range(max(y - 1, 0), min(y + 2, objects.shape[0])):
            for x2 in range(max(x - 1, 0), min(x + 2, objects.shape[1])):
                if (y2, x2) == (y, x) or objects[y2, x2] != objects[y, x]:
                    continue
                offered = length + steps[abs(y2 - y), abs(x2 - x)]
                if offered < lengths[y2, x2]:
                    lengths[y2, x2] = offered
                    heapq.heappush(waiting, (offered, y2, x2))
    return lengths


def _same_bits(objects: np.ndarray, starts: np.ndarray, spacing=(1.0, 1.0)) -> np.ndarray:
    """Return the lengths after comparing them with the reference as integers."""
    found = path_lengths(objects, starts, spacing)
    expected = _reference(np.asarray(objects), starts, spacing)
    assert found.dtype == np.float64 and found.shape == objects.shape
    np.testing.assert_array_equal(found.view(np.int64), expected.view(np.int64))
    return found


def _disc(shape: tuple[int, int], centre: tuple[int, int], radius: float) -> np.ndarray:
    y, x = np.ogrid[: shape[0], : shape[1]]
    return (y - centre[0]) ** 2 + (x - centre[1]) ** 2 <= radius**2


def _at(shape: tuple[int, int], *pixels: tuple[int, int]) -> np.ndarray:
    starts = np.zeros(shape, dtype=bool)
    for pixel in pixels:
        starts[pixel] = True
    return starts


def _masks() -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Return the difficult masks, each with its starting pixels."""
    cell, middle = _disc((60, 70), (30, 35), 27), _disc((60, 70), (28, 32), 8)
    holes = cell & ~_disc(cell.shape, (30, 50), 6) & ~_disc(cell.shape, (45, 30), 5)
    pieces = cell.copy()
    pieces[:, 45:48] = False  # the right piece holds no start
    corner = np.zeros((12, 12), dtype=bool)
    corner[:6, :6] = corner[6:, 6:] = True  # one label, two blocks that meet at a corner
    winding = np.zeros((41, 41), dtype=bool)
    winding[::2] = winding[1::4, -1] = winding[3::4, 0] = True
    quarters = np.ones((30, 40), dtype=np.uint16)  # four objects that touch, on every border
    quarters[15:] += 1
    quarters[:, 20:] += 2
    line = np.ones((1, 50), dtype=np.int32)
    return {
        "round": (cell, middle),
        "one start": (cell, _at(cell.shape, (28, 32))),
        "holes": (holes, middle & holes),
        "disconnected": (pieces, middle & pieces),
        "meeting at a corner": (corner, _at(corner.shape, (0, 0))),
        "starts with a hole": (cell, middle & ~_disc(cell.shape, (28, 32), 3)),
        "all starts": (cell, cell),
        "touching objects": (quarters, _at(quarters.shape, (3, 3), (28, 2), (14, 20), (20, 39))),
        "touching, one without a start": (quarters, _at(quarters.shape, (14, 19), (15, 19))),
        "touching at a corner": (
            np.where(corner, 1, 0) + 1,
            _at(corner.shape, (0, 0), (0, 11)),
        ),
        "whole image": (np.ones((30, 40), dtype=bool), _at((30, 40), (4, 9), (29, 39))),
        "one pixel": (np.ones((1, 1), dtype=np.uint8), _at((1, 1), (0, 0))),
        "one row": (line, _at(line.shape, (0, 7))),
        "one column": (line.T, _at(line.T.shape, (49, 0))),
        "long winding": (winding, _at(winding.shape, (0, 0))),
        "large": (_disc((300, 320), (150, 160), 149), _disc((300, 320), (120, 150), 40)),
        "no object": (np.zeros((9, 8), dtype=np.int32), np.zeros((9, 8), dtype=bool)),
        "no start": (cell, np.zeros_like(cell)),
    }


@pytest.mark.parametrize("name", sorted(_masks()))
def test_difficult_masks_give_the_reference_bit_for_bit(name):
    objects, starts = _masks()[name]
    for spacing in SPACINGS[1:3] if name == "large" else SPACINGS:
        lengths = _same_bits(objects, starts, spacing)
        assert (lengths[starts] == 0.0).all() and np.isinf(lengths[objects == 0]).all()


def test_random_masks_give_the_reference_bit_for_bit():
    generator = np.random.default_rng(121)
    with_starts = 0
    for _ in range(150):
        shape = tuple(generator.integers(1, 30, 2))
        blocks = generator.integers(0, 4, ((shape[0] + 4) // 5, (shape[1] + 4) // 5))
        objects = np.kron(blocks, np.ones((5, 5), dtype=np.int64))[: shape[0], : shape[1]]
        objects[generator.random(shape) < generator.uniform(0, 0.5)] = 0
        starts = (generator.random(shape) < generator.choice([0.01, 0.1, 0.9])) & (objects > 0)
        spacing = tuple(float(value) for value in 10 ** generator.uniform(-3, 2, 2))
        _same_bits(objects, starts, spacing)
        with_starts += bool(starts.any())
    assert with_starts > 100


def test_one_call_gives_each_object_the_lengths_it_has_alone():
    objects, starts = _masks()["touching objects"]
    together = path_lengths(objects, starts, (0.7, 1.3))
    for label in range(1, 5):
        alone = path_lengths(objects == label, starts & (objects == label), (0.7, 1.3))
        assert np.array_equal(together[objects == label], alone[objects == label])


def test_lengths_are_compared_without_a_tolerance():
    # A length found first can be a last bit longer than one found later: the least is kept.
    lengths = _same_bits(np.ones((40, 40), dtype=bool), _at((40, 40), (0, 0)))
    steps = [math.sqrt(2.0)] * 20 + [1.0] * 19
    # Added one by one: from Python 3.12, sum() corrects the rounding this test is about.
    orders = {float(np.add.accumulate(order)[-1]) for order in (steps, steps[::-1])}
    assert len(orders) == 2  # the order of the steps does change the last bits
    assert lengths[20, 39] <= min(orders)


@pytest.mark.parametrize("spacing", [(1e-300, 1e-300), (1e200, 1.0), (1.0, 1e200)])
def test_steps_beyond_the_float_range_are_infinite_and_the_search_ends(spacing):
    objects, starts = _masks()["holes"]
    _same_bits(objects, starts, spacing)


def test_the_arrays_given_are_not_changed():
    objects, starts = _masks()["touching objects"]
    before = objects.copy(), starts.copy()
    path_lengths(objects, starts)
    assert np.array_equal(objects, before[0]) and np.array_equal(starts, before[1])


MASK = np.ones((3, 4), dtype=np.int32)
STARTS = _at((3, 4), (1, 1))


@pytest.mark.parametrize(
    ("objects", "starts", "spacing", "said"),
    [
        (MASK.astype(float), STARTS, (1, 1), "whole-number labels"),
        (-MASK, STARTS, (1, 1), "negative labels"),
        (MASK[None], STARTS, (1, 1), "must be a 2D instance mask"),
        (MASK[:0], STARTS[:0], (1, 1), "is empty"),
        (MASK, STARTS.astype(int), (1, 1), "true/false"),
        (MASK, STARTS.T, (1, 1), "has shape"),
        (MASK - 1, STARTS, (1, 1), r"1 starting pixel\(s\) lie outside every object"),
        (MASK, STARTS, (1, 1, 1), "two numbers"),
        (MASK, STARTS, 1.0, "two numbers"),
        (MASK, STARTS, "11", "two numbers"),
        (MASK, STARTS, (True, 1.0), "two numbers"),
        (MASK, STARTS, (0.0, 1.0), "above 0"),
        (MASK, STARTS, (1.0, -1.0), "above 0"),
        (MASK, STARTS, (math.nan, 1.0), "finite"),
        (MASK, STARTS, (1.0, math.inf), "finite"),
    ],
)
def test_bad_input_is_refused_with_a_clear_message(objects, starts, spacing, said):
    with pytest.raises(ValueError, match=said):
        path_lengths(objects, starts, spacing)


def test_the_public_name_and_signature_are_pinned():
    assert package.path_lengths is path_lengths and "path_lengths" in package.__all__
    assert str(inspect.signature(path_lengths)) == (
        "(objects: 'ArrayLike', starts: 'ArrayLike', spacing: 'Sequence[float]' = (1.0, 1.0)) "
        "-> 'np.ndarray'"
    )
