"""Mount points: read as any folder, refused where files are written; hard links warned.

A Linux bind mount below the experiment is an ordinary folder to the walk, not a link. It is
read with no warning (owner, 24 December 2026), and refused in the masks folder by what writes
there. Hard-linked images and masks (a link count above 1) are a warning.

The tests with a real bind mount need ``mount --bind`` (root on Linux) and are skipped by
name otherwise; the others replace the mount table, so they always run.
"""

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from described_tree import main_described, run_described
from morphobricks_preprocessing import (
    RunInputs,
    prefill_mapping,
)
from morphobricks_preprocessing import mounts as mounts_module
from morphobricks_preprocessing.discovery import discover_experiment
from morphobricks_preprocessing.links import LinkRefusedError
from morphobricks_preprocessing.mounts import MountCheck, mount_points, mounts_below
from morphobricks_preprocessing.run import preflight
from morphobricks_preprocessing.segmentation_handoff import SegmentationError, _paired
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.unrecorded import listed_masks
from morphobricks_preprocessing.validation import Severity
from tiff_tree import write_data


def _errors(issues):
    return sorted(issue.code for issue in issues if issue.is_error)


def _warnings(issues):
    return sorted(issue.code for issue in issues if issue.severity == Severity.WARNING)


def _issue(issues, code):
    return next(issue for issue in issues if issue.code == code)


@pytest.fixture
def tree(tmp_path):
    """An experiment of two leaf folders, and a folder outside it holding one image."""
    root, outside = tmp_path / "exp", tmp_path / "outside"
    for rel in ("ctrl/rep1/a.tif", "drug/rep1/a.tif"):
        write_data(root / rel, np.zeros((4, 4), np.uint8), "YX")
    write_data(outside / "far.tif", np.ones((4, 4), np.uint8), "YX")
    return root, outside


# The mount table replaced: always runs ----------------------------------------------------


@pytest.fixture
def mounted(monkeypatch):
    """Make the given real paths read as mount points (as /proc/self/mountinfo lists them)."""
    points: set[Path] = set()

    def table(*_args):
        return frozenset(points)

    monkeypatch.setattr(mounts_module, "mount_points", table)

    def mount(path):
        points.add(Path(os.path.realpath(path)))

    return mount


def test_a_mounted_folder_is_read_as_any_other(tree, mounted, tmp_path):
    root, _ = tree
    mounted(root / "drug/rep1")
    found = discover_experiment(root)
    assert found.ok and not found.issues and "drug/rep1/a.tif" in found.images
    out = tmp_path / "out"
    assert main_described(["check", str(root), "--output", str(out)]) == 0
    result = run_described(root, prefill_mapping("YX"), output_folder=out)
    assert result.written and "mounted_folder" not in {issue.code for issue in result.issues}
    RunInputs.open(out)


def test_masks_are_not_written_into_a_masks_folder_with_a_mount_point(tmp_path, mounted):
    clean = make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",))
    inputs = RunInputs.open(clean.output)
    found = discover_experiment(clean.experiment)
    assert listed_masks(clean.masks, found, found.images)
    assert _paired(inputs, clean.masks, "Cells")
    mounted(clean.masks / "Cells/drug")
    pre = preflight(clean.experiment, clean.output, masks_folder=clean.masks)
    assert not pre.masks.issues  # read as any other folder
    RunInputs.open(clean.output)
    with pytest.raises(
        LinkRefusedError, match=r"mount point[\s\S]*Cells/drug"
    ):  # conversion helpers
        listed_masks(clean.masks, found, found.images)
    with pytest.raises(SegmentationError, match="mount point.*Cells/drug.*mounted_folder"):
        _paired(inputs, clean.masks, "Cells")


def test_the_mount_points_below_a_folder_are_named_once(tmp_path, mounted, monkeypatch):
    (tmp_path / "a/b/c").mkdir(parents=True)
    (tmp_path / ".snapshot").mkdir()
    assert mounts_below(tmp_path) == mounts_below(tmp_path / "missing") == []
    mounted(tmp_path / "a/b")
    mounted(tmp_path / ".snapshot")  # hidden: never read, never written
    mounted(tmp_path)
    assert mounts_below(tmp_path) == ["a/b"]


def test_a_path_inside_a_mount_point_counts_as_one(tmp_path, mounted):
    (tmp_path / "m/sub").mkdir(parents=True)
    (tmp_path / "ctrl").mkdir()
    mounted(tmp_path / "m")
    root = Path(os.path.realpath(tmp_path))
    check = MountCheck(root)
    assert check.is_mounted_folder(root / "m/sub", os.lstat(root / "m/sub"))
    assert check.in_mount(root / "m/sub/b.tif")
    assert not check.is_mounted_folder(root / "ctrl", os.lstat(root / "ctrl"))


