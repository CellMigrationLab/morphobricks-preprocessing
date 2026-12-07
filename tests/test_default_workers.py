"""One worker default on every route: Auto, memory-capped (owner decision 11 of 7 December 2026).

Unset, the number of images read at once is Auto under half the memory available when the run
starts, one image at a time when that memory cannot be read (or its half is below 0.5 GiB) or
when that cap cannot hold the largest image to read: the rule the notebook starts from
(``notebook_options.default_max_ram_gib``), now ``run.workers.default_workers`` for the run
itself, the command line and Python. The outputs are byte-identical for any number
(``tests/test_run_workers_bytes.py``); here the default is checked to be that rule.
"""

from __future__ import annotations

import threading

import pytest

from described_tree import main_described, run_described
from morphobricks_preprocessing import run as run_module
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.run import workers as workers_module
from morphobricks_preprocessing.run.modes import AUTO, settings_workers
from morphobricks_preprocessing.run.workers import (
    MIN_DEFAULT_CAP,
    PARENT_RESERVE,
    Workers,
    default_max_ram,
    default_workers,
)
from run_files import outputs
from test_run_workers import IMAGES, TYX, experiment
from worker_bytes import fixed_clock

__all__ = ["experiment", "fixed_clock"]  # the fixtures, imported to apply to this module


def _memory(monkeypatch, available):
    monkeypatch.setattr(workers_module, "available_memory", lambda: available)


def _planned(monkeypatch):
    """Record the ``Workers`` every run plans with."""
    seen, real = [], run_module.resume.plan_workers

    def spy(workers, *args):
        seen.append(workers)
        return real(workers, *args)

    monkeypatch.setattr(run_module.resume, "plan_workers", spy)
    return seen


@pytest.mark.parametrize(
    ("available", "cap"),
    [
        (None, None),  # unknown: one image at a time
        (2**30 - 1, None),  # half is below 0.5 GiB
        (2**30, MIN_DEFAULT_CAP),  # exactly 0.5 GiB
        (9 * 2**30, round(4.5 * 2**30)),
        (int(7.3 * 2**30), round(3.6 * 2**30)),  # rounded down to 0.1 GiB, as the notebook shows
    ],
)
def test_the_default_cap_is_the_notebooks(available, cap):
    from morphobricks_preprocessing.notebook_options import default_max_ram_gib

    assert default_max_ram(available) == cap
    shown = default_max_ram_gib(available)
    assert (None if shown is None else round(shown * 2**30)) == cap  # what the notebook passes


def test_the_default_workers_follow_the_available_memory(monkeypatch):
    _memory(monkeypatch, None)
    assert default_workers() == Workers(1)
    _memory(monkeypatch, 16 * 2**30)
    assert default_workers() == Workers(AUTO, 8 * 2**30, fit=True)


@pytest.mark.parametrize(
    ("workers", "max_ram", "mode"),
    [
        (None, None, (None, None)),  # the default
        ("auto", None, (None, None)),  # auto without max_ram: the default too
        ("auto", 0, ("auto", None)),  # 0: no cap, as the notebook's "0: no cap"
        (None, 8 * 2**30, ("auto", 8 * 2**30)),  # max_ram alone caps the default Auto
        (3, None, (3, None)),
    ],
)
def test_settings_workers(workers, max_ram, mode):
    assert settings_workers(workers, max_ram) == mode


def test_the_default_reads_one_image_at_a_time_when_memory_is_unknown(
    tmp_path, experiment, monkeypatch
):
    _memory(monkeypatch, None)
    readers, read = set(), run_module.resume._read_file

    def recording(path, rel, *args):
        readers.add(threading.current_thread())
        return read(path, rel, *args)

    monkeypatch.setattr(run_module.resume, "_read_file", recording)
    result = run_described(experiment, TYX, output_folder=tmp_path / "out")
    assert result.written and result.workers == 1
    assert readers == {threading.main_thread()}


def test_the_default_is_auto_under_half_the_memory_with_the_same_bytes(
    tmp_path, experiment, monkeypatch
):
    _memory(monkeypatch, 16 * 2**30)
    planned = _planned(monkeypatch)
    default = run_described(experiment, TYX, output_folder=tmp_path / "default")
    assert planned == [Workers(AUTO, 8 * 2**30, fit=True)]
    serial = tmp_path / "serial"
    assert run_described(experiment, TYX, output_folder=serial, mode=RunMode(workers=1)).written
    assert default.written and outputs(tmp_path / "default") == outputs(serial)


def test_the_default_reads_one_at_a_time_when_its_cap_cannot_hold_the_largest_image(
    tmp_path, experiment, monkeypatch
):
    # As the notebook starts (D4b): Auto under the default cap would refuse (image_over_max_ram);
    # the default reads one image at a time instead. A cap the user gives keeps its refusal.
    _memory(monkeypatch, 2**30)  # a 0.5 GiB default cap
    monkeypatch.setattr(workers_module, "layout_memory", lambda layout, bins: 300 * 2**20)
    result = run_described(experiment, TYX, output_folder=tmp_path / "default")
    assert result.written and result.workers == 1
    assert not any(i.code == "image_over_max_ram" for i in result.issues)
    given = RunMode(workers=AUTO, max_ram=PARENT_RESERVE + 2**28)
    refused = run_described(experiment, TYX, output_folder=tmp_path / "given", mode=given)
    assert not refused.written
    assert [i.code for i in refused.issues if i.is_error] == ["image_over_max_ram"]


@pytest.mark.parametrize("argv", [[], ["--workers", "auto"]])
def test_the_command_line_default_is_the_same(tmp_path, experiment, monkeypatch, argv):
    _memory(monkeypatch, 16 * 2**30)
    planned = _planned(monkeypatch)
    out = tmp_path / "out"
    assert main_described(["run", experiment, "--axes", "TYX", "--output", out, *argv]) == 0
    assert planned == [Workers(AUTO, 8 * 2**30, fit=True)]
    assert len(IMAGES) > 1
