"""A spy on every call that turns stored bytes into pixels, for the bricks' tests (Spec ADR 0007).

ADR 0007's conformance rows E2 and E6 say "0 reads": no call of any pixel-decoding route of
preprocessing, whichever ``RunInputs`` method, window reader or mask conversion makes it.
:func:`decoder_spy` counts the calls at the decoder layer, so a new reader that decodes through
one of them is counted without being named here:

- tifffile: ``TiffFile.asarray``, ``TiffPageSeries.asarray``, ``TiffPage.asarray``,
  ``TiffFrame.asarray``, a strip or tile decoded by ``TiffPage.decode`` (a call with data; the
  same function called with ``None`` only gives a piece's place and decodes nothing),
  ``FileHandle.read_array`` (uncompressed pieces read straight from the file) and
  ``tifffile.imread``;
- ``tiff_pieces._decode_bytes`` (a strip or tile of a codec that gives plain bytes, decoded
  without ``TiffPage.decode``, issue #723);
- :func:`.jpeg_piece.decode_jpeg_piece` (a JPEG piece decoded by libjpeg alone, issue #356);
- zarr: indexing a ``zarr.Array`` (OME-Zarr images and label images), when zarr is installed.

It counts calls, not pieces: a piece that ``_decode_bytes`` hands on to ``TiffPage.decode`` (LERC,
packed bits, floating-point prediction) counts twice. Zero means that nothing was decoded.

A format reader added to preprocessing later joins this list in the same pull request, with a
case in ``tests/test_testing_spy.py`` that shows it is counted.
"""

from __future__ import annotations

import functools
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

ROUTES = (
    "TiffFile.asarray",
    "TiffPageSeries.asarray",
    "TiffPage.asarray",
    "TiffFrame.asarray",
    "TiffPage.decode",
    "FileHandle.read_array",
    "tifffile.imread",
    "tiff_pieces.decode_bytes",
    "jpeg_piece.decode_jpeg_piece",
    "zarr.Array.__getitem__",
)
"""Every decoder route :func:`decoder_spy` counts, by name."""


@dataclass
class DecoderCalls:
    """The decoder calls counted while a :func:`decoder_spy` was active.

    Attributes
    ----------
    counts
        Route name (one of :data:`ROUTES`) -> number of calls.
    """

    counts: Counter = field(default_factory=Counter)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def total(self) -> int:
        """The number of decoder calls of every route."""
        return sum(self.counts.values())

    def add(self, route: str) -> None:
        """Count one call of ``route`` (thread-safe: windows are read in worker threads)."""
        with self._lock:
            self.counts[route] += 1


def _counted(calls: DecoderCalls, route: str, function: Callable) -> Callable:
    """Return ``function`` counting each call as ``route``."""

    @functools.wraps(function)
    def counted(*args: object, **kwargs: object) -> object:
        calls.add(route)
        return function(*args, **kwargs)

    return counted


def _decode_property(calls: DecoderCalls, original: object) -> property:
    """Return ``TiffPage.decode`` whose function counts each call given data to decode."""

    def get(page: object) -> Callable:
        decode = original.__get__(page, type(page))

        @functools.wraps(decode)
        def counted(data: object, *args: object, **kwargs: object) -> object:
            if data is not None:  # decode(None, index) only places the piece
                calls.add("TiffPage.decode")
            return decode(data, *args, **kwargs)

        return counted

    return property(get)


@contextmanager
def decoder_spy() -> Iterator[DecoderCalls]:
    """Count every decoder call made inside the ``with`` block (see the module docstring).

    The routes are patched on their classes and modules and restored on exit, also after an
    error. Not for concurrent use with another spy.

    Yields
    ------
    DecoderCalls
        The counts, filled as calls are made.
    """
    import tifffile

    from . import jpeg_piece, tiff_pieces

    calls = DecoderCalls()
    patched: list[tuple[object, str, object]] = []

    def patch(owner: object, name: str, replacement: object) -> None:
        patched.append(
            (owner, name, owner.__dict__[name] if isinstance(owner, type) else getattr(owner, name))
        )
        setattr(owner, name, replacement)

    try:
        for owner, label in (
            (tifffile.TiffFile, "TiffFile"),
            (tifffile.TiffPageSeries, "TiffPageSeries"),
            (tifffile.TiffPage, "TiffPage"),
            (tifffile.TiffFrame, "TiffFrame"),
        ):
            patch(owner, "asarray", _counted(calls, f"{label}.asarray", owner.asarray))
        decode = tifffile.TiffPage.__dict__["decode"]
        patch(tifffile.TiffPage, "decode", _decode_property(calls, decode))
        read_array = tifffile.FileHandle.read_array
        patch(
            tifffile.FileHandle, "read_array", _counted(calls, "FileHandle.read_array", read_array)
        )
        patch(tifffile, "imread", _counted(calls, "tifffile.imread", tifffile.imread))
        decode_bytes = tiff_pieces._decode_bytes
        patch(
            tiff_pieces,
            "_decode_bytes",
            _counted(calls, "tiff_pieces.decode_bytes", decode_bytes),
        )
        piece = jpeg_piece.decode_jpeg_piece
        patch(
            jpeg_piece, "decode_jpeg_piece", _counted(calls, "jpeg_piece.decode_jpeg_piece", piece)
        )
        try:
            import zarr
        except ImportError:  # no zarr extra: no OME-Zarr image can be read either
            zarr = None
        if zarr is not None:
            getitem = zarr.Array.__getitem__
            patch(zarr.Array, "__getitem__", _counted(calls, "zarr.Array.__getitem__", getitem))
        yield calls
    finally:
        for owner, name, original in reversed(patched):
            setattr(owner, name, original)
