"""Count the chunks of an OME-Zarr array that have no file (#739).

zarr reads a chunk with no file as the array's fill value, without an error. The format lets a
writer leave out a chunk that holds only the fill value (zarr 3 does by default), and an
interrupted copy or download loses chunks too: from the files alone the two look the same, so a
missing chunk is never refused. It is counted (owner decision, 16 December 2026):

- an **image** with missing chunks gets the warning ``missing_zarr_chunks`` in ``check`` and
  ``run`` (:func:`chunk_warnings`); the run goes on, and the missing chunks are read as the fill
  value. With pyramid levels (owner decision, 17 December 2026), only the chunks whose region the
  next level stores data for (a stored chunk or shard there, smaller than the whole array or,
  with level 0 in shards, than the level-0 shard) are warned about, as chunks that may be lost;
  the others, for which the next level gives no sign of data, were probably left out as empty and
  get a
  line in the report (:func:`left_out`), as a mask does;
- a **mask** (a label image) with missing chunks gets a line in the report
  (:attr:`.masks.MaskInventory.missing_chunks`, ``discovery_report.json``, ``report.html`` and
  the run's summary).

The count lists the array's folder (names only: no file is opened) and compares the names with
the chunk grid. In a sharded array (Zarr format 3) only shard files are compared: a shard with no
file counts each of its chunks inside the array as missing, and a shard that is there counts all
of them as stored. A chunk the shard's own index leaves out is the writer's choice (a copy loses
whole files, not parts of one), so neither the index nor a chunk is read. A store that is not a
folder (a remote store) is not counted. A damaged file is not counted here: the readers refuse it
when they read it (:mod:`.zarr_damage`, #740).
"""

from __future__ import annotations

import itertools
import logging
import math
import os
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .axes import AxisMapping, AxisReview
from .chunk_counts import MissingChunks, are, read_as
from .validation import ValidationIssue, plural, warning
from .zarr_damage import array_folder, chunk_key
from .zarr_input import (
    NgffError,
    ZarrUnavailableError,
    is_zarr_store,
    ngff_level,
    open_ngff_labels,
)

logger = logging.getLogger(__name__)

CODE = "missing_zarr_chunks"
ACTION_LOST = (
    "If the image was copied or downloaded, compare its number of files and bytes with the "
    "original's, and copy it again if they differ."
)
ACTION = (
    "Nothing to do if its writer left out empty regions (most writers do). If the image was "
    "copied or downloaded, compare its number of files and bytes with the original's, and copy "
    "it again if they differ."
)


@dataclass(frozen=True)
class ChunkCount:
    """How many chunks of an array have no file, of how many, and what zarr reads instead."""

    missing: int
    total: int
    fill_value: int | float | str | None


def count_missing(array: object) -> ChunkCount | None:
    """Return how many chunks of a zarr array (zarr 2 or 3) have no file; None if not a folder.

    Every file in the array's folder whose name is a chunk key of the grid (or, sharded, a shard
    key) counts as present; other files are left out. An array is sharded as zarr's
    ``Array.shards`` says: when its sharding codec is its only codec. With a codec after it
    (which encodes each shard file whole) a shard file counts as one chunk. A shard file that is
    there counts all its chunks inside the array as stored, whatever its index says.
    """
    layout = _layout(array)
    if layout is None:
        return None
    missing = layout.total - sum(layout.inside(unit) for unit in layout.present)
    return ChunkCount(missing, layout.total, _plain(getattr(array, "fill_value", None)))


@dataclass(frozen=True)
class ImageChunks:
    """An OME-Zarr image with chunks that are not stored, at level 0.

    ``lost`` is how many of them may be lost (the next level stores data there); None without one.
    """

    path: str
    count: ChunkCount
    lost: int | None = None

    @property
    def warned(self) -> int:
        """The chunks the warning counts: those that may be lost, or all without a pyramid."""
        return self.count.missing if self.lost is None else self.lost

    @property
    def left_out(self) -> MissingChunks | None:
        """The chunks probably left out as empty, for the report; None when there are none."""
        if self.lost is None or self.count.missing == self.lost:
            return None
        count = self.count
        return MissingChunks(self.path, count.missing - self.lost, count.total, count.fill_value)


def image_chunks(
    experiment_root: str | os.PathLike, review: AxisReview | Mapping[str, AxisMapping]
) -> tuple[ImageChunks, ...]:
    """Return the OME-Zarr images read (``review``'s) with chunks that are not stored, sorted.

    An image that cannot be opened is left to the checks that read it.
    """
    mappings = review.file_mappings if isinstance(review, AxisReview) else review
    root = Path(experiment_root)
    found = (_image_count(root / rel, rel) for rel in sorted(mappings))
    return tuple(image for image in found if image is not None)


