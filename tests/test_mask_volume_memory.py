"""The memory limit of a whole mask, ``RunInputs.read_mask_volume`` (Spec ADR 0010 VC9).

A file can keep all the planes of a mask in one compressed block (issue #71), so reading one
plane opens them all. The limit counts that beside the planes being filled, and a higher limit
reaches the reader. ``RunInputs.open`` still refuses every run with a Z-stack; these tests open
one without that check (``volume_run.open_volumes``).
"""

from __future__ import annotations

import gc
import tracemalloc

import numpy as np
import pytest

from described_tree import check_masks, describe_tree
from morphobricks_preprocessing import AxisMapping, planes, run_experiment
from morphobricks_preprocessing.masks import OME_ZARR, MaskFile
from morphobricks_preprocessing.masks.read import memory_beside_plane
from morphobricks_preprocessing.plane_errors import PlaneMemoryError
from morphobricks_preprocessing.planes import DEFAULT_MEMORY_LIMIT
from morphobricks_preprocessing.testing_spy import decoder_spy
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
LAYOUTS = {
    "one block": ONE_BLOCK,
    "a page per plane": {"compression": "zlib"},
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


@pytest.fixture(scope="module", params=[*LAYOUTS, "one chunk"])
def volume(request, tmp_path_factory):
    """A run with the same Z-stack mask stored one way, its image's name and what it opens."""
    folder = tmp_path_factory.mktemp("mask")
    run, name = _run(folder, LAYOUTS.get(request.param, {}))
    if request.param == "one chunk":
        run = _in_chunks(run, name, LABELS.shape)
    mask, where = run._recorded_mask(name, "Nuclei", None, None)
    beside = memory_beside_plane(mask, where, run.experiment_root)
    assert (beside == 0) == (request.param == "a page per plane")
    return run, name, beside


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
    run, name, beside = volume
    need = HELD + (PLANE + beside if beside else 4 * PLANE)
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
    need = (4 + 1 + 4) * binary[0].size  # as for a page per plane: room for the check too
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
    need = HELD + PLANE + several_gib * LABELS.nbytes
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
    for limit, reads in ((together, 4 * DEPTH), (together + HELD + PLANE, 0)):
        seen.clear()
        labels = run.read_mask_volume(name, "Nuclei", memory_limit=limit)
        np.testing.assert_array_equal(labels, LABELS)
        assert len(seen) == reads  # one chunk at a time, or all of them by one zarr read
