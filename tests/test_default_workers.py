"""One worker default on every route: Auto, memory-capped (owner decision 11 of 7 December 2026).

Unset, the number of images read at once is Auto under half the memory available when the run
starts, one image at a time when that memory cannot be read (or its half is below 0.5 GiB) or
when that cap cannot hold the largest image to read, and when the images are small (issue
#613): the rule the notebook starts from
(``notebook_options.default_max_ram_gib``), now ``run.workers.default_workers`` for the run
itself, the command line and Python. The outputs are byte-identical for any number
(``tests/test_run_workers_bytes.py``); here the default is checked to be that rule.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import threading

import numpy as np
import pytest

from described_tree import main_described, run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing import run as run_module
from morphobricks_preprocessing.manifest import RunSettings
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.run import workers as workers_module
from morphobricks_preprocessing.run.execution import read_execution
from morphobricks_preprocessing.run.modes import AUTO, settings_workers
from morphobricks_preprocessing.run.workers import (
    MIN_DEFAULT_CAP,
    OVER_DEFAULT_CAP,
    PARENT_RESERVE,
    SERIAL_WARNING,
    SMALL_IMAGE,
    SMALL_IMAGES,
    Workers,
    default_max_ram,
    default_workers,
    image_layout,
    layout_values,
)
from morphobricks_preprocessing.run_request import cap_text, layered_workers
from run_files import outputs
from test_run_workers import IMAGES, TYX, experiment, stack
from tiff_tree import write_data
from worker_bytes import fixed_clock

__all__ = ["experiment", "fixed_clock"]  # the fixtures, imported to apply to this module


def _memory(monkeypatch, available):
    monkeypatch.setattr(workers_module, "available_memory", lambda: available)
    monkeypatch.setattr(workers_module, "memory_is_physical", lambda: False)  # also on macOS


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


# The default's one-at-a-time read is reported and recorded (decisions 36, 51; review br B1) ----


def _over_default_cap(monkeypatch):
    """A 0.5 GiB default cap and images whose estimate (300 MiB) it cannot hold."""
    _memory(monkeypatch, 2**30)
    monkeypatch.setattr(workers_module, "layout_memory", lambda layout, bins: 300 * 2**20)


def test_the_default_reports_and_records_a_one_at_a_time_read(tmp_path, experiment, monkeypatch):
    _over_default_cap(monkeypatch)
    out = tmp_path / "default"
    result = run_described(experiment, TYX, output_folder=out)
    assert result.written and result.workers == 1
    assert result.serial_reason == OVER_DEFAULT_CAP
    found = [i for i in result.issues if i.code == SERIAL_WARNING]
    assert len(found) == 1 and not found[0].is_error
    assert sorted(found[0].paths) == sorted(IMAGES)  # which images
    assert "of the 512.0 MiB cap" in found[0].message  # the cap
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert SERIAL_WARNING in json.dumps(report)
    assert SERIAL_WARNING in (out / "discovery_report.txt").read_text(encoding="utf-8")
    record = read_execution(out)
    assert (
        record["manifest_sha256"]
        == hashlib.sha256((out / "run_manifest.json").read_bytes()).hexdigest()
    )
    assert record["workers_chosen"] == "default" and record["workers"] == 1
    assert (record["max_ram"], record["max_ram_source"]) == (MIN_DEFAULT_CAP, "default")
    assert record["memory_basis"] == "available" and record["memory_measured"] == 2**30
    assert record["serial_reason"] == OVER_DEFAULT_CAP
    assert record["images_over_cap"] == sorted(IMAGES)
    assert record["largest_estimate"] == 300 * 2**20


def test_the_execution_record_changes_no_manifest_byte(tmp_path, experiment, monkeypatch):
    # Decision 51: the record is beside the manifest, never in it; the manifest, table and QC
    # bytes are those of an explicit one-worker run (fixed clock), the record differs.
    from worker_bytes import fresh_run

    out = tmp_path / "out"
    _, serial = fresh_run(experiment, out, 1, TYX, keep=())
    _over_default_cap(monkeypatch)
    for path in out.iterdir():
        shutil.rmtree(path) if path.is_dir() else path.unlink()
    result = run_described(experiment, TYX, output_folder=out, mode=RunMode(verify_content=True))
    assert result.written and result.serial_reason == OVER_DEFAULT_CAP
    default = {
        path.name: path.read_bytes()
        for path in out.iterdir()
        if path.is_file() and path.name != "run_execution.json"
    }
    assert default.keys() == serial.keys()
    for name in ("run_manifest.json", "plane_histograms.parquet", "image_qc.csv"):
        assert default[name] == serial[name], name
    assert "workers" not in json.loads(default["run_manifest.json"])
    assert "serial_reason" not in default["run_manifest.json"].decode()


def test_the_one_worker_fallback_reads_in_one_thread_that_is_not_the_callers(
    tmp_path, experiment, monkeypatch
):
    # Review br B1: a one-worker pool is not the calling thread; the outputs are the same.
    _over_default_cap(monkeypatch)
    readers, read = set(), run_module.resume._read_file

    def recording(path, rel, *args):
        readers.add(threading.current_thread())
        return read(path, rel, *args)

    monkeypatch.setattr(run_module.resume, "_read_file", recording)
    result = run_described(experiment, TYX, output_folder=tmp_path / "out")
    assert result.written and result.workers == 1
    assert len(readers) == 1 and threading.main_thread() not in readers


@pytest.mark.parametrize(
    ("available", "physical", "basis", "reason"),
    [
        (None, False, "unknown", "memory_unknown"),
        (2**29, False, "available", "default_cap_below_minimum"),
        (2**29, True, "physical", "default_cap_below_minimum"),
    ],
)
def test_the_record_says_why_the_default_has_no_cap(
    tmp_path, experiment, monkeypatch, available, physical, basis, reason
):
    _memory(monkeypatch, available)
    monkeypatch.setattr(workers_module, "memory_is_physical", lambda: physical)
    out = tmp_path / "out"
    result = run_described(experiment, TYX, output_folder=out)
    assert result.written and result.serial_reason == reason
    assert not any(i.code == SERIAL_WARNING for i in result.issues)  # no cap to be over
    record = read_execution(out)
    assert (record["memory_basis"], record["serial_reason"]) == (basis, reason)
    assert (record["max_ram"], record["memory_measured"]) == (None, available)


def test_a_given_number_of_workers_is_recorded_as_given(tmp_path, experiment, monkeypatch):
    _memory(monkeypatch, 16 * 2**30)
    out = tmp_path / "out"
    given = RunMode(workers=AUTO, max_ram=4 * 2**30)
    result = run_described(experiment, TYX, output_folder=out, mode=given)
    assert result.written and result.serial_reason is None
    record = read_execution(out)
    assert (record["workers_chosen"], record["max_ram"], record["max_ram_source"]) == (
        AUTO,
        4 * 2**30,
        "given",
    )
    assert record["memory_basis"] is None and record["workers"] == result.workers


def test_the_command_line_summary_says_the_images_were_read_one_at_a_time(
    tmp_path, experiment, monkeypatch, capsys
):
    _over_default_cap(monkeypatch)
    out = tmp_path / "out"
    assert main_described(["run", experiment, "--axes", "TYX", "--output", out]) == 0
    printed = capsys.readouterr().out
    assert "need more working memory to read than the default memory cap allows" in printed
    assert "Read one image at a time: the default memory cap cannot hold the largest" in printed


def test_the_default_is_planned_on_the_images_still_to_read(tmp_path, experiment, monkeypatch):
    # Review br B1: reused images are not read, so a large reused image does not make the
    # default read the new small ones one at a time.
    _memory(monkeypatch, 16 * 2**30)
    out = tmp_path / "out"
    assert run_described(experiment, TYX, output_folder=out).written
    new = ["ctrl/r1/c.tif", "drug/r1/c.tif"]
    for seed, rel in enumerate(new, start=100):
        write_data(experiment / rel, stack(seed), "TYX")
    _memory(monkeypatch, 2**30)  # a 0.5 GiB cap: the old images (300 MiB) do not fit it

    _values(monkeypatch, SMALL_IMAGE)  # large enough to be read together
    monkeypatch.setattr(workers_module, "image_layout", lambda path, *_: path.name)
    monkeypatch.setattr(
        workers_module,
        "layout_memory",
        lambda name, bins: 2**20 if name == "c.tif" else 300 * 2**20,
    )
    result = run_described(experiment, TYX, output_folder=out)
    assert result.written and sorted(result.read) == sorted(new)
    assert result.serial_reason is None and result.workers == 2
    assert not any(i.code == SERIAL_WARNING for i in result.issues)


# The default reads small images one at a time (owner decision of 22 December 2026, #613) -----

ALL = min(4, len(IMAGES))
"""The images 4 CPUs read at once: as before the rule."""


def _values(monkeypatch, values):
    """Count every image as ``values`` pixel values."""
    monkeypatch.setattr(workers_module, "layout_values", lambda layout: values)


def test_the_size_of_an_image_counts_every_plane_and_channel(tmp_path):
    path = tmp_path / "a.tif"
    write_data(path, np.zeros((2, 3, 16, 8), np.uint8), "TCYX")
    layout = image_layout(path, prefill_mapping("TCYX"), RunSettings(256, 2**30))
    assert layout_values(layout) == 2 * 3 * 16 * 8


@pytest.mark.parametrize(
    ("values", "workers", "reason"),
    [
        (SMALL_IMAGE - 1, 1, SMALL_IMAGES),
        (SMALL_IMAGE, ALL, None),
        (100 * SMALL_IMAGE, ALL, None),
    ],
)
def test_the_default_reads_only_small_images_one_at_a_time(
    tmp_path, experiment, monkeypatch, values, workers, reason
):
    _memory(monkeypatch, 16 * 2**30)
    monkeypatch.setattr(workers_module, "available_cpus", lambda: 4)
    _values(monkeypatch, values)
    out = tmp_path / "default"
    result = run_described(experiment, TYX, output_folder=out)
    assert result.written and (result.workers, result.serial_reason) == (workers, reason)
    assert not any(i.code == SERIAL_WARNING for i in result.issues)  # nothing to act on
    record = read_execution(out)
    assert (record["workers"], record["serial_reason"]) == (workers, reason)
    serial = tmp_path / "serial"
    assert run_described(experiment, TYX, output_folder=serial, mode=RunMode(workers=1)).written
    assert outputs(out) == outputs(serial)


@pytest.mark.parametrize("mode", [RunMode(workers=3), RunMode(workers=AUTO, max_ram=2**33),
                                  RunMode(workers=AUTO)])  # fmt: skip
def test_the_users_own_workers_do_not_follow_the_size(tmp_path, experiment, monkeypatch, mode):
    monkeypatch.setattr(workers_module, "available_cpus", lambda: 3)
    for values in (1, 100 * SMALL_IMAGE):
        _values(monkeypatch, values)
        out = tmp_path / str(values)
        result = run_described(experiment, TYX, output_folder=out, mode=mode)
        assert result.written and (result.workers, result.serial_reason) == (3, None)


def test_one_large_image_keeps_the_default_reading_many_at_once(tmp_path, experiment, monkeypatch):
    _memory(monkeypatch, 16 * 2**30)
    monkeypatch.setattr(workers_module, "available_cpus", lambda: 4)
    monkeypatch.setattr(workers_module, "image_layout", lambda path, *_: path)
    monkeypatch.setattr(workers_module, "layout_memory", lambda path, bins: 2**20)
    large = experiment / sorted(IMAGES)[0]
    monkeypatch.setattr(
        workers_module, "layout_values", lambda path: SMALL_IMAGE if path == large else 64
    )
    result = run_described(experiment, TYX, output_folder=tmp_path / "out")
    assert result.written and result.workers == ALL


# The command line's options over a settings file: one choice (decision 10, review fix 4) ------


def _settings(tmp_path, text):
    path = tmp_path / "run.toml"
    path.write_text(f"settings_version = 1\n\n[common]\n{text}\n", encoding="utf-8")
    return path


def test_workers_given_on_the_command_line_drop_the_files_max_ram(
    tmp_path, experiment, monkeypatch, capsys
):
    # The help says the options win: --workers 2 over a file's max_ram runs with 2 workers
    # (before: refused, max_ram with a number of workers).
    _memory(monkeypatch, 16 * 2**30)
    settings = _settings(tmp_path, "max_ram = 4294967296")
    out = tmp_path / "out"
    argv = ["run", experiment, "--axes", "TYX", "--output", out, "--settings", settings]
    assert main_described([*argv, "--workers", "2"]) == 0
    record = read_execution(out)
    assert (record["workers_chosen"], record["max_ram"]) == (2, None)
    # Never silently (owner decision 55): one line names the value not used.
    line = "--workers 2: the settings file's max_ram (4 GiB) is not used"
    assert capsys.readouterr().out.count(line) == 1


def test_the_defaults_a_settings_file_leaves_out_are_listed(tmp_path, experiment, capsys):
    settings = _settings(tmp_path, "outlier_limit = 4.0")
    argv = ["run", experiment, "--axes", "TYX", "--output", tmp_path / "out"]
    assert main_described([*argv, "--settings", settings]) == 0
    out = capsys.readouterr().out
    assert "settings were left out, so their defaults are used" in out
    listed = out.split("settings file.\n", 1)[1].split("\n\n", 1)[0]
    assert "min_images = 5" in listed and "outlier_limit" not in listed
    # The earlier run's values are not defaults; without a file nothing is listed.
    assert main_described([*argv, "--settings", settings]) == 0
    again = capsys.readouterr().out.split("settings file.\n", 1)[1].split("\n\n", 1)[0]
    assert "memory_limit = 1073741824" in again and "min_images" not in again
    assert main_described(argv) == 0
    assert "left out" not in capsys.readouterr().out


def test_a_cap_given_on_the_command_line_drops_the_files_number_of_workers(
    tmp_path, experiment, monkeypatch, capsys
):
    _memory(monkeypatch, 16 * 2**30)
    settings = _settings(tmp_path, "workers = 4")
    out = tmp_path / "out"
    argv = ["run", experiment, "--axes", "TYX", "--output", out, "--settings", settings]
    assert main_described([*argv, "--max-ram", "2GiB"]) == 0
    record = read_execution(out)
    assert (record["workers_chosen"], record["max_ram"]) == (AUTO, 2 * 2**30)
    line = "--max-ram 2 GiB: the settings file's workers (4) is not used"
    assert line in capsys.readouterr().out


@pytest.mark.parametrize(
    ("base", "over", "expected"),
    [
        ({"workers": "auto", "max_ram": 8}, {"workers": "auto"}, {"workers": "auto", "max_ram": 8}),
        ({"workers": "auto", "max_ram": 8}, {"workers": 2}, {"workers": 2}),
        ({"workers": 4}, {"max_ram": 8}, {"max_ram": 8}),
        ({"workers": 4}, {}, {"workers": 4}),
        ({}, {"workers": 2, "max_ram": 8}, {"workers": 2, "max_ram": 8}),  # refused later
    ],
)
def test_layered_workers(base, over, expected):
    assert layered_workers(base, over) == expected


def test_max_ram_0_with_a_number_of_workers_is_refused_on_python_and_the_command_line(
    tmp_path, experiment, capsys
):
    with pytest.raises(ValueError, match="max_ram is used only with workers='auto'"):
        settings_workers(2, 0)
    out = tmp_path / "out"
    argv = ["run", experiment, "--axes", "TYX", "--output", out, "--workers", "2"]
    assert main_described([*argv, "--max-ram", "0"]) == 1
    assert "max_ram is used only with workers='auto'" in capsys.readouterr().out
    assert not (out / "run_manifest.json").exists()


def test_a_record_of_another_generation_is_not_read(tmp_path, experiment, monkeypatch):
    # Owner decision 57: the record belongs to the generation whose manifest it names.
    _memory(monkeypatch, 16 * 2**30)
    out = tmp_path / "out"
    assert run_described(experiment, TYX, output_folder=out).written
    assert read_execution(out) is not None
    manifest = out / "run_manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b"\n")  # another generation's manifest
    assert read_execution(out) is None


@pytest.mark.parametrize(
    ("max_ram", "text"),
    [
        (3 * 10**9, "2.79 GiB"),
        (512 * 2**20, "0.5 GiB"),
        (4 * 2**30, "4 GiB"),
        (0, "0 (no cap)"),
        (4 * 2**20, "4 MiB"),
    ],  # never "0 GiB" for a small cap
)
def test_one_cap_text_on_the_command_line_and_in_the_notebook(max_ram, text):
    # Round 4, finding 6: cli_run and notebook_run_settings both show a cap with cap_text.
    assert cap_text(max_ram) == text
