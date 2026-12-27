"""Rows computed by another version are recomputed, never recorded as this version's (#602).

A run used to keep the rows of an earlier run whatever version had computed them, and to record
them in the new manifest under the installed versions. The rule is the one resuming an
interrupted run already had: the versions of preprocessing and of normalization
(:func:`morphobricks_preprocessing.versions.row_versions`) must be the ones that computed the rows.
"""

import json
import subprocess
import sys

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import versions
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.dataset_run import plan_preprocessing
from morphobricks_preprocessing.discovery_report import REPORT_FILENAME
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME, read_manifest
from morphobricks_preprocessing.run.staging import STAGING_FOLDER
from morphobricks_preprocessing.versions import (
    ROW_PACKAGES,
    UNKNOWN_VERSION,
    other_versions,
    package_versions,
    restart_text,
)
from qc_tree import CTYX, IMAGES, SERIAL, interrupt_at_second_file, make_experiment, run
from test_notebook_ui import roles_confirmed
from tiff_tree import write_data

TABLES = ("plane_histograms.parquet", "image_qc.csv")


@pytest.fixture
def earlier(tmp_path):
    """An experiment and the output folder of a complete run of it."""
    experiment, out = make_experiment(tmp_path), tmp_path / "out"
    run(experiment, out)
    return experiment, out


def recorded_by(out, package, version):
    """Make the run in ``out`` one that recorded ``version`` of ``package`` (None: no entry)."""
    path = out / MANIFEST_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    if version is None:
        del data["versions"][package]
    else:
        data["versions"][package] = version
    path.write_text(json.dumps(data), encoding="utf-8")


def interrupted(experiment, out, monkeypatch):
    """Run one image at a time and stop at the second one: the first one's rows are staged."""
    with monkeypatch.context() as patch:
        interrupt_at_second_file(patch)
        with pytest.raises(RuntimeError, match="stopped"):
            run_described(experiment, CTYX, output_folder=out, mode=SERIAL)


@pytest.mark.parametrize("package", ROW_PACKAGES)
@pytest.mark.parametrize("version", ["0.0.1", None])
def test_rows_of_another_version_are_recomputed_with_the_reason(earlier, package, version):
    experiment, out = earlier
    tables = [(out / name).read_bytes() for name in TABLES]
    recorded_by(out, package, version)
    result = run(experiment, out)
    assert sorted(result.read) == sorted(IMAGES) and result.reused == ()
    said = f"{package} {version or 'not recorded'} (now {package_versions()[package]})"
    assert result.rebuild_reason == f"the earlier rows were computed by another version: {said}"
    report = json.loads((out / REPORT_FILENAME).read_text(encoding="utf-8"))
    assert report["recomputed"] == dict.fromkeys(IMAGES, result.rebuild_reason)
    assert dict(read_manifest(out / MANIFEST_FILENAME).versions) == package_versions()
    assert [(out / name).read_bytes() for name in TABLES] == tables  # here nothing had changed
    again = run(experiment, out)  # once: the next run reuses them
    assert again.read == () and again.rebuild_reason is None


@pytest.mark.parametrize("package", ["numpy", "tifffile", "pyarrow", "python"])
def test_another_version_of_a_library_recomputes_nothing(earlier, package):
    experiment, out = earlier
    recorded_by(out, package, "0.0.1")
    result = run(experiment, out)
    assert result.read == () and result.rebuild_reason is None


def test_an_interrupted_run_after_an_upgrade_resumes_what_it_recomputed(earlier, monkeypatch):
    experiment, out = earlier
    recorded_by(out, ROW_PACKAGES[0], "0.0.1")
    interrupted(experiment, out, monkeypatch)
    assert read_manifest(out / MANIFEST_FILENAME).versions[ROW_PACKAGES[0]] == "0.0.1"
    result = run(experiment, out)  # the earlier run is intact, and its rows still another version's
    assert result.resumed == (IMAGES[0],) and sorted(result.read) == sorted(IMAGES[1:])
    assert "another version" in result.rebuild_reason


def test_rows_staged_by_another_version_are_read_again(tmp_path, monkeypatch):
    experiment, out = make_experiment(tmp_path), tmp_path / "out"
    interrupted(experiment, out, monkeypatch)
    (record,) = (out / STAGING_FOLDER).glob("*.json")
    data = json.loads(record.read_text(encoding="utf-8"))
    assert set(data["key"]["versions"]) == set(ROW_PACKAGES)  # the same versions as for a run
    data["key"]["versions"][ROW_PACKAGES[1]] = "0.0.1"
    record.write_text(json.dumps(data), encoding="utf-8")
    result = run(experiment, out)
    assert result.resumed == () and sorted(result.read) == sorted(IMAGES)
    report = json.loads((out / REPORT_FILENAME).read_text(encoding="utf-8"))
    assert report["staged_discarded"][IMAGES[0]] == "its rows were staged by another version"


def test_other_versions_names_only_the_packages_that_compute_rows():
    now = package_versions()
    assert other_versions(now) == []
    assert other_versions({**now, "numpy": "0.0.1"}) == []
    assert other_versions({}) == [f"{name} not recorded (now {now[name]})" for name in ROW_PACKAGES]


def upgraded_on_disk(monkeypatch):
    """Install another preprocessing under a running process: its files change, not its code."""
    real = versions.version
    monkeypatch.setattr(
        versions, "version", lambda name: "99.0.0" if name == ROW_PACKAGES[0] else real(name)
    )


