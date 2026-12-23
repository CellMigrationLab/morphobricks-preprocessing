"""Distances to the object's edge (contract §16) against independent slow references.

The whole-number squares are compared with a search over every outside pixel, exactly. The
physical distances are compared with that search to the last bits, and with SciPy's transform of
the whole image, one object at a time, bit for bit.
"""

from __future__ import annotations

import inspect
import math
from fractions import Fraction

import numpy as np
import pytest
from scipy import ndimage

import morphobricks_preprocessing as package
from morphobricks_preprocessing import object_edges, squared_transform
from morphobricks_preprocessing.object_edges import (
    NO_EDGE,
    edge_distances,
    edge_squared_distances,
)

SPACINGS = ((1.0, 1.0), (0.108, 0.108), (0.7, 1.3), (3.0, 0.05))


def _least(objects: np.ndarray, border: bool, dy=1, dx=1) -> np.ndarray:
    """Return the least ``(dy rows)^2 + (dx columns)^2`` to an outside pixel; -1 without one."""
    ring = int(border)
    padded = np.pad(np.asarray(objects).astype(np.int64), ring)
    found = np.zeros(objects.shape, dtype=np.result_type(type(dy), np.int64))
    for label in np.unique(objects[objects != 0]):
        out_y, out_x = np.nonzero(padded != label)
        for y, x in np.argwhere(np.asarray(objects) == label):
            away = (dy * (out_y - y - ring)) ** 2 + (dx * (out_x - x - ring)) ** 2
            found[y, x] = away.min() if away.size else -1
    return found


def _scipy(objects: np.ndarray, spacing: tuple[float, float], border: bool) -> np.ndarray:
    """Return SciPy's transform of the whole image, one object at a time."""
    ring = int(border)
    found = np.zeros(objects.shape)
    for label in np.unique(objects[objects != 0]):
        inside = np.pad(objects == label, ring)
        if inside.all():
            return np.full(objects.shape, np.inf)
        away = ndimage.distance_transform_edt(inside, sampling=spacing)
        found += np.where(inside, away, 0)[
            ring : ring + objects.shape[0], ring : ring + objects.shape[1]
        ]
    return found


def _check(objects: np.ndarray, spacings=SPACINGS) -> None:
    """Compare both functions with the references, for both border rules."""
    objects = np.asarray(objects)
    with_border = edge_squared_distances(objects, border_is_edge=True)
    for border in (True, False):
        squared = edge_squared_distances(objects, border_is_edge=border)
        assert squared.dtype == np.int64
        np.testing.assert_array_equal(squared, _least(objects, border))
        for spacing in spacings:
            found = edge_distances(objects, spacing, border_is_edge=border)
            expected = _scipy(objects, spacing, border)
            np.testing.assert_array_equal(found.view(np.int64), expected.view(np.int64))
            least = _least(objects, border, *spacing)
            least = np.where(least < 0, np.inf, np.sqrt(np.abs(least)))
            np.testing.assert_allclose(found, least, rtol=1e-15, atol=0)
    again = edge_squared_distances(objects, border_is_edge=False, with_border=with_border)
    np.testing.assert_array_equal(again, squared)
    for ratio in (0.7, 60.0):
        found = edge_squared_distances(objects, border_is_edge=True, ratio=ratio)
        assert found.dtype == np.float64
        np.testing.assert_allclose(found, _least(objects, True, ratio, 1.0), rtol=1e-12, atol=0)


def _disc(shape: tuple[int, int], centre: tuple[int, int], radius: float) -> np.ndarray:
    y, x = np.ogrid[: shape[0], : shape[1]]
    return (y - centre[0]) ** 2 + (x - centre[1]) ** 2 <= radius**2


