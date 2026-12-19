"""Follow-ups of the unlisted-folder (#761) and report mask-folder (#762) fixes (#763, ChatGPT ix).

- #763 item 1: the conversions' check of an output type's folder refuses a folder it cannot
  list (another tool's masks of the type could be in it), instead of dropping the issue;
- item 2: a folder that cannot be listed inside the type folder of a mask type the run skips
  (``ignored_masks.toml``) does not stop check/run or ``RunInputs.open``, unless an image
  folder has the same name (masks of the other layout could be in it);
- item 3: ``System Volume Information`` and ``$RECYCLE.BIN`` (a Windows drive's root) are
  system folders, skipped like ``Thumbs.db``;
- item 4: the check of unrecorded files refuses an experiment folder it cannot list;
- ix S1: a recorded masks folder that is no longer a folder is refused, never read as empty;
- ix S2: the step's relationships compare a mask's roles, as its outline does, not the
  header's letters.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

from morphobricks_preprocessing import RunInputs, RunInputsError, preflight, run_experiment
from morphobricks_preprocessing.image_names import is_system_name
from morphobricks_preprocessing.mask_declare import ignore_masks
from morphobricks_preprocessing.run.mask_step import prepare_mask_step
from morphobricks_preprocessing.run.report_step import _same_masks
from morphobricks_preprocessing.testing import make_clean_run
from test_masks_folder_unlisted import refuse_listing
from tiff_tree import write_data

SHAPE = (16, 16)


def experiment(tmp_path, kinds=("Cells", "Nuclei")):
    root, masks, output = tmp_path / "exp", tmp_path / "masks", tmp_path / "out"
    for rel in ("ctrl/a.tif", "drug/a.tif"):
        write_data(root / rel, np.zeros(SHAPE, np.uint8))
        for kind in kinds:
            write_data(masks / kind / rel, np.ones(SHAPE, np.uint16))
    output.mkdir()
    return root, masks, output


def rerun(clean, masks):
    result = run_experiment(clean.experiment, output_folder=clean.output, masks_folder=masks)
    assert result.written, result.issues


def unreadable(inventory):
    return [issue for issue in inventory.issues if issue.code == "masks_folder_unreadable"]


# item 1 ------------------------------------------------------------------------------------


def test_an_output_type_folder_that_cannot_be_listed_is_refused(tmp_path, monkeypatch):
    clean = make_clean_run(tmp_path, mask_types=("Cells",))
    run = RunInputs.open(clean.output)
    assert run._type_files("Cells")  # readable: the type's files
    blocked = next(p for p in sorted(clean.masks.rglob("*")) if p.is_dir())
    refuse_listing(monkeypatch, blocked)
    with pytest.raises(RunInputsError) as raised:
        run._type_files("Cells")
    assert raised.value.code == "masks_folder_unreadable"
    assert blocked.relative_to(clean.masks).as_posix() in str(raised.value)


def test_an_output_target_refuses_an_experiment_folder_it_cannot_list(tmp_path, monkeypatch):
    clean = make_clean_run(tmp_path, mask_types=("Cells",))
    run = RunInputs.open(clean.output)
    blocked = next(p for p in sorted(clean.experiment.rglob("*")) if p.is_dir())
    refuse_listing(monkeypatch, blocked)
    with pytest.raises(RunInputsError) as raised:
        run._type_files("Cells")
    assert raised.value.code == "unreadable_folder"


# item 2 ------------------------------------------------------------------------------------


@pytest.mark.parametrize("blocked", ["Nuclei", "Nuclei/drug"])
def test_an_unlisted_folder_of_an_ignored_type_does_not_stop_the_check(
    tmp_path, monkeypatch, blocked
):
    root, masks, output = experiment(tmp_path)
    ignore_masks(output, ["Nuclei"])
    refuse_listing(monkeypatch, masks / blocked)
    inventory = preflight(root, output, masks_folder=masks).masks
    assert not unreadable(inventory), inventory.issues
    assert {m.mask_type for m in inventory.files} == {"Cells"}


def test_an_unlisted_folder_of_a_type_not_ignored_still_stops_the_check(tmp_path, monkeypatch):
    root, masks, output = experiment(tmp_path)
    ignore_masks(output, ["Nuclei"])
    refuse_listing(monkeypatch, masks / "Cells")
    (issue,) = unreadable(preflight(root, output, masks_folder=masks).masks)
    assert issue.paths == ("Cells",)


def test_an_ignored_type_named_like_an_image_folder_still_stops_the_check(tmp_path, monkeypatch):
    """``ctrl/`` may hold masks named after the images (``a_Cells.tif``): still an error."""
    root, masks, output = experiment(tmp_path)
    write_data(masks / "ctrl" / "a_Cells.tif", np.ones(SHAPE, np.uint16))
    ignore_masks(output, ["ctrl"])
    refuse_listing(monkeypatch, masks / "ctrl")
    (issue,) = unreadable(preflight(root, output, masks_folder=masks).masks)
    assert issue.paths == ("ctrl",)


def test_the_masks_folder_itself_is_never_ignored(tmp_path, monkeypatch):
    root, masks, output = experiment(tmp_path)
    ignore_masks(output, ["Nuclei"])
    refuse_listing(monkeypatch, masks)
    (issue,) = unreadable(preflight(root, output, masks_folder=masks).masks)
    assert issue.paths == (".",)


def test_a_later_brick_passes_an_unlisted_folder_of_an_ignored_type(tmp_path, monkeypatch):
    folder = tmp_path / "run"
    folder.mkdir()
    clean = make_clean_run(folder, mask_types=("Cells",))
    for rel in ("ctrl/rep1/a.tif", "drug/rep1/a.tif"):
        write_data(clean.masks / "Skipped" / rel, np.ones((64, 64), np.uint16))
    ignore_masks(clean.output, ["Skipped"])
    # The run again, with the list (the manifest records the skipped types).
    rerun(clean, clean.masks)
    RunInputs.open(clean.output)
    refuse_listing(monkeypatch, clean.masks / "Skipped" / "drug")
    RunInputs.open(clean.output)  # its masks are skipped: nothing is missed
    refuse_listing(monkeypatch, clean.masks / "Skipped" / "drug", clean.masks / "Cells")
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(clean.output)
    assert raised.value.code == "masks_folder_unreadable"


# item 3 ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    ["System Volume Information", "SYSTEM VOLUME INFORMATION", "$RECYCLE.BIN", "$Recycle.Bin"],
)
def test_windows_drive_root_folders_are_system_folders(name):
    assert is_system_name(name)


@pytest.mark.parametrize("name", ["System Volume Information", "$RECYCLE.BIN"])
def test_a_drive_root_system_folder_that_cannot_be_listed_is_skipped(tmp_path, monkeypatch, name):
    root, masks, output = experiment(tmp_path)
    for folder in (root, masks):
        (folder / name).mkdir()
    refuse_listing(monkeypatch, root / name, masks / name)
    pre = preflight(root, output, masks_folder=masks)
    assert not unreadable(pre.masks)
    assert "unreadable_folder" not in {issue.code for issue in pre.discovery.issues}


# item 4 ------------------------------------------------------------------------------------


def test_a_later_brick_refuses_an_experiment_folder_it_cannot_list(tmp_path, monkeypatch):
    """Images added to it since the run would be missed: never a folder without new images."""
    clean = make_clean_run(tmp_path)
    RunInputs.open(clean.output)
    blocked = clean.experiment / "drug"
    refuse_listing(monkeypatch, blocked)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(clean.output)
    assert raised.value.code == "unreadable_folder"
    assert str(raised.value).startswith("unreadable_folder: ") and "drug" in str(raised.value)


# ix S1 -------------------------------------------------------------------------------------


def _empty_masks_run(tmp_path):
    """A clean run that recorded an empty, readable masks folder."""
    clean = make_clean_run(tmp_path)
    masks = tmp_path / "empty_masks"
    masks.mkdir()
    rerun(clean, masks)
    RunInputs.open(clean.output)  # an empty readable folder: still clean
    return clean, masks


def _replace_by(masks: Path, how: str, tmp_path: Path) -> None:
    masks.rmdir()
    if how == "file":
        masks.write_text("not a folder")
    elif how == "dangling link":
        masks.symlink_to(tmp_path / "nowhere", target_is_directory=True)


@pytest.mark.parametrize(
    "how",
    [
        "removed",
        "file",
        pytest.param(
            "dangling link",
            marks=pytest.mark.skipif(sys.platform == "win32", reason="links need privileges"),
        ),
    ],
)
def test_a_recorded_masks_folder_that_is_gone_is_refused(tmp_path, how):
    clean, masks = _empty_masks_run(tmp_path)
    _replace_by(masks, how, tmp_path)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(clean.output)
    assert raised.value.code == "masks_folder_not_found"
    assert str(masks.resolve()) in str(raised.value)


def test_the_recorded_masks_folder_root_not_listed_is_refused(tmp_path, monkeypatch):
    clean, masks = _empty_masks_run(tmp_path)
    refuse_listing(monkeypatch, masks)
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(clean.output)
    assert raised.value.code == "masks_folder_unreadable"


# ix S2 -------------------------------------------------------------------------------------


def test_the_relationships_compare_the_recorded_roles_not_the_header_letters(tmp_path):
    """A stack stated ``TYX`` is recorded with ``axes`` ``IYX`` and ``roles`` ``TYX``."""
    clean = make_clean_run(tmp_path, mask_types=("Cells",))
    found = prepare_mask_step(clean.experiment, clean.output).masks
    recorded = RunInputs.open(clean.output).manifest.masks
    assert _same_masks(recorded, found, clean.experiment)
    # The header's letters differ from the roles the mask is read as: still the same masks.
    as_stated = [{**f, "axes": "IYX"} for f in recorded["files"]]
    assert _same_masks({**recorded, "files": as_stated}, found, clean.experiment)
    # Roles that differ are another reading of the mask: not the recorded masks.
    other = [{**f, "roles": "TYX"} for f in recorded["files"]]
    assert not _same_masks({**recorded, "files": other}, found, clean.experiment)
    # A record older than roles kept them in axes.
    legacy = [{k: v for k, v in f.items() if k != "roles"} for f in recorded["files"]]
    assert _same_masks({**recorded, "files": legacy}, found, clean.experiment)
