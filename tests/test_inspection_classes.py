"""Inspection thumbnails, part 2 (contract §23): non-finite reduced values refused at the colour
step, undefined pixels (``undefined="nan"``, fibre maps) and class images by majority."""

import hashlib

import numpy as np
import pytest

from morphobricks_preprocessing import inspection_reduce
from morphobricks_preprocessing.inspection_render import (
    FLAT_GREY,
    MAX_CLASSES,
    OVERLAY_PALETTE,
    UNDEFINED_COLOUR,
    Reduced,
    RenderError,
    class_colour,
    colour_map,
    display_limits,
    reduce_array,
    reduce_class_array,
    reduce_class_windows,
    reduce_windows,
    render_channel,
    render_classes,
    render_overlay,
    thumbnail_windows,
)
from test_inspection_render import decode, one

# Non-finite reduced values -------------------------------------------------------------------


def test_an_overflowing_sum_is_refused_at_the_colour_step(monkeypatch):
    monkeypatch.setattr(inspection_reduce, "MAX_SIDE", 1)
    reduced = one(reduce_array(np.full((2, 2), 1.7e308)))  # the sum overflows to infinity
    assert np.isinf(reduced.values).all()
    for scale, limits in (("display_only", None), ("measured", (0, 1))):
        with pytest.raises(RenderError, match="not finite"):
            colour_map(reduced, scale, limits)
        with pytest.raises(RenderError, match="not finite"):
            render_channel(reduced, scale, limits)


def test_a_hand_made_reduced_with_nan_is_refused():
    good = one(reduce_array(np.zeros((2, 2))))
    values = np.array([[0.0, np.nan], [1.0, 2.0]])
    with pytest.raises(RenderError, match="1 reduced values are not finite"):
        colour_map(Reduced(values, good.grid, "float64", None), "display_only")
    with pytest.raises(RenderError, match="not finite"):
        render_overlay(Reduced(values, good.grid, "float64", None), [], "measured", (0, 1))


def test_limits_whose_range_overflows_still_draw_0_128_255():
    # Review pc R1: finite values and limits, but high - low overflows to infinity, so the
    # last value was inf / inf = NaN before the 8-bit cast (not the promised 255).
    good = one(reduce_array(np.zeros((1, 3))))
    values = np.array([[-1e308, 0.0, 1e308]])
    reduced = Reduced(values, good.grid, "float64", None)
    for scale, limits in (("measured", (-1e308, 1e308)), ("display_only", None)):
        shown, used = colour_map(reduced, scale, limits)
        assert used == (-1e308, 1e308)
        assert shown.tolist() == [[0, 128, 255]]
    wide = Reduced(np.array([[-1.7e308, 0.0, 1.7e308]]), good.grid, "float64", None)
    shown, _ = colour_map(wide, "measured", (-1e308, 1e308))  # outliers clipped, not NaN
    assert shown.tolist() == [[0, 128, 255]]


def test_normal_limits_keep_their_pixels():
    good = one(reduce_array(np.zeros((1, 5))))
    reduced = Reduced(np.array([[0.0, 1.0, 2.0, 3.0, 4.0]]), good.grid, "float64", None)
    assert colour_map(reduced, "measured", (0, 4))[0].tolist() == [[0, 64, 128, 191, 255]]
    assert colour_map(reduced, "measured", (1, 3))[0].tolist() == [[0, 0, 128, 255, 255]]


# Undefined pixels ----------------------------------------------------------------------------


def fibre_map():
    """A float map, NaN outside its analysis region (as a fibre map is by design)."""
    rng = np.random.default_rng(11)
    pixels = rng.uniform(0, 1, (2100, 1300)).astype(np.float32)
    pixels[:, :600] = np.nan  # blocks with no defined pixel
    pixels[::2, 900:1000] = np.nan  # blocks with half their pixels defined
    return pixels


def test_nan_is_refused_unless_the_brick_opts_in():
    with pytest.raises(RenderError, match="undefined='nan'"):
        reduce_array(fibre_map())
    with pytest.raises(RenderError, match="undefined is one of"):
        reduce_array(fibre_map(), undefined="zero")


def test_infinity_is_refused_even_with_undefined_pixels():
    pixels = np.zeros((4, 4))
    pixels[0, 0] = np.inf
    with pytest.raises(RenderError, match="1 non-finite values"):
        reduce_array(pixels, undefined="nan")


