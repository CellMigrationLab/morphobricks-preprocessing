"""How much memory this process may use: the figure available now, or the total.

One reader for every brick (topology study F9), standard library only; it reads, never allocates.
The caller chooses the figure, as the two answer different questions:

- ``"available"``: what the process could still use now. A snapshot: other programs change it. For
  how much to do at once (:mod:`.run.workers`: how many images a run reads at a time).
- ``"total"``: the memory of the machine, or of the container or batch job that limits the process.
  The same whatever else is running, so a refusal decided from it is the same on every run on one
  machine (fiberfeatures: whether a plane's maps can fit at all).

Both count the control groups that limit the process (a container, a batch scheduler's job, a
systemd slice), even without a cgroup namespace: the group ``/proc/self/cgroup`` names, each group
above it, and the mount itself (a container's own group), in cgroup v2 and v1.

The package exports the function (this module has another name, so the two are never confused)::

    from morphobricks_preprocessing import process_memory

    total = process_memory("total")  # bytes, or None when the platform does not say
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

__all__ = ["MEMORY_FIGURES", "process_memory"]

MEMORY_FIGURES = ("available", "total")
"""The figures :func:`process_memory` gives."""

MEMINFO = Path("/proc/meminfo")
CGROUP = Path("/sys/fs/cgroup")
MEMBERSHIP = Path("/proc/self/cgroup")

_NO_LIMIT = 2**60
"""cgroup v1 writes a huge number for no limit; from here up, a limit is none."""


def process_memory(
    figure: Literal["available", "total"],
    *,
    meminfo: Path = MEMINFO,
    cgroup: Path = CGROUP,
    membership: Path = MEMBERSHIP,
) -> int | None:
    """Return the bytes of memory this process may use, or None when the platform does not say.

    Parameters
    ----------
    figure
        ``"available"`` (now) or ``"total"`` (module docstring). There is no default.
    meminfo, cgroup, membership
        Linux's memory file, control-group mount and the process's own groups (for a test).

    Returns
    -------
    int or None
        ``"available"``: Linux's ``MemAvailable``, lowered to what each control group still allows
        (its limit minus its usage, the reclaimable disk
        cache not counted, never below 0); Windows' available physical memory; elsewhere
        (macOS) the physical memory, as no available figure is offered.
        ``"total"``: the physical memory (Linux's ``MemTotal``, Windows' total, else
        ``SC_PHYS_PAGES``), lowered to each control group's limit.

    Raises
    ------
    ValueError
        For another ``figure``.
    """
    if figure == "available":
        found = meminfo_bytes(meminfo, "MemAvailable")
        if found is None:  # no control group is read where Linux's figure is not there
            return _windows_memory("avail_phys") if os.name == "nt" else _physical_pages()
    elif figure == "total":
        found = meminfo_bytes(meminfo, "MemTotal")
        if found is None:
            found = _windows_memory("total_phys") if os.name == "nt" else _physical_pages()
        if found is None:
            return None
    else:
        raise ValueError(f"figure must be one of {MEMORY_FIGURES}, not {figure!r}")
    limits = _cgroup_limits(cgroup, membership, less_usage=figure == "available")
    return min(found, *limits) if limits else found


def meminfo_bytes(meminfo: Path, field: str) -> int | None:
    """Return one field of a ``/proc/meminfo`` file (``MemAvailable``) in bytes, or None."""
    try:
        lines = meminfo.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        name, _, value = line.partition(":")
        fields = value.split()
        if name == field and fields and fields[0].isdigit():
            return int(fields[0]) * 1024  # kB
    return None


def _physical_pages() -> int | None:
    """Return the physical memory in bytes (``SC_PHYS_PAGES``), or None."""
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return None


def _cgroup_limits(cgroup: Path, membership: Path, *, less_usage: bool) -> list[int]:
    """Return the limit of each control group that sets one, less its usage when asked."""
    found = []
    for kind, mount, limit, usage in (
        ("v2", cgroup, "memory.max", "memory.current"),
        ("v1", cgroup / "memory", "memory.limit_in_bytes", "memory.usage_in_bytes"),
    ):
        for group in _cgroup_folders(mount, _cgroup_path(membership, kind)):
            cap = _whole_number(group / limit)
            used = _whole_number(group / usage) if less_usage else 0
            if less_usage and used is not None:
                used = max(used - _inactive_file(group, kind), 0)
            if cap is not None and used is not None and cap < _NO_LIMIT:
                found.append(max(cap - used, 0))
    return found


def _inactive_file(group: Path, kind: str) -> int:
    """Return the group's disk cache Linux frees when memory is needed, or 0 if not said.

    The usage file counts it, but it does not take memory away from the process.
    """
    field = "inactive_file" if kind == "v2" else "total_inactive_file"  # v1: with subgroups
    try:
        lines = (group / "memory.stat").read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeDecodeError):
        return 0
    for line in lines:
        name, _, value = line.partition(" ")
        if name == field and value.isdigit():
            return int(value)
    return 0


def _whole_number(path: Path) -> int | None:
    """Return the whole number a control-group file holds; None for "max" or no file."""
    try:
        text = path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return int(text) if text.isdigit() else None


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


def _windows_memory(field: Literal["avail_phys", "total_phys"]) -> int | None:
    """Return one figure of Windows' ``GlobalMemoryStatusEx`` in bytes, or None."""
    import ctypes

    class _Status(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_uint32),
            ("load", ctypes.c_uint32),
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
    return int(getattr(status, field))
