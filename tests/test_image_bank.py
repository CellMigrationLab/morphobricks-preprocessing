"""The image bank is made before the run; the run puts the outlines in it and reads only it."""

import errno
import json
import os
import shutil
import socket

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import RunInputs, convert_experiment, image_bank, prefill_mapping
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.discovery import default_output_folder
from morphobricks_preprocessing.fingerprint import Fingerprint
from morphobricks_preprocessing.masks import MaskFile
from morphobricks_preprocessing.ome_zarr_copy import zarr_copy_name
from morphobricks_preprocessing.run import run_experiment
from morphobricks_preprocessing.run.lock import LOCK_FILENAME
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run_inputs_error import RunInputsError
from morphobricks_preprocessing.segmentation_handoff import images_to_segment, write_mask
from morphobricks_preprocessing.segmentation_record import write_record
from morphobricks_preprocessing.testing import clean_description
from morphobricks_preprocessing.testing_described import publish_and_run
from morphobricks_preprocessing.zarr_input import ngff_label_names, open_ngff_labels
from test_segmentation_record import batch
from zarr_tree import needs_zarr3

pytestmark = needs_zarr3
IMAGES = [f"{c}/rep1/{n}.tif" for c in ("ctrl", "drug") for n in ("a", "b")]
KINDS = {"cells": "instances", "tissue": "binary"}


def outlines(shape, dtype, binary):
    """Return a mask plane by plane: objects of several sizes, one at the border."""
    found = np.zeros(shape, dtype)
    for n, plane in enumerate(found.reshape(-1, *shape[-2:])):
        plane[0:9, 3:20] = 1
        plane[30 + n : 47, 21:60] = 1 if binary else 7
        plane[60:61, 70:71] = 1 if binary else 300
    return found


