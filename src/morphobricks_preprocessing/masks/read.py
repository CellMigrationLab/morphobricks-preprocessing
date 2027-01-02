"""Read one plane of a mask, as stored (contract §15).

Moved from ``masks.py`` (PP-5).
"""

from __future__ import annotations

import math
import os
import re
import struct
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
import tifffile

from ..plane_errors import PlaneReadError
from ..planes import DEFAULT_MEMORY_LIMIT, format_bytes
from ..tiff_pieces import page_array, series_array
from ..tiff_runs import NOT_STORED, refuse_other_layout, stores_nothing, with_own_header
from ..window_memory import OPEN_BYTES, header_bytes
from ..zarr_damage import reading_pixels
from ..zarr_input import (
    NgffError,
    NgffImage,
    ZarrUnavailableError,
    is_zarr_name,
    read_stored,
)
from .header import (
    MaskDamagedError,
    MaskLossyCodecError,
    _axes_problem,
    _known_axes,
    _mask_header,
    first_series,
    open_labels,
    open_tiff,
    refuse_lossy,
    unreadable_mask,
)
from .labels import check_labels
from .layout import (
    _plane_index,
    _stated,
    _stated_axes,
    _tiff_axes,
    _wanted_plane,
    _yx,
    check_recorded,
)
from .model import FOLDER, OME_ZARR, MaskFile
from .parts import (
    CHUNKS,
    READ_FACTOR,
    MaskParts,
    contiguous_plane,
    is_contiguous,
    memory_refusal,
    tiff_parts,
    zarr_parts,
)

_ADVICE = re.compile("(copy|save) (it|the (file|mask|image)) again|copy or save", re.IGNORECASE)
"""What a message says when it already tells the reader what to do with a damaged file."""
_PAGE_MISSING = "one of its pages is missing from the file. Copy or save it again"


