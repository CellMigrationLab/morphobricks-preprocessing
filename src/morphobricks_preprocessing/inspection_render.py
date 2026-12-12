"""Inspection thumbnails: the one rendering code every brick calls (Spec ADR 0015 I1b, I1c).

A brick renders what its run measured (the input as read, each transformed image, each mask
or region it used) through this module, so two bricks show the same mask the same way and two
runs write the same bytes. The rules, each fixed here once (contract §23):

- **Geometry.** A plane of ``H × W`` pixels is reduced by one whole factor
  ``f = ceil(max(H, W) / MAX_SIDE)`` (1 for a plane of at most :data:`MAX_SIDE` pixels per side)
  to ``ceil(H / f) × ceil(W / f)`` pixels, so the longest side is at most :data:`MAX_SIDE`.
- **Downsampling.** Area average: each thumbnail pixel is the mean of its ``f × f`` block of
  source pixels; a block cut by the bottom or right edge averages the pixels it holds. Sums
  are float64, added in a fixed order (block offsets row by row), so a thumbnail assembled
  window by window equals the one reduced from the whole array, byte for byte.
- **Windows (ADR 0004).** A large plane is never read whole: :func:`read_reduced` reads the
  windows of :func:`thumbnail_windows` (block-aligned, at most :data:`WINDOW_SIDE` pixels per
  side), and :func:`reduce_windows` takes windows the brick reads itself (for example through
  ``window_map.iter_windows``). A pyramid level is reduced like any plane, as the brick names it.
- **Non-finite values are refused** (:class:`RenderError`): a NaN or infinity is never
  drawn as zero or as a colour that could be read as data.
- **Colour.** One grey 8-bit image per channel. ``"measured"`` maps the given limits
  ``(low, high)`` linearly to 0 and 255 (values outside are clipped); ``"display_only"`` takes
  the limits from the thumbnail's own values (:func:`display_limits`). A flat thumbnail
  (every value equal) is drawn :data:`FLAT_GREY`, its limits ``(v, v)``.
- **Overlays.** Boolean regions on the grey input, in the order given: region ``k`` is
  coloured :data:`OVERLAY_PALETTE` ``[k]``, blended at :data:`OVERLAY_OPACITY` times the share of
  the thumbnail pixel it covers, then outlined at full colour where its coverage reaches
  :data:`OUTLINE_COVERAGE` beside a pixel where it does not; a later region is drawn over an
  earlier one.
- **File.** :func:`.preview_render.png_bytes`: 8-bit PNG, IHDR, IDAT and IEND only, unfiltered
  rows, zlib level :data:`ZLIB_LEVEL`; no time, host or path.

Nothing here reads a file itself, writes one, or writes ``inspection.json``:
:meth:`Thumbnail.record` gives what an entry of it needs.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

import numpy as np

from .preview_render import FLAT_GREY, HIGH_PERCENTILE, LOW_PERCENTILE, ZLIB_LEVEL, outline
from .preview_render import png_bytes as png_bytes
from .window_source import Bounds

MAX_SIDE = 1024
"""Pixels of a thumbnail's longest side at most (Spec ADR 0015, owner answer 2)."""
WINDOW_SIDE = 4096
"""Default pixels per side of a :func:`thumbnail_windows` window (rounded down to the factor)."""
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

__all__ = [
    "COLOUR_SCALES",
    "DISPLAY_ONLY",
    "FLAT_GREY",
    "HIGH_PERCENTILE",
    "LOW_PERCENTILE",
    "MAX_SIDE",
    "MEASURED",
    "OUTLINE_COVERAGE",
    "OVERLAY_OPACITY",
    "OVERLAY_PALETTE",
    "WINDOW_SIDE",
    "ZLIB_LEVEL",
    "Grid",
    "Reduced",
    "RenderError",
    "Thumbnail",
    "colour_map",
    "display_limits",
    "png_bytes",
    "read_reduced",
    "reduce_array",
    "reduce_windows",
    "render_channel",
    "render_overlay",
    "thumbnail_grid",
    "thumbnail_windows",
]


class RenderError(ValueError):
    """Raised for an input a thumbnail cannot show as it is (shape, type, values, windows)."""


@dataclass(frozen=True)
class Grid:
    """How a plane is reduced: its shape, the whole factor and the thumbnail's shape."""

    source_shape: tuple[int, int]
    factor: int
    shape: tuple[int, int]


