"""Write one image as an OME-Zarr copy (OME-NGFF 0.4), plane by plane (contract §17).

Owner (11 November 2026): the notebook can also save the experiment as OME-Zarr, once the axes
are confirmed, as a recorded conversion. A copy is written by
:func:`.conversion.convert_experiment` with ``store="ome-zarr"``: the same plan, lock,
work folder (``.partial``) and conversion record as the named-axis OME-TIFF copies, with these
writers in place of :mod:`.ome_tiff_copy`'s.

The store is written directly (no ``zarr`` package is needed to write it; reading it needs the
``zarr`` extra, as for any OME-Zarr image): a Zarr version 2 group with one array ``0``,
uncompressed, little-endian, in chunks of one plane by at most :data:`CHUNK_SIDE` rows and
columns (``1 x ... x 1024 x 1024``, :func:`chunk_shape`), so every chunk has a fixed file and
the same copy is the same bytes. Spatial chunks let a later brick read a window of a large
image by decoding only the chunks under it (:mod:`.window_reader`): a whole plane in one chunk
had to be decoded whole for every window, which no memory limit could serve on a slide
(v0.10.1). Each plane is written as it is read, block by block (:meth:`.planes.Plane.blocks`,
within the memory limit), each block's part of each chunk written in place: a plane is never
held whole unless it is read whole. One level only (no pyramid): the brick reads level 0 alone
(:data:`.windows.LEVEL`). Each plane is the plane read under the
confirmed roles, bit for bit; a projected copy's planes are computed as in
:func:`.ome_tiff_copy.write_projected_copy`. The metadata follow the copy's layout
(:class:`.copy_axes.CopyLayout`): the axes by role with their units, the level-0 ``scale`` from
the pixel sizes (an unknown size is the placeholder 1, named under ``metadata`` /
``unknown_scale`` so it is read as unknown, :mod:`.physical_sizes`), the channel names under
``omero`` (with the ``color`` and ``window`` OME-NGFF 0.4 requires: white and the pixel type's
whole range, never read from the pixels), and a projected copy's description under
``morphobricks``. Significant bits cannot be stated in OME-NGFF 0.4 and are not written (the
record says so).

A copy's name is the image's with ``.ome.zarr`` in place of its TIFF extension
(:func:`zarr_copy_name`), so its position ID is unchanged; the record keeps the source's own
path (:attr:`.conversion_record.CopyEntry.source_relative_path`).
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from typing import BinaryIO

import numpy as np

from .axes import AxisMapping
from .copy_axes import CopyLayout
from .image_names import position_id
from .ome_tiff_copy import CopyWriteError
from .physical_sizes import UNKNOWN_SCALE_KEY
from .planes import DEFAULT_MEMORY_LIMIT, iter_planes, read_plane
from .planned_copy import PlannedCopy
from .projection import PlaneAccumulator
from .projection_record import ProjectionEntry, projection_description

NOTEBOOK_FOLDER_NAME = "ome_zarr"
"""The folder of OME-Zarr copies the notebook writes in the output folder (*Images*: a copy as
OME-Zarr, :mod:`.notebook_zarr_copy`). Here, outside the notebook, so that :mod:`.log_target`
protects it without importing a UI module."""

OME_TIFF = "ome-tiff"
"""The store of a named-axis copy written as OME-TIFF (the default)."""
OME_ZARR = "ome-zarr"
"""The store of a copy written as OME-Zarr."""
STORES = (OME_TIFF, OME_ZARR)
ZARR_COPY_SUFFIX = ".ome.zarr"
NGFF_VERSION = "0.4"
_AXIS_TYPES = {"T": "time", "C": "channel", "Z": "space", "Y": "space", "X": "space"}
BITS_NOT_WRITTEN = "OME-NGFF 0.4 has no field for significant bits"
CHUNK_SIDE = 1024
"""The largest chunk along Y and along X of an OME-Zarr copy (one plane along every other axis).

