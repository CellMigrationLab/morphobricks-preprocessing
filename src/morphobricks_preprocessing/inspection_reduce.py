"""Inspection thumbnails, step 1: reduce a plane to the thumbnail grid (contract §23).

The geometry, the window assembly and the two reductions of :mod:`.inspection_render` (the
public module bricks import; the names here are re-exported there):

- **Geometry.** One whole factor ``f = ceil(max(H, W) / MAX_SIDE)``; the thumbnail is
  ``ceil(H / f) × ceil(W / f)``. Block ``(i, j)`` is rows ``i·f`` to ``(i+1)·f`` and columns
  ``j·f`` to ``(j+1)·f``, cut by the bottom and right edges.
- **Area average** (:func:`reduce_windows`): the mean of each block, float64 sums added in a
  fixed order (block offsets row by row), so windows give the bytes of the whole array; whole
  numbers are summed exactly, in any order, with the same result. With
  ``undefined="nan"`` a NaN pixel is undefined: the mean is of the block's defined pixels and
  ``Reduced.defined`` is their share; a block without one is undefined (its value NaN).
- **Majority** (:func:`reduce_class_windows`): each block takes the declared class with the
  most pixels; a tie goes to the class declared first.
- **Windows.** Block-aligned and non-overlapping, covering every block once
  (:func:`thumbnail_windows`); a brick's windows with halos are cropped to their cores first.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass

import numpy as np

from .window_source import Bounds

MAX_SIDE = 1024
"""Pixels of a thumbnail's longest side at most (Spec ADR 0015, owner answer 2)."""
WINDOW_SIDE = 4096
"""Default pixels per side of a :func:`thumbnail_windows` window (rounded down to the factor)."""
AXES = ("CYX", "YXC")
"""The axes a 3-D array may declare; a 2-D array is ``YX`` and needs none."""
UNDEFINED_MODES = ("refuse", "nan")
"""``"refuse"``: a NaN is refused (the default). ``"nan"``: a NaN pixel is undefined."""
EXACT = 2**53
"""Whole numbers up to this size are exact in float64: a block's sum stays below it."""
MAX_CLASSES = 256
"""Declared classes of a class image at most: more is a label image, never drawn as classes."""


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
    """One channel reduced by area average (read-only arrays).

    ``values`` are the block means (float64; NaN for an undefined block); ``dtype`` the
    source's; ``defined`` the share of each block's pixels that are defined, None when the
    source was reduced with ``undefined="refuse"`` (every pixel defined).
    """

    values: np.ndarray
    grid: Grid
    dtype: str
    defined: np.ndarray | None


@dataclass(frozen=True)
class ReducedClasses:
    """A class image reduced by majority: ``indices`` into ``classes`` (read-only, uint16)."""

    indices: np.ndarray
    grid: Grid
    classes: tuple[int, ...]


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
    return grid_within(source_shape, (MAX_SIDE, MAX_SIDE))