@dataclass(frozen=True)
class Reduced:
    """One channel reduced by area average: float64 values (read-only), its grid, its dtype."""

    values: np.ndarray
    grid: Grid
    dtype: str


@dataclass(frozen=True)
class Thumbnail:
    """A rendered thumbnail: the PNG bytes and what ``inspection.json`` says about them.

    ``limits`` are the values drawn as 0 and 255 (equal for a flat thumbnail); ``regions`` the
    number of regions drawn over the input (0 for a plain channel).
    """

    png: bytes
    colour_scale: str
    limits: tuple[float, float]
    grid: Grid
    regions: int

    def record(self) -> dict[str, object]:
        """Return the rendering facts of an ``inspection.json`` entry (plain data, no path)."""
        return {
            "colour_scale": self.colour_scale,
            "limits": [self.limits[0], self.limits[1]],
            "size": list(self.grid.shape),
            "source_size": list(self.grid.source_shape),
            "factor": self.grid.factor,
            "regions": self.regions,
        }


def _shape(source_shape: object) -> tuple[int, int]:
    """Return a checked ``(H, W)`` plane shape of two positive whole numbers."""
    valid = isinstance(source_shape, tuple | list) and len(source_shape) == 2
    if valid:
        valid = all(
            isinstance(n, int | np.integer) and not isinstance(n, bool) and n > 0
            for n in source_shape
        )
    if not valid:
        raise RenderError(f"a plane shape is two positive whole numbers, not {source_shape!r}")
    return int(source_shape[0]), int(source_shape[1])


