"""The public names of ``pixel_shapes`` and ``resolver_versions`` are pinned."""

from __future__ import annotations

from morphobricks_preprocessing import pixel_shapes, resolver_versions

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
RESOLVER_VERSIONS_NAMES = {
    "RESOLVER_CONTRACT_VERSION",
    "RESOLVER_VERSION",
    "check_resolver",
    "resolver_supported",
    "resolver_version",
    "resolver_version_text",
}


def test_pixel_shapes_public_names():
    assert set(pixel_shapes.__all__) == PIXEL_SHAPES_NAMES
    assert all(hasattr(pixel_shapes, name) for name in PIXEL_SHAPES_NAMES)


def test_resolver_versions_public_names():
    assert set(resolver_versions.__all__) == RESOLVER_VERSIONS_NAMES
    assert all(hasattr(resolver_versions, name) for name in RESOLVER_VERSIONS_NAMES)
