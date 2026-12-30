"""A damaged image is left out, named and recorded, and the run goes on (owner, 25 Dec 2026)."""

import json
import os
import shutil
from pathlib import Path

import numpy as np
import pytest
import tifffile

from described_tree import check_masks, describe_tree, main_described, run_described
from morphobricks_preprocessing import (
    RunMode,
    metadata,
    planes,
    prefill_mapping,
    preflight,
    run_experiment,
    zarr_input,
)
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.manifest import RunManifest
from morphobricks_preprocessing.run_inputs import RunInputs
from test_links import _can_link
from tiff_tree import write_file
from zarr_tree import write_ngff

YX = prefill_mapping("YX")
GOOD = ("ctrl/rep1/a.tif", "drug/rep1/a.tif", "drug/rep1/b.tif")
BAD = "ctrl/rep1/b.tif"


def write(path, seed):
    """One compressed plane that names its axes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    plane = np.random.default_rng(seed).integers(0, 4000, (32, 32), dtype=np.uint16)
    tifffile.imwrite(path, plane, metadata={"axes": "YX"}, ome=True, compression="zlib")


def damage_pixels(path):
    """The header opens; the plane cannot be decoded."""
    with tifffile.TiffFile(path) as tif:
        (offset, *_), (count, *_) = tif.pages[0].dataoffsets, tif.pages[0].databytecounts
    with path.open("r+b") as handle:
        handle.seek(offset)
        handle.write(b"\xff" * count)
    # A coarse clock (Windows) can give the damaged file the time of the good one: same size, same
    # time, so the repair is not seen as a change. One second later, on every computer.
    found = path.stat()
    os.utime(path, ns=(found.st_atime_ns, found.st_mtime_ns + 1_000_000_000))


def cut_short(path):
    """The copy stopped: the header cannot be opened."""
    path.write_bytes(path.read_bytes()[:5])


DAMAGE = pytest.mark.parametrize("damage", [damage_pixels, cut_short])


@pytest.fixture
def experiment(tmp_path):
    root = tmp_path / "exp"
    for seed, rel in enumerate((*GOOD, BAD)):
        write(root / rel, seed)
    return root


@DAMAGE
@pytest.mark.parametrize("mode", ["restart", "full"])
def test_a_damaged_image_is_left_out_and_named_everywhere(tmp_path, experiment, damage, mode):
    damage(experiment / BAD)
    out = tmp_path / "out"
    result = run_described(experiment, YX, output_folder=out, mode=RunMode(mode, workers=2))
    assert result.written and result.damaged == (BAD,) and result.excluded == ()
    assert sorted(result.read) == sorted(GOOD) and result.resumed == ()
    (told,) = [i for i in result.issues if i.code == "damaged_images_left_out"]
    assert told.paths == (BAD,) and "never counted as a field without objects" in told.message
    manifest = RunManifest.from_dict(json.loads((out / "run_manifest.json").read_text()))
    assert [f.relative_path for f in manifest.files] == sorted(GOOD)
    (entry,) = manifest.damaged_images
    assert entry["relative_path"] == BAD and entry["reason"]
    assert manifest.settings.exclude == ()  # nobody chose it: the next run tries it again
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert report["damaged_images"] == [entry] and report["excluded"] == []
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "Damaged images, left out" in page and BAD in page
    # A later brick opens the run; the image is missing by name, not an empty field.
    inputs = RunInputs.open(out)
    assert BAD not in [f.relative_path for f in inputs.manifest.files]
    assert inputs.manifest.damaged_images[0]["relative_path"] == BAD


def test_the_other_images_get_the_rows_they_have_without_the_damaged_one(tmp_path, experiment):
    whole = run_described(experiment, YX, output_folder=tmp_path / "whole", exclude=[BAD])
    damage_pixels(experiment / BAD)
    left = run_described(experiment, YX, output_folder=tmp_path / "left")
    assert left.csv_path.read_bytes() == whole.csv_path.read_bytes()


@DAMAGE
def test_a_repaired_image_is_taken_by_the_next_run(tmp_path, experiment, damage):
    kept = tmp_path / "kept.tif"
    shutil.copy2(experiment / BAD, kept)
    damage(experiment / BAD)
    out = tmp_path / "out"
    assert run_described(experiment, YX, output_folder=out).damaged == (BAD,)
    again = run_experiment(experiment, YX, output_folder=out)
    assert again.written and again.damaged == (BAD,) and again.read == ()
    shutil.copy2(kept, experiment / BAD)
    with pytest.raises(Exception, match="RUN_FOLDER_UNRECORDED"):  # a new image for this run
        RunInputs.open(out)
    repaired = run_experiment(experiment, YX, output_folder=out)
    assert repaired.written and repaired.damaged == () and repaired.read == (BAD,)
    assert "damaged_images" not in json.loads((out / "run_manifest.json").read_text())


@DAMAGE
def test_an_experiment_without_one_good_image_stops(tmp_path, experiment, damage):
    for rel in (*GOOD, BAD):
        damage(experiment / rel)
    pre = preflight(experiment, tmp_path / "out")
    if damage is cut_short:
        assert not pre._damaged and "unreadable_tiff" in {i.code for i in pre.issues}
        return
    result = run_described(experiment, YX, output_folder=tmp_path / "out")
    assert not result.written and "unreadable_planes" in {i.code for i in result.issues}


@DAMAGE
def test_a_described_folder_without_one_good_image_stops_and_names_both(
    tmp_path, experiment, damage
):
    """The description promises the folder, so a run without it is refused (experiment-v1 §8)."""
    out = tmp_path / "out"
    describe_tree(experiment, out, YX)
    damage(experiment / GOOD[0])
    damage(experiment / BAD)
    result = run_experiment(experiment, YX, output_folder=out)
    assert not result.written
    said = {i.code: i for i in result.issues}
    assert said["damaged_images_left_out"].paths == (GOOD[0], BAD)
    assert "no images there to analyse" in said["R_UNIT_NOT_FOUND"].message


def test_an_error_of_the_computer_stops_the_run(tmp_path, experiment, monkeypatch):
    out = tmp_path / "out"
    describe_tree(experiment, out, YX)

    def no_memory(*args, **kwargs):
        raise planes.PlaneMemoryError("too large for the limit")

    from morphobricks_preprocessing.run import rows

    monkeypatch.setattr(rows, "_measure", no_memory)
    result = run_experiment(experiment, YX, output_folder=out)
    assert not result.written and result.damaged == ()
    assert "unreadable_planes" in {i.code for i in result.issues}


def test_a_header_the_system_refuses_is_not_damage(experiment, tmp_path, monkeypatch):
    from morphobricks_preprocessing import metadata

    real = metadata.tifffile.TiffFile

    def refused(path, *args, **kwargs):
        if Path(path).as_posix().endswith(BAD):
            raise PermissionError(13, "Permission denied")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(metadata.tifffile, "TiffFile", refused)
    pre = preflight(experiment, tmp_path / "out")
    assert not pre._damaged and "unreadable_tiff" in {i.code for i in pre.issues}


def test_a_damaged_image_that_changes_during_the_run_stops_it(tmp_path, experiment, monkeypatch):
    """Such as a copy still being written: what the run read of it is no longer true."""
    from morphobricks_preprocessing.run import pipeline

    cut_short(experiment / BAD)
    real = pipeline.check_intensities

    def meanwhile(*args, **kwargs):
        write(experiment / BAD, 9)
        return real(*args, **kwargs)

    monkeypatch.setattr(pipeline, "check_intensities", meanwhile)
    result = run_described(experiment, YX, output_folder=tmp_path / "out")
    assert not result.written
    (found,) = [i for i in result.issues if i.is_error]
    assert found.code == "source_changed_during_run" and found.paths == (BAD,)


@DAMAGE
def test_the_run_command_ends_with_exit_code_3(tmp_path, experiment, damage, capsys):
    damage(experiment / BAD)
    out = tmp_path / "out"
    assert main_described(["run", experiment, "--output", out, "--axes", "YX"]) == 3
    printed = capsys.readouterr().out
    assert (
        "1 image cannot be read and was left out" in printed
        and "Damaged, left out: 1 image" in printed
    )
    assert main(["check", str(experiment), "--output", str(out)]) == 0
    # check reads the headers only: it finds the damage there, not in the pixels.
    assert ("Damaged, left out: 1 image" in capsys.readouterr().out) == (damage is cut_short)


@DAMAGE
def test_the_masks_of_the_other_images_are_checked(tmp_path, experiment, damage):
    """The mask step judges the run's images: the damaged one and its mask are left out."""
    masks = tmp_path / "masks"
    for rel in (*GOOD, BAD):
        path = masks / "Cells" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        labels = np.zeros((32, 32), dtype=np.uint16)
        labels[4:9, 4:9] = 1
        tifffile.imwrite(path, labels, metadata={"axes": "YX"}, ome=True)
    damage(experiment / BAD)
    out = tmp_path / "out"
    result = run_described(experiment, YX, output_folder=out, masks_folder=masks)
    assert result.written and result.damaged == (BAD,)
    check_masks(out)
    manifest = RunManifest.from_dict(json.loads((out / "run_manifest.json").read_text()))
    assert [e["relative_path"] for e in manifest.damaged_images] == [BAD]
    assert RunInputs.open(out) is not None


