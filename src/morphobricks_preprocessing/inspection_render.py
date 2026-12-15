"""Inspection thumbnails: the one rendering code every brick calls (Spec ADR 0015 I1b, I1c).

A brick renders what its run measured (the input as read, each transformed image, each mask,
region or class image it used) through this module, so two bricks show the same mask the same
way and two runs write the same bytes. The rules, each fixed here or in
:mod:`.inspection_reduce` once (contract §23):

- **Geometry and downsampling** (:mod:`.inspection_reduce`, re-exported here). One whole
  factor ``f = ceil(max(H, W) / MAX_SIDE)``; the area average of each ``f × f`` block (float64,
  a fixed order of additions, so windows give the bytes of the whole array); class images by
  majority, a tie to the class declared first. A large plane is reduced window by window
  (:func:`read_reduced`, :func:`reduce_windows`), never read whole (ADR 0004). A 3-D array
  declares its axes (``"CYX"`` or ``"YXC"``).
- **Undefined pixels.** Refused by default (a NaN or infinity is never drawn as a number).
  With ``undefined="nan"`` a NaN pixel is undefined: a block holding at least one defined
  pixel shows the mean of its defined pixels; a block without one is drawn
  :data:`UNDEFINED_COLOUR`, and the picture is then RGB.
- **Colour.** One 8-bit image per channel. ``"measured"`` maps the given limits
  ``(low, high)`` linearly to 0 and 255 (clipped); ``"display_only"`` takes the limits from the
  thumbnail's drawn values (:func:`display_limits`). A flat thumbnail is :data:`FLAT_GREY`.
- **Overlays.** Boolean regions on the input, in the order given: region ``k`` is
  :data:`OVERLAY_PALETTE` ``[k]``, blended at :data:`OVERLAY_OPACITY` times the share of the
  thumbnail pixel it covers, then outlined in full colour where its coverage reaches
  :data:`OUTLINE_COVERAGE` beside a pixel where it does not; a later region over an earlier one.
- **Class images.** Declared class ``k`` (by position) is :func:`class_colour` ``(k)``: the
  overlay palette, then colours of fixed hues spaced by the golden ratio.
- **File.** :func:`.preview_render.png_bytes`: 8-bit PNG, IHDR, IDAT and IEND only, unfiltered
  rows, zlib level :data:`ZLIB_LEVEL`; no time, host or path.

Nothing here reads a file itself, writes one, or writes ``inspection.json``:
:meth:`Thumbnail.record` gives what an entry of it needs.
"""

from __future__ import annotations

import colorsys
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .inspection_reduce import (
    AXES,
    MAX_CLASSES,
    MAX_SIDE,
    UNDEFINED_MODES,
    WINDOW_SIDE,
    Grid,
    Reduced,
    ReducedClasses,
    RenderError,
    read_reduced,
    reduce_array,
    reduce_class_array,
    reduce_class_windows,
    reduce_windows,
    thumbnail_grid,
    thumbnail_windows,
)
from .preview_render import FLAT_GREY, HIGH_PERCENTILE, LOW_PERCENTILE, MAGENTA, ZLIB_LEVEL, outline
from .preview_render import png_bytes as png_bytes

MEASURED, DISPLAY_ONLY = "measured", "display_only"
COLOUR_SCALES = (MEASURED, DISPLAY_ONLY)
"""The ``colour_scale`` values of ``inspection.json`` (Spec ADR 0015 I1)."""
OVERLAY_PALETTE = (
    (230, 159, 0),
    (86, 180, 233),
    (0, 158, 115),
    (240, 228, 66),
    (0, 114, 178),
    (213, 94, 0),
    (204, 121, 167),
)
"""Region colours in drawing order (Okabe and Ito's colour-blind safe set, without black)."""
OVERLAY_OPACITY = 0.4
"""The weight of a region's colour over a pixel it covers whole."""
OUTLINE_COVERAGE = 0.5
"""A thumbnail pixel is inside a region for its outline when the region covers this share."""
UNDEFINED_COLOUR = MAGENTA
"""A thumbnail pixel whose block holds no defined source pixel (as the previews' non-finite)."""
CLASS_HUE_STEP = 0.618033988749895
"""Hue step of the class colours after the overlay palette (the golden ratio's fraction)."""
CLASS_SATURATION, CLASS_VALUE = 0.65, 0.9
"""Saturation and value of the class colours after the overlay palette."""

