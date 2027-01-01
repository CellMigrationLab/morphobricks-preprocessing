"""Write one image as an OME-Zarr copy (OME-NGFF 0.5), plane by plane (contract §17).

The folder of these copies is the image bank: it is made before the run, which then reads it, and
its masks are put in it (:mod:`.image_bank`). A copy is written by
:func:`.conversion.convert_experiment` with ``store="ome-zarr"``: the same plan, lock,
work folder (``.partial``) and conversion record as the named-axis OME-TIFF copies, with these
writers in place of :mod:`.ome_tiff_copy`'s.

The store is written directly: a Zarr version 3 group with one array ``0``, compressed without
loss, in chunks of one plane by about 512 x 512 pixels that lie together in one file per image
(:mod:`.zarr_chunks`), so the same copy is the same bytes. It is the only form that is written;
OME-NGFF 0.4 is still read. Writing it needs the ``zarr`` extra with zarr 3, as reading it does
(:func:`can_write`). Small chunks let a later brick read a window of a large image by decoding
only the chunks under it (:mod:`.window_reader`). Each plane is written as it is read, block by
block (:meth:`.planes.Plane.blocks`, within the memory limit), and a chunk is written once its
pixels have arrived: a plane is never held whole unless it is read whole. One level only (no
pyramid): the brick reads level 0 alone (:data:`.windows.LEVEL`). The axes have the order that
OME-NGFF requires (:func:`ngff_order`). Each plane is the plane read under the
confirmed roles, bit for bit; a projected copy's planes are computed as in
:func:`.ome_tiff_copy.write_projected_copy`. The metadata follow the copy's layout
(:class:`.copy_axes.CopyLayout`): the axes by role with their units, the level-0 ``scale`` from
the pixel sizes (an unknown size is the placeholder 1, named under ``metadata`` /
``unknown_scale`` so it is read as unknown, :mod:`.physical_sizes`), the channel names under
``omero`` (with the ``color`` and ``window`` OME-NGFF requires: white and the pixel type's
whole range, never read from the pixels), and a projected copy's description under
``morphobricks``. Significant bits cannot be stated in OME-NGFF and are not written (the
record says so).

A copy's name is the image's with ``.ome.zarr`` in place of its TIFF extension
(:func:`zarr_copy_name`), so its position ID is unchanged; the record keeps the source's own
path (:attr:`.conversion_record.CopyEntry.source_relative_path`).
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

import numpy as np

from ._io import free_space
from .axes import AxisMapping
from .conversion_issues import INSTALL_ZARR
from .copy_axes import CopyLayout
from .image_names import position_id
from .metadata import TiffMetadata
from .ome_tiff_copy import CopyWriteError
from .physical_sizes import UNKNOWN_SCALE_KEY
from .plane_issues import format_bytes
from .planes import DEFAULT_MEMORY_LIMIT, iter_planes, read_plane
from .planned_copy import PlannedCopy
from .projection import PlaneAccumulator
from .projection_record import ProjectionEntry, projection_description
from .zarr_chunks import ZSTD_LEVEL, ArrayWriter, chunk_grid
from .zarr_input import ZarrUnavailableError, _zarr_major

OME_TIFF = "ome-tiff"
"""The store of a named-axis copy written as OME-TIFF (the default)."""
OME_ZARR = "ome-zarr"
"""The store of a copy written as OME-Zarr."""
STORES = (OME_TIFF, OME_ZARR)
ZARR_COPY_SUFFIX = ".ome.zarr"
NGFF_VERSION = "0.5"
_AXIS_TYPES = {"T": "time", "C": "channel", "Z": "space", "Y": "space", "X": "space"}
"""The type of each axis, in the order OME-NGFF requires: time, channel, then space."""
OMERO_COLOUR = "FFFFFF"
"""The ``color`` of every ``omero`` channel (required by OME-NGFF; display only)."""


def zarr_copy_name(relative_path: str) -> str:
    """Return the OME-Zarr copy's path for an image: the same folder and position ID."""
    folder, _, _name = relative_path.rpartition("/")
    name = position_id(relative_path) + ZARR_COPY_SUFFIX
    return f"{folder}/{name}" if folder else name


def bank_folder(root: Path, made: str = "") -> Path:
    """Return the image bank's folder: beside the experiment, so that every run on it shares it.

    ``made`` names the projection the images of the bank are, if any.
    """
    return root.with_name(f"{root.name}{made and '_'}{made}_image_bank")


def space_text(files: Iterable[TiffMetadata], folder: Path) -> str:
    """Say how much room an image bank takes at most: its pixels before they are compressed."""
    need = sum(math.prod(f.shape) * np.dtype(f.dtype).itemsize for f in files if f.readable)
    free = free_space(folder)
    room = "" if free is None else f" ({format_bytes(free)} free there)"
    return f"It takes at most {format_bytes(need)}{room}."


def can_write() -> bool:
    """Return True with zarr 3, which reads the copies, and a numcodecs that writes them.

    An upgrade of zarr 2 to zarr 3 can leave a numcodecs without the checksum of a shard.
    """
    try:
        from numcodecs import CRC32C  # noqa: F401

        return _zarr_major() >= 3
    except (ImportError, ZarrUnavailableError):
        return False


def ngff_order(axes: str, shape: tuple[int, ...]) -> tuple[str, tuple[int, ...]]:
    """Return axes and their lengths in the order OME-NGFF requires: time, channel, space."""
    order = "".join(axis for axis in _AXIS_TYPES if axis in axes)
    return order, tuple(shape[axes.index(axis)] for axis in order)