def test_an_upgrade_in_a_running_kernel_is_never_recorded_before_the_restart(
    earlier, monkeypatch, caplog
):
    experiment, out = earlier
    loaded = package_versions()
    assert restart_text() is None
    upgraded_on_disk(monkeypatch)
    result = run(experiment, out)  # still the code that computed the rows: they are kept
    assert result.read == ()
    assert dict(read_manifest(out / MANIFEST_FILENAME).versions) == loaded
    said = f"{ROW_PACKAGES[0]} 99.0.0 is installed, but {loaded[ROW_PACKAGES[0]]} is still running"
    assert restart_text() == f"Restart the kernel, then run again: {said}."
    assert restart_text() in caplog.messages


def test_an_unknown_version_equals_none_itself_included(tmp_path, monkeypatch):
    monkeypatch.setitem(versions._LOADED, ROW_PACKAGES[0], UNKNOWN_VERSION)
    assert other_versions(package_versions())
    experiment, out = make_experiment(tmp_path), tmp_path / "out"
    interrupted(experiment, out, monkeypatch)
    result = run(experiment, out)
    assert result.resumed == () and sorted(result.read) == sorted(IMAGES)
    report = json.loads((out / REPORT_FILENAME).read_text(encoding="utf-8"))
    assert report["staged_discarded"][IMAGES[0]] == (
        "the version in use is unknown (not installed), so no staged row is reused"
    )
    again = run(experiment, out)
    assert sorted(again.read) == sorted(IMAGES)
    assert again.rebuild_reason == (
        "the version of morphobricks-preprocessing in use is unknown (it is run without being "
        "installed), so earlier rows are never reused; install it with pip to reuse them"
    )
    assert "Runs after this one" not in plan_preprocessing(experiment, out).reread


def test_a_recorded_unknown_version_is_said_in_words(monkeypatch):
    now = package_versions()
    (said,) = other_versions({**now, ROW_PACKAGES[0]: UNKNOWN_VERSION})
    assert said == f"{ROW_PACKAGES[0]} unknown version (now {now[ROW_PACKAGES[0]]})"


def test_a_package_without_installed_metadata_has_an_unknown_version():
    """``pyarrow``'s is read this way at import, where a missing one must not stop it."""
    assert versions._installed("no-such-package-of-ours") == UNKNOWN_VERSION
    code = (
        "import importlib.metadata as m\n"
        "real = m.version\n"
        "def version(name):\n"
        "    if name == 'pyarrow':\n"
        "        raise m.PackageNotFoundError(name)\n"
        "    return real(name)\n"
        "m.version = version\n"
        "from morphobricks_preprocessing.versions import package_versions\n"
        "print(package_versions()['pyarrow'])\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.stdout.strip() == UNKNOWN_VERSION, done.stderr


def test_the_plan_and_the_command_say_it_before_the_run(earlier, capsys):
    experiment, out = earlier
    assert plan_preprocessing(experiment, out).reread is None
    recorded_by(out, ROW_PACKAGES[0], "0.0.1")
    said = plan_preprocessing(experiment, out).reread
    assert said.startswith("Every image will be read again: the earlier rows were computed by")
    assert f"{ROW_PACKAGES[0]} 0.0.1 (now " in said and "minutes per 1,000 images" in said
    assert "read only new or changed images, except kept Z-stacks, which every run reads." in said
    assert main(["run", str(experiment), "--output", str(out), "--mode", "full"]) == 0
    assert "Every image will be read again" not in capsys.readouterr().out  # full: as asked
    recorded_by(out, ROW_PACKAGES[0], "0.0.1")
    assert main(["run", str(experiment), "--output", str(out)]) == 0
    printed = capsys.readouterr().out
    assert said in printed and printed.index(said) < printed.index("Preprocessing completed")
    assert main(["run", str(experiment), "--output", str(out)]) == 0
    assert "Every image will be read again" not in capsys.readouterr().out


def notebook_after_a_run(tmp_path):
    """The notebook, confirmed and run once, on two small images."""
    root = tmp_path / "exp"
    for i, rel in enumerate(("ctrl/rep1/a.tif", "drug/rep1/a.tif")):
        write_data(root / rel, np.full((2, 16, 16), i + 1, dtype=np.uint8), axes="CYX")
    nb = roles_confirmed(root)
    nb.run()
    return nb


def test_the_plan_says_that_every_image_is_read_again_after_an_upgrade(tmp_path, monkeypatch):
    nb = notebook_after_a_run(tmp_path)
    before = dict(versions._LOADED)
    name = versions.ROW_PACKAGES[1]  # a normalization whose values were never compared
    monkeypatch.setitem(versions._LOADED, name, "99.0.0")  # the next session, after an upgrade
    nb._refresh_run_step()
    assert "<b>Every image will be read again: " in nb.plan.value
    assert "minutes per 1,000 images" in nb.plan.value
    assert f"{name} {before[name]} (now 99.0.0)" in nb.plan.value
    assert "Restart the kernel" not in nb.plan.value
    assert len(nb.run().read) == 2


def test_the_plan_asks_for_a_restart_when_a_package_was_replaced_under_the_kernel(
    tmp_path, monkeypatch
):
    nb = notebook_after_a_run(tmp_path)
    monkeypatch.setattr(versions, "version", lambda name: "99.0.0")
    nb._refresh_run_step()
    assert "Restart the kernel, then run again" in nb.plan.value
    assert "only new or changed images will be read" in nb.plan.value  # the loaded code's rows