def _masks() -> dict[str, np.ndarray]:
    """Return the difficult masks."""
    cell = _disc((36, 40), (18, 20), 14)
    pieces = cell.copy()
    pieces[:, 26:28] = False
    scattered = np.zeros((40, 44), dtype=np.int32)  # one label in opposite corners
    scattered[:4, :5] = scattered[-3:, -6:] = 1
    scattered[20, 20] = 1
    winding = np.zeros((21, 21), dtype=bool)
    winding[::2] = winding[1::4, -1] = winding[3::4, 0] = True
    quarters = np.ones((24, 30), dtype=np.uint16)  # four objects that touch, on every border
    quarters[11:] += 1
    quarters[:, 16:] += 2
    small = np.zeros((20, 20), dtype=np.int32)
    small[::3, ::3] = np.arange(1, 50).reshape(7, 7)  # one pixel each
    return {
        "round": cell,
        "cut by the border": _disc((30, 34), (4, 30), 13),
        "holes": cell & ~_disc(cell.shape, (18, 26), 3) & ~_disc(cell.shape, (24, 14), 2),
        "disconnected": pieces,
        "scattered": scattered,
        "touching": quarters,
        "one pixel each": small,
        "long winding": winding,
        "whole image but one pixel": ~_disc((22, 26), (0, 0), 0.5),
        "whole image": np.ones((12, 17), dtype=np.uint8),
        "one pixel image": np.ones((1, 1), dtype=np.int32),
        "one row": np.array([[0, 1, 1, 1, 2, 2, 0, 3]]),
        "one column": np.array([[1, 1, 1, 0, 2, 2, 2, 2]]).T,
        "largest label": cell * np.int64(2**31 - 1),
        "no object": np.zeros((9, 8), dtype=np.int32),
    }


@pytest.mark.parametrize("name", sorted(_masks()))
def test_difficult_masks_give_the_references(name):
    _check(_masks()[name])


