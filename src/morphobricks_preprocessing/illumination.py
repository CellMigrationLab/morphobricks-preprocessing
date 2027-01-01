"""Uneven light and fixed shadows: what every image of a group has at the same place.

Dirt in the light path, an uneven lamp or the lens darken the **same place of every image** of a
plate, while cells lie somewhere else in each. So the usual (median) value at each place, over
many images, shows the light and not the cells. The measure, per biological repeat and channel:

1. each image is reduced to :data:`GRID` x :data:`GRID` tile means (:class:`TileMeans`, summed
   from the blocks the histogram reads: no pixel is read again) and divided by its own median
   tile, so bright and dim images count the same; a time-lapse image is one image, the median
   of its frames (the same cells at the same place in every frame are not a shadow);
2. the **pattern** is the median over the images, tile by tile;
3. a smooth surface (a polynomial of degree :data:`DEGREE` in log, fitted without the tiles far
   from it) is the slow part: ``darkest_corner`` is its darkest corner over its centre;
4. what is left is the local part. A **shadow** is one connected area darker than the smooth
   surface by :data:`SHADOW_DEPTH` or more, over :data:`SHADOW_AREA` of the image. Where the
   two halves of the images disagree by more than that allows (large bright cells, few
   images), the limit is :data:`NOISE_FACTOR` times their disagreement (``shadow_limit``).

A finding must be there in all the images and in each half of them (every second image). Under
:data:`MIN_IMAGES` images nothing is said of shadows: with fewer, cells that happen to lie
together look like one (measured, ``docs/developer/design/illumination-check.md``). Uneven light
is judged from :data:`.image_check_limits.LIGHT_FEWEST` images, with a stricter limit. An
observation only: it corrects nothing, excludes nothing and changes no other output.

The idea is that of CellProfiler's illumination functions over all images and of BaSiC (Peng
et al. 2017), without their correction image.
"""

from __future__ import annotations

import base64
import hashlib
import zlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from operator import itemgetter

import numpy as np
from scipy import ndimage

from .image_check_limits import LIGHT_CANNOT_TELL, LIGHT_CORNER, LIGHT_FEWEST
from .preview_render import png_bytes

VERSION = "2"
"""The definition of the measure; changed whenever a value could change.

Version 2 judges groups of 10 to 29 images (:mod:`.image_check_limits`); from 30 images its values
are those of version 1."""
FIELD = "illumination"
"""The key of ``discovery_report.json``."""
GRID = 64
MIN_SIDE = 2 * GRID
"""An image side under this many pixels is not reduced (tiles of under 2 pixels)."""
MIN_IMAGES = 30
"""Images from which shadows are judged, and uneven light by :data:`CORNER_LIMIT`."""
DEGREE = 4
SHADOW_DEPTH = 0.10
SHADOW_AREA = 0.005
NOISE_FACTOR = 3.0
"""A shadow is darker than this many times the disagreement of the two halves."""
CORNER_LIMIT = 0.80
"""Uneven light: the darkest corner is under this share of the centre."""
FIXED_BRIGHT_AREA = 0.02
"""Bright fixed structure over this share of the image: the images show one same scene."""
FLAT_RANGE = 0.02
"""A pattern that varies less than this holds background only, or corrected images."""
_CORNER, _CENTRE = GRID // 10, slice(3 * GRID // 8, 5 * GRID // 8)
_PICTURE_LOW, _PICTURE_HIGH = 0.3, 1.2

ASSESSED, NOT_ASSESSED = "assessed", "not_assessed"
FEW, COLOUR, VOLUME, SMALL = "few_images", "colour_images", "z_stacks", "small_images"
REUSED, SAME_SCENE, NO_LIGHT = "images_not_read", "same_scene", "no_light"
NO_VALUES, ZEROS = "mostly_zero_images", "zero_area"
REASONS = frozenset({FEW, COLOUR, VOLUME, SMALL, REUSED, SAME_SCENE, NO_LIGHT, NO_VALUES, ZEROS})
"""Why a group is not assessed."""


def settings() -> dict:
    """Return the fixed settings of the measure, as the report records them."""
    return {
        "grid": GRID,
        "min_images": MIN_IMAGES,
        "smooth_degree": DEGREE,
        "shadow_depth": SHADOW_DEPTH,
        "shadow_area": SHADOW_AREA,
        "noise_factor": NOISE_FACTOR,
        "corner_limit": CORNER_LIMIT,
        "fixed_bright_area": FIXED_BRIGHT_AREA,
        "flat_range": FLAT_RANGE,
    }