def chunk_warnings(images: Iterable[ImageChunks]) -> list[ValidationIssue]:
    """Return one ``missing_zarr_chunks`` warning per image with chunks it warns about."""
    return [_image_warning(image) for image in images if image.warned]


def left_out(images: Iterable[ImageChunks]) -> tuple[MissingChunks, ...]:
    """Return the images' chunks probably left out as empty (pyramid rule), for the report."""
    return tuple(image.left_out for image in images if image.left_out is not None)


def check_missing_chunks(
    experiment_root: str | os.PathLike, review: AxisReview | Mapping[str, AxisMapping]
) -> list[ValidationIssue]:
    """Return the warnings, ``missing_zarr_chunks``, of :func:`image_chunks`."""
    return chunk_warnings(image_chunks(experiment_root, review))


def label_counts(root: Path, paths: Iterable[str]) -> Iterator[tuple[str, ChunkCount]]:
    """Yield each label image (``<image>/labels/<name>``) with missing chunks, and its count.

    A label image that cannot be opened is left to the checks that read it.
    """
    for path in paths:
        image, name = path.rsplit("/labels/", 1)
        try:
            count = count_missing(open_ngff_labels(root / image, name).array)
        except (NgffError, ZarrUnavailableError, OSError, ValueError):
            logger.debug("Cannot count the chunks of %s", path, exc_info=True)
            continue
        if count is not None and count.missing:
            yield path, count


def _image_count(path: Path, rel: str) -> ImageChunks | None:
    """Return an OME-Zarr image's count, if it has chunks not stored; None for a TIFF image."""
    if not is_zarr_store(path):
        return None
    try:
        level0 = ngff_level(path, 0)
        count = count_missing(level0)
        if count is None or not count.missing:
            return None
    except (NgffError, ZarrUnavailableError, OSError, ValueError):
        logger.debug("Cannot count the chunks of %s", path, exc_info=True)
        return None
    try:
        lost = _lost(level0, ngff_level(path, 1))
    except (NgffError, OSError, ValueError):  # the count stands: every chunk is in the warning
        logger.warning("Cannot compare %s with its next pyramid level", rel, exc_info=True)
        lost = None
    return ImageChunks(rel, count, lost)


def _image_warning(image: ImageChunks) -> ValidationIssue:
    """Return the warning of one image with missing chunks."""
    count, n = image.count, image.warned
    share = f"{100 * n / count.total:.3g}%"
    said = f"{n:,} of {plural(count.total, 'chunk')} {are(n)} not stored ({share})"
    if image.lost is None:
        why = (
            "Writers usually leave out empty regions; an interrupted copy or download also loses "
            "chunks, and the files do not tell which."
        )
    else:
        said += " where the next pyramid level stores data"
        why = (
            "Writers usually leave out empty regions, also next to data, but these may be lost: "
            "an interrupted copy or download loses chunks."
        )
    return warning(
        CODE,
        f"The OME-Zarr image {image.path}: {said}; zarr reads them as "
        f"{read_as(count.fill_value)}, and the run counts those pixels so in the histograms and "
        f"the image QC. {why}",
        [image.path],
        ACTION if image.lost is None else ACTION_LOST,
    )


