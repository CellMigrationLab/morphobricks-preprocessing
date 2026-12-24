"""The white from the exact joint histogram equals NumPy's on the pixels (Spec ADR 0005 TM3, TC4).

``white_from_histogram`` replaced ``estimate_white`` (NumPy ``percentile`` and ``median`` on the
pixels) so that both routes compute the white in one implementation: the whole-plane route from
the plane's joint histogram, the tiled route from the sum of its windows'. :func:`numpy_white` is
the replaced implementation, kept here only as the reference the statistic must equal (floats
equal, never close): on 720 random planes and on the edge cases of TM3 (one pixel, constant
planes, ties at the percentile, sizes whose virtual index ``(n - 1) * 0.999`` is whole).
"""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing.he_tissue_glass import NEAR_BRIGHTEST
from morphobricks_preprocessing.he_tissue_rule import (
    WHITE_PERCENTILE,
    joint_histogram,
    white_from_histogram,
)


def numpy_white(rgb: np.ndarray, share: float = 1.0) -> tuple[float, float, float]:
    """The replaced ``estimate_white``: NumPy's percentile and median on the pixels themselves."""
    total = rgb.astype(np.int32).sum(axis=-1)
    bright = total >= share * np.percentile(total, WHITE_PERCENTILE, method="linear")
    white = np.maximum(np.median(rgb[bright], axis=0), 1.0)
    return tuple(float(value) for value in white)


def histogram_white(
    rgb: np.ndarray, *, pieces: int = 1, share: float = 1.0
) -> tuple[float, float, float]:
    """The white from joint histograms of ``pieces`` row bands, added (the tiled route's sum)."""
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    edges = np.linspace(0, pixels.shape[1], pieces + 1).astype(int)
    joint = sum(
        joint_histogram(np.ascontiguousarray(pixels[:, a:b]))
        for a, b in zip(edges, edges[1:], strict=False)
    )
    return white_from_histogram(joint, rgb.shape[0] * rgb.shape[1], share)


def random_plane(index: int) -> np.ndarray:
    """One of 720 seeded planes: sizes from 1 to about 120 px a side, several value ranges."""
    rng = np.random.default_rng(index)
    shape = (int(rng.integers(1, 120)), int(rng.integers(1, 120)), 3)
    kind = index % 4
    if kind == 0:  # uniform values
        return rng.integers(0, 256, shape, dtype=np.uint8)
    if kind == 1:  # few values: many ties everywhere
        return rng.choice(np.array([0, 17, 200, 254, 255], np.uint8), shape)
    if kind == 2:  # H&E-like with a little glass
        base = rng.normal((225, 150, 190), 12, shape)
        glass = rng.random(shape[:2]) < 0.01
        base[glass] = rng.normal((240, 238, 242), 3, (int(glass.sum()), 3))
        return np.clip(np.rint(base), 0, 255).astype(np.uint8)
    return rng.integers(int(rng.integers(0, 200)), 256, shape, dtype=np.uint8)  # dark floor


@pytest.mark.parametrize("block", range(8))
def test_the_histogram_white_equals_numpys_on_720_random_planes(block):
    for index in range(block * 90, block * 90 + 90):
        rgb = random_plane(index)
        expected = numpy_white(rgb)
        assert white_from_histogram(*_joint(rgb)) == expected, index  # share 1
        if rgb.shape[0] >= 3:  # windows' histograms added give the same white
            assert histogram_white(rgb, pieces=3) == expected, index
            near = numpy_white(rgb, NEAR_BRIGHTEST)  # the share the rule takes
            assert histogram_white(rgb, pieces=3, share=NEAR_BRIGHTEST) == near, index


def _joint(rgb):
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    return joint_histogram(pixels), rgb.shape[0] * rgb.shape[1]


def whole_virtual_index_sizes():
    """Pixel counts whose virtual index ``(n - 1) * 0.999`` (NumPy's float64) is whole."""
    # 99.9 / 100 is 0.9990000000000001 in float64, so few sizes give a whole index.
    return [n for n in range(2, 600_000) if ((n - 1) * (WHITE_PERCENTILE / 100)).is_integer()]


def test_there_are_sizes_whose_virtual_index_is_whole():
    sizes = whole_virtual_index_sizes()
    assert sizes[:3] == [33001, 66001, 132001] and len(sizes) >= 6


@pytest.mark.parametrize(
    "case",
    ["one pixel", "zeros", "constant grey", "constant white", "ties at the percentile",
     "whole virtual index", "two values", "one bright pixel"],
)  # fmt: skip
def test_the_histogram_white_equals_numpys_on_the_edge_cases(case):
    rng = np.random.default_rng(7)
    if case == "one pixel":
        rgb = np.array([[[12, 200, 3]]], np.uint8)
    elif case == "zeros":
        rgb = np.zeros((5, 7, 3), np.uint8)
    elif case == "constant grey":
        rgb = np.full((40, 30, 3), (127, 135, 145), np.uint8)
    elif case == "constant white":
        rgb = np.full((40, 30, 3), 255, np.uint8)
    elif case == "ties at the percentile":
        rgb = rng.integers(0, 200, (100, 100, 3), dtype=np.uint8)
        rgb[:3, :10] = (250, 240, 230)  # 30 pixels share the top sum: the percentile is on them
        rgb[3, :10] = (240, 250, 230)  # the same sum, other channel values
    elif case == "whole virtual index":
        n = 33001  # (33001 - 1) * 0.9990000000000001 = 32967.0
        rgb = rng.integers(0, 256, (61, 541, 3), dtype=np.uint8)
        assert rgb.shape[0] * rgb.shape[1] == n
    elif case == "two values":
        rgb = np.where(rng.random((50, 50, 1)) < 0.5, 10, 250).astype(np.uint8).repeat(3, axis=2)
    else:
        rgb = np.full((64, 64, 3), 100, np.uint8)
        rgb[5, 5] = (255, 254, 253)
    expected = numpy_white(rgb)
    assert white_from_histogram(*_joint(rgb), 1.0) == expected
    if rgb.shape[0] >= 2:
        assert histogram_white(rgb, pieces=2) == expected


@pytest.mark.parametrize("n", whole_virtual_index_sizes()[:6])
def test_every_whole_virtual_index_size_equals_numpy(n):
    rgb = np.random.default_rng(n).integers(0, 256, (1, n, 3), dtype=np.uint8)
    assert white_from_histogram(*_joint(rgb), 1.0) == numpy_white(rgb)


def test_the_joint_histogram_counts_every_pixel_once_per_channel():
    rgb = np.random.default_rng(3).integers(0, 256, (31, 17, 3), dtype=np.uint8)
    joint, n = _joint(rgb)
    assert joint.shape == (3, 766, 256) and joint.dtype == np.int64
    assert all(int(joint[c].sum()) == n for c in range(3))
    sums = rgb.astype(int).sum(axis=-1)
    for c in range(3):
        y, x = 4, 9
        assert joint[c, sums[y, x], rgb[y, x, c]] >= 1


def test_counts_that_do_not_hold_the_pixels_are_refused():
    joint, n = _joint(np.full((2, 2, 3), 9, np.uint8))
    with pytest.raises(ValueError, match="do not hold 5 pixels"):
        white_from_histogram(joint, n + 1, 1.0)
    with pytest.raises(ValueError, match="joint counts"):
        white_from_histogram(joint[:, :10], n, 1.0)
    with pytest.raises(ValueError, match="joint counts"):
        white_from_histogram(joint, 0, 1.0)
