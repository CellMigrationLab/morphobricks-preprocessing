"""``--log`` writes nothing for a refused command, and protects what it cannot see (pb M1, L2, L3).

Review pb of #668:

- M1: ``run`` refused a folder at ``run_manifest.json`` ("Nothing was read or written") only
  after the log was opened, and after ``--remove-stale-lock`` removed the lock.
- L2: the earlier-run table ``plane_histograms.csv`` was not a protected name, and a
  protected name that is itself a link out of the output folder was checked only where it
  leads.
- L3: with an earlier manifest that cannot be read, the experiment and masks folders it
  recorded are unknown, so a log there was accepted.
"""

import json
import os
import socket

import pytest
from morphobricks_normalization.table_format import EARLIER_FILENAME

from described_tree import main_described
from morphobricks_preprocessing.log_target import PROTECTED_OUTPUTS
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.run.lock import LOCK_FILENAME
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.write_target import write_target_refusal
from run_files import finished_pid
from test_cli_log import _refused, _run
from test_run_manifest_folder import _convert


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(
        tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",), design=True
    )


def _tree(folder):
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def _link(link, target, directory=False):
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links cannot be made here")


# M1 ------------------------------------------------------------------------------------------


def _manifest_folder(clean):
    path = clean.output / MANIFEST_FILENAME
    path.unlink()
    path.mkdir()
    (path / "kept.txt").write_text("user data")


def test_a_refused_run_opens_no_log(clean, tmp_path, capsys):
    _manifest_folder(clean)
    log = tmp_path / "run.log"
    before = _tree(clean.output)
    assert main_described(_run(clean, "--log", str(log))) == 1
    out = capsys.readouterr().out
    assert "holds a folder named run_manifest.json" in out and "Nothing was read or written" in out
    assert not log.exists(), "the log was created by a command that wrote nothing"
    assert _tree(clean.output) == before


def test_a_refused_run_keeps_the_stale_lock_and_opens_no_log(clean, tmp_path, capsys):
    _manifest_folder(clean)
    lock = clean.output / LOCK_FILENAME
    data = {"host": socket.gethostname(), "pid": finished_pid(), "started_at": "2026-11-01"}
    lock.write_text(json.dumps(data), encoding="utf-8")
    before = _tree(clean.output)
    log = tmp_path / "run.log"
    assert main_described(_run(clean, "--remove-stale-lock", "--log", str(log))) == 1
    assert "Nothing was read or written" in capsys.readouterr().out
    assert not log.exists()
    assert _tree(clean.output) == before, "the lock is kept"


# L2 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", [EARLIER_FILENAME, EARLIER_FILENAME.upper()])
def test_a_log_over_the_earlier_run_table_is_refused(clean, capsys, name):
    target = clean.output / name
    assert main_described(_run(clean, "--log", str(target))) == 1
    assert "the run's" in _refused(capsys, target)


def test_a_protected_name_linking_out_of_the_output_is_refused(clean, tmp_path, capsys):
    name = "calibration.csv"
    assert name in PROTECTED_OUTPUTS and not (clean.output / name).exists()
    outside = tmp_path / "elsewhere.txt"
    outside.write_bytes(b"user file\n")
    _link(clean.output / name, outside)
    assert main_described(_run(clean, "--log", str(clean.output / name))) == 1
    assert f"the run's {name}" in _refused(capsys, outside, b"user file\n")


@pytest.mark.parametrize("folder", ["ome_zarr", "projected_max", "Projected_Mean_z2-5_zarr"])
def test_a_protected_folder_linking_out_of_the_output_is_refused(clean, tmp_path, capsys, folder):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    _link(clean.output / folder, outside, directory=True)
    log = clean.output / folder / "run.log"
    assert main_described(_run(clean, "--log", str(log))) == 1
    _refused(capsys, outside / "run.log")


def test_a_chained_link_out_is_refused_by_the_shared_rule(tmp_path):
    output, outside = tmp_path / "out", tmp_path / "outside"
    output.mkdir()
    outside.mkdir()
    _link(tmp_path / "hop", outside, directory=True)
    _link(output / "ome_zarr", tmp_path / "hop", directory=True)
    why = write_target_refusal(
        output / "ome_zarr" / "a.log",
        protected_folders={},
        output=output,
        output_names={"ome_zarr"},
    )
    assert why == "it would write over the run's ome_zarr"
    ok = write_target_refusal(
        output / "run.log", protected_folders={}, output=output, output_names={"ome_zarr"}
    )
    assert ok is None


# L3 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("damage", ["corrupt", "folder"])
def test_an_unreadable_manifest_refuses_a_log_it_may_have_protected(
    clean, tmp_path, capsys, damage
):
    manifest = clean.output / MANIFEST_FILENAME
    manifest.unlink()
    if damage == "folder":
        manifest.mkdir()
    else:
        manifest.write_text("{not json")
    log = clean.masks / "convert.log"  # the earlier run's masks folder, which it recorded
    before = _tree(clean.masks)
    assert main_described(_convert(clean, tmp_path, "--log", str(log))) == 1
    out = _refused(capsys, log)
    assert MANIFEST_FILENAME in out
    assert "Give --log another file, directly in the output folder" in out
    assert _tree(clean.masks) == before
    assert not (tmp_path / "copies").exists()


def test_an_unreadable_manifest_still_allows_a_log_in_the_output_folder(clean, tmp_path, capsys):
    (clean.output / MANIFEST_FILENAME).write_text("{not json")
    log = clean.output / "convert.log"
    assert main_described(_convert(clean, tmp_path, "--log", str(log))) == 0
    assert log.is_file()


def test_a_readable_manifest_allows_a_log_elsewhere(clean, tmp_path):
    log = tmp_path / "convert.log"
    assert main_described(_convert(clean, tmp_path, "--log", str(log))) == 0
    assert log.is_file() and os.path.getsize(log) > 0