def thumbnail_grid(source_shape: tuple[int, int]) -> Grid:
    """Return how a plane of ``source_shape`` is reduced (the module's geometry rule).

    Raises
    ------
    RenderError
        When ``source_shape`` is not two positive whole numbers.
    """
    height, width = _shape(source_shape)
    factor = -(-max(height, width) // MAX_SIDE)
    return Grid((height, width), factor, (-(-height // factor), -(-width // factor)))


def thumbnail_windows(
    source_shape: tuple[int, int], *, side: int = WINDOW_SIDE
) -> tuple[Bounds, ...]:
    """Return block-aligned ``(y0, y1, x0, x1)`` windows that tile the plane, row by row.

    Each window is at most ``side`` pixels per side, rounded down to a whole number of blocks
    (at least one block), so no block is split between windows. Give them to the brick's
    window reader (or ``window_map.map_plan``) and the results to :func:`reduce_windows`.

    Raises
    ------
    RenderError
        For a bad ``source_shape`` or a ``side`` that is not a positive whole number.
    """
    grid = thumbnail_grid(source_shape)
    if isinstance(side, bool) or not isinstance(side, int | np.integer) or side < 1:
        raise RenderError(f"a window side is a positive whole number of pixels, not {side!r}")
    step = max(1, int(side) // grid.factor) * grid.factor
    height, width = grid.source_shape
    return tuple(
        (y0, min(y0 + step, height), x0, min(x0 + step, width))
        for y0 in range(0, height, step)
        for x0 in range(0, width, step)
    )


def _as_channels(pixels: object, what: str) -> np.ndarray:
    """Return a window as ``(C, h, w)``, refusing types and values a thumbnail cannot show."""
    if not isinstance(pixels, np.ndarray) or pixels.ndim not in (2, 3) or pixels.size == 0:
        shape = getattr(pixels, "shape", type(pixels).__name__)
        raise RenderError(f"{what} is a non-empty (Y, X) or (C, Y, X) array, not {shape}")
    if pixels.dtype.kind not in "buif":
        raise RenderError(f"{what} holds {pixels.dtype}: only booleans, integers and floats")
    if pixels.dtype.kind == "f":
        missing = int(pixels.size - np.count_nonzero(np.isfinite(pixels)))
        if missing:
            raise RenderError(
                f"{what} has {missing} non-finite values: a thumbnail never draws them as "
                "numbers; replace or mask them in the brick before rendering"
            )
    return pixels if pixels.ndim == 3 else pixels[None]


def _check_window(bounds: object, grid: Grid) -> Bounds:
    """Return checked bounds of a window inside the plane, aligned on the block grid."""
    height, width = grid.source_shape
    if not (
        isinstance(bounds, tuple | list)
        and len(bounds) == 4
        and all(isinstance(v, int | np.integer) and not isinstance(v, bool) for v in bounds)
    ):
        raise RenderError(f"window bounds are (y0, y1, x0, x1) whole numbers, not {bounds!r}")
    y0, y1, x0, x1 = (int(v) for v in bounds)
    if not (0 <= y0 < y1 <= height and 0 <= x0 < x1 <= width):
        raise RenderError(f"the window {bounds!r} is not inside the plane {grid.source_shape}")
    f = grid.factor
    if y0 % f or x0 % f or (y1 % f and y1 != height) or (x1 % f and x1 != width):
        raise RenderError(
            f"the window {bounds!r} splits a block of {f} × {f} pixels: plan the windows "
            "with thumbnail_windows"
        )
    return y0, y1, x0, x1


def _add_window(total: np.ndarray, window: np.ndarray, by: int, bx: int, factor: int) -> None:
    """Add a window's pixels to the block sums, offsets row by row (the fixed order)."""
    _, height, width = window.shape
    for dy in range(min(factor, height)):
        rows = window[:, dy::factor, :]
        for dx in range(min(factor, width)):
            part = rows[:, :, dx::factor]
            target = total[:, by : by + part.shape[1], bx : bx + part.shape[2]]
            np.add(target, part, out=target)


def reduce_windows(
    source_shape: tuple[int, int], windows: Iterable[tuple[Bounds, np.ndarray]]
) -> tuple[Reduced, ...]:
    """Reduce a plane by area average from its windows, one :class:`Reduced` per channel.

    Parameters
    ----------
    source_shape
        The ``(H, W)`` shape of the plane (or pyramid level) the windows come from.
    windows
        ``(bounds, pixels)`` pairs: half-open ``(y0, y1, x0, x1)`` bounds aligned on the block
        grid (:func:`thumbnail_windows`) and a ``(h, w)`` or ``(C, h, w)`` array of the stored
        values, each block covered by exactly one window; in any order.

    Raises
    ------
    RenderError
        For a window outside the plane, splitting a block, overlapping another or of another
        shape, channel count or dtype; a non-finite value; or blocks no window covered.
    """
    grid = thumbnail_grid(source_shape)
    f, (out_h, out_w) = grid.factor, grid.shape
    covered = np.zeros(grid.shape, bool)
    total: np.ndarray | None = None
    dtype: np.dtype | None = None
    for bounds, pixels in windows:
        y0, y1, x0, x1 = _check_window(bounds, grid)
        window = _as_channels(pixels, f"the window {bounds!r}")
        if window.shape[1:] != (y1 - y0, x1 - x0):
            raise RenderError(f"the window {bounds!r} holds {window.shape[1:]} pixels")
        if total is None:
            total = np.zeros((window.shape[0], out_h, out_w), np.float64)
            dtype = window.dtype
        if window.shape[0] != total.shape[0] or window.dtype != dtype:
            raise RenderError(f"the window {bounds!r} differs from the first in channels or dtype")
        blocks = covered[y0 // f : -(-y1 // f), x0 // f : -(-x1 // f)]
        if blocks.any():
            raise RenderError(f"the window {bounds!r} overlaps a window already reduced")
        blocks[...] = True
        _add_window(total, window, y0 // f, x0 // f, f)
    if total is None or not covered.all():
        missing = covered.size - int(np.count_nonzero(covered))
        raise RenderError(f"the windows leave {missing} of {covered.size} blocks unread")
    rows = np.minimum(f, grid.source_shape[0] - f * np.arange(out_h))
    cols = np.minimum(f, grid.source_shape[1] - f * np.arange(out_w))
    means = total / np.outer(rows, cols).astype(np.float64)
    means.setflags(write=False)
    return tuple(Reduced(channel, grid, str(dtype)) for channel in means)


def reduce_array(pixels: np.ndarray) -> tuple[Reduced, ...]:
    """Reduce an array the brick holds (``(Y, X)`` or ``(C, Y, X)``), one per channel.

    The same result, byte for byte, as :func:`reduce_windows` over any block-aligned windows.

    Raises
    ------
    RenderError
        As :func:`reduce_windows`.
    """
    window = _as_channels(pixels, "the array")
    height, width = window.shape[1:]
    return reduce_windows((height, width), [((0, height, 0, width), pixels)])


def read_reduced(
    read: Callable[[Bounds], np.ndarray],
    source_shape: tuple[int, int],
    *,
    side: int = WINDOW_SIDE,
) -> tuple[Reduced, ...]:
    """Reduce a plane window by window, never reading it whole (Spec ADR 0004, ADR 0015 IC3).

    Parameters
    ----------
    read
        Returns the ``(h, w)`` or ``(C, h, w)`` pixels of ``(y0, y1, x0, x1)`` bounds, for
        example ``lambda b: reader.read_window(t=t, z=z, bounds=b, channels=ids)`` of a
        ``RunInputs.window_reader``. Called once per window of :func:`thumbnail_windows`, in
        order; at most two windows are held at once (the one reduced and the one read).
    source_shape
        The plane's ``(H, W)`` shape (``RunInputs.plane_shape``, from the header).
    side
        Pixels per side of a window at most, as :func:`thumbnail_windows`.

    Raises
    ------
    RenderError
        As :func:`reduce_windows`; the reader's own errors pass unchanged.
    """
    windows = thumbnail_windows(source_shape, side=side)
    return reduce_windows(source_shape, ((bounds, read(bounds)) for bounds in windows))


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


def _limits(reduced: Reduced, colour_scale: str, limits: object) -> tuple[float, float]:
    """Return the limits for ``colour_scale``: checked when measured, computed when display."""
    if colour_scale not in COLOUR_SCALES:
        raise RenderError(f"colour_scale is one of {COLOUR_SCALES}, not {colour_scale!r}")
    if colour_scale == DISPLAY_ONLY:
        if limits is not None:
            raise RenderError("display_only limits are computed from the thumbnail, not given")
        return display_limits(reduced.values)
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


def colour_map(
    reduced: Reduced, colour_scale: str, limits: tuple[float, float] | None = None
) -> tuple[np.ndarray, tuple[float, float]]:
    """Return the 8-bit grey pixels of a reduced channel and the limits drawn as 0 and 255.

    ``round(255 × clip((v - low) / (high - low), 0, 1))``, rounding half to even, in float64.

    Parameters
    ----------
    reduced
        One channel from :func:`reduce_array`, :func:`reduce_windows` or :func:`read_reduced`.
    colour_scale
        ``"measured"`` (``limits`` required: the limits the run measured with) or
        ``"display_only"`` (``limits`` must be None: :func:`display_limits`).
    limits
        ``(low, high)``, finite, ``low < high``, for ``"measured"``.

    Raises
    ------
    RenderError
        For another ``colour_scale``, or limits given or missing against it, or invalid.
    """
    low, high = _limits(reduced, colour_scale, limits)
    if low == high:
        return np.full(reduced.grid.shape, FLAT_GREY, np.uint8), (low, high)
    scaled = np.clip((reduced.values - low) / (high - low), 0.0, 1.0)
    return np.rint(scaled * 255.0).astype(np.uint8), (low, high)


def render_channel(
    reduced: Reduced, colour_scale: str, limits: tuple[float, float] | None = None
) -> Thumbnail:
    """Render one reduced channel as an 8-bit grey PNG thumbnail.

    Raises
    ------
    RenderError
        As :func:`colour_map`.
    """
    pixels, used = colour_map(reduced, colour_scale, limits)
    return Thumbnail(png_bytes(pixels), colour_scale, used, reduced.grid, 0)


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
        it marks (``labels != 0``, one object, a zone) and passes that boolean mask.
    colour_scale, limits
        As :func:`colour_map`, for the input.

    Raises
    ------
    RenderError
        For a region that is not boolean or not on the input's grid, too many regions, or as
        :func:`colour_map`.
    """
    regions = tuple(regions)
    if len(regions) > len(OVERLAY_PALETTE):
        raise RenderError(
            f"{len(regions)} regions over one input: at most {len(OVERLAY_PALETTE)} have a colour"
        )
    for index, region in enumerate(regions):
        if region.dtype != "bool":
            raise RenderError(f"region {index} was reduced from {region.dtype}, not a boolean mask")
        if region.grid != reduced.grid:
            raise RenderError(
                f"region {index} is on another grid than the input: {region.grid.source_shape} "
                f"pixels reduced by {region.grid.factor}, not {reduced.grid.source_shape} by "
                f"{reduced.grid.factor}; it is never resampled to fit"
            )
    grey, used = colour_map(reduced, colour_scale, limits)
    picture = np.repeat(grey[..., None].astype(np.float64), 3, axis=2)
    for region, colour in zip(regions, OVERLAY_PALETTE, strict=False):
        _blend(picture, region, colour)
    pixels = np.rint(picture).astype(np.uint8)
    return Thumbnail(png_bytes(pixels), colour_scale, used, reduced.grid, len(regions))
