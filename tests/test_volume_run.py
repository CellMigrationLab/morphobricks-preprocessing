"""Z2: a run writes volumes behind the closed gate (Z-stack plan §5, §11 A2; ADR 0010 VC1).

Every plane of every volume is read once per run (no histogram, normalization or QC); the check
and its pictures are staged bound to the input, reused only on resume of an interrupted run
while the file, its masks and the check's algorithm are what they were; a run of volumes only
writes no table and removes an earlier run's (P99). The gate is opened by ``z_gate.open_gate``.
"""

from __future__ import annotations

import json
import os

import numpy as np
import pytest
import tifffile
from morphobricks_normalization.parquet_io import read_plane_histograms

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, volume_check
from morphobricks_preprocessing.run import resume, volume_staging
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run.staging import STAGING_FOLDER
from tiff_tree import write_data, write_plain
from volume_tree import write_ome
from z_gate import open_gate

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
ZYX = AxisMapping("ZYX", "ZYX")


def _write(root, paths=(A, B), z=5, seed=0):
    rng = np.random.default_rng(seed)
    for path in paths:
        write_ome(root / path, rng.integers(0, 1000, (z, 16, 16), dtype=np.uint16), "ZYX")


@pytest.fixture
def gate(monkeypatch):
    open_gate(monkeypatch)
    return monkeypatch


@pytest.fixture
def reads(gate):
    """Every plane the read check decodes, as ``(file name, t, z, c)``."""
    found = []
    original = volume_check.iter_planes

    def spy(path, *args, **kwargs):
        for plane in original(path, *args, **kwargs):
            found.append((os.path.basename(path), plane.t, plane.z, plane.c))
            yield plane

    gate.setattr(volume_check, "iter_planes", spy)
    return found


def _manifest(out):
    return json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))


def _run(tmp_path, **kwargs):
    """Run the experiment, one image at a time (an interrupted run stops at a known image)."""
    kwargs.setdefault("mode", RunMode("restart", workers=1))
    return run_described(tmp_path / "exp", ZYX, output_folder=tmp_path / "out", **kwargs)


def test_a_run_of_volumes_reads_every_plane_once_and_writes_no_table(tmp_path, reads):
    _write(tmp_path / "exp")
    result = _run(tmp_path)
    assert result.ok and result.written
    out = tmp_path / "out"
    assert sorted(reads) == sorted(
        (name, None, z, None) for name in ("a.ome.tif", "b.ome.tif") for z in range(5)
    )
    data = _manifest(out)
    assert data["statistics_artifacts"] == {"state": "not_computed", "reason": "all_volumes"}
    assert data["histogram_table_sha256"] is None and data["image_qc"] is None
    assert {f["image_kind"] for f in data["files"]} == {"volume"}
    assert not (out / "plane_histograms.parquet").exists()
    assert not (out / "image_qc.csv").exists()
    assert not (out / STAGING_FOLDER).exists()


def test_every_new_run_reads_every_plane_again(tmp_path, reads):
    _write(tmp_path / "exp")
    assert _run(tmp_path).written
    first = sorted(reads)
    reads.clear()
    assert _run(tmp_path).ok
    assert sorted(reads) == first  # unchanged inputs: read again, never kept


def test_a_mixed_run_writes_rows_for_its_plane_images_only(tmp_path, reads):
    root = tmp_path / "exp"
    _write(root, (A,))
    write_ome(root / B, np.ones((1, 16, 16), np.uint16), "ZYX")  # one slice: a plane image
    assert _run(tmp_path, missing_as_singleton=True).written
    records = read_plane_histograms(tmp_path / "out" / "plane_histograms.parquet")
    assert {r.source_relative_path for r in records} == {B}
    kinds = {f["relative_path"]: f["image_kind"] for f in _manifest(tmp_path / "out")["files"]}
    assert kinds == {A: "volume", B: "plane"}
    assert {name for name, *_ in reads} == {"a.ome.tif"}
    reads.clear()
    second = _run(tmp_path, missing_as_singleton=True)
    assert second.written
    assert {name for name, *_ in reads} == {"a.ome.tif"}  # the volume again, not the plane image


