"""Builders of the tiled tissue-mask tests (Spec ADR 0005 TC1-TC10).

:func:`he_like` is an H&E-like plane (the amendment's prototype): tissue discs, about one lumen
of 860-1130 px per 40 000 px, nuclei and red cells of a few pixels, per-pixel noise, on white or
grey glass. :func:`both_routes` writes one mask on each route of the same run, under the same
output mask ID (the first is moved away first), so their files and lineage lines can be compared
byte for byte.
"""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np

from he_tissue_tree import NUCLEUS, PINK, WHITE, _region, rgb_run
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask

IMAGE = "CTRL/rep1/a.tif"
BIG = 8 << 30
"""A memory budget no test plane reaches: routes are compared, not budgets."""


def _disk(plane, centre, radius, value, only=None):
    """Set the pixels of a disc (``< radius``) to ``value``, within ``only`` when given."""
    height, width = plane.shape[:2]
    cy, cx = centre
    reach = int(np.ceil(radius))
    y0, y1 = max(0, cy - reach), min(height, cy + reach + 1)
    x0, x1 = max(0, cx - reach), min(width, cx + reach + 1)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    inside = (yy - cy) ** 2 + (xx - cx) ** 2 < radius * radius
    if only is not None:
        inside &= only[y0:y1, x0:x1]
    plane[y0:y1, x0:x1][inside] = value


def he_like(shape: tuple[int, int], seed: int = 1, *, grey: bool = False) -> np.ndarray:
    """Return a seeded H&E-like ``uint8`` ``(Y, X, 3)`` plane (white glass, or grey glass)."""
    height, width = shape
    rng = np.random.default_rng(seed)
    rgb = np.empty((height, width, 3), np.float64)
    rgb[:] = (250, 249, 251)
    tissue = np.zeros(shape, bool)
    for _ in range(max(1, height * width // 400_000)):
        _disk(
            tissue, (rng.integers(0, height), rng.integers(0, width)), rng.integers(150, 500), True
        )
    rgb[tissue] = (225, 150, 190)
    for _ in range(height * width // 40_000):  # lumens of about 860-1130 px
        _disk(rgb, (rng.integers(0, height), rng.integers(0, width)), rng.uniform(16.5, 19.0),
              (250, 249, 251))  # fmt: skip
    for count, colour, radii in ((2000, (90, 60, 150), (1.5, 4)), (6000, (230, 60, 70), (1.5, 3))):
        for _ in range(height * width // count):
            centre = (rng.integers(0, height), rng.integers(0, width))
            _disk(rgb, centre, rng.uniform(*radii), colour, tissue)
    if grey:
        rgb *= np.array([140, 136, 146]) / 250.0
    rgb += rng.normal(0, 4, rgb.shape)
    return np.clip(np.rint(rgb), 0, 255).astype(np.uint8)


def both_routes(
    tmp_path: Path, rgb: np.ndarray, rule: str, geometry: TileGeometry, workers: int = 1
):
    """Return ``{route: (file bytes, line, result)}`` of the same mask on each route of one run.

    ``workers`` computes the tiled route's tiles (``TileGeometry.workers``).
    """
    run = rgb_run(tmp_path, {"a.tif": rgb})
    found = {}
    for route in ("whole_plane", "tiled"):
        chosen = replace(geometry, workers=workers) if route == "tiled" else geometry
        result = he_tissue_mask(
            run, IMAGE, output_mask_id="HET", rule=rule, route=route, memory_limit=BIG,
            geometry=chosen,
        )  # fmt: skip
        folder = run.masks_root / "HET"
        found[route] = ((run.masks_root / result.path).read_bytes(), result.line, result)
        shutil.rmtree(folder)
    return found


def place(rgb: np.ndarray, part: np.ndarray, colour) -> np.ndarray:
    """Paint ``part`` (a boolean mask) with ``colour``; return ``part``."""
    rgb[part] = colour
    return part


def background_piece(shape, top: int, left: int, size: int) -> np.ndarray:
    """Return a near-white piece of exactly ``size`` px (794 to 815) an opening keeps whole."""
    return _region(shape, top, left, size)


def edge_piece(shape, size: int, edge: str, along: int) -> np.ndarray:
    """Return a :func:`background_piece` of ``size`` px laid against one plane edge.

    Built on its own canvas and cropped to its bounding box, so nothing wraps around the plane.
    """
    local = _region((40, 40), 3, 3, size)
    rows, cols = np.nonzero(local)
    piece = local[rows.min() : rows.max() + 1, cols.min() : cols.max() + 1]
    height, width = piece.shape
    top = {"top": 0, "bottom": shape[0] - height}.get(edge, along)
    left = {"left": 0, "right": shape[1] - width}.get(edge, along)
    part = np.zeros(shape, bool)
    part[top : top + height, left : left + width] = piece
    return part


def bar(shape, row: int, left: int, length: int) -> np.ndarray:
    """Return a one-pixel-wide horizontal bar of ``length`` px."""
    part = np.zeros(shape, bool)
    part[row, left : left + length] = True
    return part


def diagonal(shape, top: int, left: int, length: int) -> np.ndarray:
    """Return an 8-connected diagonal line of ``length`` px (one pixel per row)."""
    part = np.zeros(shape, bool)
    rows = np.arange(length)
    part[top + rows, left + rows] = True
    return part


def grain(rgb: np.ndarray, where: np.ndarray) -> None:
    """Vary the colours at ``where``, as tissue's do: flat paint is one colour, like glass."""
    noise = np.random.default_rng(5).integers(-12, 13, rgb.shape) * where[..., None]
    rgb[:] = np.clip(rgb + noise, 0, 255)


def pink(shape) -> np.ndarray:
    """Return a uniform eosin-pink plane."""
    rgb = np.empty((*shape, 3), np.uint8)
    rgb[...] = PINK
    return rgb


__all__ = ["NUCLEUS", "WHITE"]
