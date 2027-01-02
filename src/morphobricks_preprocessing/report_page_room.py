"""How the report page keeps its pictures within a size (design ``html-report.md`` section 7).

One rule for the file and for its copy inside a notebook, each with its own limit: the pictures are
first stored as WebP (:data:`STEPS`), the last in order of use first, and only then left out. The
order of use (:func:`by_turn`) gives every section one picture, or one pair, before any has a
second, and these first ones are the last to go. The copy in the notebook (:func:`in_notebook`) is
made from the file: it only stores the pictures smaller, leaves none out, and says so.
Pure: bytes and text in, no file is read.
"""

from __future__ import annotations

import base64
import binascii
import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from itertools import zip_longest

import imagecodecs
import numpy as np

from ._report_text import texts
from .preview_render import as_colour, png_bytes, png_pixels
from .report_kit import esc
from .report_page_model import LEFT_OUT, Picture, Shot

say = texts("page")

BEST = 90
"""The WebP quality of a picture, before any is made smaller."""
STEPS = ((80, 512), (60, 300))
"""How a picture is made smaller, one step after the other: the WebP quality, and the pixels on its
long side at most. A page shows a large picture about 300 pixels wide and a small one 150."""
_PICTURE = re.compile(r"data:image/(?:png|webp);base64,([A-Za-z0-9+/=]+)")
_CARD = '<section class="card"'


def _unit(shot: Shot) -> str:
    """Return the name of the pictures that stay or go together with this one."""
    return shot.unit or shot.group or shot.key


def _family(shot: Shot) -> str:
    """Return the figure a picture is for: the first word of its key."""
    return shot.key.partition("-")[0]


def _units(shots: Sequence[Shot]) -> dict[str, dict[str, list[Shot]]]:
    """Return the pictures by figure, then by unit, in their order."""
    found: dict[str, dict[str, list[Shot]]] = {}
    for shot in shots:
        found.setdefault(_family(shot), {}).setdefault(_unit(shot), []).append(shot)
    return found


def by_turn(shots: Sequence[Shot]) -> list[Shot]:
    """Return the pictures in order of use: the first of every figure, then the second of each."""
    turns = zip_longest(*(units.values() for units in _units(shots).values()), fillvalue=())
    return [shot for turn in turns for unit in turn for shot in unit]


def media_type(picture: bytes) -> str:
    """Return the media type of a picture of the page."""
    return "image/webp" if picture[:4] == b"RIFF" else "image/png"


def _pixels(picture: bytes) -> np.ndarray:
    if media_type(picture) == "image/webp":
        return imagecodecs.webp_decode(picture)
    return png_pixels(picture)


def stored(pixels: np.ndarray, exact: bool) -> bytes:
    """Return a drawn picture as the page holds it: WebP, or PNG without that codec.

    ``exact``: every pixel as drawn, for outlines one pixel wide; else the quality :data:`BEST`, in
    which 1,080 pixels take about as many bytes as 360 in a PNG.
    """
    try:
        colour = np.ascontiguousarray(as_colour(pixels))
        return bytes(imagecodecs.webp_encode(colour, level=BEST, lossless=exact))
    except (ValueError, RuntimeError, ImportError):
        return png_bytes(pixels)


def smaller(picture: bytes, step: tuple[int, int]) -> bytes:
    """Return a picture at one of the :data:`STEPS`; unchanged when that is not smaller."""
    quality, side = step
    try:
        pixels = as_colour(_pixels(picture))
        factor = -(-max(pixels.shape[:2]) // side)
        if factor > 1:
            pixels = _reduced(pixels, factor)
        made = imagecodecs.webp_encode(np.ascontiguousarray(pixels), level=quality, lossless=False)
    except (ValueError, RuntimeError, ImportError):  # not a picture of this package, or no WebP
        return picture
    return bytes(made) if len(made) < len(picture) else picture


def _reduced(pixels: np.ndarray, factor: int) -> np.ndarray:
    """Return the average of blocks of the shown pixels, those at the edges smaller."""
    total, count = pixels.astype(np.float64), np.ones(pixels.shape[:2])
    for axis, size in enumerate(pixels.shape[:2]):
        starts = np.arange(0, size, factor)
        total = np.add.reduceat(total, starts, axis=axis)
        count = np.add.reduceat(count, starts, axis=axis)
    return np.rint(total / count[..., None]).astype(np.uint8)


def _in_page(picture: bytes) -> int:
    """Return the bytes a picture takes in the page."""
    return 4 * -(-len(picture) // 3)


def lighter(
    pictures: Mapping[str, Picture], excess: int, step: tuple[int, int]
) -> dict[str, Picture]:
    """Return the pictures, the last ones stored smaller until ``excess`` bytes are freed."""
    found, freed = dict(pictures), 0
    for key, picture in reversed(pictures.items()):
        if freed > excess:
            break
        if picture.png is not None:
            found[key] = replace(picture, png=smaller(picture.png, step))
            freed += _in_page(picture.png) - _in_page(found[key].png)
    return found


def text_bytes(page: str) -> int:
    """Return the bytes of a page without its pictures."""
    return len(page.encode("utf-8")) - sum(len(m[1]) for m in _PICTURE.finditer(page))


def fewer(pictures: Mapping[str, Picture], excess: int, *, every: bool) -> dict[str, Picture]:
    """Return the pictures without the last ones, at least ``excess`` bytes of them.

    Those of one unit go together. The first of each figure stay, unless ``every`` one may go.
    """
    found, freed = dict(pictures), 0
    figures = _units([p.shot for p in pictures.values() if p.png is not None]).values()
    units = {name: unit for figure in figures for name, unit in list(figure.items())[not every :]}
    for shot in reversed([p.shot for p in pictures.values()]):
        if freed > excess:
            break
        for each in units.pop(_unit(shot), ()):
            freed += _in_page(pictures[each.key].png)
            found[each.key] = replace(pictures[each.key], png=None, reason=LEFT_OUT)
    return found


def in_notebook(page: str, limit: int) -> str | None:
    """Return ``page`` with its pictures stored smaller, of ``limit`` bytes at most.

    The page itself when it fits; None when it is too large also with the smallest pictures.
    """
    if len(page.encode("utf-8")) <= limit:
        return page
    said = f'<p class="note" id="smaller-pictures">{esc(say("smaller_in_notebook"))}</p>'
    page = page.replace(_CARD, said + _CARD, 1)
    for step in STEPS:
        page = _PICTURE.sub(lambda found, step=step: _smaller_text(found, step), page)
        if len(page.encode("utf-8")) <= limit:
            return page
    return None


def _smaller_text(found: re.Match, step: tuple[int, int]) -> str:
    """Return a picture written in the page, stored smaller."""
    try:
        picture = base64.b64decode(found[1], validate=True)
    except (binascii.Error, ValueError):
        return found[0]
    made = smaller(picture, step)
    return f"data:{media_type(made)};base64,{base64.b64encode(made).decode('ascii')}"


__all__ = ["STEPS", "by_turn", "fewer", "in_notebook", "lighter", "media_type", "smaller"]
