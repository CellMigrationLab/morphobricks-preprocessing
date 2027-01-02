"""Pictures for people to look at, drawn by the shared rendering code (Spec ADR 0015 I1c).

The report page's pictures follow the rules of :mod:`.inspection_render` (area average, display
limits, encoder), with what a picture of *any* image needs and an inspection file refuses:

- **Size and part.** The longest side is the caller's limit, and the picture may show a part of
  the plane (``box``). Both are read in bands of whole blocks, never whole (ADR 0004).
- **Non-finite pixels.** NaN and infinity are never drawn as numbers. A block holding **at least
  one** is :data:`.inspection_render.UNDEFINED_COLOUR` (magenta), so one bad pixel is not
  averaged away, and the note gives their exact number in the source.
- **Flat images.** When every finite source value is the same, the note says which.
- **One range for several pictures.** :func:`shared_limits` of what each picture would use, so
  pictures that are compared show a difference of intensity only when there is one.
- **Labels are never averaged.** A mask is sampled (the first pixel of each block) and outlined
  on the picture's own pixels, or what is outside a region is tinted.

Nothing here reads or writes a file. For display only: no value drawn is a measurement.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace

import numpy as np

from .inspection_reduce import Grid, Reduced, RenderError, grid_within, reduce_on
from .inspection_render import DISPLAY_ONLY, MEASURED, UNDEFINED_COLOUR, colour_map, display_limits
from .preview_render import COLOURS
from .validation import plural
from .window_source import Bounds

FAINT = 0.1
"""A picture whose brightest blocks are below this share of its shared range is called faint."""

Limits = tuple[float, float]
Reader = Callable[[Bounds], np.ndarray]


MIX = {"cyan": (0, 1, 1), "magenta": (1, 0, 1), "yellow": (1, 1, 0)}
"""The colours of merged channels, in their order, as shares of red, green and blue."""
EDGE = (20, 0, 20)
"""The dark edge around an outline, one pixel wide."""
THIN = 2
"""The width of the outlines of small objects, without a dark edge: it would dim them."""


@dataclass(frozen=True)
class ShownChannel:
    """One channel of a picture, reduced.

    ``reduced.defined`` is None, or 0 for a block that holds a non-finite pixel and 1 for the
    others; ``nonfinite`` counts those pixels in the source and ``extremes`` are its lowest and
    highest finite values (None without any).
    """

    reduced: Reduced
    nonfinite: int
    extremes: Limits | None

    def limits(self) -> Limits | None:
        """Return the display limits of this picture alone (None: nothing is drawn)."""
        values, defined = self.reduced.values, self.reduced.defined
        kept = values if defined is None else values[defined > 0]
        return display_limits(kept) if kept.size else None

    def faint(self, limits: Limits | None) -> bool:
        """Return True when all of it is in the darkest :data:`FAINT` of a shared range."""
        own = self.limits()
        if own is None or limits is None or not all(map(math.isfinite, (*own, *limits))):
            return False
        return own[0] < own[1] <= limits[0] + FAINT * (limits[1] - limits[0])


@dataclass(frozen=True)
class Mark:
    """A mask drawn on a picture: its labels on the picture's pixels (:func:`read_labels`).

    Each object is outlined in ``colour``, ``width`` pixels wide and outside the object
    (:func:`lines`); for a ``region``, what is outside it (label 0) is drawn half as bright with
    ``colour`` added, or in ``colour`` alone where it is ``solid``.
    """

    labels: np.ndarray
    colour: tuple[int, int, int]
    region: bool = False
    width: int = 1
    solid: bool = False


@dataclass(frozen=True)
class Drawn:
    """A picture's 8-bit pixels, the values drawn black and white, and what to say about it."""

    pixels: np.ndarray
    limits: Limits | None
    note: str


