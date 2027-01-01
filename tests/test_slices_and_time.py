"""What a run keeps of slices and time points, and the one rule of each check (made-up values)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import ndimage

from morphobricks_preprocessing.illumination import TileMeans
from morphobricks_preprocessing.image_moves import farthest, moves
from morphobricks_preprocessing.plane_copies import PlaneCopies
from morphobricks_preprocessing.plane_series import SliceSeries, rows_of
from morphobricks_preprocessing.slices_and_time import (
    Slices,
    film_move,
    places_text,
    series_of_report,
)

RNG = np.random.default_rng(3)


def cells(side=256, seed=1):
    """An image of blobs on a background with noise."""
    rng, image = np.random.default_rng(seed), np.zeros((side, side))
    image[tuple(rng.integers(0, side, (2, 60)))] = 1
    image = ndimage.gaussian_filter(image, 4)
    return (100 + 3000 * image / image.max() + rng.normal(0, 5, image.shape)).astype(np.uint16)


def tiles(image):
    means = TileMeans(image.shape, image.dtype)
    means.add(0, 0, image)
    return means.finish()


def series(data, blocks=1, bits=None):
    """The values of the slices of a ``TZCYX`` array, each plane given in ``blocks`` parts."""
    times, slices, channels, *shape = data.shape
    found = SliceSeries((times, slices, channels), tuple(shape), data.dtype, bits)
    for t, z, c in np.ndindex(times, slices, channels):
        for rows in np.array_split(np.arange(shape[0]), blocks):
            found.add_block(int(rows[0]), 0, data[t, z, c, rows[0] : rows[-1] + 1], t, c)
        found.end_plane(t, z, c)
    return found.result()


def test_the_signal_has_no_offset_and_the_parts_a_slice_is_read_in_do_not_matter():
    data = np.stack([cells(700, s) for s in range(6)]).reshape(2, 3, 1, 700, 700)
    whole = series(data)
    assert whole == series(data, blocks=7)
    signal, raised = rows_of(whole["signal"][0]), rows_of(series(data + 1000)["signal"][0])
    np.testing.assert_allclose(signal, raised)
    exact = np.percentile(data, 99.8, axis=(3, 4)) - np.median(data, axis=(3, 4))
    np.testing.assert_allclose(signal, exact[..., 0], rtol=0.1)  # of every second row and column


def test_cut_off_pixels_are_counted_at_the_highest_value_of_the_camera_and_at_zero():
    data = np.stack([cells(), cells(seed=2)]).reshape(1, 2, 1, 256, 256)
    data[0, 0, 0, :64] = 4095
    cut = np.maximum(data[0, 1, 0].astype(int) - 100, 0)  # half of the background is now at 0
    data[0, 1, 0] = cut
    found = series(data, bits=12)
    assert rows_of(found["high"][0])[0] == pytest.approx([0.25, 0], abs=0.001)
    assert rows_of(found["zero"][0])[0][1] == pytest.approx((cut == 0).mean(), abs=0.001)
    filled = data.copy()
    filled[0, 1, 0] = np.where(cut < 50, 0, cut + 500)  # filled in: nothing just above it
    assert rows_of(series(filled)["zero"][0])[0].tolist() == [0, 0]
    assert rows_of(series(data)["high"][0])[0].tolist() == [0, 0]  # 65535 without the header's bits
    assert np.isnan(rows_of(series(data.astype(np.float32))["high"][0])).all()


@pytest.mark.parametrize("share", [0.0, 0.2, 0.39])
def test_a_slice_is_dark_beside_the_time_points_before_and_after(share):
    signal = np.full((5, 4), 1000.0) * [0.2, 1, 0.8, 0.3]
    assert Slices("a", "x", signal).dark(0.4, 10) == []
    for t, z in np.ndindex(5, 4):
        faulty = signal.copy()
        faulty[t, z] *= share
        ((time, place, found),) = Slices("a", "x", faulty).dark(0.4, 10)
        assert (time, place) == (t, z) and found == pytest.approx(share)
    assert Slices("a", "x", signal / 1000).dark(0.4, 10) == []  # nearly nothing in it


def test_without_time_a_slice_is_compared_with_those_above_and_below():
    signal = np.array([[100.0, 600, 900, 1000, 700, 90]])
    assert Slices("a", "x", signal).dark(0.4, 10) == []
    signal[0, 3] = 200
    assert [(t, z) for t, z, _ in Slices("a", "x", signal).dark(0.4, 10)] == [(0, 3)]


def test_the_picture_is_followed_from_its_first_time_point():
    image, side = cells(512), 512
    steps = [(0, 0), (8, 0), (16, 12), (24, 24), (40, 40)]
    copies = [tiles(np.roll(image, step, (0, 1))) for step in steps]
    found = moves(copies)
    assert found == pytest.approx([np.hypot(*step) / side for step in steps], abs=0.004)
    noise = RNG.normal(200, 60, (5, *image.shape))
    noisy = [tiles((image + more).clip(0).astype(np.uint16)) for more in noise]
    assert farthest(moves(noisy)) < 0.003


def test_a_time_point_that_shows_something_else_is_left_out_and_most_of_them_leave_no_answer():
    image = tiles(cells(512))
    other, empty = tiles(cells(512, 9)), None
    assert moves([image, other, empty, image]) == (0.0, None, None, 0.0)
    assert farthest(moves([image, other, empty, image, image])) == 0
    assert farthest(moves([image, other, empty, None, image])) is None


def test_the_channel_that_moves_least_speaks_for_the_stage():
    assert film_move({"cells": (0.0, 0.2), "beads": (0.0, 0.01), "none": (None, None)}) == (
        "beads",
        0.01,
        1,
    )
    assert film_move({"none": (None, None)}) is None
    record = {"slices": {}, "moved": {"a": {"x": places_text((0.0, None, 0.0712))}}}
    found = series_of_report({"slices_and_time": {"version": "1", "repeated": {}, **record}})
    assert found.moved == {"a": {"x": (0.0, None, 0.0712)}}
    assert series_of_report({}) is series_of_report({"slices_and_time": {"version": "0"}}) is None


def test_a_time_point_is_repeated_only_when_every_slice_and_channel_is():
    data = RNG.integers(1, 900, (4, 3, 2, 16, 16)).astype(np.uint16)
    data[2] = data[0]
    data[3] = data[0]
    data[3, 1, 1, 0, 0] += 1
    copies = PlaneCopies()
    for t, z, c in np.ndindex(*data.shape[:3]):
        copies.add_block(data[t, z, c])
        copies.end_plane(t, z, c)
    assert copies.repeated() == [[2, 0]]
    empty = PlaneCopies()
    for t, z in np.ndindex(3, 2):
        empty.add_block(np.zeros((8, 8), np.uint16))
        empty.end_plane(t, z, None)
    assert empty.repeated() == []
