"""The plane read check of a volume, with its orientation pictures from the same pass (Z1).

Z-stack plan §5 and its amendments A2, A3, A6 and A8 (MorphoFeature
``docs/restart/PLAN-2026-12-17-ZSTACKS.md``; owner answers of 16, 19 and 20 December 2026).
The run stages what it returns (:mod:`.run.volume_staging`) and shows it on the report page.

- **What is checked.** Every logical sample plane ``(t, z, c)`` of the image is decoded once,
  through :func:`.planes.iter_planes` (one page or plane at a time, in blocks when a plane is over
  the memory limit). Nothing about the values is recorded but which neighbouring planes hold the
  same pixels (:mod:`.plane_copies`). The expected planes come from the
  header and the confirmed axis mapping; each plane read is ticked off by its coordinates, and a
  plane read twice, one not expected or one never read is a check error. A count alone is not
  enough (A2).
- **Failure.** A plane that cannot be decoded stops the check with :class:`VolumeCheckError`
  naming the file, ``t``, ``z`` and channel.
- **Memory (A3).** One plan covers, together, the decoding of one plane (or block), the running
  maximum and the shown plane of every channel, one mask plane and the rendering. When reading
  does not fit the limit the check is refused with a memory reason; validation is never skipped
  for memory. When reading fits but the pictures do not, the pictures are left out with a reason.
- **OME-Zarr chunks (A6).** A missing chunk decodes to the fill value, so decoding is not
  completeness: the check reports the expected, present and absent chunks of level 0 and the fill
  value (:func:`.zarr_missing.count_missing`, as #739). It never claims the source is complete
  because every plane decoded.

Not here yet (Z2): binding the result to the input fingerprint in the run's staging, resume, and
reading a Z-chunked store in slabs (each plane is read on its own: a chunk holding several planes
is decoded once per plane, which costs time, never memory).
"""

from __future__ import annotations

import math
import os
from collections.abc import Iterator, Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .axes import AxisMapping
from .inspection_render import MAX_SIDE
from .plane_blocks import Block
from .plane_copies import ChannelCopies, PlaneCopies
from .plane_errors import PlaneMemoryError, PlaneReadError
from .plane_series import SliceSeries
from .planes import (
    DEFAULT_MEMORY_LIMIT,
    Plane,
    PlaneLayout,
    _position,
    format_bytes,
    iter_planes,
    plane_layout,
)
from .projection import PlaneAccumulator, ProjectionRefused
from .volume_pictures import (
    PlaneChoice,
    VolumeMask,
    VolumePicture,
    choose_plane,
    render_pictures,
)
from .zarr_input import NgffError, ZarrUnavailableError, is_zarr_store, ngff_level
from .zarr_missing import count_missing

CHECK_VERSION = "volume-read-check-4"
"""The check's algorithm, recorded with its result so that a staged result is never reused by a
different rule (A2). 2: with the neighbouring planes that are alike (:mod:`.plane_copies`).
3: with the values of each slice (:mod:`.plane_series`) and the time points that are there twice.
4: with the sum of the slices, when asked for."""

PLANE_UNREADABLE = "volume_plane_unreadable"
PLANES_INCOMPLETE = "volume_planes_incomplete"
CHECK_MEMORY = "volume_check_memory"
"""The codes of :class:`VolumeCheckError`."""

RENDER_BYTES = 64
"""Working bytes per thumbnail pixel of rendering one channel's two pictures: the area average,
the colour map, the PNG and the pictures already made. Measured with :mod:`tracemalloc` (#787
review): 60 to 63 bytes for 1 to 2 channels from 512 x 512 to 4096 x 4096 pixels."""

OVERLAY_BYTES = 56
"""Working bytes per thumbnail pixel of drawing outlines over the shown plane: the colour
picture and the blend. Measured: 48 bytes with one mask."""

REGION_BYTES = 8
"""Bytes per thumbnail pixel of each mask's reduced region (float64), all kept while drawing.
Measured: 8 bytes a region."""

RENDER_FIXED = 2**20
"""Bytes rendering uses whatever the size (PNG encoder, array headers). Measured: 0.47 MiB."""


class VolumeCheckError(PlaneReadError):
    """The read check failed: ``code`` says how; ``t``, ``z``, ``c`` where (None if unknown)."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        t: int | None = None,
        z: int | None = None,
        c: int | None = None,
    ) -> None:
        """Keep the code and the coordinates beside the message."""
        super().__init__(message)
        self.code, self.t, self.z, self.c = code, t, z, c


@dataclass(frozen=True)
class ChunkInventory:
    """The chunks (or shards) of an OME-Zarr image's level 0: how many exist of how many."""

    expected: int
    present: int
    fill_value: int | float | str | None

    @property
    def absent(self) -> int:
        """Chunks with no file: zarr reads the fill value there."""
        return self.expected - self.present