class TileMeans:
    """The tile means of one plane, summed block by block (blocks in any order).

    Whole-number pixels are summed exactly, so the blocks do not change the result. ``finish``
    gives None for a plane too small, with a pixel that is not finite, or whose median tile is
    not positive (nothing to divide by). ``grid`` is the number of rows and columns of tiles.
    """

    def __init__(
        self, shape: tuple[int, int], dtype: np.dtype, grid: tuple[int, int] = (GRID, GRID)
    ) -> None:
        self.edges = tuple(
            (np.arange(n + 1) * int(side)) // n for n, side in zip(grid, shape, strict=True)
        )
        self.used = min(shape) >= MIN_SIDE
        dtype = np.dtype(dtype)
        self.kind = np.float64 if dtype.kind == "f" else np.int64
        # A tile's column of 8- or 16-bit pixels fits uint32, the fastest to add up.
        small = dtype.kind == "u" and dtype.itemsize <= 2 and max(shape) // min(grid) < 2**16
        self.column = np.uint32 if small else self.kind
        self.sums = np.zeros(grid, self.kind)

    def add(self, y: int, x: int, pixels: np.ndarray) -> None:
        """Add one block whose first pixel is at plane row ``y`` and column ``x``."""
        if not self.used or pixels.size == 0:
            return
        rows, cols = (
            self._parts(edges, start, size)
            for edges, start, size in zip(self.edges, (y, x), pixels.shape, strict=True)
        )
        part = np.empty((len(rows), pixels.shape[1]), self.column)
        for i, (_, top, bottom) in enumerate(rows):  # converted in small pieces: twice as fast
            np.add.reduce(pixels[top:bottom].astype(self.column), axis=0, out=part[i])
        starts = [left for _, left, _ in cols]
        found = np.add.reduceat(part, starts, axis=1, dtype=self.kind)
        self.sums[rows[0][0] : rows[-1][0] + 1, cols[0][0] : cols[-1][0] + 1] += found

    @staticmethod
    def _parts(edges: np.ndarray, start: int, size: int) -> list[tuple[int, int, int]]:
        """Return each tile a block meets along one axis, with its first and last pixel in it."""
        first = int(np.searchsorted(edges, start, "right")) - 1
        last = int(np.searchsorted(edges, start + size, "left"))
        return [
            (i, max(int(edges[i]) - start, 0), min(int(edges[i + 1]) - start, size))
            for i in range(first, last)
        ]

    def means(self) -> np.ndarray | None:
        """Return the tile means as they are, or None as :meth:`finish` (any median will do)."""
        if not self.used:
            return None
        means = self.sums / np.outer(*(np.diff(edges) for edges in self.edges))
        return means if np.isfinite(means).all() else None

    def finish(self) -> np.ndarray | None:
        """Return the tile means over their median, as float16 (0.1 % steps), or None."""
        means = self.means()
        middle = 0.0 if means is None else float(np.median(means))
        if middle <= 0:
            return None
        return np.clip(means / middle, 0, 6e4).astype(np.float16)


def one_image(frames: Sequence[np.ndarray | None]) -> np.ndarray | None:
    """Return one image's reduced image from its frames: their median, tile by tile."""
    found = [frame for frame in frames if frame is not None]
    if not found:
        return None
    return found[0] if len(found) == 1 else np.median(np.stack(found), axis=0).astype(np.float16)


@dataclass(frozen=True)
class LightImage:
    """One analysed image, as the grouping needs it.

    ``light`` is None when its pixels were not read in this run (its rows were taken over).
    """

    path: str
    group: str
    size: tuple[int, int]
    channels: tuple[str, ...]
    volume: bool = False
    light: Mapping[str, np.ndarray | None] | None = None


def _basis() -> np.ndarray:
    axis = (np.arange(GRID) + 0.5) / GRID * 2 - 1
    y, x = np.meshgrid(axis, axis, indexing="ij")
    powers = [(i, j) for i in range(DEGREE + 1) for j in range(DEGREE + 1 - i)]
    return np.stack([(x**i * y**j).ravel() for i, j in powers], axis=1)


_BASIS = _basis()


def usual_spread(values: np.ndarray) -> float:
    """Return the usual spread of ``values``: the interquartile range as a normal curve's SD."""
    low, high = np.quantile(values, [0.25, 0.75])
    return float(high - low) / 1.349


