"""Distances to the object's edge (contract §16) against independent slow references.

They are compared with a search over every outside pixel, exactly in whole numbers for square
pixels of size 1 and to the last bits for others, and with SciPy's transform of the whole image,
one object at a time, bit for bit.
"""

from __future__ import annotations

import inspect
import math

import numpy as np
import pytest
from scipy import ndimage

import morphobricks_preprocessing as package
from morphobricks_preprocessing import object_edges
from morphobricks_preprocessing.object_edges import edge_distances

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
    """Compare the distances with the references, for both border rules."""
    objects = np.asarray(objects)
    for border in (True, False):
        squares = _least(objects, border)
        one = edge_distances(objects, (1, 1), border_is_edge=border)
        assert np.array_equal(np.isinf(one), squares < 0)
        np.testing.assert_array_equal(np.rint(one[squares >= 0] ** 2), squares[squares >= 0])
        for spacing in spacings:
            found = edge_distances(objects, spacing, border_is_edge=border)
            expected = _scipy(objects, spacing, border)
            np.testing.assert_array_equal(found.view(np.int64), expected.view(np.int64))
            least = _least(objects, border, *spacing)
            least = np.where(least < 0, np.inf, np.sqrt(np.abs(least)))
            np.testing.assert_allclose(found, least, rtol=1e-15, atol=0)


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
    rows, cols = 1100, 1240
    found = edge_distances(np.ones((rows, cols), dtype=bool), (1, 1), border_is_edge=True)
    y, x = np.ogrid[:rows, :cols]
    away = np.minimum(np.minimum(y + 1, rows - y), np.minimum(x + 1, cols - x))
    np.testing.assert_array_equal(found, away)


def test_measuring_piece_by_piece_does_not_change_a_value(monkeypatch):
    masks = [_masks()[name] for name in ("disconnected", "touching", "scattered", "round")]

    def _all():
        return [
            edge_distances(mask, (0.108, 0.2), border_is_edge=border).tobytes()
            for mask in masks
            for border in (True, False)
        ]

    before = _all()
    monkeypatch.setattr(object_edges, "_SCATTERED", 0)
    assert _all() == before


@pytest.mark.parametrize("labels", [(1, 2, 3), (2, 7, 30), (5, 2**20, 2**31 - 1)])
def test_the_numbers_of_the_objects_do_not_matter(labels):
    """In order, with gaps, or far above the number of pixels: these are numbered again first."""
    mask = np.zeros((6, 9), dtype=np.int32)
    mask[1:5, 0:3], mask[0:6, 3:5], mask[2:4, 6:9] = labels
    expected = edge_distances(np.searchsorted([0, *labels], mask), (1, 2), border_is_edge=False)
    np.testing.assert_array_equal(edge_distances(mask, (1, 2), border_is_edge=False), expected)
    np.testing.assert_array_equal(expected, _scipy(mask, (1, 2), False))


def test_a_scattered_object_is_never_measured_in_its_empty_box(monkeypatch):
    """The transform takes about 40 bytes per pixel of its box: the memory of a far piece."""
    boxes, real = [], ndimage.distance_transform_edt
    monkeypatch.setattr(
        ndimage,
        "distance_transform_edt",
        lambda inside, **given: boxes.append(inside.size) or real(inside, **given),
    )
    objects = np.zeros((300, 400), dtype=np.int32)
    objects[:4, :5] = objects[-3:, -6:] = objects[150:155, 200:205] = 7
    for border in (True, False):
        edge_distances(objects, (1, 1), border_is_edge=border)
    assert len(boxes) == 6 and max(boxes) <= 7 * 7


def test_an_object_that_covers_the_image_has_no_edge_without_the_border():
    whole = _masks()["whole image"]
    assert np.isinf(edge_distances(whole, (0.5, 0.5), border_is_edge=False)).all()


def test_the_mask_given_is_not_changed():
    objects = _masks()["touching"]
    before = objects.copy()
    edge_distances(objects, (1, 2), border_is_edge=False)
    assert np.array_equal(objects, before)


MASK = np.ones((3, 4), dtype=np.int32)


@pytest.mark.parametrize(
    ("objects", "spacing", "border", "said"),
    [
        (MASK.astype(float), (1, 1), True, "whole-number labels"),
        (-MASK, (1, 1), True, "negative labels"),
        (MASK[0], (1, 1), True, "must be a 2D instance mask"),
        (MASK[:0], (1, 1), True, "is empty"),
        (MASK, (1, 1), None, "True or False"),
        (MASK, (1, 1), 1, "True or False"),
        (MASK, (1,), True, "two numbers"),
        (MASK, (0, 1), True, "above 0"),
        (MASK, (1, math.inf), False, "finite"),
    ],
)
def test_bad_input_is_refused_with_a_clear_message(objects, spacing, border, said):
    with pytest.raises(ValueError, match=said):
        edge_distances(objects, spacing, border_is_edge=border)


def test_the_public_name_and_signature_are_pinned():
    assert package.edge_distances is edge_distances and "edge_distances" in package.__all__
    assert str(inspect.signature(edge_distances)) == (
        "(objects: 'ArrayLike', spacing: 'Sequence[float]', *, border_is_edge: 'bool') "
        "-> 'np.ndarray'"
    )
