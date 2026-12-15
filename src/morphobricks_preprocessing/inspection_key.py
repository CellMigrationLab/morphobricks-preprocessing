"""Inspection pictures that explain themselves: a legend and a caption under the picture.

An addition to :mod:`.inspection_render` for pictures whose colours or limits need words (Spec
ADR 0015 I1b; contract §23): the same geometry, colours and PNG encoder, then a white band of
:data:`KEY_ROWS` rows under the picture with a title, a legend and up to four lines. The whole
file stays within ``MAX_SIDE`` pixels a side, so the picture itself has the rows left
(:func:`keyed_grid`). The text is drawn with the fixed 5 x 7 dot letters below, never a system
font, so equal inputs give equal bytes on every computer.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .inspection_reduce import Grid, Reduced, RenderError, grid_within
from .inspection_render import (
    MAX_SIDE,
    OVERLAY_OPACITY,
    OVERLAY_PALETTE,
    Thumbnail,
    colour_map,
    overlay_pixels,
    png_bytes,
)

KEY_ROWS = 144
"""Rows of the band under the picture: a title, a legend and four lines of text."""
KEY_WIDTH = 624
"""The band's least width; a narrower picture is put at its left, closed by a black line."""
MARK_COLOUR = OVERLAY_PALETTE[0]
"""The mark of a limit on the grey scale (orange)."""
_LETTERS = " %(),-./:;=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DOTS = bytes.fromhex(  # five columns a letter, the lowest bit at the top
    "0000000000231308646200" "1c2241000041221c000080703000080808080800006060002010080402"
    "00363600000040340000" "14141414143e5149453e00427f400072494949462141494d331814127f10"
    "27454545393c4a49493141211109073649494936464949291e"
    "7c1211127c7f494949363e414141227f4141413e7f494949417f090909013e414151737f0808087f"
    "00417f41002040413f017f081422417f404040407f021c027f7f0408107f3e4141413e7f09090906"
    "3e4151215e7f0919294626494949320301" "7f01033f4040403f1f2040201f3f4038403f6314081463"
    "03047804036159494d43"
    "20545478407f2844443838444444283844" "44287f385454541800087e090218a4a49c787f08040478"
    "00447d400020" "40403d007f1028440000417f40007c047804787c080404783844444438fc18242418"
    "18242418fc7c08040408485454542404043f44243c4040207c1c2040201c3c4030403c4428102844"
    "4c9090907c4464544c44"
)  # fmt: skip
_SIZE, _LINE, _PAD, _GAP = 2, 22, 8, 10
_INK, _PAPER = 0, 255


@dataclass(frozen=True)
class Key:
    """The words under a picture: its ``title`` and at most four ``lines``."""

    title: str
    lines: tuple[str, ...]


@dataclass(frozen=True)
class KeyedThumbnail(Thumbnail):
    """A thumbnail with its band: ``grid`` is the picture's, ``canvas`` the whole file's size."""

    canvas: tuple[int, int]
    key: Key

    def record(self) -> dict[str, object]:
        """Return :meth:`.Thumbnail.record` with the file's size and the words in it."""
        words = {"title": self.key.title, "lines": list(self.key.lines)}
        return {**super().record(), "key": {"size": list(self.canvas), **words}}


def keyed_grid(source_shape: tuple[int, int]) -> Grid:
    """Return how a plane is reduced so that its picture and the band fit in ``MAX_SIDE``."""
    return grid_within(source_shape, (MAX_SIDE - KEY_ROWS, MAX_SIDE))


def _text(canvas: np.ndarray, top: int, left: int, text: str) -> int:
    """Write ``text`` in the band; return the column after it.

    Raises
    ------
    RenderError
        For a letter without dots, or text wider than the band.
    """
    if any(letter not in _LETTERS for letter in text):
        raise RenderError(f"a picture's text has a letter that cannot be drawn: {text!r}")
    if left + len(text) * 6 * _SIZE > KEY_WIDTH:
        raise RenderError(f"a picture's text is wider than its band: {text!r}")
    for letter in text:
        at = 5 * _LETTERS.index(letter)
        columns = np.frombuffer(_DOTS[at : at + 5], np.uint8)
        dots = np.unpackbits(columns[:, None], axis=1, bitorder="little").T.astype(bool)
        dots = dots.repeat(_SIZE, axis=0).repeat(_SIZE, axis=1)
        canvas[top : top + dots.shape[0], left : left + dots.shape[1]][dots] = _INK
        left += 6 * _SIZE
    return left


