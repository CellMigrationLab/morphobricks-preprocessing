"""A mask's header: its axes, shape and pixel type, read without pixels (contract §15).

Moved from ``masks.py`` (PP-5).
"""

from __future__ import annotations

import struct
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import MappingProxyType

import numpy as np
import tifffile

from ..zarr_input import (
    NgffError,
    NgffImage,
    open_ngff_labels,
)
from .layout import _tiff_axes
from .model import _YX, FOLDER, PLANE_AXES, MaskFile

MASK_LOSSY_CODEC = "mask_lossy_codec"
"""The error of a TIFF mask stored with a lossy codec (#360, owner decision of 24 November 2026)."""

LOSSY_CODECS: Mapping[int, str] = MappingProxyType(
    {
        6: "old-style JPEG",
        7: "JPEG",
        22610: "JPEG XR",
        33003: "JPEG 2000",
        33004: "JPEG 2000",
        33005: "JPEG 2000",
        33007: "JPEG (ALT_JPEG)",
        34712: "JPEG 2000",
        34892: "lossy JPEG (DNG)",
        34934: "JPEG XR",
        50001: "WebP",
        50002: "JPEG XL",
        52546: "JPEG XL",
    }
)
"""TIFF compression codes of lossy codecs, by name: a mask stored with one is refused."""


class MaskLossyCodecError(ValueError):
    """Raised when a TIFF mask is stored with a lossy codec (``mask_lossy_codec``, #360).

    A lossy codec changes pixel values, so the labels read may not be the labels written:
    such a mask is refused, never read. The message starts with the code and names the file
    and the codec.

    Attributes
    ----------
    path
        The mask, as given.
    codec
        The codec's name (:data:`LOSSY_CODECS`).
    """

    def __init__(self, path: str | Path, codec: str, code: int) -> None:
        self.path = str(path)
        self.codec = codec
        super().__init__(
            f"{MASK_LOSSY_CODEC}: the mask {path} is stored with the lossy codec {codec} (TIFF "
            f"compression {code}), so its labels may not be the ones written. Save the mask "
            "again uncompressed or with a lossless codec (zlib, LZW or Zstandard)."
        )


_DAMAGED = (
    "the mask {} could not be opened: {}. The file is damaged or is not a TIFF image. Copy or "
    "save it again"
)


_HEADER_ERRORS = (
    struct.error,
    ValueError,  # tifffile.TiffFileError too
    LookupError,
    RuntimeError,
    TypeError,
    AttributeError,
    ArithmeticError,
)


class MaskDamagedError(ValueError):
    """Raised for a TIFF mask whose header is damaged or whose end is missing; names the mask."""


@contextmanager
def reading_header(name: str | Path) -> Iterator[None]:
    """Turn every error of ``tifffile`` on a damaged header into one refusal, with what to do.

    Which error a file cut inside its header gives, and whether it comes when the file is
    opened, when its series are asked for or when one is first used, changes with the version of
    ``tifffile``. A file that cannot be opened at all (``OSError``) is left as it is.

    Raises
    ------
    MaskDamagedError
        Naming the mask ``name``.
    """
    try:
        yield
    except (MaskDamagedError, MaskLossyCodecError):
        raise
    except _HEADER_ERRORS as exc:
        raise MaskDamagedError(_DAMAGED.format(name, exc)) from exc


def open_tiff(path: Path, name: str | Path) -> tifffile.TiffFile:
    """Open a TIFF mask, ``name`` in messages.

    Raises
    ------
    MaskDamagedError
        If it is not a TIFF file, or ends inside its first header.
    """
    with reading_header(name):
        return tifffile.TiffFile(path)


def first_series(tif: tifffile.TiffFile, path: str | Path) -> tifffile.TiffPageSeries:
    """Return the first image series of an open TIFF mask, with its header read.

    Newer versions of ``tifffile`` read a series only when it is used, so what the readers use
    is asked for here, where an error is known to be the header's.

    Raises
    ------
    MaskDamagedError
        If its header cannot be read, as when the file ends inside it, or if it holds no image.
    """
    with reading_header(path):
        found = len(tif.series)
        if found:
            series = tif.series[0]
            _ = (series.axes, series.shape, series.dtype, series.keyframe, len(series.pages))
    if not found:
        raise MaskDamagedError(_DAMAGED.format(path, "it holds no image"))
    return series


def open_labels(mask: MaskFile, root: Path) -> NgffImage:
    """Open the OME-Zarr label image of a mask, under the experiment ``root``.

    Raises
    ------
    NgffError
        Naming the mask, if it cannot be opened.
    """
    image, name = mask.path.rsplit("/labels/", 1)
    try:
        return open_ngff_labels(root / image, name)
    except NgffError as exc:
        raise NgffError(f"the mask {mask.path} could not be opened: {exc}") from exc


def refuse_lossy(series: tifffile.TiffPageSeries, path: str | Path) -> None:
    """Refuse a TIFF mask whose pages are stored with a lossy codec (:data:`LOSSY_CODECS`).

    The codec is the series' key page's: tifffile decodes every page of a series with it.

    Raises
    ------
    MaskLossyCodecError
        If the codec is lossy.
    """
    code = int(series.keyframe.compression)
    if code in LOSSY_CODECS:
        raise MaskLossyCodecError(path, LOSSY_CODECS[code], code)


