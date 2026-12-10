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
from the same cap.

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
"""Why the default reads one image at a time (:attr:`WorkerPlan.serial_reason`, decision 36)."""
SERIAL_REASONS = {
    OVER_DEFAULT_CAP: "the default memory cap cannot hold the largest image to read",
    MEMORY_UNKNOWN: "the memory of this computer could not be read",
    CAP_TOO_SMALL: "half the memory available is below 0.5 GiB",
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
        The default's own rule (:func:`default_workers`): one image at a time, instead of the
        refusal ``image_over_max_ram``, when ``max_ram`` cannot hold the largest image to read.
        A cap the user gives keeps its refusal.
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


def available_memory(
    meminfo: Path = Path("/proc/meminfo"),
    cgroup: Path = Path("/sys/fs/cgroup"),
    membership: Path = Path("/proc/self/cgroup"),
) -> int | None:
    """Return the bytes of memory this process could still use now, or None when unknown.

    Standard library only. Linux: ``MemAvailable`` of ``meminfo``, lowered to what the
    process's control groups still allow (cgroup v2 ``memory.max - memory.current``, or v1
    ``memory/memory.limit_in_bytes - memory/memory.usage_in_bytes``) where they set a limit:
    the group ``membership`` names and each group above it, under the ``cgroup`` mount, and
    the mount itself (a container's own group). A job or session limit set on the process's
    group (a batch scheduler, a systemd slice) therefore counts even without a cgroup
    namespace. Windows: ``GlobalMemoryStatusEx``'s available physical memory. Elsewhere
    (macOS) the physical memory (``SC_PHYS_PAGES``), as no available figure is offered. It
    reads, never allocates, and is a snapshot: other programs change it.
    """
    found = _meminfo_available(meminfo)
    if found is not None:
        limits = [found]
        for kind, folder in (("v2", cgroup), ("v1", cgroup / "memory")):
            names = (
                ("memory.max", "memory.current")
                if kind == "v2"
                else ("memory.limit_in_bytes", "memory.usage_in_bytes")
            )
            for group in _cgroup_folders(folder, _cgroup_path(membership, kind)):
                limits.append(_cgroup_room(group / names[0], group / names[1]))
        return min(n for n in limits if n is not None)
    if os.name == "nt":
        return _windows_available()
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return None


def _meminfo_available(meminfo: Path) -> int | None:
    """Return ``MemAvailable`` of a ``/proc/meminfo`` file in bytes, or None."""
    try:
        lines = meminfo.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        name, _, value = line.partition(":")
        fields = value.split()
        if name == "MemAvailable" and fields and fields[0].isdigit():
            return int(fields[0]) * 1024  # kB
    return None


def _cgroup_path(membership: Path, kind: str) -> str:
    """Return the process's v2 (``0::``) or v1 ``memory`` group path of ``membership``, or ""."""
    try:
        lines = membership.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeDecodeError):
        return ""
    for line in lines:
        number, _, rest = line.partition(":")
        controllers, _, path = rest.partition(":")
        if (kind == "v2" and number == "0" and controllers == "") or (
            kind == "v1" and "memory" in controllers.split(",")
        ):
            return path
    return ""


def _cgroup_folders(mount: Path, path: str) -> list[Path]:
    """Return the mount and the folders of ``path`` under it, from the group up to the mount."""
    parts = [p for p in path.split("/") if p and p not in (".", "..")]
    return [mount.joinpath(*parts[:n]) for n in range(len(parts), -1, -1)]


def _cgroup_room(limit: Path, usage: Path) -> int | None:
    """Return a control group's limit minus its usage in bytes, or None without a limit."""
    try:
        cap, used = (p.read_text(encoding="ascii").strip() for p in (limit, usage))
    except (OSError, UnicodeDecodeError):
        return None
    if not (cap.isdigit() and used.isdigit()) or int(cap) >= 2**60:  # "max" or v1's no-limit
        return None
    return max(int(cap) - int(used), 0)


def _windows_available() -> int | None:
    """Return Windows' available physical memory in bytes (``GlobalMemoryStatusEx``)."""
    import ctypes

    class _Status(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_ulong),
            ("load", ctypes.c_ulong),
            ("total_phys", ctypes.c_ulonglong),
            ("avail_phys", ctypes.c_ulonglong),
            ("total_page", ctypes.c_ulonglong),
            ("avail_page", ctypes.c_ulonglong),
            ("total_virtual", ctypes.c_ulonglong),
            ("avail_virtual", ctypes.c_ulonglong),
            ("avail_extended", ctypes.c_ulonglong),
        ]

    status = _Status()
    status.length = ctypes.sizeof(_Status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return int(status.avail_phys)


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
    layout = plane_layout(
        path,
        mapping,
        bin_count=settings.bin_count,
        memory_limit=settings.memory_limit,
        histogram_settings=settings.histogram,
    )
    return layout_memory(layout, settings.bin_count)


def layout_memory(layout: PlaneLayout, bin_count: int) -> int:
    """Return the working memory of reading one image with this layout (:func:`image_memory`).

    One plane as the run reads it (whole, or one block when its planes are read in blocks)
    plus ``8 × bin_count`` per 2-D plane for the image's rows, kept until the run has them.
    """
    plane = layout.block_memory_estimate if layout.in_blocks else layout.memory_estimate
    return plane + layout.plane_count * 8 * bin_count


def max_ram_needed(layouts: Iterable[PlaneLayout], bin_count: Callable[[PlaneLayout], int]) -> int:
    """Return the smallest ``max_ram`` with which ``"auto"`` reads every one of these images.

    The largest image's working memory (:func:`layout_memory`, with each layout's bin count)
    plus :data:`PARENT_RESERVE`: below it, :func:`plan_workers` refuses with
    ``image_over_max_ram``. 0 without a layout.
    """
    found = [layout_memory(layout, bin_count(layout)) for layout in layouts]
    return max(found) + PARENT_RESERVE if found else 0


def memory_is_physical(meminfo: Path = Path("/proc/meminfo")) -> bool:
    """Return True when :func:`available_memory` gives the physical memory, not the available.

    That is its figure where neither ``meminfo`` nor Windows' ``GlobalMemoryStatusEx`` is
    there to read (macOS): other programs' use is not taken off.
    """
    return os.name != "nt" and _meminfo_available(meminfo) is None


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
        A whole number given is used as it is. ``"auto"``: the smaller of the CPU and RAM caps
        (module docstring). An image whose header cannot be read plane by plane is left out of
        the estimate: its read opens the same header first and fails before reading a pixel.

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
    estimates = {}
    for rel in to_read:
        try:
            estimates[rel] = image_memory(root / rel, mappings[rel], settings)
        except PlaneReadError:
            logger.debug("No memory estimate for %s", rel, exc_info=True)
    if not estimates:
        return WorkerPlan(count)
    largest = max(estimates.values())
    budget = workers.max_ram - PARENT_RESERVE
    if largest > budget and workers.fit:  # the default: one at a time, recorded (decision 36)
        over = tuple(sorted(rel for rel, needed in estimates.items() if needed > budget))
        return WorkerPlan(1, serial_reason=OVER_DEFAULT_CAP, over=over, largest=largest)
    if largest > budget:
        over = sorted(rel for rel, needed in estimates.items() if needed > budget)
        return WorkerPlan(0, over_max_ram(over, largest, workers.max_ram))
    return WorkerPlan(min(count, budget // largest))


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
