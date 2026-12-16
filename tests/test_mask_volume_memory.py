"""The memory limit of a whole mask, ``RunInputs.read_mask_volume`` (Spec ADR 0010 VC9).

A file can keep all the planes of a mask in one compressed block (issue #71), so reading one
plane opens them all. The limit counts that beside the planes being filled, with the tables of
every page, and a higher limit reaches the reader. The file is opened once for all the planes.
``RunInputs.open`` still refuses every run with a Z-stack; these tests open one without that check
(``volume_run.open_volumes``).
"""

from __future__ import annotations

import gc
import os
import shutil
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from described_tree import check_masks, describe_tree
from morphobricks_preprocessing import AxisMapping, planes, run_experiment, run_inputs_mask
from morphobricks_preprocessing.masks import FOLDER, OME_ZARR, MaskFile
from morphobricks_preprocessing.masks import read as mask_read
from morphobricks_preprocessing.masks.read import OpenMask, memory_beside_plane
from morphobricks_preprocessing.plane_errors import PlaneMemoryError
from morphobricks_preprocessing.planes import DEFAULT_MEMORY_LIMIT
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from morphobricks_preprocessing.testing_spy import decoder_spy
from morphobricks_preprocessing.window_memory import OPEN_BYTES, header_bytes
from tiff_tree import write_data
from volume_run import as_volumes, open_volumes
from volume_tree import stack, write_ome
from zarr_tree import write_labels, write_ngff

