"""#558: a link to a path inside a mount point below the folder is entered like the mount.

A same-device bind mount has the device of the selected folder, so only the mount table tells
it; a link onto a folder or file below such a mount point is the warning ``mounted_folder``
(PP2, 20 December 2026: entered and reported), its files listed.
"""

import os
import shutil
from pathlib import Path

import numpy as np
import pytest

from morphobricks_preprocessing.discovery import discover_experiment
from morphobricks_preprocessing.mounts import MountCheck
from morphobricks_preprocessing.run import preflight
from morphobricks_preprocessing.testing import make_clean_run
from test_mounts import _errors, _issue, mounted, tree  # noqa: F401
from tiff_tree import write_data


def _link(link, target, directory=False):
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links cannot be made here")


@pytest.fixture
def hidden(tree):  # noqa: F811
    """The experiment with a hidden folder (skipped by the walk) holding sub/b.tif."""
    root, _ = tree
    write_data(root / ".mounted/sub/b.tif", np.zeros((4, 4), np.uint8), "YX")
    return root


def test_a_folder_link_below_a_mount_point_is_entered_with_a_warning(hidden, mounted):  # noqa: F811
    _link(hidden / "drug/rep2", hidden / ".mounted/sub", directory=True)
    mounted(hidden / ".mounted")
    found = discover_experiment(hidden)
    assert _issue(found.issues, "mounted_folder").paths == ("drug/rep2",)
    assert _errors(found.issues) == []
    assert "drug/rep2/b.tif" in found.images


def test_a_file_link_below_a_mount_point_is_followed_with_a_warning(hidden, mounted):  # noqa: F811
    (hidden / "drug/rep2").mkdir()
    _link(hidden / "drug/rep2/b.tif", hidden / ".mounted/sub/b.tif")
    mounted(hidden / ".mounted")
    found = discover_experiment(hidden)
    assert _issue(found.issues, "mounted_folder").paths == ("drug/rep2/b.tif",)
    assert _errors(found.issues) == []
    assert "drug/rep2/b.tif" in found.images


def test_a_chain_of_links_below_a_mount_point_is_followed_with_a_warning(hidden, mounted):  # noqa: F811
    _link(hidden / "ctrl/hop", hidden / ".mounted/sub", directory=True)
    _link(hidden / "drug/rep2", hidden / "ctrl/hop", directory=True)
    mounted(hidden / ".mounted")
    found = discover_experiment(hidden)
    assert {"ctrl/hop", "drug/rep2"} <= set(_issue(found.issues, "mounted_folder").paths)
    assert _errors(found.issues) == ["linked_twice"]  # both chains end at the one file
    assert "ctrl/hop/b.tif" in found.images and "drug/rep2/b.tif" in found.images


def test_a_link_into_an_ordinary_hidden_folder_is_still_read(hidden, mounted):  # noqa: F811
    _link(hidden / "drug/rep2", hidden / ".mounted/sub", directory=True)  # nothing mounted
    found = discover_experiment(hidden)
    assert "mounted_folder" not in _errors(found.issues)
    assert "drug/rep2/b.tif" in found.images


def test_links_below_a_mounted_experiment_folder_are_still_read(hidden, mounted):  # noqa: F811
    _link(hidden / "drug/rep2", hidden / ".mounted/sub", directory=True)
    mounted(hidden)  # the selected folder itself, and a mount above it
    mounted(hidden.parent)
    found = discover_experiment(hidden)
    assert "mounted_folder" not in _errors(found.issues)
    assert "drug/rep2/b.tif" in found.images


def test_a_mask_link_below_a_mount_point_is_a_warning(tmp_path, mounted):  # noqa: F811
    clean = make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",))
    mask = next(p for p in sorted((clean.masks / "Cells").rglob("*.tif")) if p.is_file())
    kept = clean.masks / ".mounted/sub" / mask.name
    kept.parent.mkdir(parents=True)
    shutil.move(mask, kept)
    _link(mask, kept)
    mounted(clean.masks / ".mounted")
    pre = preflight(clean.experiment, clean.output, masks_folder=clean.masks)
    issue = _issue(pre.masks.issues, "mounted_folder")
    assert issue.paths == (mask.relative_to(clean.masks).as_posix(),)


def test_a_link_inside_an_ome_zarr_store_below_a_mount_point_is_a_warning(hidden, mounted):  # noqa: F811
    pytest.importorskip("zarr")
    from zarr_tree import write_ngff

    store = write_ngff(hidden / "ctrl/rep1/z.ome.zarr", np.zeros((1, 1, 4, 4), np.uint8))
    _link(store / "extra", hidden / ".mounted/sub", directory=True)
    mounted(hidden / ".mounted")
    found = discover_experiment(hidden)
    assert _issue(found.issues, "mounted_folder").paths == ("ctrl/rep1/z.ome.zarr/extra",)
    assert _errors(found.issues) == []


def test_a_path_by_path_check_refuses_below_a_mount_point(hidden, mounted):  # noqa: F811
    mounted(hidden / ".mounted")
    check = MountCheck(Path(os.path.realpath(hidden)))
    inside = Path(os.path.realpath(hidden / ".mounted/sub"))
    assert check.is_mounted_folder(inside, os.lstat(inside))
    assert check.is_mounted_folder(inside / "b.tif", os.lstat(inside / "b.tif"))
    assert not check.is_mounted_folder(Path(os.path.realpath(hidden / "ctrl")), os.lstat(hidden))
