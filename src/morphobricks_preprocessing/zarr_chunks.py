"""Write the pixels of an OME-Zarr array as they are read, compressed chunk by chunk.

The pixel writer of :mod:`.ome_zarr_copy`. The array is Zarr 3 in shards (``sharding_indexed``):
the chunks of a whole image lie side by side in one file, so a small window is read from a small
chunk and an image is still one file. A plane over :data:`SHARD_CHUNKS` chunks high or wide has
several shards.

The compression is lossless: Zstandard alone, which readers such as Fiji open without an extra
library. The chunks fit the image (:func:`fitted`), so an image of 1080 pixels is not stored as
1280. A chunk is compressed once all its pixels have arrived; the same copy is the same bytes. A
chunk of zeros is written like any other, so a file that is missing is a file that was lost.
Needs ``numcodecs``, which zarr brings.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

ZSTD_LEVEL = 3
CHUNK_SIDE = 512
"""About the side of a chunk along Y and X, one plane deep. Smaller ones make whole planes slow to
read, larger ones do not make small windows faster (measured)."""
SHARD_CHUNKS = 8
"""The most chunks of a shard along Y and along X."""
_NOT_WRITTEN = 2**64 - 1


def fitted(length: int, side: int = CHUNK_SIDE) -> int:
    """Return the chunk length nearest to ``side`` that divides ``length`` without a small rest."""
    return math.ceil(length / max(1, round(length / side)))


def chunk_grid(shape: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Return the chunks of an array, one plane deep, and how many of them a shard has."""
    *leading, rows, cols = shape
    chunks = (*(1 for _ in leading), fitted(rows), fitted(cols))
    across = (
        min(math.ceil(n / side), SHARD_CHUNKS)
        for n, side in zip((rows, cols), chunks[-2:], strict=True)
    )
    return chunks, (*leading, *across)


def last_shard(shape: tuple[int, ...]) -> tuple[str, ...]:
    """Return the path of the last shard of an array, in the folder of the array."""
    sides = (n * side for n, side in zip(*chunk_grid(shape), strict=True))
    return ("c", *(str((n - 1) // side) for n, side in zip(shape, sides, strict=True)))


class ArrayWriter:
    """The pixels of one array, given plane by plane, each in blocks in any order.

    Parameters
    ----------
    array
        The folder of the array.
    shape
        Its shape, Y and X last.
    dtype
        Its pixel type as stored.
    """

    def __init__(self, array: Path, shape: tuple[int, ...], dtype: np.dtype) -> None:
        from numcodecs import Zstd

        chunks, self.per_shard = chunk_grid(shape)
        self.plane_shape, self.chunks, self.dtype = shape[-2:], chunks[-2:], dtype
        self.folder, self.encode = array / "c", Zstd(level=ZSTD_LEVEL).encode
        self.indexes: dict[Path, np.ndarray] = {}
        self.sizes: dict[Path, int] = {}

    @contextmanager
    def plane(self, position: tuple[int, ...]) -> Iterator[PlaneWriter]:
        """Give the writer of the plane at ``position`` along the axes before Y and X."""
        writer = PlaneWriter(self, position)
        yield writer
        if writer.waiting:
            raise ValueError("a plane was given without all its pixels")

    def add(self, place: tuple[int, ...], pixels: np.ndarray) -> None:
        """Compress one whole chunk and write it after the others of its shard."""
        data = self.encode(np.ascontiguousarray(pixels))
        shard, inside = zip(*map(divmod, place, self.per_shard), strict=True)
        path = self.folder.joinpath(*map(str, shard))
        if path not in self.indexes:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.indexes[path] = np.full((*self.per_shard, 2), _NOT_WRITTEN, "<u8")
            self.sizes[path] = 0
        self.indexes[path][inside] = self.sizes[path], len(data)
        self.sizes[path] += len(data)
        with open(path, "ab") as file:
            file.write(data)

    def close(self) -> None:
        """Write the index of each shard; the array is not whole before."""
        from numcodecs import CRC32C  # adds its checksum at the end

        for path, index in self.indexes.items():
            with open(path, "ab") as file:
                file.write(CRC32C().encode(index.tobytes()))


class PlaneWriter:
    """One plane: holds only the chunks that still wait for pixels."""

    def __init__(self, array: ArrayWriter, position: tuple[int, ...]) -> None:
        self.array, self.position = array, position
        self.waiting: dict[tuple[int, int], list] = {}

    def write(self, y: int, x: int, pixels: np.ndarray) -> None:
        """Take the block whose first pixel is at row ``y`` and column ``x``."""
        height, width = self.array.chunks
        rows = range(y // height, math.ceil((y + pixels.shape[0]) / height))
        columns = range(x // width, math.ceil((x + pixels.shape[1]) / width))
        for row, column in itertools.product(rows, columns):
            top, left = row * height, column * width
            part = pixels[max(top - y, 0) : top + height - y, max(left - x, 0) : left + width - x]
            self._take((row, column), max(y - top, 0), max(x - left, 0), part)

    def _take(self, place: tuple[int, int], y: int, x: int, part: np.ndarray) -> None:
        """Put ``part`` in its chunk; write the chunk once it is complete."""
        array = self.array
        if part.shape != array.chunks:
            sides = zip(array.plane_shape, place, array.chunks, strict=True)
            wanted = math.prod(min(size - i * side, side) for size, i, side in sides)
            # Outside the image an edge chunk holds zeros, the fill value.
            chunk, got = self.waiting.pop(place, None) or (np.zeros(array.chunks, array.dtype), 0)
            chunk[y : y + part.shape[0], x : x + part.shape[1]] = part
            if got + part.size < wanted:
                self.waiting[place] = [chunk, got + part.size]
                return
            part = chunk
        array.add((*self.position, *place), part)


__all__ = ["CHUNK_SIDE", "ZSTD_LEVEL", "ArrayWriter", "PlaneWriter", "chunk_grid", "last_shard"]
