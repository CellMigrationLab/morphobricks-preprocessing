"""process_memory: one reader of the memory a process may use, the figure chosen (topology F9).

``"available"`` is the notebook's and the run's figure (``run.workers.available_memory``, tested in
``test_available_memory.py``); ``"total"`` is fiberfeatures' ``plane_windows.total_memory``, whose
own test's folders and expected values are used here.
"""

from __future__ import annotations

import ctypes
import os
import struct
from types import SimpleNamespace

import pytest

import morphobricks_preprocessing as package
from morphobricks_preprocessing import MEMORY_FIGURES, memory_figures, process_memory
from morphobricks_preprocessing.run.workers import available_memory

GIB = 2**30
MEMINFO = "MemTotal:       16777216 kB\nMemFree:  1024 kB\nMemAvailable:    1048576 kB\n"


def _machine(tmp_path, membership="", meminfo=MEMINFO, **groups):
    """Write a machine of 16 GiB, 1 GiB available; ``groups``: name -> (folder, limit, usage)."""
    if meminfo is not None:
        (tmp_path / "meminfo").write_text(meminfo, encoding="ascii")
    for version, folder, limit, usage in groups.values():
        names = (
            ("memory.max", "memory.current")
            if version == "v2"
            else ("memory.limit_in_bytes", "memory.usage_in_bytes")
        )
        place = tmp_path / "cgroup" / folder
        place.mkdir(parents=True, exist_ok=True)
        for name, value in zip(names, (limit, usage), strict=True):
            if value is not None:
                (place / name).write_text(f"{value}\n", encoding="ascii")
    (tmp_path / "self_cgroup").write_text(membership, encoding="ascii")
    return {
        "meminfo": tmp_path / "meminfo",
        "cgroup": tmp_path / "cgroup",
        "membership": tmp_path / "self_cgroup",
    }


def test_the_top_level_name_is_the_function_not_a_module():
    assert {"process_memory", "MEMORY_FIGURES"} <= set(package.__all__)
    assert package.process_memory is memory_figures.process_memory and callable(process_memory)
    assert MEMORY_FIGURES == ("available", "total")


class _Kernel32:
    """Windows' GlobalMemoryStatusEx: it fills MEMORYSTATUSEX by its documented byte offsets."""

    def __init__(self, answers):
        self.answers = answers

    def GlobalMemoryStatusEx(self, pointer):  # noqa: N802 (Windows' name)
        status = pointer._obj
        assert (ctypes.sizeof(status), status.length) == (64, 64)  # else Windows refuses it
        if self.answers:  # dwLength, dwMemoryLoad, ullTotalPhys, ullAvailPhys, five more
            values = (64, 50, 32 * GIB, 5 * GIB, 101, 102, 103, 104, 105)
            ctypes.memmove(pointer, struct.pack("<2I7Q", *values), 64)
        return int(self.answers)


@pytest.mark.parametrize(
    ("answers", "total", "available"), [(True, 32 * GIB, 5 * GIB), (False, None, None)]
)
def test_windows_gives_each_figure_from_its_own_field(
    tmp_path, monkeypatch, answers, total, available
):
    fake = SimpleNamespace(kernel32=_Kernel32(answers))
    monkeypatch.setattr(ctypes, "windll", fake, raising=False)
    monkeypatch.setattr(memory_figures, "os", SimpleNamespace(name="nt"))
    files = _machine(tmp_path, meminfo=None)
    assert process_memory("total", **files) == total
    assert process_memory("available", **files) == available


@pytest.mark.parametrize(
    ("membership", "groups", "total", "available"),
    [
        ("", {}, 16 * GIB, GIB),  # no control group
        ("", {"a": ("v2", ".", "max", 5)}, 16 * GIB, GIB),  # a group without a limit
        # A batch job's parent slice is limited: it counts, its usage only for what is available.
        (
            "0::/slice/job\n",
            {"a": ("v2", "slice", 8 * GIB, 8 * GIB - 7), "b": ("v2", "slice/job", "max", 3)},
            8 * GIB,
            7,
        ),
        ("0::/\n", {"a": ("v2", ".", 4 * GIB, GIB)}, 4 * GIB, GIB),  # a container's own group
        (
            "5:cpu,memory:/job\n",
            {"a": ("v1", "memory/job", 6 * GIB, 6 * GIB), "b": ("v1", "memory", 2**63 - 4096, 1)},
            6 * GIB,
            0,
        ),
        ("", {"a": ("v2", ".", GIB // 2, GIB)}, GIB // 2, 0),  # over its limit: never negative
        ("", {"a": ("v2", ".", GIB // 2, None)}, GIB // 2, GIB),  # no usage: no room is known
    ],
)
def test_each_figure_counts_the_control_groups(tmp_path, membership, groups, total, available):
    files = _machine(tmp_path, membership, **groups)
    assert process_memory("total", **files) == total
    assert process_memory("available", **files) == available_memory(**files) == available


def test_without_a_memory_file_the_figure_is_the_platforms(tmp_path):
    files = _machine(tmp_path, meminfo=None, a=("v2", ".", 4096, 0))
    if os.name != "nt" and "SC_PHYS_PAGES" in os.sysconf_names:
        # The total is lowered to the group's limit; the available figure reads no group there.
        assert process_memory("total", **files) == 4096
        physical = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        assert process_memory("available", **files) == physical


def test_this_machines_figures_are_ordered():
    total, available = process_memory("total"), process_memory("available")
    assert total is None or available is None or 0 <= available <= total


@pytest.mark.parametrize("figure", ["free", None, "Total"])
def test_the_figure_is_one_of_the_two_and_has_no_default(figure):
    with pytest.raises(ValueError, match="figure must be one of"):
        process_memory(figure)
    with pytest.raises(TypeError):
        process_memory()


@pytest.mark.parametrize(
    ("version", "membership", "folder", "field"),
    [
        ("v2", "0::/\n", ".", "inactive_file"),
        ("v1", "5:memory:/\n", "memory", "total_inactive_file"),
    ],
)
def test_the_reclaimable_disk_cache_is_not_counted_as_used(
    tmp_path, version, membership, folder, field
):
    # A container that has read its images: the usage is almost the limit, mostly cache.
    files = _machine(tmp_path, membership, a=(version, folder, GIB, GIB - 1024))
    (files["cgroup"] / folder / "memory.stat").write_text(
        f"anon 5\n{field} {GIB // 2}\n", encoding="ascii"
    )
    assert process_memory("available", **files) == GIB // 2 + 1024
    assert process_memory("total", **files) == GIB
