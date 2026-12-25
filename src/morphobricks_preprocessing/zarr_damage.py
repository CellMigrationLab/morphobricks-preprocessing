"""What to say of an OME-Zarr store that zarr cannot read, and of a damaged part of it (#735).

zarr and its codecs raise errors of many types, whose texts change with their versions and name
no file ("error during blosc decompression: -1"). The readers name the image or the mask and add
these texts, as they do for TIFF files. A chunk or shard with no file is not damage here: the
format lets a writer leave out one that holds only the fill value; :mod:`.zarr_missing` counts
them (#739).
"""

from __future__ import annotations

import itertools
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from .plane_errors import not_the_file

BLOSC_HEADER = 16
"""Bytes of a blosc buffer's header; the last four give the buffer's length, header included."""
COPY_AGAIN = "it may be damaged or incomplete: copy it again from the original"


class ZarrReadError(ValueError):
    """Pixels of a Zarr array that cannot be read; the caller names the image or mask."""


def metadata_problem(problem: str, exc: Exception) -> str:
    """Return what to say of metadata zarr could not read: ``problem``, why, and what to do."""
    said = f"{problem} ({type(exc).__name__}: {str(exc).rstrip('.')})"
    if not_the_file(exc):
        return said
    return f"{said}; {COPY_AGAIN}"


def _store_damaged(path: Path, error: BaseException) -> bool:
    """Return whether an OME-Zarr folder that did not open is damaged.

    zarr's versions say "not found" with different errors, for a folder that is gone and for one
    without a metadata file it needs. So the disk is asked first: a folder that is gone, empty or
    not reachable is not damaged. Only then is missing metadata a copy that stopped.
    """
    try:
        inside = {entry: entry.stat() for entry in path.iterdir()}
        for entry, found in inside.items():
            if stat.S_ISDIR(found.st_mode):
                next(entry.iterdir(), None)
    except OSError:
        return False
    cause: BaseException | None = error
    while cause is not None and not isinstance(cause, FileNotFoundError):
        cause = cause.__cause__
    return bool(inside) and (cause is not None or not not_the_file(error))


@contextmanager
def reading_pixels(array: object, selection: tuple) -> Iterator[None]:
    """Turn what a read of ``selection`` raises into one error that says what to do.

    A read the system refused is not called damage, and running out of memory stays as it is.
    Only a selection of whole numbers and slices of step 1, inside the array, is read this
    way: any other is read as zarr reads it, so that an error in it is not called damage.

    Raises
    ------
    ZarrReadError
        With the codec's own text, and that the file is damaged or incomplete.
    """
    if not _plain(array, selection):
        yield
        return
    try:
        _refuse_cut_files(array, selection)
        yield
    except MemoryError:
        raise
    except Exception as exc:  # decoding errors come from many codecs and stores
        said = str(exc).rstrip(".") or type(exc).__name__
        if not_the_file(exc):
            raise ZarrReadError(said) from exc
        raise ZarrReadError(
            f"{said}. It is damaged or incomplete: copy it again from the original"
        ) from exc


def _plain(array: object, selection: tuple) -> bool:
    """Return whether ``selection`` holds only whole numbers and slices of step 1, inside."""
    shape = getattr(array, "shape", None)
    if not isinstance(selection, tuple) or shape is None or len(selection) != len(shape):
        return not selection  # the tests' empty selection on no array
    for chosen, size in zip(selection, shape, strict=True):
        if isinstance(chosen, slice):
            if chosen.step not in (None, 1):
                return False
        elif not isinstance(chosen, int | np.integer) or not 0 <= chosen < size:
            return False
    return True


