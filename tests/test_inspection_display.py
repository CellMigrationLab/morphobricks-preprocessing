"""Pictures for people to look at (contract §23.1): what they mark, say and never average away."""

import tracemalloc

import numpy as np
import pytest

from morphobricks_preprocessing.inspection_display import (
    Mark,
    bands,
    box_grid,
    draw,
    halved,
    read_labels,
    read_shown,
    shared_limits,
)
from morphobricks_preprocessing.inspection_reduce import RenderError, reduce_array
from morphobricks_preprocessing.inspection_render import (
    DISPLAY_ONLY,
    FLAT_GREY,
    UNDEFINED_COLOUR,
    colour_map,
)

YELLOW, BLUE = (255, 210, 60), (10, 60, 110)


def whole(plane):
    return (0, plane.shape[-2], 0, plane.shape[-1])


def shown(plane, max_side=8, box=None, rows=5):
    """Reduce a (Y, X) or (C, Y, X) array as a picture does, read in bands."""
    planes = plane if plane.ndim == 3 else plane[None]
    box = box or whole(plane)
    grid = box_grid(box, max_side)
    return read_shown(lambda b: planes[:, b[0] : b[1], b[2] : b[3]], box, grid, rows)


def noise(dtype, shape=(37, 29)):
    values = np.random.default_rng(4).integers(0, 200, shape)
    return values.astype(dtype)


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.int16, np.float32, np.float64])
def test_an_ordinary_image_is_drawn_as_an_inspection_thumbnail_of_that_size(monkeypatch, dtype):
    from morphobricks_preprocessing import inspection_reduce

    plane = noise(dtype)
    (channel,) = shown(plane)
    monkeypatch.setattr(inspection_reduce, "MAX_SIDE", 8)
    (reduced,) = reduce_array(plane)
    pixels, limits = colour_map(reduced, DISPLAY_ONLY)
    made = draw([channel])
    assert np.array_equal(made.pixels, pixels)
    assert (made.limits, made.note) == (limits, "")


@pytest.mark.parametrize("dtype", [np.uint16, np.float32])
def test_the_height_of_the_bands_never_changes_the_picture(dtype):
    plane = noise(dtype)
    if dtype is np.float32:
        plane[20, 3] = np.nan
    one, *others = [shown(plane, rows=rows)[0] for rows in (1, 7, 11, 1000)]
    for other in others:
        assert np.array_equal(one.reduced.values, other.reduced.values, equal_nan=True)
        assert np.array_equal(draw([one]).pixels, draw([other]).pixels)
        assert (one.nonfinite, one.extremes) == (other.nonfinite, other.extremes)


def test_bands_cover_the_plane_once_in_whole_blocks():
    grid = box_grid((0, 37, 0, 29), 8)
    found = list(bands(grid, 12))
    assert [b[:2] for b in found] == [(0, 10), (10, 20), (20, 30), (30, 37)]
    assert all(b[2:] == (0, 29) for b in found)
    assert [b[:2] for b in bands(grid, 1)][:2] == [(0, 5), (5, 10)]  # never less than a block


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_one_bad_pixel_marks_its_block_and_is_counted(bad):
    plane = noise(np.float32)
    plane[13, 22] = bad  # in the block of rows 10-14 and columns 20-24
    made = draw(shown(plane))
    magenta = (made.pixels == UNDEFINED_COLOUR).all(axis=2)
    assert np.argwhere(magenta).tolist() == [[2, 4]]
    assert made.note == (
        "1 non-finite pixel (NaN or infinity): each magenta square holds at least one"
    )


def test_the_count_is_of_source_pixels_not_of_magenta_blocks():
    plane = noise(np.float64)
    plane[0:3, 0:4] = np.nan  # 12 pixels of one block
    plane[36, 28] = np.inf  # one of the last, smaller block
    (channel,) = shown(plane)
    made = draw([channel])
    assert int((made.pixels == UNDEFINED_COLOUR).all(axis=2).sum()) == 2
    assert channel.nonfinite == 13 and made.note.startswith("13 non-finite pixels (NaN")


