"""Z1: the plane a volume's picture shows, and the exact running maximum (Z-stack plan §6, A4)."""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing import volume_pictures as vp
from morphobricks_preprocessing.volume_pictures import VolumeMask


def _mask(name, occupied, reads=None):
    def read(z):
        if reads is not None:
            reads.append((name, z))
        plane = np.zeros((6, 6), np.uint8)
        if z in occupied:
            plane[2, 3] = 7
        return plane

    return VolumeMask(name, read, 36)


@pytest.mark.parametrize(("n", "middle"), [(1, 0), (2, 0), (5, 2), (6, 2), (60, 29)])
def test_the_middle_is_the_lower_middle(n, middle):
    assert vp.middle_plane(n) == middle
    assert vp.choose_plane(n).z == middle
    assert vp.choose_plane(n).reason == vp.NO_MASK


def test_the_search_goes_outward_and_a_tie_goes_to_the_lower_plane():
    assert vp.search_order(6) == [2, 1, 3, 0, 4, 5]
    assert vp.search_order(5) == [2, 1, 3, 0, 4]


@pytest.mark.parametrize(
    ("occupied", "z", "reason"),
    [
        ({2}, 2, vp.MIDDLE),
        ({1, 3}, 1, vp.NEAREST_MASK),
        ({3}, 3, vp.NEAREST_MASK),
        ({4}, 4, vp.NEAREST_MASK),
        (set(), 2, vp.EMPTY_MASKS),
    ],
)
def test_the_nearest_plane_with_a_labelled_pixel(occupied, z, reason):
    choice = vp.choose_plane(5, [_mask("cells", occupied)])
    assert (choice.z, choice.reason, choice.mask_ids) == (z, reason, ("cells",))


def test_the_masks_are_taken_together_and_read_nearest_first_until_one_is_found():
    reads = []
    masks = [_mask("a", {4}, reads), _mask("b", {3}, reads)]
    choice = vp.choose_plane(5, masks)
    assert choice.z == 3  # the union: b at 3 is nearer than a at 4
    assert reads == [("a", 2), ("b", 2), ("a", 1), ("b", 1), ("a", 3), ("b", 3)]


def test_an_unreadable_mask_shows_the_middle_and_says_why():
    def broken(z):
        raise OSError("truncated file")

    choice = vp.choose_plane(5, [VolumeMask("cells", broken, 36)])
    assert (choice.z, choice.reason) == (2, vp.MASK_UNREADABLE)
    assert "could not be read (truncated file)" in vp.plane_label(choice, "dapi")


def test_labels_name_the_coordinates_and_say_orientation_only():
    assert vp.plane_label(vp.choose_plane(5), "dapi") == (
        "Middle plane, t = 0, z = 2 of 5 (0-based), channel dapi. No mask registered. "
        "For orientation only."
    )
    empty = vp.choose_plane(5, [_mask("cells", set())])
    assert "Masks: cells. No labelled pixels at t = 0." in vp.plane_label(empty, "dapi")
    assert vp.projection_label(5, "dapi") == (
        "Maximum over Z of 5 planes at t = 0, channel dapi. For orientation only: not a "
        "result, not used by any step."
    )


@pytest.mark.parametrize("dtype", ["uint8", "int16", "float32", "float64"])
def test_the_running_maximum_equals_numpy_in_blocks(dtype):
    rng = np.random.default_rng(3)
    stack = (rng.normal(-100, 50, (4, 10, 12))).astype(dtype)
    running = vp.RunningMaximum((10, 12), np.dtype(dtype))
    for plane in stack:
        for y in (0, 5):
            for x in (0, 7):
                running.add_block(y, x, plane[y : y + 5, x : x + 7])
        running.end_plane()
    assert running.result().tobytes() == stack.max(axis=0).tobytes()


def test_a_nan_propagates_as_in_numpy():
    stack = np.array([[[1.0, np.nan]], [[2.0, 0.5]]], np.float32)
    running = vp.RunningMaximum((1, 2), np.dtype("float32"))
    for plane in stack:
        running.add_block(0, 0, plane)
        running.end_plane()
    assert running.result().tobytes() == stack.max(axis=0).tobytes()


def test_a_picture_that_cannot_be_drawn_is_left_out_with_a_reason():
    plane = np.full((4, 4), np.inf, np.float32)
    made, reason = vp.render_pictures(vp.choose_plane(1), [plane], [plane], ["c0"])
    assert made == ()
    assert reason.startswith("The pictures could not be made")