def described(experiment, out, capsys):
    """Describe the experiment from the command line; return the status and what was printed."""
    said = ["--channels", "DNA", "--image-type", "channels", "--accept-ids", "--comparable"]
    said += ["--confirmed-on", "2026-12-25", "--publish"]
    status = main(["describe", str(experiment), "--output", str(out), *said])
    return status, capsys.readouterr().out


def test_an_experiment_with_a_damaged_image_can_be_described(tmp_path, experiment, capsys):
    cut_short(experiment / BAD)
    status, printed = described(experiment, tmp_path / "out", capsys)
    assert status == 0 and f"left out: {BAD}" in printed
    assert main(["run", str(experiment), "--output", str(tmp_path / "out")]) == 3


def test_a_folder_whose_only_image_is_damaged_is_named(tmp_path, experiment, capsys):
    cut_short(experiment / GOOD[0])
    cut_short(experiment / BAD)
    status, printed = described(experiment, tmp_path / "out", capsys)
    assert status == 1 and "Not published" not in printed
    assert f"2 images cannot be read and were left out: {GOOD[0]}" in printed


def test_a_damaged_image_is_named_and_does_not_block_the_run(experiment):
    from test_notebook_ui import confirmed

    cut_short(experiment / BAD)
    nb = confirmed(experiment)
    assert "Ready, with 1 warning to read" in nb.folder_status.value
    assert BAD in nb.folder_issues.value
    assert "left out" in nb.folder_issues.value
    result = nb.run()
    assert result.written and result.damaged == (BAD,)