def grid_within(source_shape: tuple[int, int], limit: tuple[int, int]) -> Grid:
    """Return the reduction by the smallest whole factor to at most ``limit`` (rows, columns)."""
    height, width = _shape(source_shape)
    factor = max(-(-height // limit[0]), -(-width // limit[1]))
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


def _check_undefined(undefined: object) -> None:
    """Refuse an ``undefined`` mode that is not one of :data:`UNDEFINED_MODES`."""
    if undefined not in UNDEFINED_MODES:
        raise RenderError(f"undefined is one of {UNDEFINED_MODES}, not {undefined!r}")


def _as_channels(pixels: object, what: str, axes: str | None, undefined: str) -> np.ndarray:
    """Return a window as ``(C, h, w)``, refusing axes, types and values it cannot show."""
    if not isinstance(pixels, np.ndarray) or pixels.ndim not in (2, 3) or pixels.size == 0:
        shape = getattr(pixels, "shape", type(pixels).__name__)
        raise RenderError(f"{what} is a non-empty 2-D or 3-D array, not {shape}")
    if pixels.ndim == 2 and axes not in (None, "YX"):
        raise RenderError(f"{what} is 2-D: its axes are YX, not {axes!r}")
    if pixels.ndim == 3 and axes not in AXES:
        raise RenderError(f"{what} is 3-D: declare its axes, one of {AXES}, not {axes!r}")
    if pixels.dtype.kind not in "buif":
        raise RenderError(f"{what} holds {pixels.dtype}: only booleans, integers and floats")
    if pixels.dtype.kind == "f":
        allowed = np.isfinite(pixels) | (np.isnan(pixels) if undefined == "nan" else False)
        refused = int(pixels.size - np.count_nonzero(allowed))
        if refused:
            raise RenderError(
                f"{what} has {refused} non-finite values: a thumbnail never draws them as "
                "numbers; NaN marks an undefined pixel only with undefined='nan'"
            )
    if pixels.ndim == 2:
        return pixels[None]
    return pixels if axes == "CYX" else np.moveaxis(pixels, -1, 0)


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
            "with thumbnail_windows (crop windows with halos to their cores)"
        )
    return y0, y1, x0, x1


def _offsets(window: np.ndarray, factor: int) -> Iterator[np.ndarray]:
    """Yield a ``(C, h, w)`` window's pixels per block offset, row by row (the fixed order)."""
    _, height, width = window.shape
    for dy in range(min(factor, height)):
        rows = window[:, dy::factor, :]
        for dx in range(min(factor, width)):
            yield rows[:, :, dx::factor]


def _add(total: np.ndarray, part: np.ndarray, by: int, bx: int) -> None:
    """Add one offset's pixels to the block sums of the window's blocks."""
    target = total[:, by : by + part.shape[1], bx : bx + part.shape[2]]
    with np.errstate(over="ignore"):  # an overflowing sum is refused when it is drawn
        np.add(target, part, out=target)


def _whole_number_sums(window: np.ndarray, factor: int) -> np.ndarray | None:
    """Return the block sums of a ``(C, h, w)`` window of booleans or integers, or None.

    The sums :func:`_offsets` gives, bit for bit, in a fraction of the time: both are exact
    while no sum can pass :data:`EXACT`. None when one could (64-bit integers), and for floats,
    whose sums depend on the order of the additions.
    """
    kind, bits = window.dtype.kind, 8 * window.dtype.itemsize
    if kind not in "bui" or 2**bits * factor**2 > EXACT:
        return None
    height, width = window.shape[1:]
    starts = np.arange(0, width, factor)
    sums = np.empty((window.shape[0], -(-height // factor), len(starts)), np.float64)
    for channel, plane in zip(sums, window, strict=True):
        for row, y in enumerate(range(0, height, factor)):
            line = plane[y : y + factor].sum(axis=0, dtype=np.int64)
            channel[row] = np.add.reduceat(line, starts)
    return sums


def _assemble(
    grid: Grid,
    windows: Iterable[tuple[Bounds, np.ndarray]],
    prepare: Callable[[np.ndarray, str], np.ndarray],
    add: Callable[[np.ndarray, int, int], None],
) -> np.dtype:
    """Check every window, give each to ``add`` with its first block; return the dtype."""
    f = grid.factor
    covered = np.zeros(grid.shape, bool)
    first: np.ndarray | None = None
    for bounds, pixels in windows:
        y0, y1, x0, x1 = _check_window(bounds, grid)
        window = prepare(pixels, f"the window {bounds!r}")
        if window.shape[1:] != (y1 - y0, x1 - x0):
            raise RenderError(f"the window {bounds!r} holds {window.shape[1:]} pixels")
        if first is None:
            first = window
        if window.shape[0] != first.shape[0] or window.dtype != first.dtype:
            raise RenderError(f"the window {bounds!r} differs from the first in channels or dtype")
        blocks = covered[y0 // f : -(-y1 // f), x0 // f : -(-x1 // f)]
        if blocks.any():
            raise RenderError(f"the window {bounds!r} overlaps a window already reduced")
        blocks[...] = True
        add(window, y0 // f, x0 // f)
    if first is None or not covered.all():
        missing = covered.size - int(np.count_nonzero(covered))
        raise RenderError(f"the windows leave {missing} of {covered.size} blocks unread")
    return first.dtype


def _block_pixels(grid: Grid) -> np.ndarray:
    """Return the number of source pixels of each block (edge blocks hold fewer)."""
    (height, width), f, (out_h, out_w) = grid.source_shape, grid.factor, grid.shape
    rows = np.minimum(f, height - f * np.arange(out_h))
    cols = np.minimum(f, width - f * np.arange(out_w))
    return np.outer(rows, cols).astype(np.float64)


class BlockSums:
    """The area average of one channel from windows with any bounds, in any order.

    For what a run computes window by window on its own grid, whose windows split the blocks
    :func:`reduce_windows` needs whole. The sums are whole numbers (a float is first rounded to
    a multiple of ``1 / FIXED_POINT``, about 1e-9), so the order of the windows never changes a
    bit of the result. A window given again (computed twice) counts once. Thread-safe.
    """

    FIXED_POINT = 2**30

    def __init__(self, grid: Grid) -> None:
        self._grid, self._lock = grid, threading.Lock()
        self._sums = np.zeros(grid.shape, np.int64)
        self._added: set[Bounds] = set()
        self._dtype = ""

    def add(self, bounds: Bounds, pixels: np.ndarray) -> None:
        """Add the ``(h, w)`` pixels of one window, a few rows at a time.

        Raises
        ------
        RenderError
            For a value that is not finite, or too large for an exact sum.
        """
        y0, y1, x0, x1 = bounds
        f = self._grid.factor
        most = 2**32 / (f * f)
        if pixels.dtype.kind == "f" and not bool((np.abs(pixels) < most).all()):
            raise RenderError(f"a value of the window {bounds!r} cannot be drawn (not finite)")
        columns = np.maximum(np.arange(x0 // f, -(-x1 // f)) * f, x0) - x0
        part = np.zeros((-(-y1 // f) - y0 // f, len(columns)), np.int64)
        for start in range(y0 - y0 % f, y1, f):
            rows = pixels[max(start, y0) - y0 : min(start + f, y1) - y0]
            if pixels.dtype.kind == "f":
                rows = np.rint(rows.astype(np.float64) * self.FIXED_POINT).astype(np.int64)
            line = rows.sum(axis=0, dtype=np.int64)
            part[start // f - y0 // f] = np.add.reduceat(line, columns)
        with self._lock:
            if bounds not in self._added:
                self._added.add(bounds)
                self._dtype = str(pixels.dtype)
                self._sums[y0 // f : -(-y1 // f), x0 // f : -(-x1 // f)] += part

    def reduced(self) -> Reduced:
        """Return the block means once every pixel of the plane was added.

        Raises
        ------
        RenderError
            When the windows do not hold as many pixels as the plane.
        """
        height, width = self._grid.source_shape
        if sum((y1 - y0) * (x1 - x0) for y0, y1, x0, x1 in self._added) != height * width:
            raise RenderError("the windows added do not cover the plane exactly once")
        scale = self.FIXED_POINT if np.dtype(self._dtype).kind == "f" else 1
        means = self._sums / (_block_pixels(self._grid) * scale)
        means.setflags(write=False)
        return Reduced(means, self._grid, self._dtype, None)


def reduce_windows(
    source_shape: tuple[int, int],
    windows: Iterable[tuple[Bounds, np.ndarray]],
    *,
    axes: str | None = None,
    undefined: str = "refuse",
) -> tuple[Reduced, ...]:
    """Reduce a plane by area average from its windows, one :class:`Reduced` per channel.

    Parameters
    ----------
    source_shape
        The ``(H, W)`` shape of the plane (or pyramid level) the windows come from.
    windows
        ``(bounds, pixels)`` pairs, in any order. The half-open ``(y0, y1, x0, x1)`` bounds
        must be **block-aligned** (multiples of the factor, or the plane's edge) and **must not
        overlap**, together covering every block once: :func:`thumbnail_windows` plans them.
        Windows a brick computed with halos are cropped to their cores first. The pixels are
        ``(h, w)``, or 3-D with ``axes``.
    axes
        ``"CYX"`` or ``"YXC"`` for 3-D windows (required: never guessed); None for 2-D.
    undefined
        ``"refuse"`` (default): any NaN or infinity is refused. ``"nan"``: a NaN pixel is
        undefined (infinities are still refused): each block is the mean of its defined
        pixels, ``Reduced.defined`` their share, and a block without one is NaN.

    Raises
    ------
    RenderError
        For a window outside the plane, splitting a block, overlapping another or of another
        shape, channel count or dtype; undeclared or unknown axes; a refused value; or blocks
        no window covered.
    """
    return reduce_on(thumbnail_grid(source_shape), windows, axes=axes, undefined=undefined)


def reduce_on(
    grid: Grid,
    windows: Iterable[tuple[Bounds, np.ndarray]],
    *,
    axes: str | None = None,
    undefined: str = "refuse",
) -> tuple[Reduced, ...]:
    """Reduce a plane as :func:`reduce_windows`, on a ``grid`` of another size limit.

    For pictures that are not inspection files (:mod:`.inspection_display`); an inspection
    thumbnail always has :func:`thumbnail_grid`'s.
    """
    _check_undefined(undefined)
    sums: list[np.ndarray] = []
    pixels = _block_pixels(grid)

    def prepare(given: object, what: str) -> np.ndarray:
        return _as_channels(given, what, axes, undefined)

    def add(window: np.ndarray, by: int, bx: int) -> None:
        if not sums:
            sums.extend(np.zeros((window.shape[0], *grid.shape)) for _ in range(2))
        total, count = sums
        whole = _whole_number_sums(window, grid.factor)
        if whole is not None:
            _add(total, whole, by, bx)
            rows, columns = whole.shape[1:]
            _add(count, pixels[None, by : by + rows, bx : bx + columns], by, bx)
            return
        for part in _offsets(window, grid.factor):
            if undefined == "nan" and part.dtype.kind == "f":
                known = ~np.isnan(part)
                _add(total, np.where(known, part, 0.0), by, bx)  # + 0.0 leaves a sum unchanged
                _add(count, known, by, bx)
            else:
                _add(total, part, by, bx)
                _add(count, np.ones(part.shape, bool), by, bx)

    dtype = _assemble(grid, windows, prepare, add)
    total, count = sums
    with np.errstate(invalid="ignore", divide="ignore"):
        means = np.where(count > 0, total / np.where(count > 0, count, 1.0), np.nan)
    share = None if undefined == "refuse" else count / pixels
    for array in (means, share):
        if array is not None:
            array.setflags(write=False)
    return tuple(
        Reduced(means[c], grid, str(dtype), None if share is None else share[c])
        for c in range(means.shape[0])
    )


def reduce_array(
    pixels: np.ndarray, *, axes: str | None = None, undefined: str = "refuse"
) -> tuple[Reduced, ...]:
    """Reduce an array the brick holds, one :class:`Reduced` per channel.

    The same result, byte for byte, as :func:`reduce_windows` over any block-aligned windows;
    ``axes`` and ``undefined`` as there.
    """
    _check_undefined(undefined)
    window = _as_channels(pixels, "the array", axes, undefined)
    height, width = window.shape[1:]
    return reduce_windows(
        (height, width), [((0, height, 0, width), pixels)], axes=axes, undefined=undefined
    )


def read_reduced(
    read: Callable[[Bounds], np.ndarray],
    source_shape: tuple[int, int],
    *,
    axes: str | None = None,
    undefined: str = "refuse",
    side: int = WINDOW_SIDE,
) -> tuple[Reduced, ...]:
    """Reduce a plane window by window, never reading it whole (Spec ADR 0004, ADR 0015 IC3).

    Parameters
    ----------
    read
        Returns the pixels of ``(y0, y1, x0, x1)`` bounds, for example
        ``lambda b: reader.read_window(t=t, z=z, bounds=b, channels=ids)`` of a
        ``RunInputs.window_reader`` (``axes="CYX"``). Called once per window of
        :func:`thumbnail_windows`, in order; at most two windows are held at once.
    source_shape
        The plane's ``(H, W)`` shape (``RunInputs.plane_shape``, from the header).
    axes, undefined
        As :func:`reduce_windows`.
    side
        Pixels per side of a window at most, as :func:`thumbnail_windows`.

    Raises
    ------
    RenderError
        As :func:`reduce_windows`; the reader's own errors pass unchanged.
    """
    windows = thumbnail_windows(source_shape, side=side)
    return reduce_windows(
        source_shape,
        ((bounds, read(bounds)) for bounds in windows),
        axes=axes,
        undefined=undefined,
    )


def _check_classes(classes: object) -> tuple[int, ...]:
    """Return declared classes: 2 to MAX_CLASSES distinct whole numbers."""
    values = tuple(classes) if isinstance(classes, Sequence) else ()
    if not all(isinstance(v, int | np.integer) and not isinstance(v, bool) for v in values):
        values = ()
    if not 2 <= len(values) <= MAX_CLASSES or len(set(values)) != len(values):
        raise RenderError(
            f"a class image declares 2 to {MAX_CLASSES} distinct whole-number classes, "
            f"not {classes!r}; a label image (object IDs) is never drawn as classes"
        )
    return tuple(int(v) for v in values)


def reduce_class_windows(
    source_shape: tuple[int, int],
    windows: Iterable[tuple[Bounds, np.ndarray]],
    *,
    classes: Sequence[int],
) -> ReducedClasses:
    """Reduce a 2-D integer class image by majority from its windows (rules of the module).

    Parameters
    ----------
    source_shape, windows
        As :func:`reduce_windows`, with 2-D integer windows.
    classes
        Every class value the image may hold, in palette order (2 to :data:`MAX_CLASSES`); a
        tie in a block goes to the class declared first.

    Raises
    ------
    RenderError
        As :func:`reduce_windows`; for classes not declared as above, a window that is not
        2-D integers, or a pixel of an undeclared value.
    """
    declared = _check_classes(classes)
    grid = thumbnail_grid(source_shape)
    counts = np.zeros((len(declared), *grid.shape))

    def prepare(pixels: object, what: str) -> np.ndarray:
        if not isinstance(pixels, np.ndarray) or pixels.ndim != 2 or pixels.dtype.kind not in "iu":
            shape = getattr(pixels, "shape", None)
            raise RenderError(f"{what} of a class image is 2-D integers, not {shape}")
        unknown = ~np.isin(pixels, declared)
        if unknown.any():
            found = sorted(int(v) for v in np.unique(pixels[unknown])[:5])
            raise RenderError(f"{what} holds undeclared classes {found}")
        return pixels[None]

    def add(window: np.ndarray, by: int, bx: int) -> None:
        for index, value in enumerate(declared):
            plane = counts[index : index + 1]
            for part in _offsets(window, grid.factor):
                _add(plane, part == value, by, bx)

    _assemble(grid, windows, prepare, add)
    indices = np.argmax(counts, axis=0).astype(np.uint16)  # the first maximum: declared first
    indices.setflags(write=False)
    return ReducedClasses(indices, grid, declared)


def reduce_class_array(pixels: np.ndarray, *, classes: Sequence[int]) -> ReducedClasses:
    """Reduce a class image the brick holds, as :func:`reduce_class_windows`."""
    shape = getattr(pixels, "shape", ())
    if len(shape) != 2 or 0 in shape:
        raise RenderError(f"a class image is a non-empty 2-D array, not {shape}")
    return reduce_class_windows(shape, [((0, shape[0], 0, shape[1]), pixels)], classes=classes)