def test_bad_pixels_do_not_move_the_contrast_of_the_others():
    plane = np.zeros((16, 16))
    plane[:, 8:] = 10.0
    plane[0, 0], plane[0, 15] = np.inf, np.nan
    made = draw(shown(plane))
    assert made.limits == (0.0, 10.0)
    assert made.pixels[4, 0].tolist() == [0, 0, 0] and made.pixels[4, 7].tolist() == [255] * 3


def test_an_image_without_a_finite_value_is_magenta_and_says_so():
    made = draw(shown(np.full((20, 20), np.nan)))
    assert (made.pixels == UNDEFINED_COLOUR).all()
    assert (made.limits, made.note) == (None, "no finite values")


@pytest.mark.parametrize("value", [0, 7])
def test_a_flat_image_is_grey_and_says_its_value(value):
    made = draw(shown(np.full((37, 29), value, np.uint16)))
    assert (made.pixels == FLAT_GREY).all()
    assert (made.limits, made.note) == (None, f"flat: every finite value is {value}")


def test_a_flat_float_image_is_not_drawn_as_rounding_noise():
    # The mean of equal floats is not always that float: blocks of 25 and 20 pixels may differ.
    made = draw(shown(np.full((37, 29), 0.1)))
    assert np.unique(made.pixels).tolist() == [FLAT_GREY]
    assert made.note == "flat: every finite value is 0.1"


def test_an_image_whose_averages_are_equal_is_not_called_flat():
    plane = np.indices((16, 16)).sum(axis=0) % 2 * 100  # a fine chessboard: every mean is 50
    made = draw(shown(plane.astype(np.uint8)))
    assert (made.pixels == FLAT_GREY).all() and made.note == ""


def test_compared_pictures_share_the_widest_range():
    dim, bright = noise(np.uint16), noise(np.uint16) * 10
    one, other = shown(dim)[0], shown(bright)[0]
    limits = shared_limits([one, other])
    assert limits == (min(one.limits()[0], other.limits()[0]), other.limits()[1])
    drawn = [draw([c], limits) for c in (one, other)]
    assert drawn[0].limits == drawn[1].limits == limits
    assert drawn[0].pixels.max() < 40 < drawn[1].pixels.max()  # alone, both reach white
    assert draw([one]).pixels.max() == 255


def test_a_flat_image_in_a_comparison_is_drawn_at_its_value():
    flat, other = shown(np.full((16, 16), 50, np.uint8))[0], shown(noise(np.uint8))[0]
    low, high = limits = shared_limits([flat, other])
    made = draw([flat], limits)
    assert np.unique(made.pixels).tolist() == [round(255 * (50 - low) / (high - low))]
    assert made.note == "flat: every finite value is 50"


def test_pictures_without_any_value_have_no_shared_range():
    empty = shown(np.full((16, 16), np.nan))[0]
    assert shared_limits([empty]) is None
    assert shared_limits([empty, shown(noise(np.uint8))[0]]) == shown(noise(np.uint8))[0].limits()


def test_a_colour_picture_stretches_each_channel_and_marks_any_bad_one():
    planes = np.stack([noise(np.float32), noise(np.float32) * 5, np.full((37, 29), 3, np.float32)])
    planes[1, 0, 0] = np.nan
    channels = shown(planes)
    made = draw(channels)
    assert tuple(made.pixels[0, 0]) == UNDEFINED_COLOUR and made.limits is None
    for c in (0, 1):
        assert np.array_equal(
            made.pixels[1:, :, c], np.atleast_3d(draw([channels[c]]).pixels)[1:, :, 0]
        )
    assert made.note == (
        "blue: flat: every finite value is 3; 1 non-finite pixel value (NaN or infinity): each "
        "magenta square holds at least one"
    )