1024 x 1024 is bioformats2raw's default and common practice for OME-NGFF 0.4 images: 1 MiB
(``uint8``) to 8 MiB (``float64``) per chunk, so a window reader decodes a few MiB per chunk it
touches, while a slide of 100,000 x 100,000 pixels has about 10,000 chunk files per plane."""
OMERO_COLOUR = "FFFFFF"
"""The ``color`` of every ``omero`` channel (required by OME-NGFF 0.4; display only)."""


def zarr_copy_name(relative_path: str) -> str:
    """Return the OME-Zarr copy's path for an image: the same folder and position ID."""
    folder, _, _name = relative_path.rpartition("/")
    name = position_id(relative_path) + ZARR_COPY_SUFFIX
    return f"{folder}/{name}" if folder else name


def as_zarr_copy(planned: PlannedCopy) -> PlannedCopy:
    """Return a planned OME-TIFF copy as the same copy written as OME-Zarr.

    A byte-for-byte copy (an excluded image, an OME-Zarr image) is left as it is. The entry
    takes the copy's name and keeps the source's path; significant bits are not carried.
    """
    if planned.layout is None:
        return planned
    source = planned.entry.relative_path
    entry = replace(
        planned.entry,
        relative_path=zarr_copy_name(source),
        source_relative_path=source,
        significant_bits=None,
    )
    layout = replace(planned.layout, significant_bits=None)
    return replace(planned, entry=entry, layout=layout, store=OME_ZARR)


def _window(dtype: np.dtype) -> dict:
    """Return an ``omero`` channel window: the pixel type's whole range (display only).

    OME-NGFF 0.4 requires a ``window`` and a ``color`` for every ``omero`` channel. Neither is
    read from the pixels: the window is the type's own range, so nothing about the data (no
    contrast, no normalization) is stated, and the same copy stays the same bytes.
    """
    if dtype.kind in "iu":
        low, high = int(np.iinfo(dtype).min), int(np.iinfo(dtype).max)
    elif dtype.kind == "f":
        low, high = float(np.finfo(dtype).min), float(np.finfo(dtype).max)
    else:  # a boolean image: off and on
        low, high = 0, 1
    return {"min": low, "max": high, "start": low, "end": high}


def _metadata(layout: CopyLayout, dtype: np.dtype, description: str | None) -> dict:
    """Return the group's attributes: OME-NGFF 0.4 multiscales, channel names, description."""
    sizes = {size.role: size for size in layout.sizes}
    axes, scale, unknown = [], [], []
    for role in layout.axes:
        axis = {"name": role.lower(), "type": _AXIS_TYPES[role]}
        size = sizes.get(role)
        if role != "C" and (size is None or size.value is None):
            unknown.append(role.lower())
        if size is not None and size.value is not None:
            axis["unit"] = size.unit
        axes.append(axis)
        scale.append(float(size.value) if size is not None and size.value is not None else 1.0)
    multiscale: dict = {
        "version": NGFF_VERSION,
        "axes": axes,
        "datasets": [
            {"path": "0", "coordinateTransformations": [{"type": "scale", "scale": scale}]}
        ],
    }
    if unknown:
        multiscale["metadata"] = {UNKNOWN_SCALE_KEY: unknown}
    attrs: dict = {"multiscales": [multiscale]}
    if layout.channel_names:
        window = _window(dtype)
        attrs["omero"] = {
            "channels": [
                {"color": OMERO_COLOUR, "label": name, "window": dict(window)}
                for name in layout.channel_names
            ]
        }
    if description:
        attrs["morphobricks"] = {"description": description}
    return attrs


def _json(path: Path, data: dict) -> None:
    """Write metadata as sorted JSON with LF line endings (the same data, the same bytes)."""
    text = json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_bytes(text.encode("utf-8"))


def chunk_shape(shape: tuple[int, ...]) -> tuple[int, ...]:
    """Return the chunks of a copy of ``shape``: 1 along each leading axis, at most 1024 in Y, X."""
    *leading, rows, cols = shape
    return (*([1] * len(leading)), min(rows, CHUNK_SIDE), min(cols, CHUNK_SIDE))


