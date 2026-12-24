"""How many images a run reads at once: ``workers`` and ``max_ram`` (issue #107).

A run reads each image (one FOV: all its planes and channels) in one worker thread, and at
most ``RunMode(workers=...)`` images at once; everything else stays in the calling thread
(:func:`.resume.new_rows`). ``workers=1``, the default, reads one image after the other in
the calling thread, as before. ``workers="auto"`` takes, for the images that are read:

- the CPU cap: the number of images to read, at most the CPUs this process may use
  (:func:`available_cpus`);
- with ``max_ram``, the RAM cap: ``(max_ram - PARENT_RESERVE) // largest``, where ``largest``
  is the largest image's working-memory estimate (:func:`image_memory`, from the header's
  :func:`..planes.plane_layout`, never the size on disk);

and reads with the smaller. It is deliberately conservative: every image is counted as the
largest one. An image whose estimate alone is over what ``max_ram`` leaves is refused with
``image_over_max_ram`` before any pixel is read: the limit is never exceeded silently.

The default (``RunMode(workers=None)``, owner decision of 7 December 2026, the same on every
route): ``"auto"`` under :func:`default_max_ram`, half the memory available when the run
starts; one image at a time when that memory cannot be read (or its half is below
:data:`MIN_DEFAULT_CAP`), and when that cap cannot hold the largest image to read
(:func:`default_workers`, :attr:`Workers.fit`). The notebook's *Images read at once* starts
from the same cap. Within that cap, the default reads small images one at a time (owner decision
of 22 December 2026, issue #613): when the largest image to read has fewer than
:data:`SMALL_IMAGE` pixel values. Larger images are read as many at once as the cap allows.
A number or a cap the user gives is not changed by it.

The number of workers is operational: it is in no row key, staging key, manifest or table,
so the same images give byte-identical outputs with any value.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from ..axes import AxisMapping
from ..manifest import RunSettings
from ..memory_figures import CGROUP, MEMBERSHIP, MEMINFO, meminfo_bytes, process_memory
from ..planes import PlaneLayout, PlaneReadError, format_bytes, plane_layout
from ..validation import ValidationIssue, error, plural, warning
from .modes import AUTO, MAX_RAM_ONLY_WITH_AUTO

logger = logging.getLogger(__name__)

PARENT_RESERVE = 256 * 2**20
"""Bytes of ``max_ram`` kept for the run itself (its rows, staging and checks), not workers."""
OVER_MAX_RAM = "image_over_max_ram"
MIN_DEFAULT_CAP = 2**29
"""Below this default cap (0.5 GiB) the default reads one image at a time: too little to share."""
AVAILABLE, PHYSICAL, UNKNOWN = "available", "physical", "unknown"
"""The memory figure the default cap is half of (:attr:`Workers.basis`): the memory available
now, the physical memory (macOS: other programs' use not taken off), or none."""
OVER_DEFAULT_CAP = "largest_image_over_default_cap"
MEMORY_UNKNOWN = "memory_unknown"
CAP_TOO_SMALL = "default_cap_below_minimum"
SMALL_IMAGES = "small_images"
"""Why the default reads one image at a time (:attr:`WorkerPlan.serial_reason`, decision 36)."""
SMALL_IMAGE = 4_000_000
"""Pixel values (all planes and channels) below which the default reads one image at a time:
the staging in the calling thread then outweighs the reading (measured in issue #613)."""
SERIAL_REASONS = {
    OVER_DEFAULT_CAP: "the default memory cap cannot hold the largest image to read",
    MEMORY_UNKNOWN: "the memory of this computer could not be read",
    CAP_TOO_SMALL: "half the memory available is below 0.5 GiB",
    SMALL_IMAGES: "with images this small, reading several at once is slower",
}
"""Each reason, in words (the execution record and the report)."""


@dataclass(frozen=True)
class Workers:
    """How many images a run may read at once (from its :class:`.modes.RunMode`).

    Attributes
    ----------
    count
        A whole number of workers, at least 1, or ``"auto"``.
    max_ram
        With ``"auto"``, the bytes of memory the run may use, or None for no RAM cap.
    fit
        The default's own rules (:func:`default_workers`): one image at a time, instead of the
        refusal ``image_over_max_ram``, when ``max_ram`` cannot hold the largest image to read,
        and when every image to read is small (:data:`SMALL_IMAGE`). A cap the user gives
        keeps its refusal and every worker.
    """

    count: int | Literal["auto"] = 1
    max_ram: int | None = None
    fit: bool = False
    basis: str | None = field(default=None, compare=False)
    """The default's memory figure: :data:`AVAILABLE`, :data:`PHYSICAL` or :data:`UNKNOWN`
    (None: the workers were given). Operational: only in the execution record."""
    measured: int | None = field(default=None, compare=False)
    """The bytes of memory the default was taken from (None: unknown, or given workers)."""

    @property
    def default(self) -> bool:
        """True for the default of every route (:func:`default_workers`)."""
        return self.basis is not None


def default_max_ram(available: int | None) -> int | None:
    """Return the default memory cap in bytes: half of ``available``, or None.

    Half of ``available`` rounded down to 0.1 GiB (the figure the notebook shows), in bytes.
    None when the available memory is unknown or that half is below :data:`MIN_DEFAULT_CAP`:
    the default then reads one image at a time.
    """
    if available is None:
        return None
    tenths = int(available / 2 / 2**30 * 10)
    cap = round(tenths / 10 * 2**30)
    return cap if cap >= MIN_DEFAULT_CAP else None


def default_workers() -> Workers:
    """Return the default workers (``RunMode(workers=None)``), from the memory available now.

    ``"auto"`` under :func:`default_max_ram` of :func:`available_memory`, reading one image at
    a time when that cap cannot hold the largest image (:attr:`Workers.fit`); one image at a
    time when there is no default cap. The notebook starts from the same rule (owner decision
    of 7 December 2026: one default on every route).
    """
    measured = available_memory()
    basis = UNKNOWN if measured is None else PHYSICAL if memory_is_physical() else AVAILABLE
    cap = default_max_ram(measured)
    if cap is None:
        return Workers(1, basis=basis, measured=measured)
    return Workers(AUTO, cap, fit=True, basis=basis, measured=measured)


def available_cpus() -> int:
    """Return the number of CPUs this process may run on (at least 1)."""
    if hasattr(os, "process_cpu_count"):  # Python 3.13
        return os.process_cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0)) or 1
    return os.cpu_count() or 1