DEPTH, SIDE = 16, 256
PLANE = SIDE * SIDE * 2
HELD = (DEPTH + 1) * PLANE
TYX = AxisMapping("TYX", "TYX")
LABELS = np.kron(  # objects of 8 x 8 pixels, other ones in every plane
    np.random.default_rng(3).integers(0, 999, (DEPTH, SIDE // 8, SIDE // 8)), np.ones((1, 8, 8))
).astype(np.uint16)
ONE_BLOCK = {"volumetric": True, "tile": LABELS.shape, "compression": "zlib"}
PAGES = {"compression": "zlib", "rowsperstrip": SIDE}
LAYOUTS = {  # how the mask is written, its pages, and its strips or tiles over all of them
    "one block": (ONE_BLOCK, 1, 1),
    "a page per plane": (PAGES, DEPTH, DEPTH),
    "a strip per row": ({**PAGES, "rowsperstrip": 1}, DEPTH, DEPTH * SIDE),
    "one chunk": ({}, 0, 0),
}


def _run(folder, layout, labels=LABELS, representation="instances"):
    """Run an experiment whose mask, ``labels``, is written with ``layout``, as a Z-stack."""
    root, out, masks = folder / "exp", folder / "out", folder / "masks"
    name, other = "ctrl/rep1/v.tif", "ctrl/rep1/other.ome.tif"
    write_data(root / name, labels.astype(np.uint16), "TYX")
    write_data(masks / "Nuclei" / name, labels, "TYX", **layout)
    write_ome(root / other, stack(t=2), "TYX")
    write_ome(masks / "Nuclei" / other, (stack(t=2) % 2).astype(np.uint8), "TYX")
    describe_tree(root, out, TYX, masks_folder=masks, representation=representation)
    assert run_experiment(root, TYX, output_folder=out, masks_folder=masks).written
    check_masks(out)
    as_volumes(out, {name})
    with pytest.MonkeyPatch.context() as patch:
        return open_volumes(patch, out), name


def _in_chunks(run, name, chunks):
    """The run, as if it had recorded its mask as an OME-Zarr label image in such chunks.

    A run records a label image with its image, and no run holds an OME-Zarr Z-stack yet.
    """
    write_labels(
        write_ngff(run.experiment_root / "v.ome.zarr", LABELS, "zyx"),
        {"Nuclei": LABELS},
        "zyx",
        chunks=chunks,
    )
    path = "v.ome.zarr/labels/Nuclei"
    mask = MaskFile(name, "Nuclei", path, OME_ZARR, LABELS.shape, LABELS.dtype, "ZYX")
    object.__setattr__(run, "_recorded_mask", lambda *where: (mask, None))
    return run


@pytest.fixture(scope="module", params=LAYOUTS)
def volume(request, tmp_path_factory):
    """A run with the same Z-stack mask stored one way, its image's name and what it opens."""
    layout, pages, pieces = LAYOUTS[request.param]
    run, name = _run(tmp_path_factory.mktemp("mask"), layout)
    if not pages:
        run = _in_chunks(run, name, LABELS.shape)
    mask, where = run._recorded_mask(name, "Nuclei", None, None)
    beside = memory_beside_plane(mask, where, run.experiment_root)
    assert (beside == 0) == (pages == DEPTH)
    return run, name, beside, header_bytes(pages, pieces) if pages else OPEN_BYTES


def _peak(read):
    """Return what ``read()`` gives and the most memory it held."""
    gc.collect()
    tracemalloc.start()
    try:
        start = tracemalloc.get_traced_memory()[0]
        return read(), tracemalloc.get_traced_memory()[1] - start
    finally:
        tracemalloc.stop()


def test_vc9_the_limit_counts_what_is_opened_beside_a_plane(volume):
    run, name, beside, header = volume
    need = HELD + header + (PLANE + beside if beside else 4 * PLANE)
    run.read_mask_volume(name, "Nuclei")  # what the first read imports is not counted
    labels, peak = _peak(lambda: run.read_mask_volume(name, "Nuclei", memory_limit=need))
    np.testing.assert_array_equal(labels, LABELS)
    assert labels.dtype == LABELS.dtype
    assert peak <= need
    for limit in (need - 1, peak - 1):
        with decoder_spy() as calls, pytest.raises(PlaneMemoryError) as refused:
            run.read_mask_volume(name, "Nuclei", memory_limit=limit)
        assert calls.total == 0
        assert ("keeps several planes together" in str(refused.value)) == bool(beside)
        assert "read one plane at a time" in str(refused.value)


def test_vc9_checking_the_values_of_a_binary_mask_is_counted(tmp_path):
    binary = (np.kron(LABELS[:4], np.ones((1, 4, 4))) > 500).astype(np.uint8)
    blocks = {**ONE_BLOCK, "tile": (1, 128, 128)}  # little is opened beside a plane
    run, name = _run(tmp_path, blocks, binary, "binary")
    # As for a page per plane: room for the check too. 4 planes in 8 x 8 tiles, in one page.
    need = (4 + 1 + 4) * binary[0].size + header_bytes(1, 4 * 8 * 8)
    run.read_mask_volume(name, "Nuclei")
    labels, peak = _peak(lambda: run.read_mask_volume(name, "Nuclei", memory_limit=need))
    np.testing.assert_array_equal(labels, binary)
    assert peak <= need
    with pytest.raises(PlaneMemoryError, match="needs about"):
        run.read_mask_volume(name, "Nuclei", memory_limit=need - 1)


def test_vc9_a_limit_above_the_usual_one_lets_the_mask_be_read(tmp_path, monkeypatch):
    run, name = _run(tmp_path, {**ONE_BLOCK, "compression": "zstd"})  # opened whole for a plane
    several_gib = 1 << 12  # counts this small mask as one of several GiB
    monkeypatch.setattr("morphobricks_preprocessing.masks.read.READ_FACTOR", several_gib)
    need = HELD + header_bytes(1, 1) + PLANE + several_gib * LABELS.nbytes
    for limit in ({}, {"memory_limit": need - 1}):
        with decoder_spy() as calls, pytest.raises(PlaneMemoryError) as refused:
            run.read_mask_volume(name, "Nuclei", **limit)
        assert calls.total == 0
        assert "Raise memory_limit, or save the mask again with each plane" in str(refused.value)
    assert need > DEFAULT_MEMORY_LIMIT and "needs about 8.0 GiB" in str(refused.value)
    labels = run.read_mask_volume(name, "Nuclei", memory_limit=need)
    np.testing.assert_array_equal(labels, LABELS)


def test_vc9_chunks_are_opened_together_only_in_what_the_volume_leaves(tmp_path, monkeypatch):
    run, name = _run(tmp_path, {})
    run = _in_chunks(run, name, (DEPTH, SIDE // 2, SIDE // 2))
    seen, read = [], planes.read_selection
    monkeypatch.setattr(planes, "read_selection", lambda a, s: seen.append(s) or read(a, s))
    together = 4 * LABELS.nbytes  # what opening the four chunks of a plane at once counts
    for limit, reads in ((together, 4 * DEPTH), (together + HELD + OPEN_BYTES + PLANE, 0)):
        seen.clear()
        labels = run.read_mask_volume(name, "Nuclei", memory_limit=limit)
        np.testing.assert_array_equal(labels, LABELS)
        assert len(seen) == reads  # one chunk at a time, or all of them by one zarr read


def test_vc9_a_plane_smaller_than_its_tile_counts_the_whole_tile(tmp_path):
    padded = {"compression": "zlib", "tile": (2 * SIDE, 2 * SIDE)}
    run, name = _run(tmp_path, padded, LABELS[:4])
    need = (4 + 1) * PLANE + 4 * (4 * PLANE) + header_bytes(4, 4)
    run.read_mask_volume(name, "Nuclei")
    labels, peak = _peak(lambda: run.read_mask_volume(name, "Nuclei", memory_limit=need))
    np.testing.assert_array_equal(labels, LABELS[:4])
    assert peak <= need
    with pytest.raises(PlaneMemoryError, match="4 Z planes"):
        run.read_mask_volume(name, "Nuclei", memory_limit=need - 1)


def test_vc9_a_mask_of_one_plane_counts_no_plane_read_before(tmp_path):
    run, _ = _run(tmp_path, PAGES, LABELS[:2])
    flat = "ctrl/rep1/other.ome.tif"
    plane = run.read_mask(flat, "Nuclei", t=1)
    need = (1 + 4) * plane.nbytes + header_bytes(2, 2)
    labels = run.read_mask_volume(flat, "Nuclei", t=1, memory_limit=need)
    np.testing.assert_array_equal(labels, plane[None])
    with pytest.raises(PlaneMemoryError) as refused:
        run.read_mask_volume(flat, "Nuclei", t=1, memory_limit=need - 1)
    assert "Reading the one plane of the mask" in str(refused.value)
    assert "or read it with read_mask(fov, type, t=)" in str(refused.value)
    assert "Z planes" not in str(refused.value)


def test_vc9_the_file_is_opened_once_for_all_its_planes(volume, monkeypatch):
    run, name, *_ = volume
    opened = []
    for opener in ("open_tiff", "open_labels"):
        real = getattr(mask_read, opener)
        monkeypatch.setattr(mask_read, opener, lambda *a, real=real: opened.append(a) or real(*a))
    np.testing.assert_array_equal(run.read_mask_volume(name, "Nuclei"), LABELS)
    assert len(opened) == 1


@pytest.mark.parametrize("layout", ["one block", "a page per plane", "a strip per row"])
def test_vc9_a_mask_cut_while_its_planes_are_read_is_refused(tmp_path, monkeypatch, layout):
    run, name = _run(tmp_path, LAYOUTS[layout][0])
    path, real = tmp_path / "masks/Nuclei" / name, OpenMask.read

    def cut_after_the_first(self, wanted, memory_limit):
        if wanted["Z"] == 1:
            os.truncate(path, path.stat().st_size // 2)
        return real(self, wanted, memory_limit)

    monkeypatch.setattr(OpenMask, "read", cut_after_the_first)
    with pytest.raises(ValueError, match=r"v\.tif cannot be read: .* again"):
        run.read_mask_volume(name, "Nuclei")


@pytest.mark.parametrize("stored_as", ["a page per plane", "one chunk"])
@pytest.mark.parametrize("when", ["before it is opened", "after the first plane"])
def test_vc9_a_mask_deleted_while_it_is_read_is_refused(tmp_path, monkeypatch, stored_as, when):
    run, name = _run(tmp_path, LAYOUTS[stored_as][0])
    path = tmp_path / "masks/Nuclei" / name
    if stored_as == "one chunk":
        run = _in_chunks(run, name, LABELS.shape)
        monkeypatch.setattr(type(run), "_mask_unchanged", lambda *_: path.exists())

    def delete():
        path.unlink()
        shutil.rmtree(run.experiment_root / "v.ome.zarr", ignore_errors=True)

    opening, real = run_inputs_mask.open_mask, OpenMask.read
    if when == "before it is opened":
        monkeypatch.setattr(run_inputs_mask, "open_mask", lambda *a: delete() or opening(*a))
    else:
        monkeypatch.setattr(
            OpenMask, "read", lambda self, at, n: (at["Z"] == 1 and delete()) or real(self, at, n)
        )
    with pytest.raises(RunFolderError) as refused:
        run.read_mask_volume(name, "Nuclei")
    assert refused.value.code == "RUN_FOLDER_STALE"


def test_vc9_an_error_of_the_system_on_an_unchanged_mask_stays_as_it_is(tmp_path, monkeypatch):
    run, name = _run(tmp_path, PAGES)

    def refused(*_):
        raise PermissionError("not allowed")

    monkeypatch.setattr(run_inputs_mask, "open_mask", refused)
    with pytest.raises(PermissionError):
        run.read_mask_volume(name, "Nuclei")


def test_threads_that_share_an_open_mask_read_one_plane_at_a_time(tmp_path):
    path = tmp_path / "m.tif"
    planes = np.arange(1, 241, dtype=np.uint16)[:, None, None] * np.ones((240, 64, 64), np.uint16)
    write_data(path, planes, "TYX", imagej=True, truncate=True)
    mask = MaskFile("", "", "m.tif", FOLDER, planes.shape, planes.dtype, "TYX")
    with mask_read.open_mask(mask, tmp_path, tmp_path) as opened:
        inside, most = [], []
        read = opened.__class__._read

        def counted(self, *args):
            inside.append(1)
            most.append(len(inside))
            time.sleep(0.0005)
            try:
                return read(self, *args)
            finally:
                inside.pop()

        with pytest.MonkeyPatch.context() as patch, ThreadPoolExecutor(8) as pool:
            patch.setattr(OpenMask, "_read", counted)
            found = list(pool.map(lambda t: opened.read({"Z": None, "T": t}, 1 << 30), range(240)))
    np.testing.assert_array_equal(np.stack(found), planes)
    assert max(most) == 1


def test_vc9_a_mask_changed_while_its_planes_are_read_is_refused(tmp_path, monkeypatch):
    run, name = _run(tmp_path, PAGES)
    path, real = tmp_path / "masks/Nuclei" / name, OpenMask.read

    def changed_at_the_last(self, wanted, memory_limit):
        plane = real(self, wanted, memory_limit)
        if wanted["Z"] == DEPTH - 1:
            path.write_bytes(path.read_bytes() + b"more")
        return plane

    monkeypatch.setattr(OpenMask, "read", changed_at_the_last)
    with pytest.raises(RunFolderError) as refused:
        run.read_mask_volume(name, "Nuclei")
    assert refused.value.code == "RUN_FOLDER_STALE"