def read_mask(
    mask: MaskFile,
    masks_folder: Path | None,
    experiment_root: Path,
    *,
    z: int | None = None,
    t: int | None = None,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> np.ndarray:
    """Read one plane of a mask as a 2D array.

    Parameters
    ----------
    mask
        The mask, as found by :func:`find_masks`.
    masks_folder, experiment_root
        Where its file is (:attr:`MaskInventory.folder` for a TIFF mask, the experiment for
        a label image).
    z, t
        The depth slice and time point to read, zero-based, the image's ``z`` and ``t``. Each
        is required when the mask has that axis (``mask.axes``), and may only be None or 0
        otherwise: a mask's planes are never guessed (issue #36).
    memory_limit
        The most memory, in bytes, that may be read beside the plane when the mask keeps
        several planes in one page or chunk (:mod:`.parts`, issue #71). A mask saved one plane
        per page, or of one plane, is read whatever the limit.

    Raises
    ------
    MaskMemoryError
        A ``ValueError``: the planes stored together need more than ``memory_limit``. No pixel
        is read.
    ValueError
        If the mask's dimensions are not the ones its header gave (``mask.axes``), or ``z``
        or ``t`` is missing or outside the mask, or the plane holds a label outside 0 to
        :data:`LARGEST_LABEL` (:func:`check_labels`), or a TIFF mask is stored with a lossy
        codec (:class:`.header.MaskLossyCodecError`).
    """
    pixels = read_mask_plane(
        mask, masks_folder, experiment_root, z=z, t=t, memory_limit=memory_limit
    )
    check_labels(pixels, f"the mask {mask.path}")
    return pixels


def read_mask_plane(
    mask: MaskFile,
    masks_folder: Path | None,
    experiment_root: Path,
    *,
    z: int | None = None,
    t: int | None = None,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> np.ndarray:
    """Read one plane of a mask as stored, without the label check of :func:`read_mask`.

    For the readers that apply a stricter rule of their own to the stored values: the mask
    step's binary rule and ``RunInputs.read_objects`` (Spec ADR 0005 BM11, which refuse a
    negative or float ``binary`` plane with ``R_MASK_CONTRADICTS_REPRESENTATION``, not as a
    label). Arguments as :func:`read_mask`.

    Raises
    ------
    MaskMemoryError
        As :func:`read_mask`.
    ValueError
        If the mask's dimensions are not the ones its header gave (``mask.axes``), or ``z``
        or ``t`` is missing or outside the mask, or a part of it is missing or damaged.
    """
    wanted = _wanted_plane(mask, z, t)
    with open_mask(mask, masks_folder, experiment_root) as opened:
        return opened.read(wanted, memory_limit)


@dataclass(frozen=True)
class OpenMask:
    """A mask's file, open: its planes are read from one opening and one reading of its header.

    ``stored`` is the TIFF's first series, or the label image. Every check of
    :func:`read_mask_plane` is made again for each plane.
    """

    mask: MaskFile
    path: Path
    stored: tifffile.TiffPageSeries | NgffImage

    def read(self, wanted: Mapping[str, int | None], memory_limit: int) -> np.ndarray:
        """Return the plane at ``wanted`` Z and T as :func:`read_mask_plane` does."""
        mask, labels = self.mask, self.stored
        if mask.source == FOLDER:
            pixels, axes = _read_tiff_plane(self, wanted, memory_limit)
        else:
            check_recorded(mask, labels.axes, labels.array.shape)
            selection = _plane_index(labels.axes, labels.array.shape, wanted)
            pixels = _read_zarr_plane(labels, mask, selection, wanted, memory_limit)
            kept = zip(labels.axes, selection, strict=True)
            axes = "".join(a for a, s in kept if s == slice(None))
        if axes != "YX" or (mask.axes and pixels.shape != tuple(_yx(mask.axes, mask.shape))):
            raise ValueError(f"the mask {mask.path} is not the 2D plane its header gave ({axes})")
        return pixels

    @cached_property
    def together(self) -> tuple[MaskParts | None, int]:
        """Return how a plane stored with others in a TIFF is read, and what is read beside it.

        The reader in parts, or None when the plane is read at its place in the file (0 bytes) or
        the whole mask is read for it.
        """
        series = self.stored
        parts = tiff_parts(series, self.mask, self.path)
        if parts is not None:
            return parts, parts.memory_beside()
        if is_contiguous(series):
            return None, 0
        return None, READ_FACTOR * _series_decoded(series) * np.dtype(series.dtype).itemsize

    def memory_beside(self) -> int:
        """Return :func:`memory_beside_plane` of this mask."""
        if self.mask.source == FOLDER:
            wanted = {axis: 0 for axis in self.mask.planes}
            axes, shape, _, split = _tiff_layout(self.stored, wanted, self.mask)
            apart = split is not None or not _keeps_planes_together(axes, shape)
            return 0 if apart else self.together[1]
        if not _deep(self.stored):
            return 0
        return zarr_parts(self.stored, self.mask, Path(self.mask.path)).memory_beside()

    def plane_pixels(self) -> int:
        """Return :func:`plane_read_pixels` of this mask."""
        mask, series = self.mask, self.stored
        if mask.source != FOLDER:
            return _chunks_decoded(self.stored)
        wanted = {axis: 0 if axis in mask.axes else None for axis in "ZT"}
        axes, shape, _, split = _tiff_layout(series, wanted, mask)
        if split is not None:
            return _page_decoded(series.keyframe)
        if _keeps_planes_together(axes, shape):
            if (parts := self.together[0]) is not None:
                return parts.decoded_pixels
            if is_contiguous(series):
                return math.prod(_yx(axes, shape))
        return _series_decoded(series)

    def read_work(self) -> int:
        """Return an upper bound of what reading one plane holds, the plane included."""
        itemsize, beside = np.dtype(self.mask.dtype).itemsize, self.memory_beside()
        if not beside:
            return READ_FACTOR * self.plane_pixels() * itemsize
        plane = math.prod(_yx(self.mask.axes, self.mask.shape)) * itemsize
        return max(READ_FACTOR * plane, plane + beside)

    def read_memory(self) -> int:
        """Return :meth:`read_work` and the file's header (:meth:`header_memory`)."""
        return self.read_work() + self.header_memory()

    def header_memory(self) -> int:
        """Return what the open file's header holds, in bytes: the tables of every page."""
        if self.mask.source != FOLDER:
            return OPEN_BYTES
        key = self.stored.keyframe
        with _naming(self.mask):
            pages = max(len(key.parent.pages), len(self.stored.pages))
        return header_bytes(pages, pages * len(key.dataoffsets))


@contextmanager
def open_mask(
    mask: MaskFile, masks_folder: Path | None, experiment_root: Path
) -> Iterator[OpenMask]:
    """Open a mask's file once, to read several of its planes; no pixel is read by opening it."""
    if mask.source == FOLDER:
        path = Path(masks_folder) / mask.path
        with open_tiff(path, mask.path) as tif:
            yield OpenMask(mask, path, first_series(tif, mask.path))
    else:
        yield OpenMask(mask, experiment_root / mask.path, open_labels(mask, experiment_root))


def read_mask_planes(
    mask: MaskFile, masks_folder: Path | None, experiment_root: Path, memory_limit: int
) -> np.ndarray:
    """Read every plane of a mask as stored, in its stored axis order, without the label check.

    For the mask conversion. All the planes are held, whatever ``memory_limit``, which bounds
    what is read beside each one (:func:`read_mask_plane`, whose errors these are).
    """
    others = [axis for axis in mask.axes if axis not in "YX"]
    sizes = [mask.shape[mask.axes.index(axis)] for axis in others]
    planes = []
    for index in np.ndindex(*sizes):
        where = dict(zip((a.lower() for a in others), index, strict=True))
        planes.append(
            read_mask_plane(mask, masks_folder, experiment_root, memory_limit=memory_limit, **where)
        )
    if not others:
        return planes[0]
    # Stacked as (other axes in stored order, Y, X), then transposed to the stored order: a
    # reshape would move pixels whenever Y and X are not the last two axes (YTX, #384).
    stacked = np.stack(planes).reshape(*sizes, *planes[0].shape)
    order = "".join(others) + "YX"
    return np.ascontiguousarray(np.transpose(stacked, [order.index(axis) for axis in mask.axes]))


def memory_beside_plane(mask: MaskFile, masks_folder: Path | None, experiment_root: Path) -> int:
    """Return what reading one plane of a mask holds beside it, in bytes, from its header.

    What :func:`read_mask_plane` refuses over its limit: 0 for a mask whose planes are stored
    apart. No pixel is read.
    """
    with open_mask(mask, masks_folder, experiment_root) as opened:
        return opened.memory_beside()


def read_mask_file(
    path: str | os.PathLike, *, z: int | None = None, t: int | None = None
) -> np.ndarray:
    """Read one plane of a mask file by its own header, without :func:`find_masks`.

    For bricks given a mask path directly (MorphoBricks D86): the mask is read as
    :func:`read_mask` reads it, with the same rules. Its axes are those its metadata names
    (length-1 axes aside, except Y and X: a mask one pixel high or wide is read as a 2D
    array): Y and X, plus at most a depth axis Z and a time axis T; a
    dimension the metadata does not name (a plain stack, ``IYX``) is refused, never taken
    for depth, time or a channel. ``z`` and ``t`` select the plane and are required for a
    mask with that axis. The labels are checked with :func:`check_labels`.

    Parameters
    ----------
    path
        A TIFF mask, or a label image of an OME-Zarr image, ``<image>.zarr/labels/<name>``
        (needs the ``zarr`` extra).
    z, t
        The depth slice and time point to read, zero-based.

    Returns
    -------
    numpy.ndarray
        The 2D plane, in the mask's own pixel type.

    Raises
    ------
    ValueError
        If the mask cannot be opened or holds several series, is stored with a lossy codec
        (:class:`.header.MaskLossyCodecError`, ``mask_lossy_codec``), has a dimension its
        metadata does not name as Z or T, is not of integers or booleans, ``z`` or ``t`` is missing
        or outside the mask, or a label is outside 0 to :data:`LARGEST_LABEL`.
    """
    path = Path(path).absolute()  # the reader joins the mask's path to its folder
    label_image = path.parent.name == "labels" and is_zarr_name(path.parent.parent.name)
    mask = MaskFile("", "", path.as_posix(), OME_ZARR if label_image else FOLDER)
    try:
        axes, shape, dtype = _mask_header(mask, path.parent, path.parent)
    except (MaskDamagedError, MaskLossyCodecError, NgffError):  # they name the mask
        raise
    except (OSError, ValueError, tifffile.TiffFileError, ZarrUnavailableError) as exc:
        raise ValueError(f"the mask {path} could not be opened: {exc}") from exc
    if not _known_axes(axes):
        raise ValueError(
            f"the mask {path} has axes {axes!r} (shape {shape}): {_axes_problem(axes, shape)}"
        )
    if dtype.kind not in "biu":
        raise ValueError(
            f"the mask {path} is of {dtype}, not integer labels or true/false; save the mask "
            "as integers"
        )
    return read_mask(
        MaskFile("", "", mask.path, mask.source, shape, dtype, axes),
        path.parent,
        path.parent,
        z=z,
        t=t,
    )


def _read_tiff_plane(
    opened: OpenMask, wanted: Mapping[str, int | None], memory_limit: int
) -> tuple[np.ndarray, str]:
    """Read the plane at ``wanted`` Z and T of a TIFF mask; return it and its axes.

    One page is read when the planes are stored one per page (the usual layout). A plane stored
    with others is read in parts, or at its place in the file, where its storage allows
    (:mod:`.parts`); otherwise the whole mask is read, within ``memory_limit`` only, and the
    plane copied out of it, so the rest is freed on return.

    Raises
    ------
    ValueError
        If the file no longer holds the axes and shape its header gave, or is cut short.
    MaskMemoryError
        If more than ``memory_limit`` would be held beside the plane, before any pixel is read.
    """
    mask, path, series = opened.mask, opened.path, opened.stored
    refuse_lossy(series, path)
    axes, shape, index, split = _tiff_layout(series, wanted, mask)
    kept = "".join(a for a, i in zip(axes, index, strict=True) if i == slice(None))
    if split is not None:
        key = int(np.ravel_multi_index(index[:split], shape[:split]))
        with _naming(mask):
            page = series.pages[key]
            if page is None:
                raise ValueError(_PAGE_MISSING)
            refuse_other_layout(page, series.keyframe, mask.path)
            pixels = page_array(page, mask.path).reshape(shape[split:])
            _check_stored([page])
        return pixels[index[split:]], kept
    if kept != "YX":
        raise ValueError(f"the mask {mask.path} is not the 2D plane its header gave ({kept})")
    if not _keeps_planes_together(axes, shape):  # one plane: all of it is asked for
        with _naming(mask):
            plane = series_array(series, mask.path).reshape(shape)[index]
            _check_stored(series.pages)
            return plane, kept
    parts, needed = opened.together
    if needed > memory_limit:
        stored = f"a file of {format_bytes(path.stat().st_size)}"
        size = math.prod(shape) * np.dtype(series.dtype).itemsize
        raise memory_refusal(mask, needed, memory_limit, size, stored)
    if parts is not None:
        return _in_parts(parts, mask, wanted, np.dtype(series.dtype)), kept
    with _naming(mask):
        if is_contiguous(series):
            with_own_header(series.keyframe, mask.path)  # refuses strips the header hides
            return contiguous_plane(series, axes, shape, index), kept
        stack = series_array(series, mask.path).reshape(shape)
        _check_stored(series.pages)
        return np.array(stack[index], dtype=stack.dtype.newbyteorder("=")), kept


def _check_stored(pages: Iterable[tifffile.TiffPage | tifffile.TiffFrame | None]) -> None:
    """Refuse pages just decoded whose stored pixels are not all in the file, or not stored.

    :func:`.tiff_pieces.page_array` refuses a strip or tile that decodes to too few pixels. This
    also finds a file cut during the read and, whatever the codec, a piece that ends after the
    file does: checked after the decoding, against the file as it is then.

    Raises
    ------
    ValueError
        If a page is missing or stores no pixels at all, or the file ends before one of its
        strips or tiles does.
    """
    for page in pages:
        if page is None:
            raise ValueError(_PAGE_MISSING)
        if stores_nothing(page):
            raise ValueError(NOT_STORED)
        size = os.stat(page.parent.filehandle.path).st_size
        pieces = zip(page.dataoffsets, page.databytecounts, strict=True)
        if any(count and offset + count > size for offset, count in pieces):
            raise ValueError("the file ends before its pixels do. Copy or save it again")


@contextmanager
def _naming(mask: MaskFile) -> Iterator[None]:
    """Turn what a missing or damaged page raises into a ``MaskDamagedError`` with what to do.

    It names the mask, and says to copy or save it again unless the error does: ``tifffile``'s and
    the codecs' own errors, which change with their versions, do not.
    """
    try:
        yield
    except (
        ValueError, IndexError, RuntimeError, struct.error, tifffile.TiffFileError, PlaneReadError,
    ) as exc:  # fmt: skip
        said = str(exc).rstrip(".") or type(exc).__name__
        advice = "" if _ADVICE.search(said) else ". Copy or save it again"
        said = f"the mask {mask.path} cannot be read: {said}{advice}"
        raise unreadable_mask(said, exc) from exc


def _read_zarr_plane(
    labels: NgffImage,
    mask: MaskFile,
    selection: tuple[int | slice, ...],
    wanted: Mapping[str, int | None],
    memory_limit: int,
) -> np.ndarray:
    """Read the plane at ``selection`` of a label image: zarr decodes only the chunks it crosses.

    When those chunks hold other planes too and are together over ``memory_limit``, they are read
    one at a time (:mod:`.parts`).

    Raises
    ------
    MaskMemoryError
        If one chunk alone is over ``memory_limit``, before any pixel is read.
    """
    array = labels.array
    dtype = labels.dtype if labels.dtype == bool else np.dtype(array.dtype)
    itemsize = dtype.itemsize
    if not _deep(labels) or READ_FACTOR * _chunks_decoded(labels) * itemsize <= memory_limit:
        with _naming(mask), reading_pixels(array, selection):
            return np.asarray(read_stored(array, selection)).astype(dtype, copy=False)
    parts = zarr_parts(labels, mask, Path(mask.path))
    needed = parts.memory_beside()
    if needed > memory_limit:
        stored = f"in chunks of {' x '.join(str(n) for n in array.chunks)} pixels"
        opened = math.prod(array.shape) * itemsize
        raise memory_refusal(mask, needed, memory_limit, opened, stored, CHUNKS)
    return _in_parts(parts, mask, wanted, dtype)


def _deep(labels: NgffImage) -> bool:
    """Return whether the chunks of a label image hold more than one plane each."""
    array = labels.array
    return any(
        min(n, c) > 1
        for a, n, c in zip(labels.axes, array.shape, array.chunks, strict=True)
        if a not in "YX"
    )


def _in_parts(
    parts: MaskParts, mask: MaskFile, wanted: Mapping[str, int | None], dtype: np.dtype
) -> np.ndarray:
    """Read a plane in parts; a missing or damaged part is a ``ValueError`` naming the mask."""
    with _naming(mask):
        return parts.read(wanted, dtype)


def _keeps_planes_together(axes: str, shape: tuple[int, ...]) -> bool:
    """Return whether a mask has more than one plane (its header's axes and lengths)."""
    return any(n > 1 for a, n in zip(axes, shape, strict=True) if a not in "YX")


def _tiff_layout(
    series: tifffile.TiffPageSeries, wanted: Mapping[str, int | None], mask: MaskFile
) -> tuple[str, tuple[int, ...], tuple, int | None]:
    """Return a TIFF mask's axes, shape, the plane's index, and how it is read.

    The last value is the number of leading axes that number the pages when the plane is
    one page of several (read alone); None when the whole series is read for it.

    Raises
    ------
    ValueError
        If they are not those the mask's header gave (:func:`.layout.check_recorded`).
    """
    axes, shape = _tiff_axes(series)
    check_recorded(mask, axes, shape)
    if (roles := _stated(mask)) is not None:
        axes = _stated_axes(axes, shape, roles)
    index = _plane_index(axes, shape, wanted)
    pages = len(series.pages)
    split = next((k for k in range(len(shape) + 1) if math.prod(shape[:k]) == pages), None)
    if (
        split is not None
        and all(isinstance(i, int) for i in index[:split])
        and all(n == 1 or a in "YX" for a, n in zip(axes[split:], shape[split:], strict=True))
        and pages > 1
    ):
        return axes, shape, index, split
    return axes, shape, index, None


def plane_read_pixels(mask: MaskFile, masks_folder: Path | None, experiment_root: Path) -> int:
    """Return how many pixels a whole-plane read of this mask decodes, from its storage header.

    No pixel is read. A TIFF mask stored one plane per page decodes one page; a plane stored
    with others decodes the strips or tiles it crosses, itself alone when it is read in place,
    or the whole series when neither is possible (:func:`_read_tiff_plane`); each page counts
    padded to whole tiles (volumetric tiles included) or strips. An OME-Zarr label image
    decodes every chunk the plane crosses: whole chunks along Y and X, and a chunk's extent
    along every other axis. The mask step's whole-plane plan counts this
    (:func:`.mask_scan_windows.whole_plane_estimate`).

    Raises
    ------
    ValueError
        As :func:`read_mask_plane`, for a mask that is not the planes its header gave.
    """
    _wanted_plane(mask, 0 if "Z" in mask.axes else None, 0 if "T" in mask.axes else None)
    with open_mask(mask, masks_folder, experiment_root) as opened:
        return opened.plane_pixels()


def _chunks_decoded(labels: NgffImage) -> int:
    """Return the pixels of every chunk one plane of a label image crosses, each chunk whole."""
    array = labels.array
    return math.prod(
        _whole(n, c) if a in "YX" else c
        for a, n, c in zip(labels.axes, array.shape, array.chunks, strict=True)
    )


def _series_decoded(series: tifffile.TiffPageSeries) -> int:
    """Return the items reading a whole TIFF series decodes.

    A truncated series (tifffile ``truncate=True``, a Fiji hyperstack over 4 GiB) lists one page
    for the whole contiguous, uncompressed stack: the whole series counts.
    """
    return max(_page_decoded(series.keyframe) * len(series.pages), math.prod(series.shape))


def _page_decoded(page: tifffile.TiffPage) -> int:
    """Return the items one TIFF page decodes: its image padded to whole tiles or strips."""
    depth, samples = page.imagedepth or 1, page.samplesperpixel or 1
    if page.is_tiled:
        rows, columns = (
            _whole(page.imagelength, page.tilelength),
            _whole(page.imagewidth, page.tilewidth),
        )
        return _whole(depth, page.tiledepth or 1) * rows * columns * samples
    rows = _whole(page.imagelength, page.rowsperstrip or page.imagelength or 1)
    return depth * rows * page.imagewidth * samples


def _whole(length: int, unit: int) -> int:
    """Return ``length`` rounded up to whole ``unit``s (tiles, strips or chunks)."""
    return -(-length // unit) * unit if unit else length