def test_a_masked_area_average_is_the_mean_of_the_defined_pixels(monkeypatch):
    monkeypatch.setattr(inspection_reduce, "MAX_SIDE", 2)
    pixels = np.array(
        [[1.0, np.nan, 4.0, np.nan], [3.0, np.nan, np.nan, np.nan], [5, 6, 7, 8], [9, 10, 11, 12]]
    )
    got = one(reduce_array(pixels, undefined="nan"))
    assert got.defined.tolist() == [[0.5, 0.25], [1.0, 1.0]]
    assert got.values.tolist() == [[2.0, 4.0], [7.5, 9.5]]
    assert not got.defined.flags.writeable
    empty = one(reduce_array(np.full((4, 4), np.nan), undefined="nan"))
    assert np.isnan(empty.values).all() and (empty.defined == 0).all()
    assert one(reduce_array(np.ones((4, 4), np.uint8), undefined="nan")).defined.min() == 1


def test_undefined_blocks_are_drawn_in_the_undefined_colour_and_counted():
    reduced = one(reduce_array(fibre_map(), undefined="nan"))
    thumb = render_channel(reduced, "display_only")
    shown = decode(thumb.png)
    assert shown.shape == (700, 434, 3)
    assert (shown[:, :200] == UNDEFINED_COLOUR).all()  # columns 0-599: factor 3
    assert thumb.undefined == 700 * 200 == thumb.record()["undefined"]
    grey = shown[:, 200:]
    assert (grey[..., 0] == grey[..., 1]).all() and (grey[..., 1] == grey[..., 2]).all()
    # the limits are those of the drawn values only
    assert thumb.limits == display_limits(reduced.values[reduced.defined > 0])
    assert np.isfinite(thumb.limits).all()


def test_undefined_pixels_give_the_same_bytes_window_by_window():
    pixels = fibre_map()
    whole = one(reduce_array(pixels, undefined="nan"))
    windows = list(thumbnail_windows(pixels.shape, side=700))
    np.random.default_rng(1).shuffle(windows)
    pairs = [(b, pixels[b[0] : b[1], b[2] : b[3]]) for b in windows]
    parts = one(reduce_windows(pixels.shape, pairs, undefined="nan"))
    assert parts.values.tobytes() == whole.values.tobytes()
    assert parts.defined.tobytes() == whole.defined.tobytes()
    assert (
        render_channel(parts, "measured", (0, 1)).png
        == render_channel(whole, "measured", (0, 1)).png
    )


def test_a_map_with_nothing_defined_is_all_undefined_without_limits():
    reduced = one(reduce_array(np.full((3, 5), np.nan), undefined="nan"))
    thumb = render_channel(reduced, "display_only")
    assert thumb.limits is None and thumb.record()["limits"] is None
    assert (decode(thumb.png) == UNDEFINED_COLOUR).all() and thumb.undefined == 15
    measured = render_channel(reduced, "measured", (0, 1))
    assert measured.limits == (0.0, 1.0)


def test_an_overlay_keeps_the_undefined_colour_under_no_region():
    pixels = np.full((4, 4), 0.5)
    pixels[:, 0] = np.nan
    reduced = one(reduce_array(pixels, undefined="nan"))
    region = np.zeros((4, 4), bool)
    region[0, 3] = True
    thumb = render_overlay(reduced, [one(reduce_array(region))], "display_only")
    shown = decode(thumb.png)
    assert (shown[:, 0] == UNDEFINED_COLOUR).all() and thumb.undefined == 4
    assert shown[2, 2].tolist() == [FLAT_GREY] * 3
    with pytest.raises(RenderError, match="not a boolean mask"):
        render_overlay(reduced, [reduced], "display_only")


def test_an_overlay_keeps_the_undefined_colour_under_a_region():
    # Review pc R2: the region was blended over undefined blocks while the record still said
    # they were drawn undefined.
    pixels = np.full((4, 4), 0.5)
    pixels[:, 0] = np.nan
    reduced = one(reduce_array(pixels, undefined="nan"))
    region = one(reduce_array(np.ones((4, 4), bool)))  # covers everything
    thumb = render_overlay(reduced, [region], "display_only")
    shown = decode(thumb.png)
    assert (shown[:, 0] == UNDEFINED_COLOUR).all() and thumb.undefined == 4
    assert np.count_nonzero((shown == UNDEFINED_COLOUR).all(axis=2)) == thumb.undefined
    assert shown[1, 2].tolist() != [FLAT_GREY] * 3, "the defined pixels are still overlaid"


