"""The shared square-pixel reader (owner decisions D4, B1 and B2 of 21 December 2026)."""

from __future__ import annotations

import math

import pytest

import morphobricks_preprocessing as package
from morphobricks_preprocessing import pixel_shapes as shapes
from morphobricks_preprocessing.pixel_shapes import (
    NOT_SQUARE,
    PARTIAL,
    PIXELS,
    SQUARE,
    SQUARE_PIXEL_TOLERANCE,
    UNKNOWN,
    PixelShape,
    pixel_shape,
    square_pixels,
)
from morphobricks_preprocessing.recorded_sizes import RecordedSize


def _length(role, value, unit="micrometer", source="stated"):
    return RecordedSize(role, value, unit, source)


def _sizes(x, y):
    return {"X": x, "Y": y, "Z": RecordedSize("Z"), "T": RecordedSize("T")}


def test_the_tolerance_is_one_thousandth_of_the_larger_size():
    assert SQUARE_PIXEL_TOLERANCE == 1e-3 == package.PIXEL_SIZE_TOLERANCE


@pytest.mark.parametrize(
    ("x", "y", "square"),
    [
        (1.0, 1.0, True),
        (1.0, 1.001, True),  # 1e-3 of the larger (1.001) is 0.001001: inside
        (1000.0, 999.0, True),  # exactly 1e-3 of the larger
        (999.0, 1000.0, True),
        (1000.0, 998.999, False),  # just above
        (1.0, 1.0011, False),
        (0.1, 0.1 + 1e-16, True),  # float noise
        (0.65, 0.65000000001, True),
    ],
)
def test_square_pixels_compares_with_the_larger_size(x, y, square):
    assert square_pixels(x, y) is square
    assert square_pixels(y, x) is square


def test_the_larger_not_the_mean_decides_at_the_boundary():
    # |x - y| = 1e-3 * max: square by the larger, not square by the mean (mean < max).
    assert square_pixels(1000.0, 999.0)
    assert not abs(1000.0 - 999.0) <= 1e-3 * (1000.0 + 999.0) / 2


@pytest.mark.parametrize("bad", [0, 0.0, -1.0, math.nan, math.inf, True, "1.0", None])
def test_a_size_that_is_not_positive_and_finite_is_refused(bad):
    with pytest.raises(ValueError, match="positive finite"):
        square_pixels(bad, 1.0)
    with pytest.raises(ValueError, match="positive finite"):
        square_pixels(1.0, bad)


def test_both_lengths_give_the_exact_per_axis_sizes_never_the_mean():
    shape = pixel_shape(_sizes(_length("X", 0.65), _length("Y", 0.6504, source="header")))
    assert shape == PixelShape(SQUARE, 0.65, 0.6504, "micrometer")
    assert shape.square is True and not shape.refused
    assert shape.x != shape.y  # both kept, B2


def test_lengths_are_compared_in_micrometres():
    shape = pixel_shape(_sizes(_length("X", 650.0, "nanometer"), _length("Y", 0.65)))
    assert shape.status == SQUARE and shape.x == pytest.approx(0.65) and shape.y == 0.65


def test_non_square_lengths_are_reported_not_refused():
    shape = pixel_shape(_sizes(_length("X", 1.0), _length("Y", 2.0)))
    assert shape == PixelShape(NOT_SQUARE, 1.0, 2.0, "micrometer")
    assert shape.square is False and not shape.refused


def test_both_axes_stated_as_pixels_are_allowed_in_pixels():
    shape = pixel_shape(_sizes(RecordedSize("X", source=PIXELS), RecordedSize("Y", source=PIXELS)))
    assert shape == PixelShape(PIXELS, unit="pixel")
    assert shape.square is True and not shape.refused


@pytest.mark.parametrize("unknown", [None, "unknown"])
def test_an_unknown_size_is_reported_for_the_caller_to_decide(unknown):
    """Unknown is a fact, not a refusal, and never "pixels" (Spec register CAL-011, CAL-017)."""
    for other in (RecordedSize("Y", source=PIXELS), RecordedSize("Y", source=unknown)):
        shape = pixel_shape(_sizes(RecordedSize("X", source=unknown), other))
        assert shape.status == UNKNOWN and not shape.refused and shape.square is None
        assert shape.x is shape.y is shape.unit is None
        assert (
            "nothing gives the size along X" in shape.reason and "calibration.csv" in shape.reason
        )


@pytest.mark.parametrize("other", [PIXELS, None, "unknown"])
def test_one_length_and_one_axis_without_a_length_is_partial(other):
    for x, y in (
        (_length("X", 0.65), RecordedSize("Y", source=other)),
        (RecordedSize("X", source=other), _length("Y", 0.65)),
    ):
        shape = pixel_shape(_sizes(x, y))
        assert shape.status == PARTIAL and shape.refused and shape.square is None
        assert shape.x is shape.y is None
        assert "partial calibration" in shape.reason


@pytest.mark.parametrize("value", [0.0, -0.65, math.nan, math.inf])
def test_a_recorded_length_that_is_not_positive_and_finite_is_refused(value):
    with pytest.raises(ValueError, match="positive and finite"):
        pixel_shape(_sizes(_length("X", value), _length("Y", 0.65)))


def test_a_length_in_a_unit_that_is_not_one_is_refused():
    with pytest.raises(ValueError, match="not a length"):
        pixel_shape(_sizes(_length("X", 0.65, "second"), _length("Y", 0.65)))


def test_two_sizes_without_a_normal_product_are_refused():
    """As a provider's calibration: an area would underflow or overflow."""
    for size in (1e-200, 1e200):
        with pytest.raises(ValueError, match="product is not a normal float64"):
            pixel_shape(_sizes(_length("X", size), _length("Y", size)))


def test_an_axis_without_a_length_has_no_value():
    with pytest.raises(ValueError, match="a value from source 'pixels'"):
        pixel_shape(_sizes(_length("X", 0.5, source=PIXELS), RecordedSize("Y", source=PIXELS)))


def test_a_missing_axis_or_unknown_source_is_refused():
    with pytest.raises(ValueError, match="no Y size"):
        pixel_shape({"X": _length("X", 0.65)})
    with pytest.raises(ValueError, match="unknown source"):
        pixel_shape(_sizes(_length("X", 0.65, source="guessed"), _length("Y", 0.65)))


def test_the_reader_is_a_public_namespace():
    assert "pixel_shapes" in package.__all__ and package.pixel_shapes is shapes
    for name in ("PixelShape", "pixel_shape", "square_pixels", "SQUARE_PIXEL_TOLERANCE"):
        assert name in shapes.__all__ and hasattr(shapes, name)
    assert shapes.PIXEL_SHAPES == (SQUARE, NOT_SQUARE, PIXELS, UNKNOWN, PARTIAL)