__all__ = [
    "AXES",
    "CLASS_HUE_STEP",
    "CLASS_SATURATION",
    "CLASS_VALUE",
    "COLOUR_SCALES",
    "DISPLAY_ONLY",
    "FLAT_GREY",
    "HIGH_PERCENTILE",
    "LOW_PERCENTILE",
    "MAX_CLASSES",
    "MAX_SIDE",
    "MEASURED",
    "OUTLINE_COVERAGE",
    "OVERLAY_OPACITY",
    "OVERLAY_PALETTE",
    "UNDEFINED_COLOUR",
    "UNDEFINED_MODES",
    "WINDOW_SIDE",
    "ZLIB_LEVEL",
    "Grid",
    "Reduced",
    "ReducedClasses",
    "RenderError",
    "Thumbnail",
    "class_colour",
    "colour_map",
    "display_limits",
    "png_bytes",
    "read_reduced",
    "reduce_array",
    "reduce_class_array",
    "reduce_class_windows",
    "reduce_windows",
    "render_channel",
    "render_classes",
    "render_overlay",
    "thumbnail_grid",
    "thumbnail_windows",
]


@dataclass(frozen=True)
class Thumbnail:
    """A rendered thumbnail: the PNG bytes and what ``inspection.json`` says about them.

    ``limits`` are the values drawn as 0 and 255 (equal for a flat thumbnail; None when nothing
    was drawn on a scale: a class image, or every block undefined); ``regions`` the regions
    drawn over the input; ``undefined`` the thumbnail pixels drawn :data:`UNDEFINED_COLOUR`;
    ``classes`` the declared classes of a class image, in palette order (else None).
    """

    png: bytes
    colour_scale: str
    limits: tuple[float, float] | None
    grid: Grid
    regions: int
    undefined: int
    classes: tuple[int, ...] | None

    def record(self) -> dict[str, object]:
        """Return the rendering facts of an ``inspection.json`` entry (plain data, no path)."""
        return {
            "colour_scale": self.colour_scale,
            "limits": None if self.limits is None else [self.limits[0], self.limits[1]],
            "size": list(self.grid.shape),
            "source_size": list(self.grid.source_shape),
            "factor": self.grid.factor,
            "regions": self.regions,
            "undefined": self.undefined,
            "classes": None if self.classes is None else list(self.classes),
        }


def display_limits(values: np.ndarray) -> tuple[float, float]:
    """Return the ``"display_only"`` limits of reduced values (finite, non-empty).

    The values at the nearest ranks outside :data:`LOW_PERCENTILE` and
    :data:`HIGH_PERCENTILE`: of ``n`` sorted values, ranks ``floor((n - 1) * p / 100)`` for the
    low and ``ceil((n - 1) * p / 100)`` for the high limit (no interpolation, so the limits are
    values of the thumbnail). When they are equal, the minimum and maximum instead; equal
    limits then mean a flat thumbnail.
    """
    flat = np.asarray(values, np.float64).ravel()
    last = flat.size - 1
    low_rank = math.floor(last * LOW_PERCENTILE / 100)
    high_rank = math.ceil(last * HIGH_PERCENTILE / 100)
    ranked = np.partition(flat, (low_rank, high_rank))
    low, high = float(ranked[low_rank]), float(ranked[high_rank])
    if low == high:
        low, high = float(flat.min()), float(flat.max())
    return low, high


def _measured(limits: object) -> tuple[float, float]:
    """Return checked measured limits: two finite numbers with low < high."""
    valid = isinstance(limits, tuple | list) and len(limits) == 2
    if valid:
        valid = all(
            isinstance(v, int | float | np.integer | np.floating) and not isinstance(v, bool)
            for v in limits
        )
    if not valid:
        raise RenderError(f"measured limits are two numbers (low, high), not {limits!r}")
    low, high = float(limits[0]), float(limits[1])
    if not (math.isfinite(low) and math.isfinite(high) and low < high):
        raise RenderError(f"measured limits are finite with low < high, not {limits!r}")
    return low, high