def test_random_masks_give_the_references():
    generator = np.random.default_rng(121)
    for number in range(40):
        shape = tuple(generator.integers(1, 24, 2))
        blocks = generator.integers(0, 4, ((shape[0] + 6) // 7, (shape[1] + 6) // 7))
        objects = np.kron(blocks, np.ones((7, 7), dtype=np.int64))[: shape[0], : shape[1]]
        objects[generator.random(shape) < generator.choice([0, 0.02, 0.3])] = 0
        _check(objects, SPACINGS[number % 4 :][:1])


def test_a_very_large_object_gives_the_exact_squares():
    # Wider than the direct comparison reaches, so the envelope is used too.
    rows, cols = 1100, 1240
    found = edge_squared_distances(np.ones((rows, cols), dtype=bool), border_is_edge=True)
    y, x = np.ogrid[:rows, :cols]
    away = np.minimum(np.minimum(y + 1, rows - y), np.minimum(x + 1, cols - x))
    np.testing.assert_array_equal(found, away**2)
    assert away.max() > squared_transform._NEAR


def test_the_two_row_passes_give_the_same_integers():
    generator = np.random.default_rng(4)
    distance = generator.integers(0, 40, (60, 50))
    distance[0] = distance[-1] = 0
    squared = distance**2
    near = squared_transform._near_minimum(squared.astype(np.int32), int(distance.max()))
    np.testing.assert_array_equal(near, squared_transform.envelope(squared))


def test_batches_and_pieces_do_not_change_a_value(monkeypatch):
    masks = [_masks()[name] for name in ("one pixel each", "touching", "scattered", "round")]

    def _all():
        return [
            (
                edge_squared_distances(mask, border_is_edge=False).tobytes(),
                edge_distances(mask, (0.108, 0.2), border_is_edge=False).tobytes(),
            )
            for mask in masks
        ]

    before = _all()
    monkeypatch.setattr(object_edges, "_CELL_BUDGET", 1)
    monkeypatch.setattr(object_edges, "_SCATTERED", 0)
    assert _all() == before


def test_the_squares_and_the_distances_differ_only_by_rounding():
    # Why there are two functions: 0.108 * sqrt(2) and sqrt(2 * 0.108^2) are not the same float.
    objects = _masks()["round"]
    squared = edge_squared_distances(objects, border_is_edge=True)
    physical = edge_distances(objects, (0.108, 0.108), border_is_edge=True)
    scaled = np.sqrt(squared) * 0.108
    assert (scaled != physical).any()
    np.testing.assert_allclose(scaled, physical, rtol=1e-15, atol=0)
    exact = Fraction(0.108) ** 2 * int(squared.max())
    assert math.isclose(physical.max(), math.sqrt(exact), rel_tol=1e-15)


def test_an_object_that_covers_the_image_has_no_edge_without_the_border():
    whole = _masks()["whole image"]
    assert (edge_squared_distances(whole, border_is_edge=False) == NO_EDGE).all()
    assert np.isinf(edge_distances(whole, (0.5, 0.5), border_is_edge=False)).all()


def test_the_arrays_given_are_not_changed():
    objects = _masks()["touching"]
    first = edge_squared_distances(objects, border_is_edge=True)
    before = objects.copy(), first.copy()
    edge_squared_distances(objects, border_is_edge=False, with_border=first)
    edge_distances(objects, (1, 2), border_is_edge=False)
    assert np.array_equal(objects, before[0]) and np.array_equal(first, before[1])


MASK = np.ones((3, 4), dtype=np.int32)


@pytest.mark.parametrize(
    ("changed", "said"),
    [
        ({"objects": MASK.astype(float)}, "whole-number labels"),
        ({"objects": -MASK}, "negative labels"),
        ({"objects": MASK[0]}, "must be a 2D instance mask"),
        ({"objects": MASK[:0]}, "is empty"),
        ({"border_is_edge": None}, "True or False"),
        ({"border_is_edge": 1}, "True or False"),
        ({"ratio": 0}, "above 0"),
        ({"ratio": math.nan}, "finite"),
        ({"ratio": True}, "finite number"),
        ({"ratio": "2"}, "finite number"),
        ({"ratio": 2.0, "border_is_edge": False}, "call edge_distances"),
        ({"with_border": MASK.astype(np.int64)}, "only taken with border_is_edge=False"),
        ({"with_border": MASK, "border_is_edge": False}, "for the same mask"),
        ({"with_border": np.zeros((3, 4), np.int64), "border_is_edge": False}, "same mask"),
    ],
)
def test_bad_input_of_the_squares_is_refused(changed, said):
    given = {"objects": MASK, "border_is_edge": True, **changed}
    with pytest.raises(ValueError, match=said):
        edge_squared_distances(given.pop("objects"), **given)


@pytest.mark.parametrize(
    ("objects", "spacing", "border", "said"),
    [
        (MASK.astype(float), (1, 1), True, "whole-number labels"),
        (MASK, (1, 1), "yes", "True or False"),
        (MASK, (1,), True, "two numbers"),
        (MASK, (0, 1), True, "above 0"),
        (MASK, (1, math.inf), False, "finite"),
    ],
)
def test_bad_input_of_the_distances_is_refused(objects, spacing, border, said):
    with pytest.raises(ValueError, match=said):
        edge_distances(objects, spacing, border_is_edge=border)


def test_the_public_names_and_signatures_are_pinned():
    for function in (edge_distances, edge_squared_distances):
        assert getattr(package, function.__name__) is function
        assert function.__name__ in package.__all__
    assert str(inspect.signature(edge_squared_distances)) == (
        "(objects: 'ArrayLike', *, border_is_edge: 'bool', ratio: 'float | None' = None, "
        "with_border: 'np.ndarray | None' = None) -> 'np.ndarray'"
    )
    assert str(inspect.signature(edge_distances)) == (
        "(objects: 'ArrayLike', spacing: 'Sequence[float]', *, border_is_edge: 'bool') "
        "-> 'np.ndarray'"
    )
