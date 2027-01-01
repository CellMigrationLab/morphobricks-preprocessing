"""Write one image as an OME-Zarr copy (OME-NGFF 0.4), plane by plane (contract §17).

The images of the image bank (:mod:`.image_bank`) are written here too, as OME-NGFF 0.5 in shards.

Owner (11 November 2026): the notebook can also save the experiment as OME-Zarr, once the axes
are confirmed, as a recorded conversion. A copy is written by
:func:`.conversion.convert_experiment` with ``store="ome-zarr"``: the same plan, lock,
work folder (``.partial``) and conversion record as the named-axis OME-TIFF copies, with these
writers in place of :mod:`.ome_tiff_copy`'s.

The store is written directly: a Zarr version 2 group with one array ``0``, compressed without
loss when the ``zarr`` extra is installed (reading needs it, writing does not), little-endian, in
chunks of one plane by about :data:`CHUNK_SIDE` rows and columns that fit the image
(:func:`chunk_shape`), so every chunk has a fixed file and the same copy is the same bytes
(:mod:`.zarr_chunks`). Spatial chunks let a later brick read a window of a large
image by decoding only the chunks under it (:mod:`.window_reader`): a whole plane in one chunk
had to be decoded whole for every window, which no memory limit could serve on a slide
(v0.10.1). Each plane is written as it is read, block by block (:meth:`.planes.Plane.blocks`,
within the memory limit), and a chunk is written once its pixels have arrived: a plane is never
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
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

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
from .zarr_chunks import BIT_SHUFFLE, BLOSC, SHARD_CHUNKS, ArrayWriter, encoder, fitted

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
"""The type of each axis, in the order OME-NGFF requires: time, channel, then space."""
CHUNK_SIDE = 1024
"""About the side of a chunk along Y and X of an OME-Zarr copy (one plane along every other axis).

1024 x 1024 is bioformats2raw's default and common practice for OME-NGFF 0.4 images: 1 MiB
(``uint8``) to 8 MiB (``float64``) per chunk, so a window reader decodes a few MiB per chunk it
touches, while a slide of 100,000 x 100,000 pixels has about 10,000 chunk files per plane."""
BANK_CHUNK_SIDE = 256
"""About the side of a chunk of the image bank, which is read in windows the size of a cell."""
OMERO_COLOUR = "FFFFFF"
"""The ``color`` of every ``omero`` channel (required by OME-NGFF 0.4; display only)."""


def zarr_copy_name(relative_path: str) -> str:
    """Return the OME-Zarr copy's path for an image: the same folder and position ID."""
    folder, _, _name = relative_path.rpartition("/")
    name = position_id(relative_path) + ZARR_COPY_SUFFIX
    return f"{folder}/{name}" if folder else name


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
    source, (axes, shape) = (
        planned.entry.relative_path,
        ngff_order(planned.layout.axes, planned.layout.shape),
    )
    entry = replace(
        planned.entry,
        relative_path=zarr_copy_name(source),
        source_relative_path=source,
        copy_axes=axes,
        significant_bits=None,
    )
    layout = replace(planned.layout, axes=axes, shape=shape, significant_bits=None)
    return replace(planned, entry=entry, layout=layout, store=OME_ZARR)


def compression_note(store: str | None) -> str:
    """Return what to say of OME-Zarr copies written without the ``zarr`` extra, else nothing."""
    if store != OME_ZARR or encoder() is not None:
        return ""
    return (
        "\n\nThe copies are stored without compression. With the zarr extra "
        '(pip install "morphobricks-preprocessing[zarr]") they are smaller.'
    )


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


def chunk_shape(shape: tuple[int, ...], side: int = CHUNK_SIDE) -> tuple[int, ...]:
    """Return the chunks of a copy: 1 along each leading axis, about ``side`` in Y and X."""
    return (*([1] * (len(shape) - 2)), *(fitted(length, side) for length in shape[-2:]))


def _lay_out(
    target: Path, layout: CopyLayout, dtype: np.dtype, description: str | None
) -> ArrayWriter:
    """Write the metadata of a copy (OME-NGFF 0.4, Zarr 2) and return the writer of its pixels."""
    target.mkdir(parents=True)
    array = target / "0"
    array.mkdir()
    _json(target / ".zgroup", {"zarr_format": 2})
    _json(target / ".zattrs", _metadata(layout, dtype, description))
    stored, chunks = _stored(dtype), chunk_shape(layout.shape)
    _json(
        array / ".zarray",
        {
            "zarr_format": 2,
            "shape": list(layout.shape),
            "chunks": list(chunks),
            "dtype": stored.str,
            "compressor": {"id": "blosc", "shuffle": BIT_SHUFFLE, **BLOSC} if encoder() else None,
            "filters": None,
            "fill_value": 0,
            "order": "C",
            "dimension_separator": "/",
        },
    )
    return ArrayWriter(array, layout.shape, chunks, stored)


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
        row of chunks (about 1024 rows of the image) waits until it is complete.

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
    write_planes(array, source, layout, mapping, dtype, memory_limit)