def test_a_part_of_the_plane_is_drawn_as_that_part_alone():
    plane = noise(np.uint16, (60, 80))
    box = (10, 47, 20, 49)
    part = plane[10:47, 20:49].copy()
    assert np.array_equal(draw(shown(plane, box=box)).pixels, draw(shown(part)).pixels)


def test_labels_are_sampled_never_averaged():
    labels = np.random.default_rng(1).choice([0, 3, 900, 70_000], (37, 29)).astype(np.int32)
    box, grid = whole(labels), box_grid(whole(labels), 8)
    for rows in (1, 12, 1000):
        found = read_labels(lambda b: labels[b[0] : b[1], b[2] : b[3]], box, grid, rows)
        assert np.array_equal(found, labels[::5, ::5]) and found.dtype == labels.dtype


def test_masks_are_drawn_in_order_and_a_bad_block_stays_magenta():
    plane = np.linspace(0, 1, 64).reshape(8, 8)
    plane[7, 7] = np.nan
    labels = np.zeros((8, 8), np.uint16)
    labels[2:6, 2:6] = 1
    grey = draw(shown(plane)).pixels
    made = draw(shown(plane), marks=[Mark(labels, YELLOW), Mark(labels, BLUE, region=True)]).pixels
    assert np.array_equal(made[3:5, 3:5], grey[3:5, 3:5])  # inside both: untouched
    assert tuple(made[2, 2]) == YELLOW
    assert np.array_equal(made[0, 5], grey[0, 5] // 2 + np.array(BLUE))
    assert tuple(made[7, 7]) == UNDEFINED_COLOUR


def test_fewer_grey_levels_keep_magenta_exact():
    plane = noise(np.float32)
    plane[0, 0] = np.nan
    made = draw(shown(plane), levels=32).pixels
    assert tuple(made[0, 0]) == UNDEFINED_COLOUR
    assert not (made[1:] & 0x07).any() and len(np.unique(made[1:])) <= 32


def test_half_the_size_keeps_every_mark_and_the_notes():
    plane = noise(np.float32, (64, 64))
    plane[63, 0] = np.nan
    (channel,) = shown(plane, 16)
    half = halved(channel)
    assert half.reduced.grid.shape == (8, 8) and half.reduced.grid.factor == 8
    magenta = (draw([half]).pixels == UNDEFINED_COLOUR).all(axis=2)
    assert np.argwhere(magenta).tolist() == [[7, 0]]
    assert draw([half]).note == draw([channel]).note
    again = shown(plane, 8)[0].reduced.values
    good = half.reduced.defined > 0
    assert np.allclose(half.reduced.values[good], again[good])


def test_what_cannot_be_drawn_is_refused():
    one, other = shown(noise(np.uint8))[0], shown(noise(np.uint8, (64, 64)))[0]
    for channels in ([], [one, one], [one, one, other]):
        with pytest.raises(RenderError, match="one channel, or three of one size"):
            draw(channels)
    with pytest.raises(RenderError, match="no shared range"):
        draw([one] * 3, (0.0, 1.0))
    with pytest.raises(RenderError, match="only integers and floats"):
        shown(np.zeros((8, 8), np.complex64))


def test_a_large_plane_is_never_held_whole():
    shape, rows = (4096, 4096), 128
    box, grid = (0, 4096, 0, 4096), box_grid((0, 4096, 0, 4096), 512)
    asked = []

    def read(bounds):
        asked.append(bounds[1] - bounds[0])
        return np.full((1, bounds[1] - bounds[0], 4096), len(asked), np.uint16)

    tracemalloc.start()
    try:
        read_shown(read, box, grid, rows)
        read_labels(lambda b: read(b)[0], box, grid, rows)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert max(asked) == rows
    assert peak < shape[0] * shape[1] * 2 / 2  # the plane alone is 32 MiB