def test_tables_of_an_earlier_plane_run_are_removed_when_it_becomes_all_volumes(tmp_path, gate):
    root, out = tmp_path / "exp", tmp_path / "out"
    for path in ("ctrl/rep1/a.tif", "drug/rep1/b.tif"):  # plain stacks: their depth is a role
        write_plain(root / path, np.arange(5 * 16 * 16, dtype=np.uint16).reshape(5, 16, 16))
    as_time = AxisMapping("IYX", "TYX")  # read as time-lapses: plane images
    assert run_described(root, as_time, output_folder=out).written
    assert (out / "plane_histograms.parquet").exists() and (out / "image_qc.csv").exists()
    result = run_described(root, AxisMapping("IYX", "ZYX"), output_folder=out)
    assert result.written
    assert not (out / "plane_histograms.parquet").exists()
    assert not (out / "image_qc.csv").exists()
    assert _manifest(out)["statistics_artifacts"]["state"] == "not_computed"


def test_a_damaged_last_plane_stops_the_run_naming_it(tmp_path, gate):
    root = tmp_path / "exp"
    _write(root, (A,))
    path = write_data(root / B, np.ones((5, 16, 16), np.uint16), axes="ZYX", compression="zlib")
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[len(tif.pages) - 1]
        offset, count = page.dataoffsets[-1], page.databytecounts[-1]
    with open(path, "r+b") as handle:
        handle.seek(offset)
        handle.write(b"\xff" * count)
    result = _run(tmp_path)
    assert not result.written
    found = [i for i in result.issues if i.code == "unreadable_planes"]
    assert found and B in found[0].paths
    text = " ".join(found[0].details) if getattr(found[0], "details", None) else found[0].message
    assert "volume_plane_unreadable" in text and "z = 4" in text


class _Stop(Exception):
    pass


def _interrupt_at(gate, name):
    """Stop the run when the read check reaches the file ``name`` (a kill mid-run)."""
    original = resume._read_volume_between

    def stopping(job, rel, expected):
        if rel.endswith(name):
            raise _Stop(rel)
        return original(job, rel, expected)

    gate.setattr(resume, "_read_volume_between", stopping)
    return original


def _staged(out):
    folder = out / STAGING_FOLDER / volume_staging.VOLUMES_FOLDER
    return sorted(p.name for p in folder.glob("*.json")) if folder.is_dir() else []


def test_a_resumed_run_reuses_a_staged_check_only_while_the_input_is_unchanged(
    tmp_path, reads, gate
):
    _write(tmp_path / "exp")
    original = _interrupt_at(gate, "b.ome.tif")
    with pytest.raises(_Stop):
        _run(tmp_path)
    assert len(_staged(tmp_path / "out")) == 1  # a staged, b never staged
    gate.setattr(resume, "_read_volume_between", original)
    reads.clear()
    assert _run(tmp_path).written
    assert {name for name, *_ in reads} == {"b.ome.tif"}  # a resumed, b read


def test_a_file_changed_after_staging_is_read_again_on_resume(tmp_path, reads, gate):
    root = tmp_path / "exp"
    _write(root)
    original = _interrupt_at(gate, "b.ome.tif")
    with pytest.raises(_Stop):
        _run(tmp_path)
    _write(root, (A,), seed=1)  # tamper with the staged volume's source
    gate.setattr(resume, "_read_volume_between", original)
    reads.clear()
    assert _run(tmp_path).written
    assert {name for name, *_ in reads} == {"a.ome.tif", "b.ome.tif"}


