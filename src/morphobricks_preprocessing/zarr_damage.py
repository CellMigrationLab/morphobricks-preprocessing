"""What to say of an OME-Zarr store that zarr cannot read, and of a damaged part of it (#735).

zarr and its codecs raise errors of many types, whose texts change with their versions and name
no file ("error during blosc decompression: -1"). The readers name the image or the mask and add
these texts, as they do for TIFF files. A chunk or shard with no file is not looked for here: the
format lets a writer leave out one that holds only the fill value (#739).
"""

from __future__ import annotations

import gzip
import itertools
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

BLOSC_HEADER = 16
"""Bytes of a blosc buffer's header; the last four give the buffer's length, header included."""
COPY_AGAIN = "it may be damaged or incomplete: copy it again from the original"


class ZarrReadError(ValueError):
    """Pixels of a Zarr array that cannot be read; the caller names the image or mask."""


def metadata_problem(problem: str, exc: Exception) -> str:
    """Return what to say of metadata zarr could not read: ``problem``, why, and what to do."""
    said = f"{problem} ({type(exc).__name__}: {str(exc).rstrip('.')})"
    # A file that is not there or not allowed, and a codec that is not installed, are not damage.
    if isinstance(exc, OSError | MemoryError | ImportError) or "Codec" in type(exc).__name__:
        return said
    return f"{said}; {COPY_AGAIN}"


@contextmanager
def reading_pixels(array: object, selection: tuple) -> Iterator[None]:
    """Turn what a read of ``selection`` raises into one error that says what to do.

    A read the system refused is not called damage, and running out of memory stays as it is.

    Raises
    ------
    ZarrReadError
        With the codec's own text, and that the file is damaged or incomplete.
    """
    try:
        _refuse_cut_files(array, selection)
        yield
    except MemoryError:
        raise
    except Exception as exc:  # decoding errors come from many codecs and stores
        said = str(exc).rstrip(".") or type(exc).__name__
        if isinstance(exc, OSError) and not isinstance(exc, gzip.BadGzipFile):
            raise ZarrReadError(said) from exc
        raise ZarrReadError(
            f"{said}. It is damaged or incomplete: copy it again from the original"
        ) from exc


def _refuse_cut_files(array: object, selection: tuple) -> None:
    """Refuse a selection that needs a damaged file which zarr may read without an error.

    Two kinds, looked for in the files the selection crosses, when the store is a folder:

    - a **blosc chunk cut short**: numcodecs does not give blosc the chunk's length, so blosc reads
      past its end, and whether that fails depends on what the memory holds there. A chunk blosc
      could not compress (noise) never failed: its missing pixels were whatever was in memory.
      The chunk's own header says how many bytes it has;
    - an **empty shard file**: some zarr versions (3.1.6) read it as if it were absent, so as the
      fill value. A shard always holds its index.

    A chunk or shard with no file is left to zarr, and every other damage to the codecs.

    Raises
    ------
    ValueError
        Naming the chunk or shard by its place in the array.
    """
    sharded = getattr(array, "shards", None) is not None
    if not sharded and not _ends_in_blosc(array):
        return
    for place, file in _files(array, selection):
        try:
            size = file.stat().st_size
            if sharded:
                whole = max(size, 1)
            else:
                with file.open("rb") as opened:
                    header = opened.read(BLOSC_HEADER)
                held = int.from_bytes(header[12:16], "little")
                whole = held if len(header) == BLOSC_HEADER else BLOSC_HEADER
        except FileNotFoundError:
            continue
        if size < whole:
            name = f"{'shard' if sharded else 'chunk'} {'/'.join(map(str, place))}"
            raise ValueError(f"the file of its {name} is cut short: {size} of {whole} bytes")


def _ends_in_blosc(array: object) -> bool:
    """Return whether the stored bytes of a chunk are a blosc buffer (zarr 2 and 3)."""
    used = getattr(array, "compressors", None)
    if used is None:  # zarr 2
        used = (getattr(array, "compressor", None),)
    return bool(used) and type(used[-1]).__name__ in ("Blosc", "BloscCodec")


def _files(array: object, selection: tuple) -> Iterator[tuple[tuple[int, ...], Path]]:
    """Yield the place and file of each chunk, or shard, that ``selection`` crosses.

    Nothing for a store that is not a folder.
    """
    store = array.store
    root = getattr(store, "root", None) or getattr(store, "path", None)
    if root is None:
        return
    spans = []
    units = getattr(array, "shards", None) or array.chunks
    for chosen, unit, size in zip(selection, units, array.shape, strict=True):
        span = chosen if isinstance(chosen, slice) else slice(chosen, chosen + 1)
        start, stop, _ = span.indices(size)
        spans.append(range(start // unit, -(-stop // unit)))
    for place in itertools.product(*spans):
        if hasattr(array, "_chunk_key"):  # zarr 2
            yield place, Path(root, array._chunk_key(place))
        else:
            yield place, Path(root, array.path, array.metadata.encode_chunk_key(place))
