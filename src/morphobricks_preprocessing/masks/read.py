"""Read one plane of a mask, as stored (contract §15).

Moved from ``masks.py`` (PP-5).
"""

from __future__ import annotations

import math
import numbers
import os
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import tifffile

from ..plane_errors import PlaneReadError
from ..tiff_pieces import page_array, series_array
from ..zarr_input import (
    NgffError,
    ZarrUnavailableError,
    is_zarr_name,
    open_ngff_labels,
)
from .header import MaskLossyCodecError, _axes_problem, _known_axes, _mask_header, refuse_lossy
from .labels import check_labels
from .layout import _plane_index, _stated_axes, _tiff_axes, _yx
from .model import FOLDER, OME_ZARR, MaskFile


def read_mask(
    mask: MaskFile,
    masks_folder: Path | None,
    experiment_root: Path,
    *,
    z: int | None = None,
    t: int | None = None,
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

    Raises
    ------
    ValueError
        If the mask's dimensions are not the ones its header gave (``mask.axes``), or ``z``
        or ``t`` is missing or outside the mask, or the plane holds a label outside 0 to
        :data:`LARGEST_LABEL` (:func:`check_labels`), or a TIFF mask is stored with a lossy
        codec (:class:`.header.MaskLossyCodecError`).
    """
    pixels = read_mask_plane(mask, masks_folder, experiment_root, z=z, t=t)
    check_labels(pixels, f"the mask {mask.path}")
    return pixels


def read_mask_plane(
    mask: MaskFile,
    masks_folder: Path | None,
    experiment_root: Path,
    *,
    z: int | None = None,
    t: int | None = None,
) -> np.ndarray:
    """Read one plane of a mask as stored, without the label check of :func:`read_mask`.

    For the readers that apply a stricter rule of their own to the stored values: the mask
    step's binary rule and ``RunInputs.read_objects`` (Spec ADR 0005 BM11, which refuse a
    negative or float ``binary`` plane with ``R_MASK_CONTRADICTS_REPRESENTATION``, not as a
    label). Arguments as :func:`read_mask`.

    Raises
    ------
    ValueError
        If the mask's dimensions are not the ones its header gave (``mask.axes``), or ``z``
        or ``t`` is missing or outside the mask.
    """
    wanted = _wanted_plane(mask, z, t)
    if mask.source == FOLDER:
        pixels, axes = _read_tiff_plane(Path(masks_folder) / mask.path, wanted, _stated(mask))
    else:
        name = mask.path.rsplit("/labels/", 1)[1]
        image = experiment_root / mask.path.rsplit("/labels/", 1)[0]
        labels = open_ngff_labels(image, name)
        selection = _plane_index(labels.axes, labels.array.shape, wanted)
        pixels = np.asarray(labels.array[selection])
        axes = "".join(a for a, s in zip(labels.axes, selection, strict=True) if s == slice(None))
    if axes != "YX" or (mask.axes and pixels.shape != tuple(_yx(mask.axes, mask.shape))):
        raise ValueError(f"the mask {mask.path} is not the 2D plane its header gave ({axes})")
    return pixels


def _wanted_plane(mask: MaskFile, z: int | None, t: int | None) -> dict[str, int | None]:
    """Return the plane's ``{"Z": z, "T": t}`` after checking it is one of the mask's.

    Each index is required when the mask has that axis (``mask.axes``), and may only be None
    or 0 otherwise: a mask's planes are never guessed (issue #36).

    Raises
    ------
    ValueError
        If the mask's axes are not confirmed (empty ``mask.axes``: its inventory's
        ``mask_not_2d``), or ``z`` or ``t`` is not a whole number (``bool`` and floats
        included, #477), or is missing or outside the mask.
    """
    if not mask.axes:  # an inventory's mask_not_2d: never read as one plane (#478)
        raise ValueError(
            f"the mask {mask.path} (header axes {mask.header_axes or 'unknown'}): its axes are "
            "not confirmed, so its planes are not known; state them for its mask type (for "
            f"example --mask-axes {mask.mask_type or 'Cells'}=TYX)"
        )
    wanted = {"Z": z, "T": t}
    for axis, index in wanted.items():
        if index is not None and (
            isinstance(index, bool | np.bool_) or not isinstance(index, numbers.Integral)
        ):
            raise ValueError(
                f"the mask {mask.path}: {axis.lower()}={index!r} is not a whole number; give "
                "the plane's index as an integer"
            )
        length = mask.planes[axis]
        if index is None and length > 1:
            raise ValueError(
                f"the mask {mask.path} has {length} planes along {axis}; say which one to read"
            )
        if index is not None and not 0 <= index < length:
            raise ValueError(f"the mask {mask.path} has no plane {axis}={index}")
    return wanted


def _stated(mask: MaskFile) -> str | None:
    """Return the stated roles of a plain-stack TIFF mask's axes, or None for its header's own.

    A mask whose axes were stated (a plain stack) is read by those roles, as stored.
    """
    return mask.axes if mask.header_axes and mask.header_axes != mask.axes else None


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
    except MaskLossyCodecError:
        raise
    except (OSError, ValueError, tifffile.TiffFileError, NgffError, ZarrUnavailableError) as exc:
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
    path: Path, wanted: Mapping[str, int | None], roles: str | None = None
) -> tuple[np.ndarray, str]:
    """Read the plane at ``wanted`` Z and T of a TIFF mask; return it and its axes.

    ``roles`` gives the roles of the header's axes without their length-1 axes other than
    Y and X (the axes stated for a plain stack); by default the header's own letters. One
    page is read when the planes are stored one per page (the usual layout); otherwise the
    whole mask is read and the plane copied out of it, so the rest is freed on return.
    """
    with tifffile.TiffFile(path) as tif:
        series = tif.series[0]
        refuse_lossy(series, path)
        axes, shape, index, split = _tiff_layout(series, wanted, roles)
        kept = "".join(a for a, i in zip(axes, index, strict=True) if i == slice(None))
        if split is not None:
            key = int(np.ravel_multi_index(index[:split], shape[:split]))
            pixels = _page(series, key, path).reshape(shape[split:])
            pixels = pixels[index[split:]]
        else:
            stack = _all_pages(series, path).reshape(shape)
            pixels = stack[index]
            if pixels.size < stack.size:  # the same values; the stack is not kept alive
                pixels = pixels.copy()
    return pixels, kept


def _page(series: tifffile.TiffPageSeries, number: int, path: Path) -> np.ndarray:
    """Decode one page of a TIFF mask; a missing or damaged one is a ValueError."""
    page = series.pages[number]
    if page is None:
        raise ValueError(f"page {number} of the mask {path} is missing from the file")
    try:
        return page_array(page, path)
    except PlaneReadError as exc:
        raise ValueError(f"the mask {path} cannot be read: {exc}") from exc


def _all_pages(series: tifffile.TiffPageSeries, path: Path) -> np.ndarray:
    """Decode every page of a TIFF mask; a missing or damaged one is a ValueError."""
    try:
        return series_array(series, path)
    except PlaneReadError as exc:
        raise ValueError(f"the mask {path} cannot be read: {exc}") from exc


def _tiff_layout(
    series: tifffile.TiffPageSeries, wanted: Mapping[str, int | None], roles: str | None
) -> tuple[str, tuple[int, ...], tuple, int | None]:
    """Return a TIFF mask's axes, shape, the plane's index, and how it is read.

    The last value is the number of leading axes that number the pages when the plane is
    one page of several (read alone); None when the whole series is read for it.
    """
    axes, shape = _tiff_axes(series)
    if roles is not None:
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

    No pixel is read. A TIFF mask stored one plane per page decodes one page; any other TIFF
    layout decodes its whole series (:func:`_read_tiff_plane`); each page counts padded to
    whole tiles (volumetric tiles included) or strips. An OME-Zarr label image decodes every
    chunk the plane crosses: whole chunks along Y and X, and a chunk's extent along every
    other axis. The mask step's whole-plane plan counts this
    (:func:`.mask_scan_windows.whole_plane_estimate`).

    Raises
    ------
    ValueError
        As :func:`read_mask_plane`, for a mask that is not the planes its header gave.
    """
    wanted = _wanted_plane(mask, 0 if "Z" in mask.axes else None, 0 if "T" in mask.axes else None)
    if mask.source == FOLDER:
        with tifffile.TiffFile(Path(masks_folder) / mask.path) as tif:
            series = tif.series[0]
            _, _, _, split = _tiff_layout(series, wanted, _stated(mask))
            page = _page_decoded(series.keyframe)
            if split is not None:
                return page
            # A truncated series (tifffile truncate=True, a Fiji hyperstack over 4 GiB) lists
            # one page for the whole contiguous, uncompressed stack: count the whole series.
            return max(page * len(series.pages), math.prod(series.shape))
    name = mask.path.rsplit("/labels/", 1)[1]
    labels = open_ngff_labels(experiment_root / mask.path.rsplit("/labels/", 1)[0], name)
    array = labels.array
    return math.prod(
        _whole(n, c) if a in "YX" else c
        for a, n, c in zip(labels.axes, array.shape, array.chunks, strict=True)
    )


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