def _lay_out(target: Path, layout: CopyLayout, dtype: np.dtype, description: str | None) -> Path:
    """Write the store's metadata and return the folder of the array's chunks."""
    target.mkdir(parents=True)
    array = target / "0"
    array.mkdir()
    _json(target / ".zgroup", {"zarr_format": 2})
    _json(target / ".zattrs", _metadata(layout, dtype, description))
    stored = dtype.newbyteorder("<") if dtype.itemsize > 1 else dtype
    _json(
        array / ".zarray",
        {
            "zarr_format": 2,
            "shape": list(layout.shape),
            "chunks": list(chunk_shape(layout.shape)),
            "dtype": stored.str,
            "compressor": None,
            "filters": None,
            "fill_value": 0,
            "order": "C",
            "dimension_separator": "/",
        },
    )
    return array


class _PlaneChunks:
    """The chunk files of one plane, written in place block by block (never the whole plane).

    Each chunk file is created at its full size (an edge chunk too, as Zarr version 2 stores
    it, its outside zero, the ``fill_value``) the first time a block reaches it; each block's
    part of it is written at its place. Files of the chunk rows a block no longer reaches are
    closed, so a plane read in bands holds about two rows of chunk files open at once.
    """

    def __init__(
        self, array: Path, position: tuple[int, ...], chunks: tuple[int, int], dtype: np.dtype
    ) -> None:
        self.folder = array.joinpath(*(str(i) for i in position))
        self.chunks, self.itemsize = chunks, dtype.itemsize
        self.open: dict[tuple[int, int], BinaryIO] = {}
        self.made: set[tuple[int, int]] = set()

    def _file(self, key: tuple[int, int]) -> BinaryIO:
        """Return the open file of the chunk at ``key`` (its grid row and column)."""
        stream = self.open.get(key)
        if stream is not None:
            return stream
        path = self.folder / str(key[0]) / str(key[1])
        if key in self.made:
            stream = open(path, "r+b")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            stream = open(path, "w+b")
            stream.truncate(self.chunks[0] * self.chunks[1] * self.itemsize)
            self.made.add(key)
        self.open[key] = stream
        return stream

    def _drop(self, below: int) -> None:
        """Close the files of the chunk rows above grid row ``below``."""
        for key in [key for key in self.open if key[0] < below]:
            self.open.pop(key).close()

    def write(self, y: int, x: int, pixels: np.ndarray) -> None:
        """Write the stored values ``pixels`` (little-endian) at row ``y`` and column ``x``."""
        ch, cw = self.chunks
        height, width = pixels.shape
        self._drop(y // ch)
        for gy in range(y // ch, -(-(y + height) // ch)):
            a, b = max(y, gy * ch), min(y + height, (gy + 1) * ch)
            for gx in range(x // cw, -(-(x + width) // cw)):
                c, d = max(x, gx * cw), min(x + width, (gx + 1) * cw)
                part = pixels[a - y : b - y, c - x : d - x]
                stream = self._file((gy, gx))
                start = ((a - gy * ch) * cw + (c - gx * cw)) * self.itemsize
                if d - c == cw:  # whole chunk rows: one contiguous run of the file
                    stream.seek(start)
                    stream.write(memoryview(np.ascontiguousarray(part)).cast("B"))
                    continue
                for r in range(b - a):
                    stream.seek(start + r * cw * self.itemsize)
                    stream.write(memoryview(np.ascontiguousarray(part[r])).cast("B"))

    def close(self) -> None:
        """Close every chunk file still open."""
        while self.open:
            self.open.popitem()[1].close()


def _little(pixels: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Return pixels of exactly ``dtype`` as contiguous little-endian values; never a cast."""
    if pixels.dtype != dtype:
        raise CopyWriteError(f"a plane is {pixels.dtype}, not {dtype} as its header said")
    stored = dtype.newbyteorder("<") if dtype.itemsize > 1 else dtype
    return np.ascontiguousarray(pixels).astype(stored, copy=False)


def write_named_zarr(
    source: str | os.PathLike,
    target: str | os.PathLike,
    layout: CopyLayout,
    mapping: AxisMapping,
    *,
    dtype: np.dtype,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> None:
    """Write ``source``, read under ``mapping``, to ``target`` as an OME-Zarr image.

    Parameters
    ----------
    source
        The TIFF image.
    target
        The folder to write (the caller's folder in its work folder); it must not exist.
    layout
        The copy's axes, shape and metadata (:func:`.copy_axes.copy_layout`).
    mapping
        The image's own confirmed mapping.
    dtype
        The pixel type the inspected header gives; a plane of another type is refused.
    memory_limit
        Working-memory limit per plane, which is only read (``measure=False``).

    Raises
    ------
    PlaneReadError
        If the source cannot be read under ``mapping`` within the memory limit.
    CopyWriteError
        If a plane is not of ``dtype``.
    OSError
        If the store cannot be written.
    """
    dtype = np.dtype(dtype)
    array = _lay_out(Path(target), layout, dtype, layout.description)
    chunks = chunk_shape(layout.shape)[-2:]
    roles = [role.lower() for role in layout.axes[:-2]]
    for plane in iter_planes(source, mapping, memory_limit=memory_limit, measure=False):
        position = tuple(int(plane.coordinates[role]) for role in roles)
        files = _PlaneChunks(array, position, chunks, dtype)
        try:
            for block in plane.blocks():
                files.write(block.y, block.x, _little(block.pixels, dtype))
        finally:
            files.close()
        del block, plane  # let go before the next one is read, as its plan counts


def write_projected_zarr(
    source: str | os.PathLike,
    target: str | os.PathLike,
    layout: CopyLayout,
    mapping: AxisMapping,
    details: ProjectionEntry,
    *,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> None:
    """Write the Z projection of ``source`` to ``target`` as a 2-D OME-Zarr image.

    The planes are computed exactly as :func:`.ome_tiff_copy.write_projected_copy` computes
    them (the slices ``details.z_range`` of each (t, c), ascending, into one running plane);
    the store's ``morphobricks`` attribute says how the copy was made.

    Raises
    ------
    PlaneReadError, CopyWriteError, ProjectionRefused, OSError
        As :func:`.ome_tiff_copy.write_projected_copy`.
    """
    start, stop = details.z_range
    out = np.dtype(details.output_dtype)
    array = _lay_out(Path(target), layout, out, projection_description(details))
    chunks = chunk_shape(layout.shape)[-2:]
    roles = [role.lower() for role in layout.axes[:-2]]
    has_z = mapping.index_of("Z") is not None
    for position in np.ndindex(*layout.shape[:-2]):
        where = dict(zip(roles, position, strict=True))
        running = PlaneAccumulator(
            layout.plane_shape, details.source_dtype, details.method, stop - start
        )
        for z in range(start, stop):
            plane = read_plane(
                source,
                mapping,
                z=z if has_z else None,
                c=where.get("c"),
                t=where.get("t"),
                memory_limit=memory_limit,
            )
            if plane.pixels is None:
                raise CopyWriteError(f"a plane of {source} does not fit the memory limit")
            running.add(plane.pixels)
        files = _PlaneChunks(array, tuple(int(i) for i in position), chunks, out)
        try:
            files.write(0, 0, _little(running.result(), out))
        finally:
            files.close()


__all__ = [
    "BITS_NOT_WRITTEN",
    "CHUNK_SIDE",
    "NGFF_VERSION",
    "OMERO_COLOUR",
    "OME_TIFF",
    "OME_ZARR",
    "STORES",
    "ZARR_COPY_SUFFIX",
    "as_zarr_copy",
    "chunk_shape",
    "write_named_zarr",
    "write_projected_zarr",
    "zarr_copy_name",
]