def write_planes(
    array: ArrayWriter,
    source: str | os.PathLike,
    layout: CopyLayout,
    mapping: AxisMapping,
    dtype: np.dtype,
    memory_limit: int,
) -> None:
    """Write every plane of ``source``, each read only, at its place in the array."""
    roles = [role.lower() for role in layout.axes[:-2]]
    for plane in iter_planes(source, mapping, memory_limit=memory_limit, measure=False):
        with array.plane(tuple(int(plane.coordinates[role]) for role in roles)) as chunks:
            for block in plane.blocks():
                chunks.write(block.y, block.x, _little(block.pixels, dtype))
        del block, plane  # let go before the next one is read, as its plan counts
    array.close()


def start_bank_image(target: Path, layout: CopyLayout, dtype: np.dtype) -> ArrayWriter:
    """Write the metadata of an image of the image bank: OME-NGFF 0.5, one shard for the image.

    Its ``labels`` follow with :func:`start_bank_labels`. The caller writes the group's own
    metadata last (:func:`finish_bank_image`), so an image without it is not whole.
    """
    return _sharded(target / "0", layout, dtype)


def start_bank_labels(target: Path, name: str, layout: CopyLayout, dtype: np.dtype) -> ArrayWriter:
    """Write the metadata of a label image of an image of the bank; return its pixels' writer."""
    group = target / "labels" / name
    writer = _sharded(group / "0", layout, dtype)
    _group(group, {**_ngff_05(layout, dtype), "image-label": {"source": {"image": "../../"}}})
    return writer


def finish_bank_image(
    target: Path, layout: CopyLayout, dtype: np.dtype, labels: Sequence[str], record: dict
) -> None:
    """Write the metadata that make a bank's image whole; ``record`` says what it was made of."""
    if labels:
        _group(target / "labels", {"version": "0.5", "labels": list(labels)})
    _group(target, _ngff_05(layout, dtype), morphobricks=record)


def _ngff_05(layout: CopyLayout, dtype: np.dtype) -> dict:
    """Return the ``ome`` attribute: the metadata of 0.4, with the version stated once."""
    found = _metadata(layout, dtype, None)
    del found["multiscales"][0]["version"]
    return {"version": "0.5", **found}


def _group(folder: Path, ome: dict, **others: dict) -> None:
    attributes = {"ome": ome, **others}
    _json(folder / "zarr.json", {"zarr_format": 3, "node_type": "group", "attributes": attributes})


def _sharded(array: Path, layout: CopyLayout, dtype: np.dtype) -> ArrayWriter:
    """Write the metadata of a Zarr 3 array whose chunks lie together in shards."""
    *leading, rows, cols = layout.shape
    chunks = chunk_shape(layout.shape, BANK_CHUNK_SIDE)
    grid = [
        min(-(-n // side), SHARD_CHUNKS) for n, side in zip((rows, cols), chunks[-2:], strict=True)
    ]
    per_shard = (*leading, *grid)
    little = {"name": "bytes", "configuration": {"endian": "little"}}
    blosc = {"typesize": dtype.itemsize, "shuffle": "bitshuffle", **BLOSC}
    sharding = {
        "chunk_shape": list(chunks),
        "codecs": [little, {"name": "blosc", "configuration": blosc}],
        "index_codecs": [little, {"name": "crc32c"}],
        "index_location": "end",
    }
    shard = [n * side for n, side in zip(per_shard, chunks, strict=True)]
    array.mkdir(parents=True)
    _json(
        array / "zarr.json",
        {
            "zarr_format": 3,
            "node_type": "array",
            "shape": list(layout.shape),
            "data_type": dtype.name,
            "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": shard}},
            "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
            "fill_value": False if dtype.kind == "b" else 0,
            "codecs": [{"name": "sharding_indexed", "configuration": sharding}],
            "dimension_names": [role.lower() for role in layout.axes],
            "attributes": {"morphobricks": {"image_bank": True}},
        },
    )
    return ArrayWriter(array, layout.shape, chunks, _stored(dtype), per_shard)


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
        with array.plane(position) as plane:
            plane.write(0, 0, _little(running.result(), out))
    array.close()


__all__ = [
    "CHUNK_SIDE",
    "NGFF_VERSION",
    "OMERO_COLOUR",
    "OME_TIFF",
    "OME_ZARR",
    "STORES",
    "ZARR_COPY_SUFFIX",
    "as_zarr_copy",
    "chunk_shape",
    "compression_note",
    "finish_bank_image",
    "ngff_order",
    "start_bank_image",
    "start_bank_labels",
    "write_planes",
    "write_named_zarr",
    "write_projected_zarr",
    "zarr_copy_name",
]
