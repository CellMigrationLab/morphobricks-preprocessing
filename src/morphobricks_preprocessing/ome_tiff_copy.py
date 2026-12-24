"""Write one image as a named-axis OME-TIFF copy, plane by plane (design v0.4 §5).

The planes are read with the run's reader under the confirmed roles
(:func:`.planes.iter_planes`), so each copy plane is the plane the run would read, value for
value: same pixel type, no rescaling, no rounding. Planes over the memory limit are read in
blocks, as the run reads them, and each block is written to its place in the file: no plane
is ever held whole when the run would not hold it. The copy is uncompressed, so every plane
has a fixed place in the file, and BigTIFF when it would not fit a classic TIFF.
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid5

import numpy as np
import tifffile

from .axes import AxisMapping
from .copy_axes import CopyLayout
from .planes import DEFAULT_MEMORY_LIMIT, Block, iter_planes, read_plane
from .projection import PlaneAccumulator
from .projection_record import ProjectionEntry, projection_description

BIGTIFF_FROM = 2**32 - 2**25
"""Copies whose file would take more bytes than this are written as BigTIFF (a classic
TIFF addresses at most 4 GiB; the margin leaves room for the header and the OME-XML)."""

PAGE_OVERHEAD = 1024
"""Bytes allowed per page for its directory and tags besides its pixels (``tifffile``
writes about 170 in an uncompressed OME-TIFF), so that many small pages cannot overflow a
classic TIFF whose pixels alone would fit."""


UUID_NAMESPACE = UUID("6d6f7270-686f-4272-6963-6b7350726f6a")
"""The namespace of the OME-XML UUID of a projected copy (a name-based UUID of its
description: the same projection of the same source is the same file)."""


class CopyWriteError(OSError):
    """Raised when a copy cannot be written as planned."""


def copy_nbytes(layout: CopyLayout, dtype: np.dtype) -> int:
    """Return the bytes the pixels of a copy take.

    Parameters
    ----------
    layout
        The copy's layout.
    dtype
        Its pixel type.

    Returns
    -------
    int
    """
    count = 1
    for length in layout.shape:
        count *= length
    return count * np.dtype(dtype).itemsize


def needs_bigtiff(layout: CopyLayout, dtype: np.dtype) -> bool:
    """Return True when a copy would not fit a classic TIFF, its pages' directories counted.

    Parameters
    ----------
    layout
        The copy's layout.
    dtype
        Its pixel type.

    Returns
    -------
    bool
    """
    return copy_nbytes(layout, dtype) + layout.plane_count * PAGE_OVERHEAD > BIGTIFF_FROM


def write_named_copy(
    source: str | os.PathLike,
    target: str | os.PathLike,
    layout: CopyLayout,
    mapping: AxisMapping,
    *,
    dtype: np.dtype,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> None:
    """Write ``source``, read under ``mapping``, to ``target`` as a named-axis OME-TIFF.

    Parameters
    ----------
    source
        The TIFF image.
    target
        The file to write (the caller's file in its work folder); replaced if it exists.
    layout
        The copy's axes, shape and metadata (:func:`.copy_axes.copy_layout`).
    mapping
        The image's own confirmed mapping.
    dtype
        The pixel type the inspected header gives (native byte order): the header is not
        read again for it (issue #96), and a plane of another type is refused, never cast.
    memory_limit
        Working-memory limit per plane, which is only read (``measure=False``).

    Raises
    ------
    PlaneReadError
        If the source cannot be read under ``mapping`` within the memory limit.
    CopyWriteError
        If the planes do not lie where the file was laid out, or are not of ``dtype``.
    OSError
        If the file cannot be written.
    """
    dtype = np.dtype(dtype)
    offset, _ = tifffile.imwrite(
        target,
        shape=layout.shape,
        dtype=dtype,
        ome=True,
        photometric="minisblack",
        bigtiff=needs_bigtiff(layout, dtype),
        metadata=layout.ome_metadata(),
        returnoffset=True,
    )
    rows, cols = layout.plane_shape
    plane_nbytes = rows * cols * dtype.itemsize
    _check_contiguous(Path(target), offset, plane_nbytes, layout.plane_count)
    with open(target, "r+b") as stream:
        for plane in iter_planes(source, mapping, memory_limit=memory_limit, measure=False):
            start = offset + layout.plane_index(plane.coordinates) * plane_nbytes
            for block in plane.blocks():
                _write_block(stream, start, block, cols, dtype)
            del block, plane  # let go before the next one is read, as its plan counts


def write_projected_copy(
    source: str | os.PathLike,
    target: str | os.PathLike,
    layout: CopyLayout,
    mapping: AxisMapping,
    details: ProjectionEntry,
    *,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> None:
    """Write the projection of ``source`` to ``target`` as a 2-D named-axis OME-TIFF.

    Each page of the copy is one (t, c): its slices ``details.z_range`` are read in
    ascending order with :func:`.planes.read_plane` and added into one running plane
    (:class:`.projection.PlaneAccumulator`), so only one input plane and the running plane
    are held. The copy is uncompressed, so every page has a fixed place in the file; its
    ``Image/Description`` says how it was made.

    Parameters
    ----------
    source
        The TIFF image.
    target
        The file to write (the caller's file in its work folder); replaced if it exists.
    layout
        The projected copy's layout (:func:`.projection_layout.projected_layout`: no Z).
    mapping
        The image's own confirmed mapping.
    details
        How it is projected, with the source's content SHA-256.
    memory_limit
        Working-memory limit for one plane, as the run's.

    Raises
    ------
    PlaneReadError
        If the source cannot be read under ``mapping``.
    CopyWriteError
        If a plane is over the memory limit, or the pages do not lie where planned.
    ProjectionRefused
        If the sum overflows to infinity or is undefined (nothing is written to keep).
    OSError
        If the file cannot be written.
    """
    start, stop = details.z_range
    out = np.dtype(details.output_dtype)
    description = projection_description(details)
    layout = replace(layout, description=description)
    # A fixed UUID, from the description, so the same projection is the same bytes.
    uuid = uuid5(UUID_NAMESPACE, description)
    offset, _ = tifffile.imwrite(
        target,
        shape=layout.shape,
        dtype=out,
        ome=True,
        photometric="minisblack",
        bigtiff=needs_bigtiff(layout, out),
        metadata={**layout.ome_metadata(), "UUID": f"urn:uuid:{uuid}"},
        returnoffset=True,
    )
    rows, cols = layout.plane_shape
    plane_nbytes = rows * cols * out.itemsize
    _check_contiguous(Path(target), offset, plane_nbytes, layout.plane_count)
    roles = [role.lower() for role in layout.axes[:-2]]
    has_z = mapping.index_of("Z") is not None
    with open(target, "r+b") as stream:
        for page, position in enumerate(np.ndindex(*layout.shape[:-2])):
            where = dict(zip(roles, position, strict=True))
            running = PlaneAccumulator(
                layout.plane_shape, details.source_dtype, details.method, stop - start
            )
            for z in range(start, stop):
                plane = read_plane(
                    source, mapping, z=z if has_z else None, c=where.get("c"), t=where.get("t"),
                    memory_limit=memory_limit,
                )  # fmt: skip
                if plane.pixels is None:
                    raise CopyWriteError(f"a plane of {source} does not fit the memory limit")
                running.add(plane.pixels)
            block = Block(0, 0, running.result())
            _write_block(stream, offset + page * plane_nbytes, block, cols, out)


def _check_contiguous(path: Path, offset: int, plane_nbytes: int, count: int) -> None:
    """Refuse a laid-out file whose pages do not follow each other from ``offset``."""
    with tifffile.TiffFile(path) as tif:
        pages = tif.pages
        if len(pages) != count:
            raise CopyWriteError(f"{path} was laid out with {len(pages)} pages, not {count}")
        for index in range(count):
            page = pages[index]
            start = offset + index * plane_nbytes
            if page.dataoffsets[0] != start or sum(page.databytecounts) != plane_nbytes:
                raise CopyWriteError(f"page {index} of {path} does not lie where it was planned")


def _write_block(stream: BinaryIO, start: int, block: Block, cols: int, dtype: np.dtype) -> None:
    """Write one block of a plane at its place; a block as wide as the plane in one write."""
    if block.pixels.dtype != dtype:
        raise CopyWriteError(f"a plane is {block.pixels.dtype}, not {dtype} as its header said")
    pixels = np.ascontiguousarray(block.pixels)
    row_nbytes = cols * dtype.itemsize
    first = start + block.y * row_nbytes + block.x * dtype.itemsize
    if pixels.shape[1] == cols:
        stream.seek(first)
        stream.write(memoryview(pixels).cast("B"))
        return
    for r in range(pixels.shape[0]):
        stream.seek(first + r * row_nbytes)
        stream.write(memoryview(pixels[r]).cast("B"))