def _banded(pixels: np.ndarray, key: Key) -> tuple[np.ndarray, int]:
    """Return the picture on its canvas with the key's words, and the legend's first row."""
    if len(key.lines) > 4:
        raise RenderError("a picture's key has at most four lines under its legend")
    height, width = pixels.shape[:2]
    canvas = np.full((height + KEY_ROWS, max(width, KEY_WIDTH), 3), _PAPER, np.uint8)
    canvas[:height, width : width + _SIZE] = _INK  # the edge of a picture narrower than its band
    canvas[:height, :width] = pixels if pixels.ndim == 3 else pixels[..., None]
    top = height + _PAD
    _text(canvas, top, _PAD, key.title)
    for number, line in enumerate(key.lines):
        _text(canvas, top + (2 + number) * _LINE, _PAD, line)
    return canvas, top + _LINE


def _thumbnail(
    canvas: np.ndarray, key: Key, scale: str, used: tuple[float, float], grid: Grid, regions: int
) -> KeyedThumbnail:
    """Return the finished picture (every block of its source is defined)."""
    size = canvas.shape[:2]
    return KeyedThumbnail(png_bytes(canvas), scale, used, grid, regions, 0, None, size, key)


def render_signal(
    reduced: Reduced, colour_scale: str, key: Key, mark: float, *, off_scale: Key
) -> KeyedThumbnail:
    """Render a transformed channel in grey, its legend the grey scale with a limit marked.

    Parameters
    ----------
    reduced
        The channel, reduced on :func:`keyed_grid`, every pixel defined.
    colour_scale
        ``"display_only"``: the limits are taken from the picture and written beside the scale.
    key, off_scale
        The words when ``mark`` is within the limits drawn, and when it is not.
    mark
        The value marked on the scale in :data:`MARK_COLOUR`.
    """
    pixels, (low, high) = colour_map(reduced, colour_scale)
    shown = low <= mark <= high and low < high
    key = key if shown else off_scale
    canvas, top = _banded(pixels, key)
    if low == high:
        _text(canvas, top, _PAD, f"The same value everywhere: {low:.3g}")
    else:
        digits = 2 - math.floor(math.log10(high - low))
        left = _text(canvas, top, _PAD, f"{round(low, digits):g}") + _GAP
        canvas[top : top + 7 * _SIZE, left : left + 256] = np.arange(256)[None, :, None]
        if shown:
            at = left + round(255 * (mark - low) / (high - low))
            canvas[top - 3 : top + 7 * _SIZE + 3, max(at - 1, 0) : at + 2] = MARK_COLOUR
        _text(canvas, top, left + 256 + _GAP, f"{round(high, digits):g}")
    return _thumbnail(canvas, key, colour_scale, (low, high), reduced.grid, 0)


def render_named_regions(
    reduced: Reduced,
    regions: Sequence[tuple[str, int, Reduced]],
    colour_scale: str,
    limits: tuple[float, float],
    key: Key,
) -> KeyedThumbnail:
    """Render regions over an input channel, its legend each region's colour and name.

    ``regions`` are ``(name, palette index, region)`` in drawing order, drawn as
    :func:`.inspection_render.render_overlay` draws them; a name's square is the region's
    outline around its tint on mid-grey.
    """
    colours = [OVERLAY_PALETTE[index] for _name, index, _region in regions]
    pixels, used = overlay_pixels(reduced, [r for *_, r in regions], colour_scale, limits, colours)
    canvas, top = _banded(pixels, key)
    left, side = _PAD, 7 * _SIZE
    for (name, *_), colour in zip(regions, colours, strict=True):
        tint = (1 - OVERLAY_OPACITY) * 128 + OVERLAY_OPACITY * np.array(colour)
        canvas[top : top + side, left : left + side] = colour
        canvas[top + 3 : top + side - 3, left + 3 : left + side - 3] = np.rint(tint)
        left = _text(canvas, top, left + side + _GAP // 2, name) + 2 * _GAP
    return _thumbnail(canvas, key, colour_scale, used, reduced.grid, len(regions))
