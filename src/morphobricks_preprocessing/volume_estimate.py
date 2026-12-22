"""What the read check of a run's Z-stacks will cost, by arithmetic from the headers (Z5).

Z-stack plan section 5 and its amendment A5 (MorphoFeature
``docs/restart/PLAN-2026-12-17-ZSTACKS.md``): the run decodes every plane of every Z-stack once,
and the user sees what that means before choosing to keep them. No pixel is read for it: the
numbers come from each image's layout (:func:`.planes.plane_layout`, its header) and the stored
sizes the folder check already has.

- **Parts decoded.** A plane is read through the parts that hold it: a TIFF page, or the chunks of
  an OME-Zarr image. A part that holds several planes is decoded once for each of them, so
  ``decodes`` counts more than ``parts``.
- **Bytes read.** The decoding reads each stored part it needs. When the run also checks the
  content, the whole file is read :data:`HASH_PASSES` times more.
- **Seconds.** A range between two stated speeds (:data:`FAST`, :data:`SLOW`), one image at a time.
  They are assumptions about a computer's own disk, not a measurement: a network folder or Google
  Drive can be far slower. Downloads are not included.
- **Memory** is the check's own plan (:func:`.volume_check.plan_memory`), pictures included when
  they fit, for the largest image.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .axes import AxisMapping
from .inspection_render import MAX_SIDE
from .planes import PlaneLayout, format_bytes
from .validation import plural
from .volume_check import plan_memory, volume_sizes

FAST = (1000, 1000)
"""Megabytes read, and megabytes decoded, per second on a fast computer."""
SLOW = (50, 100)
"""The same on a slow one."""
MEGABYTE = 1_000_000
HASH_PASSES = 3
"""How often a ``verify_content`` run reads a file whole to hash it, besides decoding it: before
the first read, straight after its own, and just before the results are published."""


@dataclass(frozen=True)
class VolumeEstimate:
    """The read check of all the Z-stacks of a run.

    Attributes
    ----------
    images
        How many Z-stacks.
    sizes
        The smallest and largest number of time points, Z planes and channels, by ``"T"``,
        ``"Z"`` and ``"C"``.
    planes
        Planes to read: time points × Z planes × channels, over all of them.
    decoded_bytes
        Size of all their pixels.
    stored_bytes
        Size of the files; for an OME-Zarr image, of all its files, smaller copies included.
    read_bytes
        What is read from the disk in all, the passes that hash each file included.
    hash_passes
        How often each file is read whole to hash it.
    parts, decodes
        TIFF pages or OME-Zarr chunks to read, and how many times one is decoded in all.
    staging_bytes
        The most disk space the pictures of an unfinished run take.
    memory
        The largest working memory of one image's check, in bytes.
    seconds
        The time at :data:`FAST` and at :data:`SLOW`.
    """

    images: int
    sizes: Mapping[str, tuple[int, int]]
    planes: int
    decoded_bytes: int
    stored_bytes: int
    read_bytes: int
    hash_passes: int
    parts: int
    decodes: int
    staging_bytes: int
    memory: int
    seconds: tuple[float, float]


def _parts(layout: PlaneLayout, planes: int, mapping: AxisMapping) -> tuple[int, int, int]:
    """Return the parts of one image, how often one is decoded, and the bytes that gives."""
    page = (1,) * layout.page_ndim + tuple(layout.page_shape)
    counts = [-(-n // p) for n, p in zip(layout.shape, page, strict=True)]
    each = math.prod(counts[mapping.index_of(role)] for role in "YX")  # the parts of a plane
    decodes = planes * each
    return math.prod(counts), decodes, decodes * math.prod(page) * layout.dtype.itemsize


def _seconds(read: float, decoded: float, speed: tuple[int, int]) -> float:
    return (read / speed[0] + decoded / speed[1]) / MEGABYTE


def estimate_volumes(
    stacks: Sequence[tuple[PlaneLayout, AxisMapping, int]], *, hash_passes: int = 0
) -> VolumeEstimate | None:
    """Return the estimate of ``(layout, axis mapping, stored bytes)`` per Z-stack.

    ``layout`` is worked out with ``measure=False``: no histogram is made of a Z-stack.
    ``hash_passes``: how often each file is read whole besides (:data:`HASH_PASSES`). None
    without any stack.
    """
    if not stacks:
        return None
    lengths, memory = [], 0
    planes = decoded = stored = parts = decodes = staging = 0
    fast = slow = all_read = 0.0
    for layout, mapping, size in stacks:
        t, z, c = volume_sizes(layout, mapping)
        lengths.append((t, z, c))
        count = t * z * c
        pixels = math.prod(layout.plane_shape)
        of_image, times, work = _parts(layout, count, mapping)
        read = size * (times / of_image + hash_passes)
        all_read += read
        fast += _seconds(read, work, FAST)
        slow += _seconds(read, work, SLOW)
        planes += count
        decoded += count * pixels * layout.dtype.itemsize
        stored += size
        parts += of_image
        decodes += times
        staging += 2 * c * 3 * min(pixels, MAX_SIDE**2)  # two colour pictures per channel
        plan = plan_memory(layout)
        memory = max(memory, plan.reading + (plan.pictures if plan.pictures_fit else 0))
    ranges = {
        role: (min(n[i] for n in lengths), max(n[i] for n in lengths))
        for i, role in enumerate("TZC")
    }
    return VolumeEstimate(
        len(stacks),
        ranges,
        planes,
        decoded,
        stored,
        math.ceil(all_read),
        hash_passes,
        parts,
        decodes,
        staging,
        memory,
        (fast, slow),
    )


def estimate_lines(found: VolumeEstimate) -> list[str]:
    """Return what the read check costs, in words, with what the seconds assume."""

    def span(role: str, word: str) -> str:
        low, high = found.sizes[role]
        return plural(low, word) if low == high else f"{low} to {plural(high, word)}"

    each = ", ".join((span("T", "time point"), span("Z", "Z plane"), span("C", "channel")))
    fast, slow = (duration_words(s) for s in found.seconds)
    return [
        f"{plural(found.images, 'Z-stack')}, one field of view each: {each}. "
        f"{found.planes:,} planes to read.",
        f"Size: {format_bytes(found.stored_bytes)} stored, {format_bytes(found.decoded_bytes)} "
        "once unpacked.",
        f"Read from the disk: {format_bytes(found.read_bytes)}"
        + (
            f". Each file is read {found.hash_passes + 1} times: once to open its planes and "
            f"{found.hash_passes} times to check that its content did not change (a setting of "
            "the run)."
            if found.hash_passes
            else ", to open the planes. The content of the files is not checked (a setting of the "
            "run)."
        ),
        f"Pieces to unpack (TIFF pages or OME-Zarr chunks): {found.decodes:,}"
        + (
            f", for {found.parts:,} stored: a piece that holds several planes is unpacked again "
            "for each of them."
            if found.decodes > found.parts
            else "."
        ),
        f"Memory: about {format_bytes(found.memory)} for the largest image, for each image read "
        "at the same time.",
        f"Disk space while the run is not finished: up to {format_bytes(found.staging_bytes)}.",
        f"Time: {fast if fast == slow else f'from {fast} to {slow}'}. An estimate, not a "
        f"measurement: it assumes one image at a time, a disk that reads {SLOW[0]} to "
        f"{FAST[0]:,} MB per second and a computer that unpacks {SLOW[1]} to {FAST[1]:,} MB per "
        "second. A network folder or Google Drive can be much slower.",
    ]


def duration_words(seconds: float) -> str:
    """Return a duration rounded up, in words: ``under a minute``, ``4 minutes``, ``2 hours``."""
    if seconds < 60:
        return "under a minute"
    minutes = math.ceil(seconds / 60)
    if minutes < 90:
        return f"{minutes} minutes"
    return f"{math.ceil(minutes / 60)} hours"


__all__ = [
    "FAST",
    "HASH_PASSES",
    "SLOW",
    "VolumeEstimate",
    "duration_words",
    "estimate_lines",
    "estimate_volumes",
]
