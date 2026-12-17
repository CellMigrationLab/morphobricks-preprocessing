"""Count the chunks of an OME-Zarr array that have no file (#739).

zarr reads a chunk with no file as the array's fill value, without an error. The format lets a
writer leave out a chunk that holds only the fill value (zarr 3 does by default), and an
interrupted copy or download loses chunks too: from the files alone the two look the same, so a
missing chunk is never refused. It is counted (owner decision, 16 December 2026):

- an **image** with missing chunks gets the warning ``missing_zarr_chunks`` in ``check`` and
  ``run`` (:func:`check_missing_chunks`); the run goes on, and the missing chunks are read as
  the fill value;
- a **mask** (a label image) with missing chunks gets a line in the report
  (:attr:`.masks.MaskInventory.missing_chunks`, ``discovery_report.json``, ``report.html`` and
  the run's summary).

The count lists the array's folder (names only: no chunk is opened) and compares the names with
the chunk grid. In a sharded array (Zarr format 3) a chunk is missing when its shard has no file
or the shard's index marks it empty; only the index of each shard is read (16 bytes per chunk,
at one end of the file), never a chunk. A damaged file is not counted here: the readers refuse
it when they read it (:mod:`.zarr_damage`, #740), and a shard too short to hold its index counts
as present for the same reason.
"""

from __future__ import annotations

import logging
import math
import os
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .axes import AxisMapping, AxisReview
from .validation import ValidationIssue, plural, warning
from .zarr_damage import array_folder, chunk_key
from .zarr_input import (
    NgffError,
    ZarrUnavailableError,
    is_zarr_store,
    open_ngff,
    open_ngff_labels,
)

logger = logging.getLogger(__name__)

CODE = "missing_zarr_chunks"
EMPTY = 2**64 - 1
"""The offset and length a shard index gives a chunk that is not stored."""
ACTION = (
    "If the image was copied or downloaded, compare its number of files and bytes with the "
    "original's, and copy it again if they differ. If its writer left out chunks that hold only "
    "the fill value, nothing is lost."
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
    (which encodes each shard file whole) a shard file counts as one chunk.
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
    present = 0
    for relative in _names(folder):
        place = _place(relative, first, grid)
        if place is None:
            continue
        present += _stored(array, folder / relative, place) if shards else 1
    total = math.prod(-(-size // unit) for size, unit in zip(shape, chunks, strict=True))
    return ChunkCount(total - present, total, _plain(getattr(array, "fill_value", None)))


def check_missing_chunks(
    experiment_root: str | os.PathLike, review: AxisReview | Mapping[str, AxisMapping]
) -> list[ValidationIssue]:
    """Warn, ``missing_zarr_chunks``, about each OME-Zarr image with chunks that have no file.

    Parameters
    ----------
    experiment_root
        The experiment folder.
    review
        The axis review, or its per-file mappings keyed by relative path: the images read.

    Returns
    -------
    list of ValidationIssue
        One warning per image with missing chunks, naming how many. An image that cannot be
        opened is left to the checks that read it.
    """
    mappings = review.file_mappings if isinstance(review, AxisReview) else review
    root = Path(experiment_root)
    found = []
    for rel in sorted(mappings):
        count = _image_count(root / rel)
        if count is not None and count.missing:
            found.append(_image_warning(rel, count))
    return found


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


def chunks_text(count: ChunkCount) -> str:
    """Return e.g. ``"2 of 16 chunks have no file"``."""
    have = "has" if count.missing == 1 else "have"
    return f"{count.missing:,} of {plural(count.total, 'chunk')} {have} no file"


def _image_count(path: Path) -> ChunkCount | None:
    """Return the count of an OME-Zarr image's level 0, or None for a TIFF or one not opened."""
    if not is_zarr_store(path):
        return None
    try:
        return count_missing(open_ngff(path).array)
    except (NgffError, ZarrUnavailableError, OSError, ValueError):
        logger.debug("Cannot count the chunks of %s", path, exc_info=True)
        return None


def _image_warning(rel: str, count: ChunkCount) -> ValidationIssue:
    """Return the warning of one image with missing chunks."""
    share = 100 * count.missing / count.total
    fill = count.fill_value
    return warning(
        CODE,
        f"The OME-Zarr image {rel}: {chunks_text(count)} ({share:.3g}%). The run goes on: zarr "
        f"reads each missing chunk as the array's fill value ({fill}), so those pixels count as "
        f"{fill} in the histograms and the image QC. A writer may leave out a chunk that holds "
        "only the fill value; an interrupted copy or download also loses chunks, and the files "
        "do not tell which.",
        [rel],
        ACTION,
    )


def _names(folder: Path) -> Iterator[str]:
    """Yield the path of every file under ``folder``, relative to it with ``/``, unsorted.

    Links are followed, as zarr follows them. A folder that cannot be listed raises.
    """
    pending = [""]
    while pending:
        relative = pending.pop()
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


def _stored(array: object, path: Path, place: tuple[int, ...]) -> int:
    """Return how many chunks of the shard at ``place``, inside the array, its index stores.

    A shard whose index cannot be read (too short, or index codecs other than ``bytes`` and
    ``crc32c``) counts all its chunks as stored: a damaged shard is refused when it is read.
    """
    shape, chunks = array.shape, array.chunks
    per = tuple(s // c for s, c in zip(array.shards, chunks, strict=True))
    inside = tuple(
        slice(0, min(n, -(-size // c) - p * n))
        for n, size, c, p in zip(per, shape, chunks, place, strict=True)
    )
    whole = math.prod(s.stop for s in inside)
    index = _shard_index(array, path, per)
    if index is None:
        return whole
    return int(np.count_nonzero(index[inside][..., 0] != EMPTY))


def _shard_index(array: object, path: Path, per: tuple[int, ...]) -> np.ndarray | None:
    """Return a shard's index, ``per + (2,)`` offsets and lengths, or None if it is not read.

    The byte order of the index is not needed: only the value with every bit set (an empty
    chunk) is looked for, the same in either order.
    """
    sharding = array.metadata.codecs[0]
    names = [type(codec).__name__ for codec in sharding.index_codecs]
    if names not in (["BytesCodec"], ["BytesCodec", "Crc32cCodec"]):
        return None
    size = 16 * math.prod(per)
    stored = size + 4 * (len(names) - 1)
    with path.open("rb") as opened:
        length = os.fstat(opened.fileno()).st_size
        if length < stored:
            return None
        at_start = _name(sharding.index_location) == "start"
        opened.seek(0 if at_start else length - stored)
        raw = opened.read(size)
    return np.frombuffer(raw, dtype=np.uint64).reshape((*per, 2))


def _name(setting: object) -> str:
    """Return a codec setting as text: zarr gives an enum (3.1) or the text itself (later)."""
    return str(getattr(setting, "value", setting))


def _plain(value: object) -> int | float | str | None:
    """Return a fill value as a plain number (or text) for messages and JSON."""
    if isinstance(value, np.generic):
        value = value.item()
    if value is None or isinstance(value, bool | int | float | str):
        return value
    return str(value)


__all__ = ["CODE", "ChunkCount", "check_missing_chunks", "count_missing", "label_counts"]
