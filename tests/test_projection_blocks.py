"""``PlaneAccumulator.add_block``: the projection's one arithmetic, a block at a time (#787).

The volume check's maximum over Z is taken by the same accumulator as the projected copies
(owner rule: maths once); a slice added in blocks gives the same bytes as the slice added whole.
"""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing.projection import PlaneAccumulator

TILES = ((0, 0, 5, 7), (0, 7, 5, 5), (5, 0, 5, 7), (5, 7, 5, 5))


def _stack(dtype):
    rng = np.random.default_rng(3)
    stack = rng.normal(-100, 50, (4, 10, 12))
    if np.dtype(dtype).kind == "u":
        stack = np.abs(stack)
    stack = stack.astype(dtype)
    if np.dtype(dtype).kind == "f":
        stack[1, 2, 3], stack[2, 4, 4] = np.nan, np.inf
    return stack


@pytest.mark.parametrize("dtype", ["uint8", "uint16", "int16", "float32", "float64"])
@pytest.mark.parametrize("method", ["max", "sum", "mean"])
def test_blocks_give_the_bytes_of_whole_slices(dtype, method):
    stack = _stack(dtype)
    whole = PlaneAccumulator((10, 12), dtype, method, len(stack))
    blocks = PlaneAccumulator((10, 12), dtype, method, len(stack))
    for plane in stack:
        whole.add(plane)
        for y, x, h, w in TILES:
            blocks.add_block(y, x, plane[y : y + h, x : x + w])
        blocks.end_slice()
    assert blocks.result().dtype == whole.result().dtype
    assert blocks.result().tobytes() == whole.result().tobytes()


@pytest.mark.parametrize("dtype", ["int16", "float32"])
def test_the_maximum_starts_from_the_first_slice(dtype):
    stack = -np.abs(_stack(dtype)) - 1
    stack = np.nan_to_num(stack, nan=-5, posinf=-5).astype(dtype)
    running = PlaneAccumulator((10, 12), dtype, "max", len(stack))
    for plane in stack:
        for y, x, h, w in TILES:
            running.add_block(y, x, plane[y : y + h, x : x + w])
        running.end_slice()
    assert running.result().tobytes() == stack.max(axis=0).tobytes()
    assert (running.result() < 0).all()


def test_a_nan_propagates_as_in_numpy():
    stack = np.array([[[1.0, np.nan]], [[2.0, 0.5]]], np.float32)
    running = PlaneAccumulator((1, 2), "float32", "max", 2)
    for plane in stack:
        running.add_block(0, 0, plane)
        running.end_slice()
    assert running.result().tobytes() == stack.max(axis=0).tobytes()


@pytest.mark.parametrize(
    ("y", "x", "block", "match"),
    [
        (0, 0, np.zeros((2, 2), np.int16), "not 2-D uint16"),
        (0, 0, np.zeros((2, 2, 1), np.uint16), "not 2-D uint16"),
        (3, 0, np.zeros((2, 2), np.uint16), "outside"),
        (0, -1, np.zeros((2, 2), np.uint16), "outside"),
    ],
)
def test_a_block_of_another_type_or_outside_is_refused(y, x, block, match):
    running = PlaneAccumulator((4, 4), "uint16", "max", 1)
    with pytest.raises(ValueError, match=match):
        running.add_block(y, x, block)


def test_no_more_slices_than_declared():
    running = PlaneAccumulator((1, 1), "uint8", "max", 1)
    running.add_block(0, 0, np.ones((1, 1), np.uint8))
    running.end_slice()
    with pytest.raises(ValueError, match="more than the declared 1"):
        running.add_block(0, 0, np.ones((1, 1), np.uint8))
    with pytest.raises(ValueError, match="more than the declared 1"):
        running.end_slice()