def as_zarr_copy(planned: PlannedCopy) -> PlannedCopy:
    """Return a planned OME-TIFF copy as the same copy written as OME-Zarr.

    A byte-for-byte copy (an excluded image, an OME-Zarr image) is left as it is. The entry
    takes the copy's name and keeps the source's path; significant bits are not carried. The
    axes take the order of OME-NGFF (:func:`ngff_order`).
    """
    if planned.layout is None:
        return planned
    source = planned.entry.relative_path
    axes, shape = ngff_order(planned.layout.axes, planned.layout.shape)
    entry = replace(
        planned.entry,
        relative_path=zarr_copy_name(source),
        source_relative_path=source,
        copy_axes=axes,
        significant_bits=None,
    )
    layout = replace(planned.layout, axes=axes, shape=shape, significant_bits=None)
    return replace(planned, entry=entry, layout=layout, store=OME_ZARR)


def _window(dtype: np.dtype) -> dict:
    """Return an ``omero`` channel window: the pixel type's whole range (display only).

    OME-NGFF requires a ``window`` and a ``color`` for every ``omero`` channel. Neither is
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
    """Return the group's attributes: OME-NGFF multiscales, channel names, description."""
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
        "axes": axes,
        "datasets": [
            {"path": "0", "coordinateTransformations": [{"type": "scale", "scale": scale}]}
        ],
    }
    if unknown:
        multiscale["metadata"] = {UNKNOWN_SCALE_KEY: unknown}
    ome: dict = {"version": NGFF_VERSION, "multiscales": [multiscale]}
    if layout.channel_names:
        window = _window(dtype)
        ome["omero"] = {
            "channels": [
                {"color": OMERO_COLOUR, "label": name, "window": dict(window)}
                for name in layout.channel_names
            ]
        }
    made = {"morphobricks": {"description": description}} if description else {}
    return {"ome": ome, **made}


def _json(path: Path, data: dict) -> None:
    """Write metadata as sorted JSON with LF line endings (the same data, the same bytes)."""
    text = json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_bytes(text.encode("utf-8"))


def _node(folder: Path, kind: str, **metadata: object) -> None:
    """Write the ``zarr.json`` of a group or an array."""
    _json(folder / "zarr.json", {"zarr_format": 3, "node_type": kind, **metadata})


def _lay_out(
    target: Path, layout: CopyLayout, dtype: np.dtype, description: str | None
) -> ArrayWriter:
    """Write the metadata of a copy and return the writer of its pixels."""
    array = target / "0"
    array.mkdir(parents=True)
    _node(target, "group", attributes=_metadata(layout, dtype, description))
    chunks, per_shard = chunk_grid(layout.shape)
    little = {"name": "bytes", "configuration": {"endian": "little"}}
    zstd = {"name": "zstd", "configuration": {"level": ZSTD_LEVEL, "checksum": False}}
    sharding = {
        "chunk_shape": chunks,
        "codecs": [little, zstd],
        "index_codecs": [little, {"name": "crc32c"}],
        "index_location": "end",
    }
    shard = [n * side for n, side in zip(per_shard, chunks, strict=True)]
    _node(
        array,
        "array",
        shape=layout.shape,
        data_type=dtype.name,
        chunk_grid={"name": "regular", "configuration": {"chunk_shape": shard}},
        chunk_key_encoding={"name": "default", "configuration": {"separator": "/"}},
        fill_value=False if dtype.kind == "b" else 0,
        codecs=[{"name": "sharding_indexed", "configuration": sharding}],
        dimension_names=[role.lower() for role in layout.axes],
    )
    return ArrayWriter(array, layout.shape, _stored(dtype))


def _stored(dtype: np.dtype) -> np.dtype:
    """Return the pixel type as the store holds it: little-endian."""
    return dtype.newbyteorder("<") if dtype.itemsize > 1 else dtype


def _little(pixels: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Return pixels of exactly ``dtype`` as little-endian values; never a cast."""
    if pixels.dtype != dtype:
        raise CopyWriteError(f"a plane is {pixels.dtype}, not {dtype} as its header said")
    return pixels.astype(_stored(dtype), copy=False)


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
        Working-memory limit per plane, which is only read (``measure=False``). Beside it, one
        row of chunks (about 512 rows of the image) waits until it is complete.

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
    roles = [role.lower() for role in layout.axes[:-2]]
    for plane in iter_planes(source, mapping, memory_limit=memory_limit, measure=False):
        with array.plane(tuple(int(plane.coordinates[role]) for role in roles)) as chunks:
            for block in plane.blocks():
                chunks.write(block.y, block.x, _little(block.pixels, dtype))
        del block, plane  # let go before the next one is read, as its plan counts
    array.close()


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
        with array.plane(position) as chunks:
            chunks.write(0, 0, _little(running.result(), out))
    array.close()


__all__ = [
    "INSTALL_ZARR",
    "NGFF_VERSION",
    "OMERO_COLOUR",
    "OME_TIFF",
    "OME_ZARR",
    "STORES",
    "ZARR_COPY_SUFFIX",
    "as_zarr_copy",
    "bank_folder",
    "can_write",
    "ngff_order",
    "space_text",
    "write_named_zarr",
    "write_projected_zarr",
    "zarr_copy_name",
]
