"""Read one plane of a mask stored with other planes, in parts, or refuse it (issue #71).

A TIFF page or an OME-Zarr chunk can hold many planes of a mask: a volumetric page, or the one
page that stands for a whole contiguous Fiji stack. One plane of such a mask is read through the
first of these its storage allows, chosen from the header:

- **in parts**: only the strips, tiles or chunks the plane crosses, one at a time, through the
  window reader the images use (:mod:`..window_tiff`, :mod:`..windows`);
- **at its place in the file**: an uncompressed contiguous TIFF series whose pages are not all
  listed; only the plane's own bytes are read, never mapped (a mapped file that is cut short
  during the read would end Python);
- **whole**: every other TIFF layout (a codec whose memory is not measured, a page whose rows
  and columns are not the plane's), as before: all its planes are decoded for one.

What is read beside the plane asked for is estimated before any pixel is read, and refused over
the memory limit (:class:`MaskMemoryError`). The plane itself is not counted against the limit
when it is read in parts: it is what a mask saved one plane per page holds too.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import tifffile

from ..axes import AxisMapping
from ..plane_errors import PlaneMemoryError, PlaneReadError
from ..planes import _position, format_bytes
from ..tiff_runs import stored_in_one_run
from ..window_source import _Source
from ..windows import _plan, _tiff_source, _zarr_source
from ..zarr_input import NgffImage
from .model import MaskFile
from .window import _mapping, _tiff_mapping

READ_FACTOR = 4
"""Peak bytes of one whole-plane read per byte its storage decodes for it
(:func:`.read.plane_read_pixels`), the plane kept included: measured 1.0 for a plane per
page, 2.5 to 3.6 for a tiled deflate page, 2.5 to 3.1 for a plane per OME-Zarr chunk, 1.0 to
3.1 for a volumetric TIFF read whole (its tiles counted padded) and 1.5 to 2.2 for an OME-Zarr
chunk of many planes."""


PAGES = (
    "Save the mask again as an uncompressed TIFF, or with one page per slice or time point: for "
    "an 8-bit or 16-bit mask, open it in Fiji and choose File > Save As > Tiff"
)
CHUNKS = "Save the label image again with chunks that each hold one slice or time point"
"""What to do about a refused TIFF mask, and about a refused OME-Zarr label image."""


class MaskMemoryError(PlaneMemoryError, ValueError):
    """Reading one plane of a mask would decode more than the memory limit allows."""


@dataclass(frozen=True)
class MaskParts:
    """An open mask whose planes are read in parts: its block reader and its axes."""

    source: _Source
    mapping: AxisMapping

    @property
    def decoded_pixels(self) -> int:
        """Return the pixels of every stored piece one plane crosses, each piece whole."""
        blocking, shape = self.source.layout.blocking, self.source.layout.shape
        down = math.ceil(shape[blocking.rows] / blocking.unit[0])
        across = math.ceil(shape[blocking.cols] / blocking.unit[1])
        return down * across * blocking.piece_nbytes // self.source.layout.dtype.itemsize

    def boxes(self) -> list[tuple[int, int, int, int]]:
        """Return the boxes a plane is read in: whole for TIFF, one chunk each for OME-Zarr.

        The TIFF reader decodes one strip or tile at a time whatever the box; zarr decodes every
        chunk of a box at once.
        """
        height, width = self.source.layout.plane_shape
        blocking = self.source.layout.blocking
        rows, cols = blocking.unit if blocking.kind == "zarr" else (height, width)
        return [
            (y, min(y + rows, height), x, min(x + cols, width))
            for y in range(0, height, rows)
            for x in range(0, width, cols)
        ]

    def memory_beside(self) -> int:
        """Return what reading a plane holds beside the plane itself, in bytes.

        The smaller of two upper bounds: the window reader's estimate, and what the mask step's
        plan counts for the same read (:data:`READ_FACTOR`), so a plane that plan allows is
        never refused here.
        """
        layout, box = self.source.layout, self.boxes()[0]
        plan = _plan(self.source, box, (0,), 0).memory_estimate
        if layout.blocking.kind == "zarr":  # each chunk's window is held beside the plane
            return plan
        counted = READ_FACTOR * self.decoded_pixels * layout.dtype.itemsize
        return min(plan, counted) - math.prod(layout.plane_shape) * layout.dtype.itemsize

    def read(self, wanted: Mapping[str, int | None], dtype: np.dtype) -> np.ndarray:
        """Return the plane at ``wanted`` Z and T as stored, in ``dtype`` (its own type).

        Raises
        ------
        PlaneReadError
            For a stored piece that is missing, damaged or cut short.
        """
        # An axis the mask lacks has no coordinate (``_wanted_plane`` allowed only None or 0).
        where = {r: wanted[r] if self.mapping.index_of(r) is not None else None for r in "ZT"}
        position = _position(self.source.layout, self.mapping, where)
        pixels = np.empty(self.source.layout.plane_shape, dtype=dtype)
        for y0, y1, x0, x1 in self.boxes():  # Y before X: ``_mapping`` refuses any other mask
            self.source.read(position, (y0, y1, x0, x1), (0,), [pixels[y0:y1, x0:x1]])
        return pixels


def tiff_parts(series: tifffile.TiffPageSeries, mask: MaskFile, path: Path) -> MaskParts | None:
    """Return the reader in parts of an open TIFF mask, or None when its storage allows none.

    Raises
    ------
    ValueError
        If the mask's plane is not the 2D plane its header gave (:func:`.window._mapping`).
    """
    try:
        mapping = _tiff_mapping(series, mask, path)
        return MaskParts(_tiff_source(series, mapping, path, 0), mapping)
    except PlaneReadError:  # not stored in parts the window reader takes
        return None


def zarr_parts(labels: NgffImage, mask: MaskFile, path: Path) -> MaskParts:
    """Return the reader in parts of an open OME-Zarr label image."""
    mapping = _mapping(labels.axes, labels.array.shape, labels.axes, mask)
    return MaskParts(_zarr_source(labels, mapping, path, 0), mapping)


def is_contiguous(series: tifffile.TiffPageSeries) -> bool:
    """Return whether a TIFF series is stored uncompressed, plane after plane, in one piece.

    tifffile looks at where each page starts; here every strip of every page listed is
    (:func:`..tiff_runs.stored_in_one_run`, issue #728).
    """
    if series.dataoffset is None or not series.keyframe.is_final:
        return False
    return all(page is not None and stored_in_one_run(page) for page in series.pages)


def contiguous_plane(
    series: tifffile.TiffPageSeries, axes: str, shape: tuple[int, ...], index: tuple
) -> np.ndarray:
    """Return the ``YX`` plane at ``index`` of a contiguous series, reading only where it is.

    ``index`` has a whole number for every axis but Y and X, and Y comes before X. A plane whose
    Y and X are the last axes is read in one piece; otherwise (time points stored inside each
    row, ``YTX``) the part of each row that holds it is read, one row at a time.

    Raises
    ------
    ValueError
        If the file ends before the plane does.
    """
    dtype = np.dtype(series.dtype).newbyteorder(series.keyframe.parent.byteorder)
    down = axes.index("Y")
    row_shape, row_index = shape[down + 1 :], index[down + 1 :]
    row = math.prod(row_shape)
    first = int(np.ravel_multi_index(index[:down], shape[:down])) if down else 0
    start = series.dataoffset + first * shape[down] * row * dtype.itemsize
    file = series.keyframe.parent.filehandle
    plane = np.empty((shape[down], shape[axes.index("X")]), dtype.newbyteorder("="))
    if plane.shape[1] == row:  # every other axis after Y has length 1
        file.read_array(dtype, offset=start, out=plane.view(dtype))  # swapped in place if needed
        return plane
    for y in range(shape[down]):
        pixels = file.read_array(dtype, row, start + y * row * dtype.itemsize)
        plane[y] = pixels.reshape(row_shape)[row_index]
    return plane


def memory_refusal(
    mask: MaskFile, needed: int, memory_limit: int, opened: int, stored: str, fix: str = PAGES
) -> MaskMemoryError:
    """Return the refusal of a mask whose plane needs more memory than the limit.

    ``opened`` is the size of all its planes in memory, in bytes, ``stored`` how it is kept, and
    ``fix`` what to save instead.
    """
    planes = " and ".join(
        f"{count} {name}"
        for count, name in zip(
            (mask.planes["Z"], mask.planes["T"]), ("depth slices", "time points"), strict=True
        )
        if count > 1
    )
    return MaskMemoryError(
        f"the mask {mask.path} ({stored}; {format_bytes(opened)} once opened) keeps its {planes} "
        "together, so opening one of them means opening many: that needs about "
        f"{format_bytes(needed)} of memory, more than the limit of {format_bytes(memory_limit)}. "
        "No pixel was read. A higher memory limit can be given to the mask step and to the mask "
        "conversion only: it does not help when the mask is read afterwards, here or in another "
        f"brick. {fix}. Then run preprocessing and the mask step again"
    )