def write(path, data, axes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(path, data, ome=True, photometric="minisblack", metadata={"axes": axes})


def write_masks(folder, types, axes="YX", shape=(300, 531)):
    for image in IMAGES:
        for name in types:
            binary = KINDS[name] == "binary"
            data = outlines(shape, bool if binary else np.uint16, binary)
            path = folder / name / image
            path.parent.mkdir(parents=True, exist_ok=True)
            tifffile.imwrite(path, data, photometric="minisblack", metadata={"axes": axes})


def banked(tmp_path, axes="CYX", shape=(2, 300, 531), dtype=np.uint16):
    """Write the originals, their masks, and the bank; return the three folders."""
    exp, masks, bank = (tmp_path / n for n in ("exp", "masks", "exp_image_bank"))
    rng = np.random.default_rng(0)
    for image in IMAGES:
        write(exp / image, rng.integers(0, 250, shape).astype(dtype), axes)
    sides = [(a, n) for a, n in zip(axes, shape, strict=True) if a != "C"]
    write_masks(masks, KINDS, "".join(a for a, _ in sides), tuple(n for _, n in sides))
    made = convert_experiment(exp, prefill_mapping(axes), bank, store="ome-zarr")
    assert made.written, made.issues
    return exp, masks, bank


def run_on(tmp_path, root, masks, axes="CYX", types=tuple(KINDS), channels=2):
    """Describe and run an experiment in a folder of its own, then its mask step."""
    tmp_path.mkdir(exist_ok=True)
    described = clean_description(channels, types, representations={t: KINDS[t] for t in types})
    made = publish_and_run(tmp_path, root, masks, prefill_mapping(axes), described)
    return made.output


def mask_step(output):
    step = prepare_mask_step(None, output)
    assert step.ready, step.issues
    return describe_masks(step)


def codes(issues):
    return [i.code for i in issues if i.code != "W_AXIS_UNCALIBRATED"]


def manifest_masks(output):
    return RunInputs.open(output).manifest.masks["files"]


CASES = {
    "channels": ("CYX", (2, 300, 531), np.uint16),
    "decimals": ("CYX", (2, 80, 90), np.float32),
    "film": ("TCYX", (3, 2, 80, 90), np.uint16),
}


@pytest.mark.parametrize("case", list(CASES))
def test_a_run_on_the_bank_gives_what_a_run_on_the_originals_gives(tmp_path, case):
    axes, shape, dtype = CASES[case]
    exp, masks, bank = banked(tmp_path, axes, shape, dtype)
    first = run_on(tmp_path / "1", exp, masks, axes)
    second = run_on(tmp_path / "2", bank, masks, axes)
    for name in ("exp", "masks"):  # from here the bank is enough
        shutil.move(tmp_path / name, tmp_path / f"{name}_away")
    banks = RunInputs.open(second)
    assert mask_step(second).report is not None
    for name in ("exp", "masks"):
        shutil.move(tmp_path / f"{name}_away", tmp_path / name)
    mask_step(first)
    originals = RunInputs.open(first)
    one, two = (json.loads((o / "mask_relationships.json").read_text()) for o in (first, second))
    assert one == two
    for a, b in zip(originals.fovs(), banks.fovs(), strict=True):
        t = a.t_count - 1
        assert np.array_equal(originals.read_plane(a, z=0, t=t), banks.read_plane(b, z=0, t=t))
        for name in KINDS:
            mask = banks.read_mask(b, name, 0, t)
            expected = originals.read_mask(a, name, 0, t)
            assert mask.dtype == expected.dtype and np.array_equal(mask, expected)
            window = banks.read_mask_window(b, name, z=0, t=t, bounds=(5, 50, 10, 70))
            assert window.dtype == expected.dtype and np.array_equal(window, expected[5:50, 10:70])


def test_two_runs_share_a_bank_and_the_second_copies_nothing(tmp_path, monkeypatch):
    _, masks, bank = banked(tmp_path)
    first = run_on(tmp_path / "1", bank, masks)
    monkeypatch.setattr(image_bank, "_copy", None)  # nothing is copied again
    second = run_on(tmp_path / "2", bank, masks)
    again = run_experiment(output_folder=first)
    assert again.written and not codes(again.issues), again.issues
    for output in (first, second):
        files = RunInputs.open(output).manifest.masks["files"]
        assert {f["source"] for f in files} == {"ome-zarr"} and len(files) == 8
    without = run_on(tmp_path / "3", bank, None)  # the outlines of the bank are enough
    assert RunInputs.open(without).manifest.masks["folder"] is None


def test_a_changed_mask_is_copied_again_and_earlier_runs_say_so(tmp_path):
    _, masks, bank = banked(tmp_path)
    first, second = (run_on(tmp_path / n, bank, masks) for n in ("1", "2"))
    changed = masks / "cells" / IMAGES[0]
    data = tifffile.imread(changed)
    data[100:120, 100:120] = 21
    tifffile.imwrite(changed, data, photometric="minisblack", metadata={"axes": "YX"})
    with pytest.raises(RunInputsError, match="RUN_FOLDER_UNRECORDED|since"):
        RunInputs.open(first)
    assert not prepare_mask_step(None, first).ready
    result = run_experiment(output_folder=first)
    assert result.written and "bank_outlines_replaced" in codes(result.issues)
    mask_step(first)
    banks = RunInputs.open(first)
    assert np.array_equal(banks.read_mask(banks.fovs()[0], "cells", 0, 0), data)
    with pytest.raises(RunInputsError, match="RUN_FOLDER_STALE|changed"):
        RunInputs.open(second)


def test_adding_outlines_does_not_make_an_image_count_as_changed(tmp_path):
    exp, masks, bank = banked(tmp_path)
    first = run_on(tmp_path / "1", bank, None, types=())  # before the bank has outlines
    images = [bank / zarr_copy_name(image) for image in IMAGES]
    before = [Fingerprint.of(image) for image in images]
    run_on(tmp_path / "2", bank, masks)
    assert all((image / "labels").is_dir() for image in images)
    assert [Fingerprint.of(image) for image in images] == before
    again = convert_experiment(exp, prefill_mapping("CYX"), bank, store="ome-zarr")
    assert len(again.reused) == len(IMAGES) and not again.issues
    result = run_experiment(output_folder=first)
    # Only the masks are new to this run: it asks what they are, and no image changed.
    assert set(codes(result.issues)) == {"R_MASK_TYPE_NOT_DECLARED"}


def test_a_mask_type_added_later_goes_into_the_bank(tmp_path):
    _, masks, bank = banked(tmp_path)
    shutil.move(masks / "tissue", tmp_path / "later")
    run_on(tmp_path / "1", bank, masks, types=("cells",))
    shutil.move(tmp_path / "later", masks / "tissue")
    run_on(tmp_path / "2", bank, masks)
    for image in IMAGES:
        assert ngff_label_names(bank / zarr_copy_name(image)) == ("cells", "tissue")


@pytest.mark.parametrize("replaced", [False, True])
def test_a_copy_stopped_in_the_middle_is_never_taken_for_a_mask(tmp_path, monkeypatch, replaced):
    _, masks, bank = banked(tmp_path)
    if replaced:
        run_on(tmp_path / "0", bank, masks)
        write_masks(masks, ["cells"], shape=(300, 531))
        for image in IMAGES:
            data = tifffile.imread(masks / "cells" / image)
            tifffile.imwrite(masks / "cells" / image, data + (data > 0).astype(data.dtype))

    def killed(*_, **__):
        raise KeyboardInterrupt

    with monkeypatch.context() as patched:
        patched.setattr(image_bank, "_node" if not replaced else "write_text_atomic", killed)
        with pytest.raises(KeyboardInterrupt):
            run_on(tmp_path / "1", bank, masks)
    output = run_on(tmp_path / "2", bank, masks)
    banks = RunInputs.open(output)
    for fov, image in zip(banks.fovs(), IMAGES, strict=True):
        data = tifffile.imread(masks / "cells" / image)
        assert np.array_equal(banks.read_mask(fov, "cells", 0, 0), data)
        names = {p.name for p in (bank / fov.relative_path / "labels").iterdir()}
        assert names == {"cells", "tissue", "zarr.json"}


def test_a_mask_that_cannot_be_copied_is_used_from_its_file(tmp_path, monkeypatch):
    _, masks, bank = banked(tmp_path)
    real = image_bank._write

    def write(mask, *rest):
        if mask.mask_type == "tissue":
            raise OSError("No space left on device")
        real(mask, *rest)

    monkeypatch.setattr(image_bank, "_write", write)
    output = run_on(tmp_path / "1", bank, masks)
    found = RunInputs.open(output).manifest.masks["files"]
    sources = {("cells", "ome-zarr"), ("tissue", "folder")}
    assert {(m["type"], m["source"]) for m in found} == sources
    result = run_experiment(output_folder=output)
    assert codes(result.issues) == ["bank_outlines_not_copied"]
    assert "No space left on device" in str(result.issues)
    monkeypatch.undo()
    assert codes(run_experiment(output_folder=output).issues) == []
    assert {m["source"] for m in manifest_masks(output)} == {"ome-zarr"}


@pytest.mark.parametrize("rows", [64, 6000])
def test_the_memory_limit_is_kept_with_bands_of_rows(tmp_path, rows):
    path, shape, limit = tmp_path / "masks/cells/a.tif", (6000, 5300), 40 << 20
    path.parent.mkdir(parents=True)
    data = outlines(shape, np.uint16, False)  # a plane is 61 MiB
    tifffile.imwrite(path, data, compression="zlib", rowsperstrip=rows)
    found = ("a", "cells", "cells/a.tif", "folder", shape, np.dtype(np.uint16), "YX")
    mask = MaskFile(*found, bound=Fingerprint.of(path))
    if rows == shape[0]:  # one strip: decoded whole for any band
        with pytest.raises(ValueError, match="memory"):
            image_bank._opened(mask, tmp_path / "masks", tmp_path, limit).__enter__()
        return
    with image_bank._opened(mask, tmp_path / "masks", tmp_path, limit) as bands:
        found = list(bands({"Z": 0, "T": 0}))
    assert len(found) > 1 and np.array_equal(np.concatenate(found), data)


def test_masks_of_cellpose_go_into_the_bank_and_made_again_replace_it(tmp_path):
    _, _, bank = banked(tmp_path)
    masks = tmp_path / "cellpose"
    before = RunInputs.open(run_on(tmp_path / "1", bank, None, types=()))
    shape = (300, 531)
    for fov in images_to_segment(before, "cells", masks):
        write_mask(masks, "cells", fov, outlines(shape, np.uint16, False), before)
    write_record(masks, "cells", batch())
    output = run_on(tmp_path / "2", bank, masks, types=("cells",))
    inputs = RunInputs.open(output)
    assert images_to_segment(inputs, "cells", masks) == ()
    assert {m["source"] for m in manifest_masks(output)} == {"ome-zarr"}
    fov = inputs.fovs()[0]
    made_again = 2 * outlines(shape, np.uint16, False)
    write_mask(masks, "cells", fov, made_again, inputs, overwrite=True)
    assert codes(run_experiment(output_folder=output).issues) == ["bank_outlines_replaced"]
    mask_step(output)
    assert np.array_equal(RunInputs.open(output).read_mask(fov, "cells", 0, 0), made_again)


def test_the_users_own_ome_zarr_images_are_never_written_to(tmp_path):
    _, masks, bank = banked(tmp_path)
    own = tmp_path / "own"
    shutil.copytree(bank, own)
    (own / ".morphobricks-conversion.json").unlink()
    run_on(tmp_path / "1", own, masks)
    assert not list(own.rglob("labels"))


def test_an_outline_without_its_file_and_a_folder_that_is_gone_are_said(tmp_path):
    _, masks, bank = banked(tmp_path)
    output = run_on(tmp_path / "1", bank, masks)
    (masks / "cells" / IMAGES[0]).unlink()
    assert codes(run_experiment(output_folder=output).issues) == ["outlines_only_in_bank"]
    shutil.rmtree(masks)
    result = run_experiment(output_folder=output)
    assert result.written and codes(result.issues) == ["outlines_only_in_bank"]
    RunInputs.open(output)


def test_a_run_that_read_the_files_opens_after_a_later_run_copied_them(tmp_path, monkeypatch):
    _, masks, bank = banked(tmp_path)
    with monkeypatch.context() as patched:
        patched.setattr(image_bank, "can_write", lambda: False)
        first = run_on(tmp_path / "1", bank, masks)
    assert {m["source"] for m in manifest_masks(first)} == {"folder"}
    run_on(tmp_path / "2", bank, masks)
    assert {m["source"] for m in manifest_masks(first)} == {"folder"}  # it opens
    mask_step(first)
    assert {m["source"] for m in manifest_masks(first)} == {"folder"}


@pytest.mark.parametrize("code", [errno.EACCES, errno.ENOSPC])
def test_a_bank_that_cannot_be_written_is_read_with_the_masks_of_the_folder(
    tmp_path, monkeypatch, code
):
    _, masks, bank = banked(tmp_path)

    def refused(_):
        raise OSError(code, os.strerror(code), str(bank))

    monkeypatch.setattr(image_bank, "folder_lock", refused)
    output = run_on(tmp_path / "1", bank, masks)
    assert {m["source"] for m in manifest_masks(output)} == {"folder"}
    told = run_experiment(output_folder=output).issues[0]
    assert told.code == "bank_outlines_not_copied" and f"{os.strerror(code)}." in told.message


def test_a_bank_copied_without_its_times_is_used_and_a_changed_pixel_is_found(tmp_path):
    exp, masks, bank = banked(tmp_path)
    run_on(tmp_path / "1", bank, masks)
    moved = tmp_path / "moved"
    shutil.copytree(bank, moved, copy_function=shutil.copyfile)
    for path in moved.rglob("*"):
        os.utime(path, (1, 1))
    output = run_on(tmp_path / "2", moved, masks)
    assert len(manifest_masks(output)) == 8
    again = convert_experiment(exp, prefill_mapping("CYX"), moved, store="ome-zarr")
    assert len(again.reused) == len(IMAGES) and not again.issues
    changed = next(p for p in (moved / zarr_copy_name(IMAGES[0]) / "0").rglob("*/0") if p.is_file())
    data = bytearray(changed.read_bytes())
    data[len(data) // 2] ^= 1
    changed.write_bytes(data)
    result = run_experiment(output_folder=output)
    assert codes(result.issues) == ["copy_changed_after_conversion"]


def test_the_lock_a_stopped_run_left_in_the_bank_is_said_and_removed(tmp_path, capsys):
    _, masks, bank = banked(tmp_path)
    lock = bank / LOCK_FILENAME
    lock.write_text('{"host": "another", "pid": 1}')
    output = run_on(tmp_path / "1", bank, masks)
    told = run_experiment(output_folder=output).issues[0]
    assert told.code == "bank_outlines_not_copied" and "--remove-stale-lock" in told.message
    assert main(["run", "--output", str(output), "--remove-stale-lock"]) == 0
    said = capsys.readouterr().out
    assert "Removed the lock of process 1 on another" in said
    assert "Copying 8 masks into the image bank" in said and not lock.exists()
    assert {m["source"] for m in manifest_masks(output)} == {"ome-zarr"}


@pytest.mark.skipif(os.name != "posix", reason="only POSIX can tell a process runs")
def test_of_two_locks_the_one_kept_is_named(tmp_path, capsys):
    bank, output = tmp_path / "bank", tmp_path / "o"
    holders = {output: ("another", 1), bank: (socket.gethostname(), os.getpid())}
    for folder, (host, pid) in holders.items():
        folder.mkdir()
        (folder / LOCK_FILENAME).write_text(json.dumps({"host": host, "pid": pid}))
    assert main(["calibrate", str(bank), "--output", str(output), "--remove-stale-lock"]) == 1
    said = capsys.readouterr().out
    assert "Removed the lock of process 1 on another" in said
    assert f"The lock was kept in {bank}" in said
    assert not (output / LOCK_FILENAME).exists() and (bank / LOCK_FILENAME).exists()


def test_true_and_false_are_stored_as_ome_zarr_allows(tmp_path):
    _, masks, bank = banked(tmp_path)
    output = run_on(tmp_path / "1", bank, masks)
    image = bank / zarr_copy_name(IMAGES[0])
    assert open_ngff_labels(image, "tissue").array.dtype == np.uint8
    banks = RunInputs.open(output)
    assert banks.read_mask(banks.fovs()[0], "tissue", 0, 0).dtype == bool


def test_a_masks_folder_that_is_not_there_is_an_error_unless_the_run_used_it(tmp_path):
    _, masks, bank = banked(tmp_path)
    output = run_on(tmp_path / "1", bank, masks)
    result = run_experiment(output_folder=output, masks_folder=tmp_path / "maskz")
    assert not result.written and "masks_folder_not_found" in codes(result.issues)


def test_convert_names_the_output_folder_of_the_bank(tmp_path, capsys):
    exp, _, _ = banked(tmp_path)
    bank = tmp_path / "bank"
    command = ["convert", str(exp), "--to", str(bank), "--axes", "CYX", "--store", "ome-zarr"]
    assert main(command) == 0
    said = capsys.readouterr().out
    assert said.count(f"--output {default_output_folder(bank)}") == 3
    assert str(default_output_folder(exp)) not in said