@dataclass(frozen=True)
class MemoryPlan:
    """The working memory of the check and of its pictures, decided before any pixel is read."""

    limit: int
    reading: int
    pictures: int
    pictures_fit: bool
    reason: str | None


@dataclass(frozen=True)
class VolumeCheck:
    """A volume whose every expected plane was read once.

    ``sizes`` are the T, Z and C lengths (1 for an axis the image has not); ``planes_read`` is
    T x Z x C. ``pictures`` is empty when ``pictures_left_out`` says why.
    """

    path: str
    sizes: tuple[int, int, int]
    planes_read: int
    chunks: ChunkInventory | None
    memory: MemoryPlan
    choice: PlaneChoice | None
    pictures: tuple[VolumePicture, ...]
    pictures_left_out: str | None
    algorithm: str = CHECK_VERSION
    copies: tuple[ChannelCopies, ...] = ()
    series: dict | None = None
    sums: tuple[np.ndarray, ...] = ()
    """The sum of the slices of each channel at the middle time point, when asked for."""


def volume_sizes(layout: PlaneLayout, mapping: AxisMapping) -> tuple[int, int, int]:
    """Return the T, Z and C lengths of an image (1 for an axis it has not)."""
    sizes = []
    for role in "TZC":
        dim = mapping.index_of(role)
        sizes.append(1 if dim is None else int(layout.shape[dim]))
    return sizes[0], sizes[1], sizes[2]


def expected_positions(layout: PlaneLayout, mapping: AxisMapping) -> list[tuple[int, ...]]:
    """Return the index of every non-YX dimension of every plane, in storage order."""
    skipped = {mapping.index_of("Y"), mapping.index_of("X")}
    others = [d for d in range(len(layout.shape)) if d not in skipped]
    return [tuple(index) for index in np.ndindex(*(layout.shape[d] for d in others))]


def plan_memory(
    layout: PlaneLayout, masks: Sequence[VolumeMask] = (), *, pictures: bool = True
) -> MemoryPlan:
    """Return the memory plan of a check: reading must fit; the pictures fit or are left out."""
    reading = layout.min_memory_estimate if layout.in_blocks else layout.memory_estimate
    plane = math.prod(layout.plane_shape) * layout.dtype.itemsize
    pixels = math.prod(layout.plane_shape)
    thumbnail = min(pixels, MAX_SIDE * MAX_SIDE)
    mask = max((m.plane_nbytes + pixels for m in masks), default=0)  # its plane and its booleans
    per_pixel = RENDER_BYTES + (OVERLAY_BYTES + REGION_BYTES * len(masks) if masks else 0)
    render = per_pixel * thumbnail + RENDER_FIXED
    held = 2 * layout.channel_count * plane  # the running maximum and the shown plane
    needed = held + mask + render
    limit = layout.memory_limit
    if not pictures:
        return MemoryPlan(limit, reading, 0, False, "Pictures were not asked for.")
    if reading + needed <= limit:
        return MemoryPlan(limit, reading, needed, True, None)
    reason = (
        f"The pictures were left out: with the read check they need about "
        f"{format_bytes(reading + needed)}, more than the memory limit of {format_bytes(limit)}."
    )
    return MemoryPlan(limit, reading, needed, False, reason)


def chunk_inventory(path: str | os.PathLike) -> ChunkInventory | None:
    """Return the chunk inventory of an OME-Zarr image's level 0; None for a TIFF file."""
    if not is_zarr_store(path):
        return None
    try:
        count = count_missing(ngff_level(path, 0))
    except (NgffError, ZarrUnavailableError, OSError, ValueError) as error:
        raise VolumeCheckError(
            PLANE_UNREADABLE, f"{path}: its chunks cannot be listed: {error}"
        ) from error
    if count is None:
        return None
    return ChunkInventory(count.total, count.total - count.missing, count.fill_value)


class _Pictures:
    """What the pictures keep from the pass: the shown plane and the maximum of each channel."""

    def __init__(self, layout: PlaneLayout, choice: PlaneChoice) -> None:
        self.choice = choice
        count, shape, dtype = layout.channel_count, layout.plane_shape, layout.dtype
        self.maxima = [PlaneAccumulator(shape, dtype, "max", choice.z_count) for _ in range(count)]
        self.shown: list[np.ndarray | None] = [None] * count
        self.shape, self.dtype = shape, dtype

    def add(self, plane: Plane, blocks: Iterator) -> None:
        """Take one plane's blocks."""
        c = plane.c or 0
        keep = plane.z == self.choice.z or (plane.z is None and self.choice.z == 0)
        if keep and self.shown[c] is None:
            self.shown[c] = np.empty(self.shape, dtype=self.dtype)
        for block in blocks:
            self.maxima[c].add_block(block.y, block.x, block.pixels)
            if keep:
                rows, cols = block.pixels.shape
                self.shown[c][block.y : block.y + rows, block.x : block.x + cols] = block.pixels
        self.maxima[c].end_slice()