def _refuse_cut_files(array: object, selection: tuple) -> None:
    """Refuse a selection that needs a damaged file which zarr may read without an error.

    Two kinds, looked for in the files the selection crosses, when the store is a folder:

    - a **blosc chunk cut short**: numcodecs does not give blosc the chunk's length, so blosc reads
      past its end, and whether that fails depends on what the memory holds there. A chunk blosc
      could not compress (noise) never failed: its missing pixels were whatever was in memory.
      The chunk's own header says how many bytes it has. A header that is not one blosc writes
      is left to blosc, which refuses it;
    - an **empty shard file**: some zarr versions (3.1.6) read it as if it were absent, so as the
      fill value. A shard always holds its index;
    - an **empty chunk file**, with zarr 2: it gives an empty gzip chunk the pixels of whatever
      was in memory, with no error. A chunk always holds at least one byte.

    Each file is opened once, for its size and its first 16 bytes. A chunk or shard with no file
    is left to zarr, and every other damage to the codecs.

    Raises
    ------
    ValueError
        Naming the chunk or shard by its key in the store.
    """
    sharded = getattr(array, "shards", None) is not None
    blosc = not sharded and _ends_in_blosc(array)
    if not (sharded or blosc or hasattr(array, "_chunk_key")):
        return
    for key, file in _files(array, selection):
        try:
            with file.open("rb") as opened:
                size = os.fstat(opened.fileno()).st_size
                header = opened.read(BLOSC_HEADER) if blosc else b""
        except FileNotFoundError:
            continue
        whole = _blosc_length(header) if blosc else 1
        if whole is not None and size < whole:
            name = f"{'shard' if sharded else 'chunk'} {key}"
            raise ValueError(f"the file of its {name} is cut short: {size} of {whole} bytes")


def _blosc_length(header: bytes) -> int | None:
    """Return the length a blosc header gives its buffer, or None if it is not one blosc writes.

    Bytes 0 to 3: format version (1 to 5), codec version, flags, type size; then 4 bytes each:
    the length decoded, the block size and the length stored, header included. A header cut
    short is a buffer cut short.
    """
    if len(header) < BLOSC_HEADER:
        return BLOSC_HEADER
    version, typesize = header[0], header[3]
    decoded, block, stored = (int.from_bytes(header[i : i + 4], "little") for i in (4, 8, 12))
    valid = 1 <= version <= 5 and typesize >= 1 and 0 < block
    if not valid or not BLOSC_HEADER <= stored <= decoded + BLOSC_HEADER:
        return None
    return stored


def _ends_in_blosc(array: object) -> bool:
    """Return whether the stored bytes of a chunk are a blosc buffer (zarr 2 and 3)."""
    used = getattr(array, "compressors", None)
    if used is None:  # zarr 2
        used = (getattr(array, "compressor", None),)
    return bool(used) and type(used[-1]).__name__ in ("Blosc", "BloscCodec")


def _files(array: object, selection: tuple) -> Iterator[tuple[str, Path]]:
    """Yield the key in the store and the file of each chunk, or shard, ``selection`` crosses.

    Nothing for a store that is not a folder.
    """
    folder = array_folder(array)
    if folder is None:
        return
    spans = []
    units = getattr(array, "shards", None) or array.chunks
    for chosen, unit, size in zip(selection, units, array.shape, strict=True):
        span = chosen if isinstance(chosen, slice) else slice(chosen, chosen + 1)
        start, stop, _ = span.indices(size)
        spans.append(range(start // unit, -(-stop // unit)))
    for place in itertools.product(*spans):
        key = chunk_key(array, place)
        yield key, folder / key


def array_folder(array: object) -> Path | None:
    """Return the folder of an array's chunks, or None for a store that is not a folder."""
    store = array.store
    root = getattr(store, "root", None) or getattr(store, "path", None)
    return None if root is None else Path(root, array.path or "")


def chunk_key(array: object, place: tuple[int, ...]) -> str:
    """Return the key of the chunk, or shard, at ``place`` in the grid, inside the array's folder.

    For example ``"0.1"`` (Zarr format 2) or ``"c/0/1"`` (format 3), with zarr 2 or 3.
    """
    if hasattr(array, "_chunk_key"):  # zarr 2
        prefix = f"{array.path}/" if array.path else ""
        return array._chunk_key(place).removeprefix(prefix)
    return array.metadata.encode_chunk_key(place)