def bands(grid: Grid, rows: int) -> Iterator[Bounds]:
    """Yield full-width bands of whole blocks, of about ``rows`` source rows each."""
    height, width = grid.source_shape
    step = max(1, rows // grid.factor) * grid.factor
    for y0 in range(0, height, step):
        yield y0, min(y0 + step, height), 0, width


def _inside(box: Bounds, band: Bounds) -> Bounds:
    """Return a band of the box as bounds of the plane."""
    return box[0] + band[0], box[0] + band[1], box[2] + band[2], box[2] + band[3]


def box_grid(box: Bounds, max_side: int, least: int = 1) -> Grid:
    """Return how the ``(y0, y1, x0, x1)`` part of a plane is reduced to ``max_side``.

    ``least`` is the smallest factor used: a larger one gives a smaller picture.
    """
    shape = (box[1] - box[0], box[3] - box[2])
    grid = grid_within(shape, (max_side, max_side))
    if grid.factor >= least:
        return grid
    return Grid(shape, least, tuple(-(-n // least) for n in shape))


def read_shown(read: Reader, box: Bounds, grid: Grid, rows: int) -> tuple[ShownChannel, ...]:
    """Reduce a part of a plane, read in bands, one :class:`ShownChannel` per channel.

    Parameters
    ----------
    read
        Returns the ``(C, h, w)`` pixels of ``(y0, y1, x0, x1)`` bounds of the plane.
    box
        The part shown, as bounds of the plane.
    grid
        :func:`box_grid` of ``box``.
    rows
        Source rows of a band at most (at least one block is read). The working memory is 4 to
        5.3 times a band's pixels, not one: the band as read, its copy for the averages, and
        for floats where they are finite. A caller with a memory limit divides it by 6.

    Raises
    ------
    RenderError
        For pixels that are not booleans, integers or floats; the reader's errors pass.
    """
    tallies: list[_Tally] = []

    def windows() -> Iterator[tuple[Bounds, np.ndarray]]:
        for band in bands(grid, rows):
            pixels = read(_inside(box, band))
            if pixels.dtype.kind not in "buif":
                raise RenderError(f"the image holds {pixels.dtype}: only integers and floats")
            if not tallies:
                tallies.extend(_Tally() for _ in pixels)
            yield band, np.stack([t.add(p) for t, p in zip(tallies, pixels, strict=True)])

    reduced = reduce_on(grid, windows(), axes="CYX", undefined="nan")
    return tuple(_shown(r, t) for r, t in zip(reduced, tallies, strict=True))


class _Tally:
    """The non-finite pixels and the extremes of a channel, band by band."""

    def __init__(self) -> None:
        self.nonfinite, self.low, self.high = 0, np.inf, -np.inf

    def add(self, pixels: np.ndarray) -> np.ndarray:
        """Count a band; return it with every non-finite pixel as NaN."""
        kept = pixels
        if pixels.dtype.kind == "f":
            finite = np.isfinite(pixels)
            missing = pixels.size - int(np.count_nonzero(finite))
            if missing:
                self.nonfinite += missing
                kept, pixels = pixels[finite], np.where(finite, pixels, np.nan)
        if kept.size:
            self.low = min(self.low, float(kept.min()))
            self.high = max(self.high, float(kept.max()))
        return pixels


def _shown(reduced: Reduced, tally: _Tally) -> ShownChannel:
    """Return a channel whose blocks with a non-finite pixel are undefined, whole."""
    extremes = (tally.low, tally.high) if tally.low <= tally.high else None
    if extremes is not None and tally.low == tally.high:  # a sum of equal floats is rounded
        reduced = replace(reduced, values=np.full(reduced.grid.shape, tally.low))
    whole = reduced.defined == 1.0
    defined = whole.astype(np.float64) if tally.nonfinite else None
    return ShownChannel(replace(reduced, defined=defined), tally.nonfinite, extremes)


def read_labels(read: Reader, box: Bounds, grid: Grid, rows: int) -> np.ndarray:
    """Return a mask's labels on the picture's pixels: the first pixel of each block.

    ``read`` returns the ``(h, w)`` labels of bounds of the plane; the rest as
    :func:`read_shown`. A label is never averaged, interpolated or renumbered.
    """
    return read_labels_on(read, box, (grid,), rows)[0]


def read_labels_on(read: Reader, box: Bounds, grids: Sequence[Grid], rows: int) -> list[np.ndarray]:
    """Return :func:`read_labels` on each grid of the same part, whose labels are read once."""
    kept: list[list[np.ndarray]] = [[] for _ in grids]
    for band in bands(grids[0], rows):
        labels = read(_inside(box, band))
        for parts, f in zip(kept, (grid.factor for grid in grids), strict=True):
            parts.append(labels[-band[0] % f :: f, ::f].copy())  # copies: not the band
    return [np.concatenate(parts) for parts in kept]


def shared_limits(channels: Sequence[ShownChannel]) -> Limits | None:
    """Return the one range of pictures that are compared: the widest of their own limits.

    An average that overflowed (floats near 1e308) is not a limit: :func:`draw` refuses that
    picture alone, and the others keep their range.
    """
    found = [w for c in channels if (w := c.limits()) and all(map(math.isfinite, w))]
    if not found:
        return None
    return min(low for low, _ in found), max(high for _, high in found)


def _grown(found: np.ndarray, by: int) -> np.ndarray:
    """Return the pixels within about ``by`` pixels of those found (an octagon)."""
    for step in range(by):
        padded = np.pad(found, 1)
        sides = padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
        if step % 2:
            sides |= padded[:-2, :-2] | padded[:-2, 2:] | padded[2:, :-2] | padded[2:, 2:]
        found = found | sides
    return found


def lines(labels: np.ndarray, width: int) -> tuple[np.ndarray, np.ndarray]:
    """Return the pixels of the objects' outlines, and those of a dark edge around them.

    The line lies outside each object, so that a small one stays visible. Where two objects touch
    there is no outside: the line is then on the pixels of both along their border.
    """
    objects = labels != 0
    line, touching = _grown(objects, width), np.zeros(labels.shape, bool)
    for axis in (0, 1):
        one, two = np.moveaxis(labels, axis, 0)[:-1], np.moveaxis(labels, axis, 0)[1:]
        border, both = (one != two) & (one != 0) & (two != 0), np.moveaxis(touching, axis, 0)
        both[:-1] |= border
        both[1:] |= border
    edge = _grown(line, 1) & ~line if width > THIN else np.zeros(labels.shape, bool)
    return (line & ~objects) | (_grown(touching, (width - 1) // 2) & objects), edge


def draw(
    channels: Sequence[ShownChannel],
    limits: Limits | None = None,
    *,
    marks: Sequence[Mark] = (),
    levels: int = 256,
    merged: bool = False,
) -> Drawn:
    """Draw one channel in grey, or several in one picture, each with its own range.

    The three of a colour image are its red, green and blue. Channels that are ``merged``, two or
    three, are cyan, magenta and yellow (:data:`MIX`), never red beside green.

    Parameters
    ----------
    channels
        One, two or three channels of one plane, on one grid.
    limits
        The range of pictures that are compared (:func:`shared_limits`), for one channel; None
        for the channel's own.
    marks
        Masks drawn over the picture: regions first, then outlines, each with a dark edge that
        shows it on a bright or a pink sample. A magenta block stays so.
    levels
        Grey levels, 2 to 256: fewer make a smaller file. Each value takes the nearest of the
        levels from black to white, so a signal just above black is not drawn black.

    Raises
    ------
    RenderError
        For another number of channels, grids that differ, limits for a colour picture, a mask
        of another size than the picture, or ``levels`` that is not a whole number from 2 to 256.
    """
    colour = len(channels) > 1
    if len(channels) not in ((2, 3) if merged else (1, 3)) or (
        len({c.reduced.grid for c in channels}) != 1
    ):
        raise RenderError("a picture has one channel, three of one size, or two or three merged")
    if colour and limits is not None:
        raise RenderError("a colour picture has no shared range: each channel has its own")
    if not isinstance(levels, (int, np.integer)) or not 2 <= levels <= 256:
        raise RenderError(f"a picture has 2 to 256 grey levels, not {levels!r}")
    shape = channels[0].reduced.grid.shape
    if odd := [m.labels.shape for m in marks if m.labels.shape != shape]:
        raise RenderError(f"a mask of {odd[0]} pixels does not fit a picture of {shape}")
    use = limits is not None and limits[0] < limits[1]
    made = [
        colour_map(c.reduced, MEASURED if use else DISPLAY_ONLY, limits if use else None)
        for c in channels
    ]
    steps = np.rint(np.rint(np.arange(256) * (levels - 1) / 255) * 255 / (levels - 1))
    nearest = steps.astype(np.uint8)  # 256 levels: each value itself
    greys = [nearest[p if p.ndim == 2 else p[..., 0]] for p, _ in made]
    pixels = _mixed(greys) if merged else np.stack(greys, axis=-1) if colour else greys[0]
    undefined = [c.reduced.defined == 0 for c in channels if c.reduced.defined is not None]
    if marks or undefined:
        pixels = _as_colour(pixels)
    for mark in (m for m in marks if m.region):
        outside = mark.labels == 0
        kept = 0 if mark.solid else pixels[outside] // 2
        tinted = kept + np.array(mark.colour, np.uint16)
        pixels[outside] = np.minimum(tinted, 255).astype(np.uint8)
    drawn = [(m.colour, *lines(m.labels, m.width)) for m in marks if not m.region]
    for _, _, edge in drawn:
        pixels[edge] = EDGE
    for paint, line, _ in drawn:
        pixels[line] = paint
    for block in undefined:
        pixels[block] = UNDEFINED_COLOUR
    used = made[0][1]
    flat = colour or used is None or used[0] == used[1]
    return Drawn(pixels, None if flat else used, _note(channels, tuple(MIX) if merged else COLOURS))


def _mixed(greys: Sequence[np.ndarray]) -> np.ndarray:
    """Return channels added in the colours of :data:`MIX`.

    Where they add up to more than full brightness, all three parts of the pixel are made darker
    alike: two channels that overlap keep a hue of their own, and three are white.
    """
    total = np.tensordot(np.stack(greys, axis=-1), list(MIX.values())[: len(greys)], 1)
    full = np.maximum(total.max(axis=-1, keepdims=True), 255)
    return np.rint(total * (255 / full)).astype(np.uint8)


def _as_colour(pixels: np.ndarray) -> np.ndarray:
    """Return a colour copy of a picture."""
    return np.repeat(pixels[..., None], 3, axis=2) if pixels.ndim == 2 else pixels.copy()


def _number(value: float) -> str:
    """Return a pixel value as text: a whole number in full, another to 6 digits."""
    return f"{value:.0f}" if value.is_integer() and abs(value) < 1e15 else f"{value:.6g}"


def _note(channels: Sequence[ShownChannel], colours: Sequence[str]) -> str:
    """Return what to say about flat channels and non-finite pixels; empty for neither."""
    if all(c.extremes is None for c in channels):
        return "no finite values"
    parts = []
    for name, c in zip(colours, channels, strict=False):
        of = f"{name}: " if len(channels) > 1 else ""
        if c.extremes is None:
            parts.append(f"{of}no finite values")
        elif c.extremes[0] == c.extremes[1]:
            parts.append(f"{of}flat: every finite value is {_number(c.extremes[0])}")
    if missing := sum(c.nonfinite for c in channels):
        what = plural(
            missing, "non-finite pixel value" if len(channels) > 1 else "non-finite pixel"
        )
        parts.append(f"{what} (NaN or infinity): each magenta square holds at least one")
    return "; ".join(parts)


__all__ = [
    "Drawn",
    "MIX",
    "Mark",
    "ShownChannel",
    "bands",
    "box_grid",
    "EDGE",
    "draw",
    "lines",
    "read_labels",
    "read_shown",
    "shared_limits",
]