class _Sums:
    """The sum of the slices of each channel at one time point, the middle one."""

    def __init__(self, layout: PlaneLayout, sizes: tuple[int, int, int]) -> None:
        times, slices, channels = sizes
        self.t, shape = times // 2, layout.plane_shape
        self.of = [PlaneAccumulator(shape, layout.dtype, "sum", slices) for _ in range(channels)]

    def add_block(self, block: Block, plane: Plane) -> None:
        """Add a block of the slice being read."""
        if (plane.t or 0) == self.t:
            self.of[plane.c or 0].add_block(block.y, block.x, block.pixels)

    def end_plane(self, plane: Plane) -> None:
        """Count the slice whose blocks were added."""
        if (plane.t or 0) == self.t:
            self.of[plane.c or 0].end_slice()

    def result(self) -> tuple[np.ndarray, ...]:
        """Return the sums; none where one is not a number of its type."""
        try:
            return tuple(one.result() for one in self.of)
        except ProjectionRefused:
            return ()


def _sums(
    layout: PlaneLayout, sizes: tuple[int, int, int], plan: MemoryPlan, asked: bool
) -> _Sums | None:
    """Return the sums to fill; None unasked, over the memory limit or of a type not summed."""
    if not asked:
        return None
    try:
        sums = _Sums(layout, sizes)
    except ProjectionRefused:
        return None
    held = sum(one.rule.working_nbytes(layout.plane_shape) for one in sums.of)
    pictures = plan.pictures if plan.pictures_fit else 0
    # Then measured in bands, well under the reading of two slices.
    return sums if held + max(plan.reading + pictures, 2 * plan.reading) <= plan.limit else None


def _coordinates(mapping: AxisMapping, layout: PlaneLayout, position: tuple[int, ...]) -> dict:
    """Return ``{"t", "z", "c"}`` of a position (None for an axis the image has not)."""
    skipped = {mapping.index_of("Y"), mapping.index_of("X")}
    others = [d for d in range(len(layout.shape)) if d not in skipped]
    at = dict(zip(others, position, strict=True))
    found = {}
    for role in "TZC":
        dim = mapping.index_of(role)
        found[role.lower()] = None if dim is None else at[dim]
    return found


def _where(path: str | os.PathLike, coordinates: dict) -> str:
    named = ", ".join(f"{k} = {v}" for k, v in coordinates.items() if v is not None)
    return f"{Path(path).name} ({named or 'its only plane'}; channel is c, 0-based)"


def _read_all(
    path: str | os.PathLike,
    mapping: AxisMapping,
    layout: PlaneLayout,
    pictures: _Pictures | None,
    series: SliceSeries,
    sums: _Sums | None,
) -> tuple[int, PlaneCopies]:
    """Read every plane once, ticking off its coordinates; return how many, and the copies."""
    planes = iter_planes(path, mapping, memory_limit=layout.memory_limit, measure=False)
    with closing(planes):  # a failure closes the file at once (Windows handles)
        copies = PlaneCopies()
        return _tick_off(path, mapping, layout, (pictures, copies, series, sums), planes), copies


def _tick_off(
    path: str | os.PathLike,
    mapping: AxisMapping,
    layout: PlaneLayout,
    takers: tuple[_Pictures | None, PlaneCopies, SliceSeries, _Sums | None],
    planes: Iterator[Plane],
) -> int:
    """Take each plane of ``planes`` once, in the expected order; return how many."""
    pictures, copies, series, sums = takers
    expected = expected_positions(layout, mapping)
    wanted, seen = set(expected), set()
    for position in expected:
        where = _coordinates(mapping, layout, position)
        plane = blocks = None  # the plane before is let go first: the plan counts one (#798)
        try:
            plane = next(planes)
            blocks = _seen_by(copies, series, sums, plane)
            got = {"t": plane.t, "z": plane.z, "c": plane.c}
            key = _key(mapping, layout, got)
            if key in seen or key not in wanted:
                why = "was read twice" if key in seen else "is not a plane of the image"
                raise VolumeCheckError(PLANES_INCOMPLETE, f"{_where(path, got)} {why}.", **got)
            seen.add(key)
            if pictures is not None and plane.t in (None, 0):
                pictures.add(plane, blocks)
            else:
                for block in blocks:
                    del block
            copies.end_plane(plane.t, plane.z, plane.c)
            series.end_plane(plane.t, plane.z, plane.c)
            if sums is not None:
                sums.end_plane(plane)
        except StopIteration:
            break
        except PlaneMemoryError as error:
            raise VolumeCheckError(CHECK_MEMORY, str(error), **where) from error
        except VolumeCheckError:
            raise
        except PlaneReadError as error:
            raise VolumeCheckError(
                PLANE_UNREADABLE, f"{_where(path, where)} cannot be read: {error}", **where
            ) from error
    if seen == wanted and next(planes, None) is not None:
        raise VolumeCheckError(
            PLANES_INCOMPLETE,
            f"{Path(path).name}: more planes were read than the image has; the check needs "
            "every plane once.",
        )
    if seen != wanted:
        raise VolumeCheckError(
            PLANES_INCOMPLETE,
            f"{Path(path).name}: {len(seen)} of {len(wanted)} planes were read; the check "
            "needs every plane once.",
        )
    return len(seen)