def _split(pattern: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the log pattern's smooth surface and its local part (3 x 3 tile means)."""
    log = np.log(pattern)
    flat, kept = log.ravel(), np.ones(log.size, bool)
    for _ in range(15):
        basis = _BASIS[kept]
        solved = np.linalg.solve(basis.T @ basis, basis.T @ flat[kept])
        rest = flat - _BASIS @ solved
        inside = rest[kept]
        spread = max(usual_spread(inside), 0.004)
        now = (rest > -2.5 * spread) & (rest < 4 * spread)
        if np.array_equal(now, kept) or np.count_nonzero(now) < flat.size // 4:
            break
        kept = now
    smooth = (_BASIS @ solved).reshape(log.shape)
    return smooth, ndimage.uniform_filter(log - smooth, 3, mode="nearest")


def _corner(smooth: np.ndarray) -> float:
    """Return the darkest corner of the smooth surface over its centre."""
    light, ends = np.exp(smooth), (slice(0, _CORNER), slice(-_CORNER, None))
    corners = [light[a, b].mean() for a in ends for b in ends]
    return float(min(corners) / light[_CENTRE, _CENTRE].mean())


def _largest(mask: np.ndarray) -> np.ndarray:
    """Return the largest connected area of ``mask`` (an empty mask when there is none)."""
    labels, count = ndimage.label(mask)
    if count == 0:
        return mask
    return labels == int(np.argmax(np.bincount(labels.ravel())[1:])) + 1


def measure(grids: np.ndarray) -> tuple[dict, np.ndarray | None]:
    """Return the values of one group and channel, and its pattern when it was assessed.

    Parameters
    ----------
    grids
        The reduced images, ``(images, GRID, GRID)``, in the order of their paths. Under
        :data:`MIN_IMAGES` of them ``shadow`` is None: not judged.
    """
    few = len(grids) < MIN_IMAGES
    parts = [
        np.median(part.astype(np.float32), axis=0) for part in (grids, grids[::2], grids[1::2])
    ]
    whole = parts[0]
    low, high = np.quantile(whole, [0.01, 0.99])
    if min(part.min() for part in parts) <= 0:
        return {"status": NOT_ASSESSED, "reason": ZEROS}, None
    if high - low < FLAT_RANGE:
        return {"status": NOT_ASSESSED, "reason": NO_LIGHT}, None
    found = [_split(part) for part in parts]
    local = np.stack([rest for _, rest in found])
    apart = usual_spread(local[1] - local[2]) / 2
    edge = max(-float(np.log(1 - SHADOW_DEPTH)), NOISE_FACTOR * apart)
    dark, bright = _largest((local < -edge).all(axis=0)), _largest((local > edge).all(axis=0))
    if bright.mean() > FIXED_BRIGHT_AREA:
        return {"status": NOT_ASSESSED, "reason": SAME_SCENE}, None
    corners = [_corner(smooth) for smooth, _ in found]
    if few and corners[0] < LIGHT_CANNOT_TELL:
        return {"status": NOT_ASSESSED, "reason": SAME_SCENE}, None
    shadow = None if few else bool(dark.mean() >= SHADOW_AREA)
    values = {
        "status": ASSESSED,
        "darkest_corner": round(corners[0], 3),
        "uneven": max(corners) < (LIGHT_CORNER if few else CORNER_LIMIT),
        "shadow": shadow,
        "shadow_limit": round(1 - float(np.exp(-edge)), 3),
        "shadow_area": round(float(dark.mean()), 4) if shadow else None,
        "shadow_depth": round(1 - float(np.exp(local[0][dark].min())), 3) if shadow else None,
    }
    return values, whole / float(whole[_CENTRE, _CENTRE].mean())


def picture(pattern: np.ndarray) -> dict:
    """Return the pattern (over its centre) as a small PNG with its fixed grey range."""
    grey = (pattern - _PICTURE_LOW) / (_PICTURE_HIGH - _PICTURE_LOW)
    png = png_bytes(np.rint(np.clip(grey, 0, 1) * 255).astype(np.uint8))
    return {"low": _PICTURE_LOW, "high": _PICTURE_HIGH, "png": base64.b64encode(png).decode()}


def picture_corners(entry: Mapping) -> dict[str, float]:
    """Return the brightness of each corner over the centre, read back from an entry's picture.

    As :func:`_corner` measures it, on the smooth surface, but to the picture's grey steps: for
    naming the dark corners, never a value of the report. Empty without a picture.
    """
    if not (shown := entry.get("picture")):
        return {}
    png = base64.b64decode(shown["png"])
    at = png.index(b"IDAT")  # the one data chunk of :func:`.preview_render.png_bytes`
    rows = zlib.decompress(png[at + 4 : at + 4 + int.from_bytes(png[at - 4 : at], "big")])
    grey = np.frombuffer(rows, np.uint8).reshape(GRID, GRID + 1)[:, 1:] / 255
    light = np.exp(_split(shown["low"] + grey * (shown["high"] - shown["low"]))[0])
    centre, ends = light[_CENTRE, _CENTRE].mean(), (slice(0, _CORNER), slice(-_CORNER, None))
    return {
        f"{row} {column}": float(light[a, b].mean() / centre)
        for row, a in zip(("top", "bottom"), ends, strict=True)
        for column, b in zip(("left", "right"), ends, strict=True)
    }


def flagged(entry: Mapping) -> bool:
    """Return whether an entry of the report has something to tell the user."""
    return bool(entry.get("shadow") or entry.get("uneven"))


def illumination_data(
    images: Iterable[LightImage], *, colour: bool = False, earlier: Mapping | None = None
) -> dict:
    """Return the report's ``illumination``: every group and channel, assessed or why not.

    Parameters
    ----------
    images
        Every analysed image.
    colour
        The run's images are colour (RGB) images: brightfield, not assessed.
    earlier
        The ``illumination`` of the run whose rows this one reuses, or None. A group none of
        whose images was read again, and that has the same images, keeps its earlier entry.
    """
    groups: dict[tuple, list[LightImage]] = {}
    for image in sorted(images, key=lambda image: image.path):
        for channel in image.channels:
            key = (image.group, image.size, channel, image.volume)
            groups.setdefault(key, []).append(image)
    kept = _entries(earlier)
    entries, patterns, calm = [], {}, []
    for (group, size, channel, volume), members in groups.items():
        entry = {
            "repeat_group": group,
            "channel": channel,
            "size": list(size),
            "images": len(members),
            "images_sha256": _digest(members),
        }
        why = COLOUR if colour else VOLUME if volume else SMALL if min(size) < MIN_SIDE else None
        if why is None and len(members) < LIGHT_FEWEST:
            why = FEW
        if why is not None:
            entries.append({**entry, "status": NOT_ASSESSED, "reason": why})
            continue
        if any(image.light is None for image in members):
            same = kept.get(_key(entry)) if all(i.light is None for i in members) else None
            entries.append(same or {**entry, "status": NOT_ASSESSED, "reason": REUSED})
            continue
        grids = [image.light.get(channel) for image in members]
        grids = [grid for grid in grids if grid is not None]
        entry["images_used"] = len(grids)
        if len(grids) < (MIN_IMAGES if len(members) >= MIN_IMAGES else LIGHT_FEWEST):
            entries.append({**entry, "status": NOT_ASSESSED, "reason": NO_VALUES})
            continue
        values, pattern = measure(np.stack(grids))
        entries.append({**entry, **values})
        if flagged(values):
            patterns[_key(entry)] = pattern
        elif values["status"] == ASSESSED:
            calm.append((values["darkest_corner"], _key(entry), pattern))
    if not patterns and not any("picture" in entry for entry in entries):
        # Nothing found: the darkest corner is shown all the same.
        patterns = {key: pattern for _, key, pattern in sorted(calm, key=itemgetter(0))[:1]}
    return {
        "version": VERSION,
        "settings": settings(),
        "groups": _with_pictures(entries, patterns),
    }


def strength(entry: Mapping) -> tuple[bool, float, bool]:
    """Return the order of an assessed group: flagged, how much darker (0 to 1), and by a shadow.

    A shadow is compared with its surroundings, a corner with the centre. Only what is flagged
    counts; with nothing flagged, the darkest corner.
    """
    shadow = entry["shadow_depth"] if entry["shadow"] else 0.0
    corner = 1 - entry["darkest_corner"] if entry["uneven"] or not shadow else 0.0
    return flagged(entry), max(shadow, corner), shadow > corner


def _with_pictures(entries: list[dict], patterns: Mapping[tuple, np.ndarray]) -> list[dict]:
    """Give each repeat and image size one picture: of its most strongly marked channel."""
    best: dict[tuple, tuple] = {}
    for entry in entries:
        if (key := _key(entry)) in patterns:
            where = (entry["repeat_group"], *entry["size"])
            rank = (*strength(entry), 1 - entry["darkest_corner"])
            if where not in best or rank > best[where][0]:
                best[where] = (rank, key)
    shown = {key for _, key in best.values()}
    return [
        {**entry, "picture": picture(patterns[_key(entry)])} if _key(entry) in shown else entry
        for entry in entries
    ]


def _digest(members: Sequence[LightImage]) -> str:
    """Return a short digest of the group's image paths: the same images, the same digest."""
    text = "\n".join(image.path for image in members)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _key(entry: Mapping) -> tuple:
    return (
        entry["repeat_group"],
        entry["channel"],
        *entry["size"],
        entry["images"],
        entry["images_sha256"],
    )


def _entries(earlier: Mapping | None) -> dict[tuple, dict]:
    """Return an earlier run's entries by group, only those this version would give too."""
    if not isinstance(earlier, Mapping) or earlier.get("version") != VERSION:
        return {}
    if earlier.get("settings") != settings():
        return {}
    try:
        return {_key(e): dict(e) for e in earlier["groups"]}
    except (KeyError, TypeError):
        return {}


__all__ = [
    "ASSESSED",
    "FIELD",
    "LightImage",
    "NOT_ASSESSED",
    "TileMeans",
    "VERSION",
    "flagged",
    "illumination_data",
    "measure",
    "one_image",
    "picture_corners",
    "strength",
]
