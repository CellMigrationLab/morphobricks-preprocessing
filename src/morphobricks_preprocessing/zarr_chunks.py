"""Write the pixels of an OME-Zarr array, compressed chunk by chunk, as they are read.

The one pixel writer of :mod:`.ome_zarr_copy`, for its two forms:

- **Zarr 2** (OME-NGFF 0.4, the copies of ``convert``): one file per chunk;
- **Zarr 3 in shards** (OME-NGFF 0.5, the image bank): the chunks of a whole image side by side in
  one file (``sharding_indexed``), so that a small window is read from a small chunk and an image
  is still one file. A plane over :data:`SHARD_CHUNKS` chunks high or wide has several shards.

The compression is lossless: Blosc's zstd after a bit shuffle, which the microscopy images measured
took 0.94 times the size of their LZW TIFF files. The chunks fit the image (:func:`fitted`), so an
image of 1080 pixels is not stored as 2048. A chunk is compressed once all its pixels have arrived;
the same copy is the same bytes. Without the ``zarr`` extra a Zarr 2 chunk is stored as it is
(:func:`encoder`). A chunk of zeros is written like any other, so a file that is
missing is a file that was lost.
"""

from __future__ import annotations

import functools
import itertools
import math
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

BLOSC = {"cname": "zstd", "clevel": 3, "blocksize": 0}
"""The Blosc options that Zarr 2 and Zarr 3 name alike; the shuffle is a bit shuffle."""
BIT_SHUFFLE = 2
SHARD_CHUNKS = 16
"""The most chunks of a shard along Y and along X."""
_NOT_WRITTEN = 2**64 - 1


def fitted(length: int, side: int) -> int:
    """Return the chunk length nearest to ``side`` that divides ``length`` without a small rest."""
    return math.ceil(length / max(1, round(length / side)))


def encoder() -> Callable[[np.ndarray], bytes] | None:
    """Return the compression of a chunk, or None without the ``zarr`` extra, which brings it."""
    try:
        from numcodecs import Blosc
    except ImportError:
        return None
    return Blosc(shuffle=BIT_SHUFFLE, **BLOSC).encode


class _Files:
    """Zarr 2: each chunk in a file of its own."""

    def __init__(self, array: Path) -> None:
        self.array = array

    def add(self, place: tuple[int, ...], data: bytes) -> None:
        path = self.array.joinpath(*map(str, place))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def close(self) -> None:
        """Nothing is left to write."""


class _Shards:
    """Zarr 3: chunks one after another in the file of their shard, then the shard's index."""

    def __init__(self, array: Path, per_shard: tuple[int, ...]) -> None:
        self.array, self.per_shard = array / "c", per_shard
        self.indexes: dict[Path, np.ndarray] = {}
        self.sizes: dict[Path, int] = {}

    def add(self, place: tuple[int, ...], data: bytes) -> None:
        shard, inside = zip(*map(divmod, place, self.per_shard), strict=True)
        path = self.array.joinpath(*map(str, shard))
        if path not in self.indexes:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.indexes[path] = np.full((*self.per_shard, 2), _NOT_WRITTEN, "<u8")
            self.sizes[path] = 0
        self.indexes[path][inside] = self.sizes[path], len(data)
        self.sizes[path] += len(data)
        with open(path, "ab") as file:
            file.write(data)

    def close(self) -> None:
        for path, index in self.indexes.items():
            data = index.tobytes()
            with open(path, "ab") as file:
                file.write(data + crc32c(data).to_bytes(4, "little"))


@functools.cache
def _crc_table() -> tuple[int, ...]:
    table = []
    for value in range(256):
        for _ in range(8):
            value = value >> 1 ^ (0x82F63B78 if value & 1 else 0)
        table.append(value)
    return tuple(table)


def crc32c(data: bytes) -> int:
    """Return the CRC-32C checksum that ends a shard's index (Python's own is another one)."""
    table, found = _crc_table(), 0xFFFFFFFF
    for byte in data:
        found = table[(found ^ byte) & 255] ^ found >> 8
    return found ^ 0xFFFFFFFF


class ArrayWriter:
    """The pixels of one array, given plane by plane, each in blocks in any order."""

    def __init__(
        self,
        array: Path,
        shape: tuple[int, ...],
        chunks: tuple[int, ...],
        dtype: np.dtype,
        per_shard: tuple[int, ...] | None = None,
    ) -> None:
        self.plane_shape, self.chunks, self.dtype = shape[-2:], chunks[-2:], dtype
        self.sink = _Files(array) if per_shard is None else _Shards(array, per_shard)
        self.encode = encoder() or np.ndarray.tobytes

    def close(self) -> None:
        """Finish the files; the array is not whole before."""
        self.sink.close()

    @contextmanager
    def plane(self, position: tuple[int, ...]) -> Iterator[PlaneWriter]:
        """Give the writer of the plane at ``position`` along the axes before Y and X."""
        writer = PlaneWriter(self, position)
        yield writer
        if writer.waiting:
            raise ValueError("a plane was given without all its pixels")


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
        """Put ``part`` in its chunk; compress and write the chunk once it is complete."""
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
        array.sink.add((*self.position, *place), array.encode(np.ascontiguousarray(part)))


__all__ = [
    "BIT_SHUFFLE",
    "BLOSC",
    "SHARD_CHUNKS",
    "ArrayWriter",
    "PlaneWriter",
    "crc32c",
    "encoder",
    "fitted",
]