def refuse_incomplete(
    tif: tifffile.TiffFile, axes: str, shape: tuple[int, ...], path: str | Path
) -> None:
    """Refuse a TIFF mask that opens as one plane because the rest of the file is missing.

    An interrupted copy or download of an ImageJ or OME-TIFF stack can still open, as its first
    slice alone: a 2-D mask like any other. Its header shows what is missing: the link to a next
    page that is not in the file, or the ImageJ count of several planes over more pixels than the
    one page holds. A complete 2-D mask whose description was copied from a stack has neither.
    Not noticed: an ImageJ stack with one page for all slices that ends less than one row of pixels
    after its first slice.

    Raises
    ------
    MaskDamagedError
        If more should follow the one plane.
    """
    if any(n > 1 for a, n in zip(axes, shape, strict=True) if a not in _YX):
        return
    with reading_header(path):
        lost = _next_page_lost(tif) or _planes_lost(tif)
    if lost:
        raise MaskDamagedError(
            f"the mask {path} is incomplete: it opens as one plane, but its header says more "
            "follow and the end of the file is missing (an interrupted copy or download, or a "
            "full disk). Copy or save it again"
        )


def _next_page_lost(tif: tifffile.TiffFile) -> bool:
    """Return whether the last page read links to another one, which the file does not hold."""
    size = tif.tiff.offsetsize
    tif.filehandle.seek(tif.pages.next_page_offset)
    link = tif.filehandle.read(size)
    return len(link) < size or struct.unpack(tif.tiff.offsetformat, link)[0] != 0


def _planes_lost(tif: tifffile.TiffFile) -> bool:
    """Return whether an ImageJ file counts several planes and holds part of a second one."""
    counts = tif.imagej_metadata
    if not counts or max(int(counts.get(k, 1)) for k in ("slices", "frames", "channels")) < 2:
        return False
    page = tif.pages.first
    ends = [o + n for o, n in zip(page.dataoffsets, page.databytecounts, strict=True)]
    ends += [tag.valueoffset + tag.valuebytecount for tag in page.tags]
    ends.append(tif.pages.next_page_offset + tif.tiff.offsetsize)
    return tif.filehandle.size - max(ends) >= page.nbytes // max(page.imagelength, 1)


def _mask_header(mask: MaskFile, folder: Path | None, root: Path) -> tuple:
    """Return a mask's axes and shape without length-1 axes other than Y and X, and its dtype.

    The axes are the mask's own metadata (``tifffile``'s series axes, or the OME-NGFF axes of
    the label image); no pixels are read. Y and X are kept whatever their length: a mask one
    pixel high is ``YX`` with shape ``(1, N)``, never the 1D ``X`` (``tifffile`` and OME-NGFF
    give both axes, so nothing is guessed). Only the other length-1 axes are dropped.
    """
    if mask.source == FOLDER:
        with open_tiff(Path(folder) / mask.path, mask.path) as tif:
            series = first_series(tif, mask.path)
            if len(tif.series) != 1:
                raise ValueError(f"{len(tif.series)} image series")
            refuse_lossy(series, mask.path)
            axes, shape = _tiff_axes(series)
            refuse_incomplete(tif, axes, shape, mask.path)
            dtype = series.dtype
    else:
        labels = open_labels(mask, root)
        axes, shape, dtype = labels.axes, labels.array.shape, np.dtype(labels.array.dtype)
    kept = [(a, int(n)) for a, n in zip(axes, shape, strict=True) if n != 1 or a in _YX]
    return (
        "".join(a for a, _ in kept),
        tuple(n for _, n in kept),
        dtype.newbyteorder("="),
    )


def _axes_problem(axes: str, shape: tuple[int, ...]) -> str:
    """Say why axes that :func:`_known_axes` refuses are not a mask's.

    The axes are :func:`_mask_header`'s: length-1 axes other than Y and X already left out.
    """
    missing = [a for a in "YX" if a not in axes]
    if missing:
        return (
            f"its header gives no {' or '.join(missing)} axis, so its rows and columns are not "
            "known"
        )
    repeated = sorted({a for a in axes if axes.count(a) > 1})
    if repeated:
        return f"its header gives {', '.join(repeated)} more than once"
    other = [
        f"{a} (length {n})"
        for a, n in zip(axes, shape, strict=True)
        if a not in _YX and a not in PLANE_AXES
    ]
    several = len(other) > 1
    return (
        f"the dimension{'s' if several else ''} {', '.join(other)} {'are' if several else 'is'} "
        f"neither Y nor X, and its metadata does not name {'them' if several else 'it'} depth "
        "(Z) or time (T)"
    )


def _known_axes(axes: str) -> bool:
    """Return True if the axes are Y and X, each once, plus at most one Z and one T."""
    return (
        axes.count("Y") == 1
        and axes.count("X") == 1
        and all(axes.count(a) <= 1 for a in PLANE_AXES)
        and set(axes) <= {"Y", "X", *PLANE_AXES}
    )