def _drawn(reduced: Reduced) -> np.ndarray:
    """Return where a block is drawn (it holds a defined pixel), refusing non-finite means."""
    drawn = np.ones(reduced.grid.shape, bool) if reduced.defined is None else reduced.defined > 0
    bad = int(np.count_nonzero(~np.isfinite(reduced.values[drawn])))
    if bad:
        raise RenderError(
            f"{bad} reduced values are not finite (an overflowing sum, or a NaN in a block "
            "with defined pixels): a thumbnail never draws them"
        )
    return drawn


def colour_map(
    reduced: Reduced, colour_scale: str, limits: tuple[float, float] | None = None
) -> tuple[np.ndarray, tuple[float, float] | None]:
    """Return the 8-bit pixels of a reduced channel and the limits drawn as 0 and 255.

    ``round(255 × clip((v - low) / (high - low), 0, 1))``, rounding half to even, in float64.
    The pixels are ``(Y, X)`` grey, or ``(Y, X, 3)`` when the channel was reduced with
    ``undefined="nan"``: grey where a block is drawn, :data:`UNDEFINED_COLOUR` elsewhere.

    Parameters
    ----------
    reduced
        One channel from :func:`reduce_array`, :func:`reduce_windows` or :func:`read_reduced`.
    colour_scale
        ``"measured"`` (``limits`` required: the limits the run measured with) or
        ``"display_only"`` (``limits`` must be None: :func:`display_limits` of the drawn
        values; None when no block is drawn).
    limits
        ``(low, high)``, finite, ``low < high``, for ``"measured"``.

    Raises
    ------
    RenderError
        For another ``colour_scale``, limits given or missing against it, or invalid; or a
        drawn value that is not finite.
    """
    if colour_scale not in COLOUR_SCALES:
        raise RenderError(f"colour_scale is one of {COLOUR_SCALES}, not {colour_scale!r}")
    if colour_scale == DISPLAY_ONLY and limits is not None:
        raise RenderError("display_only limits are computed from the thumbnail, not given")
    used = _measured(limits) if colour_scale == MEASURED else None
    drawn = _drawn(reduced)
    if used is None and drawn.any():
        used = display_limits(reduced.values[drawn])
    grey = np.full(reduced.grid.shape, FLAT_GREY, np.uint8)
    if used is not None and used[0] != used[1]:
        low, high = used
        values = np.where(drawn, reduced.values, low)
        grey = np.rint(np.clip(_scaled(values, low, high), 0.0, 1.0) * 255.0).astype(np.uint8)
    if reduced.defined is None:
        return grey, used
    picture = np.repeat(grey[..., None], 3, axis=2)
    picture[~drawn] = UNDEFINED_COLOUR
    return picture, used


def _scaled(values: np.ndarray, low: float, high: float) -> np.ndarray:
    """Return ``(values - low) / (high - low)``, never NaN for finite values and limits.

    When ``high - low`` overflows (limits near the largest float64, review pc R1), every term
    is halved first: the same ratio, with differences that stay finite. A value far outside
    the limits may still give an infinity, which the clip to [0, 1] draws as 0 or 255.
    """
    with np.errstate(over="ignore"):
        if math.isfinite(high - low):
            return (values - low) / (high - low)
        return (values * 0.5 - low * 0.5) / (high * 0.5 - low * 0.5)


def _undefined(reduced: Reduced) -> int:
    """Return the number of thumbnail pixels drawn :data:`UNDEFINED_COLOUR`."""
    return 0 if reduced.defined is None else int(np.count_nonzero(reduced.defined == 0))


def render_channel(
    reduced: Reduced, colour_scale: str, limits: tuple[float, float] | None = None
) -> Thumbnail:
    """Render one reduced channel as an 8-bit PNG thumbnail (grey, or RGB with undefined blocks).

    Raises
    ------
    RenderError
        As :func:`colour_map`.
    """
    pixels, used = colour_map(reduced, colour_scale, limits)
    undefined = _undefined(reduced)
    return Thumbnail(png_bytes(pixels), colour_scale, used, reduced.grid, 0, undefined, None)


def _blend(picture: np.ndarray, region: Reduced, colour: tuple[int, int, int]) -> None:
    """Draw one region over the float64 picture: its coverage-weighted fill, then its outline."""
    weight = (OVERLAY_OPACITY * region.values)[..., None]
    paint = np.array(colour, np.float64)
    picture[...] = picture * (1.0 - weight) + paint * weight
    inside = (region.values >= OUTLINE_COVERAGE).astype(np.uint8)
    picture[outline(inside)] = paint