def test_an_all_undefined_map_under_a_full_region_stays_undefined():
    reduced = one(reduce_array(np.full((3, 5), np.nan), undefined="nan"))
    region = one(reduce_array(np.ones((3, 5), bool)))
    thumb = render_overlay(reduced, [region], "measured", (0, 1))
    assert (decode(thumb.png) == UNDEFINED_COLOUR).all() and thumb.undefined == 15


# Class images --------------------------------------------------------------------------------


def test_each_block_takes_its_majority_class_and_a_tie_the_class_declared_first(monkeypatch):
    monkeypatch.setattr(inspection_reduce, "MAX_SIDE", 2)
    pixels = np.array([[1, 1, 2, 3], [1, 2, 3, 2], [3, 3, 2, 2], [1, 1, 5, 5]], np.uint8)
    got = reduce_class_array(pixels, classes=(5, 1, 2, 3))
    # blocks: [1 1 / 1 2] -> 1; [2 3 / 3 2] tie 2, 3 -> 2; [3 3 / 1 1] tie -> 1; [2 2 / 5 5] -> 5
    assert got.classes == (5, 1, 2, 3)
    assert [[got.classes[i] for i in row] for row in got.indices.tolist()] == [[1, 2], [1, 5]]
    assert not got.indices.flags.writeable


def test_classes_give_the_same_bytes_window_by_window():
    rng = np.random.default_rng(5)
    pixels = rng.integers(0, 12, (2100, 1300)).astype(np.int32)
    classes = tuple(range(12))
    whole = reduce_class_array(pixels, classes=classes)
    windows = list(thumbnail_windows(pixels.shape, side=500))
    rng.shuffle(windows)
    pairs = [(b, pixels[b[0] : b[1], b[2] : b[3]]) for b in windows]
    parts = reduce_class_windows(pixels.shape, pairs, classes=classes)
    assert parts.indices.tobytes() == whole.indices.tobytes()
    assert render_classes(parts).png == render_classes(whole).png


def test_class_colours_extend_the_palette_beyond_seven_and_are_fixed():
    assert [class_colour(k) for k in range(7)] == list(OVERLAY_PALETTE)
    extra = [class_colour(k) for k in range(7, 12)]
    assert extra == [(230, 80, 80), (80, 124, 230), (167, 230, 80), (230, 80, 211), (80, 230, 205)]
    colours = {class_colour(k) for k in range(40)}
    assert len(colours) == 40


def test_a_class_image_renders_in_its_class_colours():
    pixels = np.repeat(np.arange(10, dtype=np.uint16)[None], 3, axis=0)
    thumb = render_classes(reduce_class_array(pixels, classes=tuple(range(10))))
    shown = decode(thumb.png)
    assert [tuple(v) for v in shown[0].tolist()] == [class_colour(k) for k in range(10)]
    assert thumb.record() == {
        "colour_scale": "display_only",
        "limits": None,
        "size": [3, 10],
        "source_size": [3, 10],
        "factor": 1,
        "regions": 0,
        "undefined": 0,
        "classes": list(range(10)),
    }
    assert (
        hashlib.sha256(shown.tobytes()).hexdigest()
        == hashlib.sha256(
            decode(render_classes(reduce_class_array(pixels, classes=range(10))).png).tobytes()
        ).hexdigest()
    )


@pytest.mark.parametrize(
    ("pixels", "classes", "match"),
    [
        (np.zeros((3, 3), np.uint8), (0,), "2 to 256 distinct"),
        (np.zeros((3, 3), np.uint8), (0, 0), "2 to 256 distinct"),
        (np.zeros((3, 3), np.uint8), (0, 1.0), "2 to 256 distinct"),
        (np.arange(300).reshape(15, 20), tuple(range(MAX_CLASSES + 1)), "label image"),
        (np.array([[0, 1], [2, 1]], np.uint8), (0, 1), "undeclared classes \\[2\\]"),
        (np.zeros((3, 3)), (0, 1), "2-D integers"),
        (np.zeros((3, 3, 1), np.uint8), (0, 1), "2-D"),
    ],
)
def test_class_images_refuse_labels_and_undeclared_or_wrong_input(pixels, classes, match):
    with pytest.raises(RenderError, match=match):
        reduce_class_array(pixels, classes=classes)