def _lost(level0: object, level1: object | None) -> int | None:
    """Return how many level-0 chunks not stored may be lost; None without a next level.

    A chunk may be lost when the next level stores a chunk (or shard) file that covers part of
    its region, by the ratio of the two levels' shapes. A file is no evidence when it covers the
    whole array, or, with level 0 in shards, the whole level-0 shard: its data may come from
    elsewhere in that region. Raises ``ValueError`` when the levels do not have the same axes.
    """
    zero = _layout(level0)
    one = None if level1 is None else _layout(level1)
    if zero is None or one is None:
        return None
    if len(one.shape) != len(zero.shape):
        raise ValueError(f"level 1 has {len(one.shape)} axes, level 0 {len(zero.shape)}")
    ratio = [a / b for a, b in zip(zero.shape, one.shape, strict=True)]
    if all(-(-s // u) == 1 for s, u in zip(one.shape, one.units, strict=True)):
        return 0  # one file holds the whole level: no evidence about any region
    sharded = zero.units != zero.chunks
    lost = 0
    for place in itertools.product(*(range(n) for n in zero.chunk_grid)):
        unit = zero.unit_of(place)
        if unit in zero.present:
            continue
        spans = []
        for p, c, size, f, width, end in zip(
            place, zero.chunks, zero.shape, ratio, one.units, one.shape, strict=True
        ):
            low = min(int(p * c / f), end - 1)
            high = max(low + 1, min(math.ceil(min((p + 1) * c, size) / f), end))
            spans.append(range(low // width, (high - 1) // width + 1))
        covers = (q for q in itertools.product(*spans) if q in one.present)
        lost += any(not (sharded and _holds(zero, unit, one, q, ratio)) for q in covers)
    return lost


def _holds(zero: _Layout, unit: tuple, one: _Layout, cover: tuple, ratio: list) -> bool:
    """Return whether level 1's file at ``cover`` covers the whole level-0 shard at ``unit``."""
    for u, w0, s0, q, w1, s1, f in zip(
        unit, zero.units, zero.shape, cover, one.units, one.shape, ratio, strict=True
    ):
        low, high = u * w0, min((u + 1) * w0, s0)
        if q * w1 * f > low or min((q + 1) * w1, s1) * f < high:
            return False
    return True


@dataclass(frozen=True)
class _Layout:
    """An array's shape, chunks and units (shards, or chunks), and the units stored."""

    shape: tuple[int, ...]
    chunks: tuple[int, ...]
    units: tuple[int, ...]
    present: frozenset[tuple[int, ...]]

    @property
    def chunk_grid(self) -> tuple[int, ...]:
        """The number of chunks along each axis."""
        return tuple(-(-s // c) for s, c in zip(self.shape, self.chunks, strict=True))

    @property
    def total(self) -> int:
        """The number of chunks of the array."""
        return math.prod(self.chunk_grid)

    def unit_of(self, place: tuple[int, ...]) -> tuple[int, ...]:
        """Return the place of the unit (shard, or chunk) that holds the chunk at ``place``."""
        return tuple(p // (u // c) for p, u, c in zip(place, self.units, self.chunks, strict=True))

    def inside(self, unit: tuple[int, ...]) -> int:
        """Return how many chunks of the unit at ``unit`` lie inside the array."""
        return math.prod(
            min(u // c, n - p * (u // c))
            for p, u, c, n in zip(unit, self.units, self.chunks, self.chunk_grid, strict=True)
        )


def _layout(array: object) -> _Layout | None:
    """Return an array's layout, its stored units from the folder's listing; None if no folder.

    An array is sharded as zarr's ``Array.shards`` says: when its sharding codec is its only
    codec. A shard file that is there counts all its chunks inside the array as stored.
    """
    folder = array_folder(array)
    shape = tuple(int(n) for n in array.shape)
    if folder is None or not shape:
        return None
    chunks = tuple(int(n) for n in array.chunks)
    shards = getattr(array, "shards", None)
    units = tuple(int(n) for n in shards) if shards else chunks
    grid = tuple(-(-size // unit) for size, unit in zip(shape, units, strict=True))
    first = chunk_key(array, (0,) * len(shape))
    places = (_place(relative, first, grid) for relative in _names(folder))
    present = frozenset(place for place in places if place is not None)
    return _Layout(shape, chunks, units, present)


def _names(folder: Path) -> Iterator[str]:
    """Yield the path of every file under ``folder``, relative to it with ``/``, unsorted.

    Links are followed, as zarr follows them; a folder reached twice (a loop of links) is listed
    once. A folder that cannot be listed raises.
    """
    pending, seen = [""], set()
    while pending:
        relative = pending.pop()
        real = os.path.realpath(folder / relative)
        if real in seen:
            continue
        seen.add(real)
        with os.scandir(folder / relative) as entries:
            for entry in entries:
                name = f"{relative}/{entry.name}" if relative else entry.name
                if entry.is_dir():
                    pending.append(name)
                elif entry.is_file():
                    yield name


def _place(relative: str, first: str, grid: tuple[int, ...]) -> tuple[int, ...] | None:
    """Return the place in ``grid`` a file name is the key of, or None if it is no key.

    ``first`` is the key of place 0 (``"0.0"``, ``"0/0"``, ``"c/0/0"`` or ``"c.0.0"``): it gives
    the prefix and the separator. Only the key zarr writes counts (``"01"`` is not ``"1"``).
    """
    prefix = first[:2] if first.startswith("c") else ""
    separator = first[len(prefix) + 1] if len(grid) > 1 else "/"
    if not relative.startswith(prefix):
        return None
    parts = relative[len(prefix) :].split(separator)
    if len(parts) != len(grid) or not all(p.isdigit() and str(int(p)) == p for p in parts):
        return None
    place = tuple(int(p) for p in parts)
    return place if all(i < n for i, n in zip(place, grid, strict=True)) else None


def _plain(value: object) -> int | float | str | None:
    """Return a fill value as a plain number (or text) for messages and JSON."""
    if isinstance(value, np.generic):
        value = value.item()
    if value is None or isinstance(value, bool | int | float | str):
        return value
    return str(value)


__all__ = [
    "CODE",
    "ChunkCount",
    "ImageChunks",
    "check_missing_chunks",
    "chunk_warnings",
    "count_missing",
    "image_chunks",
    "label_counts",
    "left_out",
]