def workers_within_memory(
    images: int, bytes_each: int, *, most: int | None = None
) -> tuple[int, str]:
    """Return how many workers a brick may start, and why when memory allows fewer.

    One rule for every brick (owner, 24 December 2026): one worker per image, at most one per CPU
    this process may use, and all together at most half of the free memory
    (:func:`default_max_ram`, a run's own default); always at least 1. A number the user gave is
    used as is, without calling this.

    Parameters
    ----------
    images
        How many images there are to measure.
    bytes_each
        The memory one worker needs for the largest image. An honest estimate has two parts the
        brick measures once: what a worker holds before it reads (Python and its libraries), plus
        a number of bytes for each pixel value (height x width x channels, x Z when it reads a
        stack), working copies included.
    most
        The most workers wanted, when that is not one per CPU (:func:`available_cpus`).

    Returns
    -------
    tuple of int and str
        The number of workers, and one sentence to show or record when memory lowered it, else "".
    """
    wanted = max(1, min(images, available_cpus() if most is None else most))
    if wanted == 1:
        return 1, ""
    memory = available_memory()
    cap = default_max_ram(memory)
    count = 1 if cap is None else max(1, min(wanted, cap // bytes_each))
    if count == wanted:
        return count, ""
    why = SERIAL_REASONS[MEMORY_UNKNOWN if memory is None else CAP_TOO_SMALL]
    if cap is not None:
        why = (
            f"each needs up to {format_bytes(bytes_each)}, and together they may use half of the "
            f"free memory, {format_bytes(cap)}"
        )
    return count, f"{plural(count, 'worker')} instead of {wanted}: {why}."


def available_memory(
    meminfo: Path = MEMINFO, cgroup: Path = CGROUP, membership: Path = MEMBERSHIP
) -> int | None:
    """Return the bytes of memory this process could still use now, or None when unknown.

    The ``"available"`` figure of :func:`..memory_figures.process_memory`, which says how it is
    read; a snapshot, as other programs change it.
    """
    return process_memory("available", meminfo=meminfo, cgroup=cgroup, membership=membership)


def image_layout(path: Path, mapping: AxisMapping, settings: RunSettings) -> PlaneLayout:
    """Return how the run reads one image, from its header (:func:`..planes.plane_layout`)."""
    return plane_layout(
        path,
        mapping,
        bin_count=settings.bin_count,
        memory_limit=settings.memory_limit,
        histogram_settings=settings.histogram,
    )


def image_memory(path: Path, mapping: AxisMapping, settings: RunSettings) -> int:
    """Return the working memory of reading one image, from its header (not its file size).

    The working memory of one plane as the run reads it (:func:`..planes.plane_layout` with
    the run's memory limit: the whole plane, or one block when its planes are read in
    blocks), plus the bin counts of every row of the image, kept until the run has them.

    Raises
    ------
    PlaneReadError
        If the header cannot be read plane by plane.
    """
    return layout_memory(image_layout(path, mapping, settings), settings.bin_count)


def layout_memory(layout: PlaneLayout, bin_count: int) -> int:
    """Return the working memory of reading one image with this layout (:func:`image_memory`).

    One plane as the run reads it (whole, or one block when its planes are read in blocks)
    plus ``8 × bin_count`` per 2-D plane for the image's rows, kept until the run has them.
    """
    plane = layout.block_memory_estimate if layout.in_blocks else layout.memory_estimate
    return plane + layout.plane_count * 8 * bin_count


def layout_values(layout: PlaneLayout) -> int:
    """Return the number of pixel values of one image: every 2-D plane, channels included."""
    height, width = layout.plane_shape
    return height * width * layout.plane_count


def max_ram_needed(layouts: Iterable[PlaneLayout], bin_count: Callable[[PlaneLayout], int]) -> int:
    """Return the smallest ``max_ram`` with which ``"auto"`` reads every one of these images.

    The largest image's working memory (:func:`layout_memory`, with each layout's bin count)
    plus :data:`PARENT_RESERVE`: below it, :func:`plan_workers` refuses with
    ``image_over_max_ram``. 0 without a layout.
    """
    found = [layout_memory(layout, bin_count(layout)) for layout in layouts]
    return max(found) + PARENT_RESERVE if found else 0


def memory_is_physical(meminfo: Path = MEMINFO) -> bool:
    """Return True when :func:`available_memory` gives the physical memory, not the available.

    That is its figure where neither ``meminfo`` nor Windows' ``GlobalMemoryStatusEx`` is
    there to read (macOS): other programs' use is not taken off.
    """
    return os.name != "nt" and meminfo_bytes(meminfo, "MemAvailable") is None


@dataclass(frozen=True)
class WorkerPlan:
    """The workers a run reads with, or why it does not read.

    Attributes
    ----------
    count
        The number of worker threads (1: in the calling thread, one image after another).
    refused
        ``image_over_max_ram`` when an image cannot be read within ``max_ram``, else None.
    serial_reason
        Why the default reads one image at a time (:data:`SERIAL_REASONS`), else None (owner
        decision 36: recorded and reported, never silent).
    over, largest
        With :data:`OVER_DEFAULT_CAP`: the images whose estimate is over the default cap's
        budget, and the largest estimate in bytes.
    """

    count: int
    refused: ValidationIssue | None = None
    serial_reason: str | None = None
    over: tuple[str, ...] = ()
    largest: int | None = None


def plan_workers(
    workers: Workers,
    root: Path,
    to_read: list[str],
    mappings: Mapping[str, AxisMapping],
    settings: RunSettings,
) -> WorkerPlan:
    """Return how many images to read at once, for the images ``to_read``.

    Parameters
    ----------
    workers
        The run's :class:`Workers`.
    root
        The experiment folder.
    to_read
        The images whose pixels the run reads (resumed ones left out).
    mappings
        Each image's axis mapping.
    settings
        The run's settings (memory limit, bins, histogram range).

    Returns
    -------
    WorkerPlan
        A whole number given is used as it is. ``"auto"``: the smaller of the CPU and RAM caps,
        and for the default one when the images are small (module docstring). An image
        whose header cannot be read plane by plane is left out of the estimate: its read opens
        the same header first and fails before reading a pixel.

    Raises
    ------
    ValueError
        For a whole number of workers with ``max_ram``: the budget would not be kept, so it
        is refused as :func:`.modes.check_workers` refuses it (an internal guard: ``RunMode``
        and the command line never pass it).
    """
    if workers.count != AUTO:
        if workers.max_ram is not None:
            raise ValueError(MAX_RAM_ONLY_WITH_AUTO)
        return serial_plan(workers)
    count = max(1, min(len(to_read), available_cpus()))
    if workers.max_ram is None or not to_read:
        return WorkerPlan(count)
    layouts = {}
    for rel in to_read:
        try:
            layouts[rel] = image_layout(root / rel, mappings[rel], settings)
        except PlaneReadError:
            logger.debug("No memory estimate for %s", rel, exc_info=True)
    if not layouts:
        return WorkerPlan(count)
    estimates = {rel: layout_memory(found, settings.bin_count) for rel, found in layouts.items()}
    largest = max(estimates.values())
    budget = workers.max_ram - PARENT_RESERVE
    if largest > budget and workers.fit:  # the default: one at a time, recorded (decision 36)
        over = tuple(sorted(rel for rel, needed in estimates.items() if needed > budget))
        return WorkerPlan(1, serial_reason=OVER_DEFAULT_CAP, over=over, largest=largest)
    if largest > budget:
        over = sorted(rel for rel, needed in estimates.items() if needed > budget)
        return WorkerPlan(0, over_max_ram(over, largest, workers.max_ram))
    count = min(count, budget // largest)
    if workers.fit and count > 1 and max(map(layout_values, layouts.values())) < SMALL_IMAGE:
        return WorkerPlan(1, serial_reason=SMALL_IMAGES)  # the default only (issue #613)
    return WorkerPlan(count)


def serial_plan(workers: Workers) -> WorkerPlan:
    """Return the plan of a whole number of workers: itself, with why when it is the default.

    The default is a whole number (1) only when it has no cap: the memory could not be read
    (:data:`MEMORY_UNKNOWN`) or its half is below :data:`MIN_DEFAULT_CAP`
    (:data:`CAP_TOO_SMALL`).
    """
    if workers.count != 1 or not workers.default:
        return WorkerPlan(workers.count)
    return WorkerPlan(
        1, serial_reason=MEMORY_UNKNOWN if workers.measured is None else CAP_TOO_SMALL
    )


def default_cap_serial_issue(plan: WorkerPlan, max_ram: int) -> ValidationIssue:
    """Return the warning that the default cap read the images one at a time (decision 36).

    ``default_cap_read_serially``: which images do not fit the default cap and the cap; the
    run completes, with the same outputs as with any number of workers.
    """
    return warning(
        SERIAL_WARNING,
        f"{plural(len(plan.over), 'image')} need more working memory to read than the default "
        f"memory cap allows: up to {format_bytes(plan.largest or 0)}, with "
        f"{format_bytes(PARENT_RESERVE)} of the {format_bytes(max_ram)} cap (half the memory "
        "available when the run started) kept for the run itself. The run read one image at a "
        "time instead of stopping; the outputs are the same with any number of images read at "
        "once. It is recorded in run_execution.json.",
        list(plan.over),
        "Nothing to do. To read several at once, give a larger memory cap (max_ram, "
        "--max-ram) if this computer has the memory; a cap you give stops the run instead.",
    )


SERIAL_WARNING = "default_cap_read_serially"
"""The warning code of :func:`default_cap_serial_issue`."""


def over_max_ram(paths: list[str], largest: int, max_ram: int) -> ValidationIssue:
    """Return the error naming the images that cannot be read within ``max_ram``."""
    return error(
        OVER_MAX_RAM,
        f"{plural(len(paths), 'image')} need more working memory to read than max_ram allows: "
        f"up to {format_bytes(largest)}, with {format_bytes(PARENT_RESERVE)} of the "
        f"{format_bytes(max_ram)} kept for the run itself (the estimate is from the image "
        "header: one plane, or one block when the memory limit has its planes read in blocks, "
        "and the image's rows). No image was read.",
        paths,
        "Raise max_ram if this computer has enough memory, or lower the memory limit so that "
        "the planes are read in smaller blocks.",
    )