def _seen_by(
    copies: PlaneCopies, series: SliceSeries, sums: _Sums | None, plane: Plane
) -> Iterator:
    """Yield a plane's blocks, each added to ``copies``, ``series`` and ``sums`` first."""
    for block in plane.blocks():
        copies.add_block(block.pixels)
        series.add_block(block.y, block.x, block.pixels, plane.t, plane.c)
        if sums is not None:
            sums.add_block(block, plane)
        yield block


def _key(mapping: AxisMapping, layout: PlaneLayout, got: dict) -> tuple[int, ...] | None:
    """Return the position of a plane read, from its coordinates (None: not one of the image).

    An axis without a role has one plane (a longer one is refused before any read,
    :func:`.planes.plane_layout`) and is taken at index 0, by the plane readers' own function.
    """
    if any(got[role.lower()] is None for role in "TZC" if mapping.index_of(role) is not None):
        return None
    try:
        position = _position(layout, mapping, {role: got[role.lower()] for role in "TZC"})
    except IndexError:
        return None
    return tuple(position[d] for d in sorted(position))


def check_volume(
    path: str | os.PathLike,
    mapping: AxisMapping,
    *,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
    masks: Sequence[VolumeMask] = (),
    channel_names: Sequence[str] | None = None,
    pictures: bool = True,
    bits: int | None = None,
    summed: bool = False,
) -> VolumeCheck:
    """Read every plane of a volume once and make its orientation pictures from the same pass.

    Parameters
    ----------
    path
        The TIFF file or OME-Zarr folder.
    mapping
        The confirmed axis mapping of the file.
    memory_limit
        Working memory allowed for the check and its pictures together, in bytes.
    masks
        The volume's registered masks at t = 0, for the shown plane and its outlines.
    channel_names
        The channel IDs for the labels; ``c0``, ``c1``, ... by default.
    pictures
        False to read only.
    bits
        The bits of a pixel that carry data, when the header says so.
    summed
        True to add up the slices of the middle time point, where the memory limit allows it.

    Raises
    ------
    VolumeCheckError
        ``volume_plane_unreadable`` naming the file, ``t``, ``z`` and channel;
        ``volume_planes_incomplete`` when a plane is missing or read twice;
        ``volume_check_memory`` when one plane cannot be read within the limit.
    """
    try:
        layout = plane_layout(path, mapping, memory_limit=memory_limit, measure=False)
    except PlaneReadError as error:
        raise VolumeCheckError(PLANE_UNREADABLE, f"{path}: {error}") from error
    if not layout.fits:
        raise VolumeCheckError(
            CHECK_MEMORY,
            f"{Path(path).name}: reading one plane needs about "
            f"{format_bytes(layout.min_memory_estimate)}, more than the memory limit of "
            f"{format_bytes(memory_limit)}, even in blocks. Raise the memory limit; the check "
            "is never skipped.",
        )
    sizes = volume_sizes(layout, mapping)
    chunks = chunk_inventory(path)
    plan = plan_memory(layout, masks, pictures=pictures)
    choice = choose_plane(sizes[1], masks) if plan.pictures_fit else None
    kept, left_out = None, plan.reason
    if choice is not None:
        try:
            kept = _Pictures(layout, choice)
        except ProjectionRefused as error:  # a pixel type no maximum is taken of
            left_out = f"The pictures were left out: {error}"
    sums = _sums(layout, sizes, plan, summed)
    series = SliceSeries(sizes, layout.plane_shape, layout.dtype, bits)
    read, copies = _read_all(path, mapping, layout, kept, series, sums)
    made = ()
    if kept is not None:
        names = channel_names or [f"c{c}" for c in range(layout.channel_count)]
        maxima = [m.result() for m in kept.maxima]
        made, left_out = render_pictures(choice, kept.shown, maxima, names, masks)
    found = {**series.result(), "repeated": copies.repeated()}
    checked = str(path), sizes, read, chunks, plan, choice, made, left_out
    return VolumeCheck(
        *checked, copies=copies.result(), series=found, sums=sums.result() if sums else ()
    )