def test_a_folder_on_another_device_is_a_mount_point(tmp_path, monkeypatch):
    # The portable rule, where no mount table can be read (macOS, Windows).
    monkeypatch.setattr(mounts_module, "mount_points", lambda *_: frozenset())
    (tmp_path / "sub").mkdir()
    check = MountCheck(tmp_path)
    (entry,) = os.scandir(tmp_path)
    assert check.device is not None
    assert not check.is_mount(tmp_path / "sub", entry)
    check.device += 1  # the selected folder on another device than its subfolder
    assert check.is_mount(tmp_path / "sub", entry)


def test_the_device_is_read_from_the_path_not_the_folder_entry(tmp_path, monkeypatch):
    # Review of #140: on Windows os.DirEntry.stat() reports st_dev 0, so reading the
    # device from the entry refused every folder of every experiment there.
    monkeypatch.setattr(mounts_module, "mount_points", lambda *_: frozenset())
    (tmp_path / "sub").mkdir()
    check = MountCheck(tmp_path)

    class WindowsEntry:
        """A folder entry as Windows gives it: its stat() has no device."""

        path = str(tmp_path / "sub")

        def is_dir(self):
            return True

        def stat(self):
            return os.stat_result((0o40755, 0, 0, 0, 0, 0, 0, 0, 0, 0))

    assert not check.is_mount(tmp_path / "sub", WindowsEntry())


def test_the_mount_table_is_read_with_its_escapes(tmp_path):
    table = tmp_path / "mountinfo"
    table.write_bytes(
        b"22 1 0:21 / / rw - ext4 /dev/vda rw\n"
        b"49 28 254:0 /data /mnt/my\\040data rw,relatime - ext4 /dev/vda rw\n"
        b"short line\n"
    )
    assert mount_points(table) == {Path("/"), Path("/mnt/my data")}
    assert mount_points(tmp_path / "missing") == frozenset()


# A real bind mount (Linux, as root) --------------------------------------------------------


def _bind(source, target):
    """Bind-mount ``source`` on ``target``; skip by name when it cannot be done here."""
    if os.name != "posix" or shutil.which("mount") is None or os.geteuid() != 0:
        pytest.skip("a bind mount needs mount --bind as root on Linux")
    done = subprocess.run(
        ["mount", "--bind", str(source), str(target)], capture_output=True, check=False
    )
    if done.returncode != 0:
        pytest.skip(f"mount --bind is not allowed here: {done.stderr.decode().strip()}")


@pytest.fixture
def bind():
    """Bind-mount folders for one test, and unmount them after it."""
    targets = []

    def mount(source, target):
        target.mkdir(parents=True, exist_ok=True)
        _bind(source, target)
        targets.append(target)

    yield mount
    for target in reversed(targets):
        subprocess.run(["umount", str(target)], check=False)


def test_a_real_bind_mount_of_the_same_file_system_is_read_and_seen(tree, bind):
    root, outside = tree
    bind(outside, root / "drug/rep2")
    # The kernel's own checks see no mount point: same device, an inode of its own.
    assert not os.path.ismount(root / "drug/rep2")
    found = discover_experiment(root)
    assert not found.issues and "drug/rep2/far.tif" in found.images
    assert mounts_below(root) == ["drug/rep2"]


# Hard-linked images and masks: a warning only ----------------------------------------------


def _hard_link(source, target):
    try:
        os.link(source, target)
    except (OSError, NotImplementedError):
        pytest.skip("hard links cannot be made here")


def test_an_image_with_another_name_outside_is_a_warning(tree, tmp_path):
    root, outside = tree
    _hard_link(root / "ctrl/rep1/a.tif", outside / "other-name.tif")
    found = discover_experiment(root)
    assert found.ok
    issue = _issue(found.issues, "hard_linked_file")
    assert not issue.is_error and issue.paths == ("ctrl/rep1/a.tif (2 names)",)
    assert found.images == ("ctrl/rep1/a.tif", "drug/rep1/a.tif")
    out = tmp_path / "out"
    assert main_described(["check", str(root), "--output", str(out)]) == 0
    result = run_described(root, prefill_mapping("YX"), output_folder=out)
    assert result.written
    assert "hard_linked_file" in {issue.code for issue in result.issues}


def test_a_hard_linked_mask_is_a_warning(tmp_path):
    clean = make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",))
    _hard_link(clean.masks / "Cells/ctrl/rep1/a.tif", tmp_path / "elsewhere.tif")
    pre = preflight(clean.experiment, clean.output, masks_folder=clean.masks)
    issue = _issue(pre.masks.issues, "hard_linked_file")
    assert issue.paths == ("Cells/ctrl/rep1/a.tif (2 names)",)
    assert not [issue for issue in pre.masks.issues if issue.is_error]
    RunInputs.open(clean.output)  # unchanged: a warning does not refuse the run