@pytest.mark.parametrize("version, left", [("0.4", "0/.zarray"), ("0.4", ""), ("0.5", "")])
def test_an_ome_zarr_copy_that_stopped_before_its_metadata_is_left_out(tmp_path, version, left):
    """``zarr`` says "not found": the folder is there, so the copy is not whole."""
    root, names = tmp_path / "exp", {".zgroup", ".zattrs", ".zarray", "zarr.json"}
    for number, name in enumerate(("a", "b")):
        pixels = np.random.default_rng(number).integers(0, 900, (32, 32), dtype=np.uint16)
        write_ngff(root / f"ctrl/rep1/{name}.ome.zarr", pixels, "yx", version=version)
    bad = root / "ctrl/rep1/b.ome.zarr"
    for path in [bad / left] if left else [p for p in bad.rglob("*") if p.name in names]:
        path.unlink()
    result = run_described(root, YX, output_folder=tmp_path / "out")
    assert result.written and result.damaged == ("ctrl/rep1/b.ome.zarr",)


def test_an_ome_zarr_folder_that_is_gone_or_refused_is_no_damage(tmp_path, monkeypatch):
    gone = tmp_path / "gone.ome.zarr"
    assert not metadata.inspect_image(gone)._damaged
    gone.mkdir()
    (gone / "0").mkdir()
    assert metadata.inspect_image(gone)._damaged

    def refused(path):
        raise PermissionError(13, "no permission", str(path))

    monkeypatch.setattr(type(gone), "iterdir", refused)
    assert not metadata.inspect_image(gone)._damaged


def test_an_ome_zarr_folder_with_a_part_that_cannot_be_reached_is_no_damage(tmp_path):
    """A dead link (its disk is gone), and an empty folder where a disk was mounted."""
    if not _can_link(tmp_path):
        pytest.skip("symbolic links cannot be made here (Windows without the privilege)")
    linked, empty = tmp_path / "linked.ome.zarr", tmp_path / "empty.ome.zarr"
    linked.mkdir()
    empty.mkdir()
    (linked / "0").symlink_to(tmp_path / "lost", target_is_directory=True)
    assert not metadata.inspect_image(linked)._damaged
    assert not metadata.inspect_image(empty)._damaged


def test_an_ome_zarr_that_needs_a_newer_zarr_is_no_damage(tmp_path, monkeypatch):
    write_file(tmp_path / "new.ome.zarr/zarr.json")
    monkeypatch.setattr(zarr_input, "_zarr_major", lambda: 2)
    found = metadata.inspect_image(tmp_path / "new.ome.zarr")
    assert "needs zarr 3" in found.error and not found._damaged
