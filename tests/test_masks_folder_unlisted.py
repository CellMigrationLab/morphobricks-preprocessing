"""A folder of the masks folder that cannot be listed is an error, never empty (ChatGPT fe B1).

``LinkGuard.files`` used to log a folder it could not list at debug level and go on, so an
unreadable masks folder (or a type or condition folder below it) read as one without masks:
the run, the projection's 3-D mask check (#563) and the later bricks' check of unrecorded
masks all passed it. The failure is injected into ``os.scandir`` (portable, and works under
root, where file modes are ignored); one test also uses real permissions where it can.
"""

import os
from pathlib import Path

import numpy as np
import pytest

from morphobricks_preprocessing import RunInputs, RunInputsError, links, preflight
from morphobricks_preprocessing.testing import make_clean_run
from test_projection_convert import (
    NAMES,
    _project_with_masks,
    _unverified,
    stack_experiment,
    tree_files,
    write_mask,
)
from tiff_tree import write_data

SHAPE = (16, 16)


def refuse_listing(monkeypatch, *blocked):
    """Make ``os.scandir`` raise PermissionError for the ``blocked`` folders only."""
    listing, refused = os.scandir, {Path(p).resolve() for p in blocked}

    def scandir(path="."):
        if Path(path).resolve() in refused:
            raise PermissionError(13, "Permission denied", os.fspath(path))
        return listing(path)

    monkeypatch.setattr(links.os, "scandir", scandir)


def experiment(tmp_path):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    for rel in ("ctrl/a.tif", "drug/a.tif"):
        write_data(root / rel, np.zeros(SHAPE, np.uint8))
        for kind in ("Cells", "Nuclei"):
            write_data(masks / kind / rel, np.ones(SHAPE, np.uint16))
    return root, masks


def unreadable(inventory):
    return [issue for issue in inventory.issues if issue.code == "masks_folder_unreadable"]


def test_a_masks_folder_that_cannot_be_listed_is_an_error(tmp_path, monkeypatch):
    root, masks = experiment(tmp_path)
    refuse_listing(monkeypatch, masks)
    inventory = preflight(root, masks_folder=masks).masks
    (issue,) = unreadable(inventory)
    assert issue.is_error and issue.paths == (".",) and not inventory.ok
    assert str(masks) in issue.message and "not taken for empty" in issue.message


@pytest.mark.parametrize("blocked", ["Nuclei", "Nuclei/drug"])
def test_a_folder_below_it_is_named_and_the_readable_masks_are_kept(tmp_path, monkeypatch, blocked):
    root, masks = experiment(tmp_path)
    refuse_listing(monkeypatch, masks / blocked)
    inventory = preflight(root, masks_folder=masks).masks
    (issue,) = unreadable(inventory)
    assert issue.is_error and issue.paths == (blocked,) and not inventory.ok
    found = {mask.path for mask in inventory.files}
    hidden = {"Nuclei/drug/a.tif"} | ({"Nuclei/ctrl/a.tif"} if blocked == "Nuclei" else set())
    every = {f"{kind}/{c}/a.tif" for kind in ("Cells", "Nuclei") for c in ("ctrl", "drug")}
    assert found == every - hidden


def test_an_empty_readable_masks_folder_is_still_empty(tmp_path):
    root, masks = experiment(tmp_path)
    for path in sorted(masks.rglob("*"), reverse=True):
        path.unlink() if path.is_file() else path.rmdir()
    assert masks.is_dir() and not any(masks.iterdir())
    inventory = preflight(root, masks_folder=masks).masks
    assert not unreadable(inventory) and not inventory.files


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="POSIX permissions, not root")
def test_a_folder_without_permissions_is_an_error(tmp_path):
    root, masks = experiment(tmp_path)
    locked = masks / "Nuclei"
    locked.chmod(0)
    try:
        (issue,) = unreadable(preflight(root, masks_folder=masks).masks)
        assert issue.paths == ("Nuclei",)
    finally:
        locked.chmod(0o755)


def test_a_3d_mask_in_a_folder_that_cannot_be_listed_stops_the_projection(tmp_path, monkeypatch):
    exp = tmp_path / "exp"
    stack_experiment(exp, names=NAMES[:1])
    masks = tmp_path / "masks"
    write_mask(masks / "Nuclei" / "ctrl" / "r1" / "a.tif", (5, 8, 9), "ZYX")  # hidden below
    write_mask(masks / "Cells" / "ctrl" / "r1" / "a.tif", (8, 9), "YX")  # readable, 2-D
    sources = {p: p.read_bytes() for p in sorted(exp.rglob("*.tif"))}
    refuse_listing(monkeypatch, masks / "Nuclei" / "ctrl")
    result, copies = _project_with_masks(tmp_path, masks)
    issue = _unverified(result, copies)
    assert issue.paths == ("Nuclei/ctrl",) and "masks_folder_unreadable" in issue.message
    assert {p: p.read_bytes() for p in sorted(exp.rglob("*.tif"))} == sources
    assert not copies.exists() or not tree_files(copies)


def test_a_later_brick_refuses_a_masks_subfolder_that_cannot_be_listed(tmp_path, monkeypatch):
    """The check of unrecorded masks would otherwise pass a folder it never saw."""
    clean = make_clean_run(tmp_path, mask_types=("Cells",))
    RunInputs.open(clean.output)  # clean
    folders = sorted(clean.masks.rglob("*"))
    blocked = next(p for p in folders if p.is_dir() and p.parent != clean.masks)
    refuse_listing(monkeypatch, blocked)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(clean.output)
    assert raised.value.code == "masks_folder_unreadable"
    message = str(raised.value)
    assert message.startswith("masks_folder_unreadable: ")
    assert blocked.relative_to(clean.masks).as_posix() in message