def test_a_tampered_staged_picture_is_discarded_and_the_volume_read_again(tmp_path, reads, gate):
    _write(tmp_path / "exp")
    original = _interrupt_at(gate, "b.ome.tif")
    with pytest.raises(_Stop):
        _run(tmp_path)
    folder = tmp_path / "out" / STAGING_FOLDER / volume_staging.VOLUMES_FOLDER
    picture = sorted(folder.glob("*.png"))[0]
    picture.write_bytes(picture.read_bytes() + b"x")
    gate.setattr(resume, "_read_volume_between", original)
    reads.clear()
    result = _run(tmp_path)
    assert result.written
    assert {name for name, *_ in reads} == {"a.ome.tif", "b.ome.tif"}


def test_a_check_of_another_algorithm_is_not_resumed(tmp_path, reads, gate):
    _write(tmp_path / "exp")
    original = _interrupt_at(gate, "b.ome.tif")
    with pytest.raises(_Stop):
        _run(tmp_path)
    gate.setattr(resume, "_read_volume_between", original)
    gate.setattr(volume_staging, "CHECK_VERSION", "volume-read-check-0")
    reads.clear()
    assert _run(tmp_path).written
    assert {name for name, *_ in reads} == {"a.ome.tif", "b.ome.tif"}


def _with_masks(tmp_path, occupied=(4,)):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    _write(root)
    for path in (A, B):
        labels = np.zeros((5, 16, 16), np.uint16)
        for z in occupied:
            labels[z, 3:7, 4:9] = 2
        write_ome(masks / "Nuclei" / path, labels, "ZYX")
    return masks


def _staged_record(out, rel):
    folder = out / STAGING_FOLDER / volume_staging.VOLUMES_FOLDER
    return json.loads((folder / f"{volume_staging._stem(rel)}.json").read_text(encoding="utf-8"))


def test_the_shown_plane_is_the_nearest_with_a_mask_and_a_changed_mask_is_read_again(
    tmp_path, reads, gate
):
    masks = _with_masks(tmp_path)
    original = _interrupt_at(gate, "b.ome.tif")
    with pytest.raises(_Stop):
        _run(tmp_path, masks_folder=masks)
    record = _staged_record(tmp_path / "out", A)
    choice = record["evidence"]["choice"]
    assert (choice["z"], choice["reason"], choice["mask_ids"]) == (4, "nearest_mask", ["Nuclei"])
    mask_type, mask_path, fingerprint = record["key"]["masks"][0]
    assert (mask_type, mask_path) == ("Nuclei", f"Nuclei/{A}")
    assert "mtime_ns" in fingerprint and "size" in fingerprint  # bound to the mask's identity
    assert len(record["pictures"]) == 2  # the plane (with outlines) and the maximum
    labels = np.zeros((5, 16, 16), np.uint16)
    labels[1, 2:5, 2:5] = 1
    write_ome(masks / "Nuclei" / A, labels, "ZYX")  # the mask changed after staging
    gate.setattr(resume, "_read_volume_between", original)
    reads.clear()
    assert _run(tmp_path, masks_folder=masks).written
    assert {name for name, *_ in reads} == {"a.ome.tif", "b.ome.tif"}


def test_a_volume_interrupted_inside_its_read_is_never_staged(tmp_path, reads, gate):
    _write(tmp_path / "exp")
    spied = volume_check.iter_planes

    def stopping(path, *args, **kwargs):
        for plane in spied(path, *args, **kwargs):
            if str(path).endswith("b.ome.tif") and plane.z == 4:
                raise _Stop(path)  # killed before its last plane
            yield plane

    gate.setattr(volume_check, "iter_planes", stopping)
    with pytest.raises(_Stop):
        _run(tmp_path)
    assert _staged(tmp_path / "out") == [f"{volume_staging._stem(A)}.json"]
    gate.setattr(volume_check, "iter_planes", spied)
    reads.clear()
    assert _run(tmp_path).written
    assert sorted(reads) == [("b.ome.tif", None, z, None) for z in range(5)]
