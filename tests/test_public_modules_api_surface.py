"""The public names of ``pixel_shapes`` are pinned."""

from __future__ import annotations

from morphobricks_preprocessing import pixel_shapes

PIXEL_SHAPES_NAMES = {
    "NOT_SQUARE",
    "PARTIAL",
    "PIXELS",
    "PIXEL_SHAPES",
    "SQUARE",
    "SQUARE_PIXEL_TOLERANCE",
    "UNKNOWN",
    "PixelShape",
    "pixel_shape",
    "square_pixels",
}


def test_pixel_shapes_public_names():
    assert set(pixel_shapes.__all__) == PIXEL_SHAPES_NAMES
    assert all(hasattr(pixel_shapes, name) for name in PIXEL_SHAPES_NAMES)