def render_overlay(
    reduced: Reduced,
    regions: Sequence[Reduced],
    colour_scale: str,
    limits: tuple[float, float] | None = None,
) -> Thumbnail:
    """Render regions over one reduced input channel as an 8-bit colour PNG thumbnail.

    Parameters
    ----------
    reduced
        The input channel, coloured as :func:`render_channel` colours it.
    regions
        Boolean masks of the same plane reduced on the same grid (their values are the share
        of each thumbnail pixel covered), in drawing order: at most as many as
        :data:`OVERLAY_PALETTE` has colours. A label image is not a region: the brick says what
        it marks (``labels != 0``, one object, a zone) and passes that boolean mask; a class
        image is drawn by :func:`render_classes`.
    colour_scale, limits
        As :func:`colour_map`, for the input.

    Raises
    ------
    RenderError
        For a region that is not boolean or not on the input's grid, too many regions, or as
        :func:`colour_map`.
    """
    regions = tuple(regions)
    pixels, used = overlay_pixels(reduced, regions, colour_scale, limits)
    undefined = _undefined(reduced)
    return Thumbnail(
        png_bytes(pixels), colour_scale, used, reduced.grid, len(regions), undefined, None
    )


def overlay_pixels(
    reduced: Reduced,
    regions: Sequence[Reduced],
    colour_scale: str,
    limits: tuple[float, float] | None = None,
    colours: Sequence[tuple[int, int, int]] = OVERLAY_PALETTE,
) -> tuple[np.ndarray, tuple[float, float] | None]:
    """Return :func:`render_overlay`'s 8-bit colour pixels and the limits drawn.

    ``colours`` are the regions' in drawing order, :data:`OVERLAY_PALETTE` unless given.
    """
    regions = tuple(regions)
    if len(regions) > len(OVERLAY_PALETTE):
        raise RenderError(
            f"{len(regions)} regions over one input: at most {len(OVERLAY_PALETTE)} have a colour"
        )
    for index, region in enumerate(regions):
        if region.dtype != "bool" or region.defined is not None:
            raise RenderError(f"region {index} was reduced from {region.dtype}, not a boolean mask")
        if region.grid != reduced.grid:
            raise RenderError(
                f"region {index} is on another grid than the input: {region.grid.source_shape} "
                f"pixels reduced by {region.grid.factor}, not {reduced.grid.source_shape} by "
                f"{reduced.grid.factor}; it is never resampled to fit"
            )
    shown, used = colour_map(reduced, colour_scale, limits)
    picture = (shown if shown.ndim == 3 else np.repeat(shown[..., None], 3, axis=2)).astype(float)
    for region, colour in zip(regions, colours, strict=False):
        _blend(picture, region, colour)
    if shown.ndim == 3:  # an undefined block stays undefined under every region (review pc R2)
        picture[~_drawn(reduced)] = UNDEFINED_COLOUR
    return np.rint(picture).astype(np.uint8), used


def class_colour(index: int) -> tuple[int, int, int]:
    """Return the colour of declared class ``index`` (0-based, by position).

    The first ones are :data:`OVERLAY_PALETTE`; class ``k`` after them has the hue
    ``((k - 7) × CLASS_HUE_STEP) mod 1``, saturation :data:`CLASS_SATURATION` and value
    :data:`CLASS_VALUE`, each channel ``round(255 × c)`` (half to even).
    """
    if index < len(OVERLAY_PALETTE):
        return OVERLAY_PALETTE[index]
    hue = ((index - len(OVERLAY_PALETTE)) * CLASS_HUE_STEP) % 1.0
    rgb = colorsys.hsv_to_rgb(hue, CLASS_SATURATION, CLASS_VALUE)
    red, green, blue = (round(255 * c) for c in rgb)
    return red, green, blue


def render_classes(reduced: ReducedClasses) -> Thumbnail:
    """Render a class image reduced by majority as an 8-bit colour PNG (:func:`class_colour`).

    The record's ``colour_scale`` is ``"display_only"`` with no limits, and ``classes`` the
    declared classes in palette order.
    """
    palette = np.array([class_colour(k) for k in range(len(reduced.classes))], np.uint8)
    pixels = palette[reduced.indices]
    return Thumbnail(png_bytes(pixels), DISPLAY_ONLY, None, reduced.grid, 0, 0, reduced.classes)
