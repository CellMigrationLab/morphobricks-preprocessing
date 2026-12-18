"""The compressed TIFF of a generated region mask (Spec ADR 0015 I3, migration step 1; F3).

A segmentation preprocessing generates as a measurement input (the H&E tissue mask) is written
full resolution and **compressed**: deflate (TIFF code 8, what tifffile names ``"zlib"``), no
predictor, in strips of :func:`strip_rows` rows, each strip one zlib stream at level
:data:`ZLIB_LEVEL`, compressed here with Python's ``zlib`` (never by a codec chosen elsewhere),
and the ImageDescription tifffile writes for ``metadata={"axes": "YX"}``. Both routes of the
tissue mask (whole plane and tiled, Spec ADR 0005 TM1) write through :func:`write_strips`, so
the same pixels give the same file bytes on both. Compression changes the file's bytes, never
its pixels: the lineage digest (:func:`.mask_lineage.content_sha256`) is of the pixels.

As for the inspection PNGs (contract §23), the bytes are equal across machines while Python's
zlib is the same deflate implementation; the decoded pixels are always equal.
"""

from __future__ import annotations

import zlib
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np
import tifffile

from .preview_render import ZLIB_LEVEL

STRIP_BYTES = 262144
"""Uncompressed bytes of one strip at most (one row at least): tifffile's own default size."""
COMPRESSION = "zlib"
"""tifffile's name of TIFF compression code 8 (Adobe deflate)."""


def strip_rows(width: int, itemsize: int = 1) -> int:
    """Return the rows of one strip of a ``(Y, X)`` image ``width`` pixels wide.

    ``max(1, STRIP_BYTES // (width × itemsize))``: a fixed function of the width, so a file's
    layout depends on its shape and type only.
    """
    return max(1, STRIP_BYTES // (int(width) * int(itemsize)))


def _strips(bands: Iterable[np.ndarray], shape: tuple[int, int], rows: int) -> Iterator[bytes]:
    """Return the compressed strips of row bands of any heights, top to bottom."""
    height, width = shape
    carry = np.empty((0, width), np.uint8)
    seen = 0
    for band in bands:
        if band.ndim != 2 or band.shape[1] != width or band.dtype != np.uint8:
            raise ValueError(
                f"a band {band.dtype} {band.shape} is not uint8 rows of a {shape} plane"
            )
        seen += band.shape[0]
        if seen > height:
            raise ValueError(f"the bands hold more than the {height} rows of the plane")
        band = np.concatenate((carry, band)) if carry.shape[0] else band
        whole = band.shape[0] - band.shape[0] % rows
        for top in range(0, whole, rows):
            yield zlib.compress(np.ascontiguousarray(band[top : top + rows]).tobytes(), ZLIB_LEVEL)
        carry = band[whole:]
    if seen != height:
        raise ValueError(f"the bands hold {seen} of the {height} rows of the plane")
    if carry.shape[0]:
        yield zlib.compress(np.ascontiguousarray(carry).tobytes(), ZLIB_LEVEL)


def write_strips(path: str | Path, shape: tuple[int, int], bands: Iterable[np.ndarray]) -> None:
    """Write a ``uint8`` ``(Y, X)`` mask, given as row bands top to bottom, as compressed TIFF.

    Raises
    ------
    ValueError
        When the bands are not the plane's full-width rows, exactly once each.
    """
    height, width = (int(n) for n in shape)
    rows = strip_rows(width)
    tifffile.imwrite(
        path,
        data=_strips(bands, (height, width), rows),
        shape=(height, width),
        dtype=np.uint8,
        photometric="minisblack",
        compression=COMPRESSION,
        rowsperstrip=rows,
        metadata={"axes": "YX"},
    )


def write_array(path: str | Path, pixels: np.ndarray) -> None:
    """Write a whole ``uint8`` ``(Y, X)`` mask with :func:`write_strips` (the same bytes)."""
    if pixels.ndim != 2 or pixels.dtype != np.uint8:
        raise ValueError(
            f"a region mask is a uint8 (Y, X) array, not {pixels.dtype} {pixels.shape}"
        )
    write_strips(path, pixels.shape, (pixels,))
