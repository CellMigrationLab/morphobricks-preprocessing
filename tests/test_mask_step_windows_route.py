"""The windowed mask step's route, refusals and memory (roadmap B5, owner answer 7).

The route of each image is chosen from the masks' headers and ``memory_limit`` before any pixel
is read; a windowed step writes the same ``mask_relationships.json`` and
``mask_representation.json`` bytes and the same issues as the whole-plane step; it reads only
bands inside the plane, never a plane whole; its measured peak stays within ``memory_limit`` and
does not grow with the plane's area; and masks that cannot be read within the limit are refused
(``mask_step_memory``), never read whole in their place, with nothing written.
"""

from __future__ import annotations

import gc
import math
import tracemalloc
from types import SimpleNamespace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import mask_scan_windows, preflight
from morphobricks_preprocessing.dataset_masks import UNUSABLE, check_mask_step, validate_masks
from morphobricks_preprocessing.mask_representation import REPRESENTATION_FILENAME, binary_refusals
from morphobricks_preprocessing.mask_scan import MASK_REPORT_FILENAME, scan_masks
from morphobricks_preprocessing.mask_scan_windows import (
    MASK_STEP_MEMORY,
    WHOLE_PLANE,
    WINDOWED,
    MaskStepMemoryRefused,
    plan_file,
    plan_reads,
)
from morphobricks_preprocessing.masks import FOLDER, MaskFile
from morphobricks_preprocessing.masks import read as whole_reads
from morphobricks_preprocessing.masks import window as window_reads
from morphobricks_preprocessing.masks.read import plane_read_pixels
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from test_mask_step_windows import forced  # noqa: F401  (a fixture)
from test_spec_binary_masks import APART, BAD, _blobs, _v08

MiB = 1 << 20


def _one_image(tmp_path, masks, **write):
    """An experiment of one image ``a.tif`` and its masks, each written with ``write``."""
    root, folder = tmp_path / "exp", tmp_path / "masks"
    shape = next(iter(masks.values())).shape
    root.mkdir(parents=True)
    tifffile.imwrite(root / "a.tif", np.zeros(shape, np.uint8), metadata={"axes": "YX"})
    for name, pixels in masks.items():
        (folder / name).mkdir(parents=True)
        tifffile.imwrite(folder / name / "a.tif", pixels, metadata={"axes": "YX"}, **write)
    inventory = preflight(root, masks_folder=folder, bind_headers=True).masks
    assert inventory.ok, inventory.issues
    return root, inventory


def no_whole_reads(monkeypatch):
    """Fail any whole-plane read of a mask; return the windows read, in order."""

    def refused(*_args, **_kwargs):
        raise AssertionError("a mask plane was read whole")

    monkeypatch.setattr(whole_reads, "_read_tiff_plane", refused)
    seen = []
    read = window_reads.MaskWindows.read

    def spy(self, bounds, **kwargs):
        seen.append((self.mask.mask_type, bounds))
        return read(self, bounds, **kwargs)

    monkeypatch.setattr(window_reads.MaskWindows, "read", spy)
    return seen


def _whole_plan(inventory, root, image="a.tif"):
    """The whole-plane plan of an image's masks, as the planner computes it."""
    masks = inventory.for_image(image)
    decoded = {
        name: plane_read_pixels(m, inventory.folder, root.resolve()) for name, m in masks.items()
    }
    return mask_scan_windows.whole_plane_estimate(masks, decoded=decoded)


def _blobs_mask(shape, seed):
    rng = np.random.default_rng(seed)
    cells = np.kron(
        rng.integers(0, 40, (shape[0] // 16 + 1, shape[1] // 16 + 1)), np.ones((16, 16))
    )
    return cells[: shape[0], : shape[1]].astype(np.uint16)


def test_the_route_is_chosen_from_the_headers_and_the_limit(tmp_path):
    cells = _blobs_mask((512, 512), 1)
    root, inventory = _one_image(tmp_path, {"Cells": cells, "Nuclei": cells // 3})
    whole = plan_reads(inventory, root.resolve(), 1 << 30)["a.tif"]
    assert (whole.route, whole.rows) == (WHOLE_PLANE, 0)
    assert whole.estimate == _whole_plan(inventory, root)
    bands = plan_reads(inventory, root.resolve(), 8 * MiB)["a.tif"]
    assert bands.route == WINDOWED and 1 < bands.rows < 512
    assert bands.estimate <= 4 * MiB  # half the limit; the other half for the sums


def test_a_windowed_scan_under_a_real_limit_reads_only_bands_and_equals_the_whole(
    tmp_path, monkeypatch
):
    cells = _blobs_mask((512, 300), 2)
    nuclei = np.where(_blobs_mask((512, 300), 3) % 2 == 0, cells, 0).astype(np.uint16)
    root, inventory = _one_image(tmp_path, {"Cells": cells, "Nuclei": nuclei}, tile=(64, 64))
    whole = scan_masks(inventory, root).to_dict()
    seen = no_whole_reads(monkeypatch)
    rows = plan_reads(inventory, root.resolve(), 8 * MiB)["a.tif"].rows
    assert scan_masks(inventory, root, memory_limit=8 * MiB).to_dict() == whole
    bands = [(y, min(y + rows, 512), 0, 300) for y in range(0, 512, rows)]
    assert seen == [(name, b) for b in bands for name in ("Cells", "Nuclei")]


# --- describe_masks: the files written and the issues --------------------------------------


def _outputs(out):
    return {
        name: (out / name).read_bytes() for name in (MASK_REPORT_FILENAME, REPRESENTATION_FILENAME)
    }


@pytest.mark.parametrize(
    "tumor",
    [
        APART * 255,
        _blobs((1, 3, 1, 3), value=3) + _blobs((5, 7, 5, 7), value=7),  # refused: {3, 7}
        np.zeros((8, 8), np.uint8),
    ],
)
def test_describe_masks_writes_the_same_bytes_and_issues_on_both_routes(tmp_path, forced, tumor):  # noqa: F811
    out, _, _, _ = _v08(tmp_path, tumor, mask_step=False)
    whole = describe_masks(prepare_mask_step(None, out))
    written = _outputs(out)
    for rows in (1, 3):
        forced(rows)
        windowed = describe_masks(prepare_mask_step(None, out, memory_limit=1))
        assert windowed.issues == whole.issues
        assert _outputs(out) == written
    assert {i.code for i in whole.issues} <= {BAD}


# --- refusals: before any read, nothing written ------------------------------------------------


def _first_report(tmp_path):
    out, masks, (image,), step = _v08(tmp_path, APART * 255)
    return out, masks, image, _outputs(out)


def _wide(tmp_path, width, **write):
    return _one_image(tmp_path, {"Region": np.ones((4, width), np.uint8)}, **write)


def test_a_mask_stored_with_a_codec_of_unmeasured_memory_is_refused_not_read_whole(
    tmp_path, monkeypatch
):
    root, inventory = _wide(tmp_path, 4000, compression="zstd")
    seen = no_whole_reads(monkeypatch)
    with pytest.raises(MaskStepMemoryRefused) as refused:
        scan_masks(inventory, root, memory_limit=256 << 10)
    assert seen == []
    message = str(refused.value)
    assert message.startswith("the masks of a.tif cannot be read within the memory limit")
    assert "No pixel was read and nothing was written." in message
    assert message.endswith(f"({MASK_STEP_MEMORY})")
    monkeypatch.undo()
    assert scan_masks(inventory, root, memory_limit=1 << 30).images == 1  # fits: read whole


def test_a_band_of_one_row_over_half_the_limit_is_refused(tmp_path, monkeypatch):
    root, inventory = _wide(tmp_path, 40_000)
    seen = no_whole_reads(monkeypatch)
    with pytest.raises(MaskStepMemoryRefused, match="a band of one row needs about"):
        scan_masks(inventory, root, memory_limit=4 * MiB)
    assert seen == []


def test_sums_that_outgrow_the_limit_are_refused_and_nothing_is_written(tmp_path):
    rng = np.random.default_rng(9)
    noise = rng.integers(1, 2**31 - 1, (600, 600)).astype(np.uint32)  # 360,000 labels
    root, inventory = _one_image(tmp_path, {"Cells": noise})
    with pytest.raises(MaskStepMemoryRefused, match="the sums of its labels need") as refused:
        scan_masks(inventory, root, memory_limit=24 * MiB)
    assert "Nothing was written." in str(refused.value)
    assert "No pixel was read" not in str(refused.value)


def test_the_step_refuses_with_its_code_and_leaves_the_earlier_report(tmp_path, monkeypatch):
    out, _, _, before = _first_report(tmp_path)

    def over(image, masks, folder, root, limit):
        raise mask_scan_windows.refuse(image, "a test")

    monkeypatch.setattr(mask_scan_windows, "plan_image", over)
    checked = check_mask_step(prepare_mask_step(None, out, memory_limit=MiB))
    assert checked.failure == UNUSABLE and checked.result is None
    (issue,) = checked.failure_issues
    assert issue.code == MASK_STEP_MEMORY and "a test" in issue.message
    assert _outputs(out) == before
    assert validate_masks(None, out).failure == UNUSABLE  # 1 GiB: the test's plan refuses


@pytest.mark.parametrize("limit", [0, -1, 1.5, True, "1GiB"])
def test_a_memory_limit_that_is_not_a_whole_number_of_bytes_is_refused(tmp_path, limit):
    with pytest.raises(ValueError, match="memory_limit must be a whole number of bytes"):
        prepare_mask_step(None, tmp_path, memory_limit=limit)


# --- memory --------------------------------------------------------------------------------------


def _peak(inventory, root, limit):
    gc.collect()
    tracemalloc.start()
    try:
        report = scan_masks(inventory, root, memory_limit=limit)
        return tracemalloc.get_traced_memory()[1], report
    finally:
        tracemalloc.stop()


def test_the_measured_peak_is_within_the_limit_and_does_not_grow_with_the_area(tmp_path):
    limit = 8 * MiB
    peaks = {}
    for scale in (1, 2):  # the area quadrupled
        side = 1500 * scale
        tissue = np.zeros((side, side), np.uint8)
        tissue[side // 8 : -side // 8, side // 5 : -side // 6] = 255
        tissue[::97, :] = 0  # pieces crossing many bands
        root, inventory = _one_image(
            tmp_path / str(scale), {"Tissue": tissue}, tile=(256, 256), compression="zlib"
        )
        assert plan_reads(inventory, root.resolve(), limit)["a.tif"].route == WINDOWED
        peak, report = _peak(inventory, root, limit)
        assert peak <= limit, (scale, peak)
        assert report.types["Tissue"].objects == 1
        peaks[scale] = peak
    assert peaks[2] <= peaks[1] * 1.10 + MiB  # bands of the same height: the peak stays


def test_the_binary_rule_on_every_label_stays_within_the_limit(tmp_path):
    # Before the fix every band's distinct values were united in one set: 2.25 million
    # labels held about 200 MiB here. Only the smallest values the rule needs are kept now.
    side, limit = 1500, 8 * MiB
    labels = np.random.default_rng(0).permutation(side * side).astype(np.uint32) + 1
    root, inventory = _one_image(
        tmp_path, {"Region": labels.reshape(side, side)}, tile=(256, 256), compression="zlib"
    )
    del labels
    binary = SimpleNamespace(representation="binary", source_type="Region")
    description = SimpleNamespace(masks={"Region": binary})
    (found,) = inventory.files
    assert plan_file(found, inventory.folder, root.resolve(), limit).route == WINDOWED
    gc.collect()
    tracemalloc.start()
    try:
        refused = binary_refusals(description, inventory, root, memory_limit=limit)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak <= limit, peak
    (issue,) = refused.values()
    assert "[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, ...]" in issue.message
    assert binary_refusals(description, inventory, root) == refused  # the whole-plane route


WORST_DTYPES = [bool, np.uint8, np.int8, np.uint16, np.int16, np.uint32, np.int32, np.int64]


def _most_labels(side, dtype, spread):
    """As many labels as the pixel type can hold (one per pixel at most), grouped or spread."""
    pixels = side * side
    if dtype is bool:
        return np.random.default_rng(1).random((side, side)) < 0.5
    top = min(pixels, mask_scan_windows.LARGEST_LABEL, int(np.iinfo(dtype).max))
    if spread:  # every label scattered over the plane (counted in its box)
        labels = np.random.default_rng(2).permutation(pixels) % top + 1
    else:  # each label a short run, labels side by side
        labels = np.arange(pixels) // -(-pixels // top) + 1
    return labels.reshape(side, side).astype(dtype)


@pytest.mark.parametrize("spread", [False, True], ids=["grouped", "spread"])
@pytest.mark.parametrize("dtype", WORST_DTYPES, ids=lambda d: np.dtype(d).name)
def test_the_whole_plane_plan_bounds_the_scan_of_the_most_labels(tmp_path, dtype, spread):
    # The plan is read from the headers only; on masks with every label their pixel type can
    # hold, and as many pairs of labels as pixels (one mask the other's transpose), the
    # measured peak of the whole-plane route (reads included) stays within it.
    side = 256 if dtype is np.uint16 else 128  # uint16: all 65,535 labels (tracemalloc is slow)
    cells = _most_labels(side, dtype, spread)
    root, inventory = _one_image(
        tmp_path, {"Cells": cells, "Nuclei": np.ascontiguousarray(cells.T)}
    )
    estimate = _whole_plan(inventory, root)
    assert plan_reads(inventory, root.resolve(), estimate)["a.tif"].route == WHOLE_PLANE
    peak, _ = _peak(inventory, root, estimate)
    assert peak <= estimate, (peak, estimate)
    print(
        f"whole-plane plan {np.dtype(dtype).name} spread={spread}: peak/plan {peak / estimate:.3f}"
    )
    description = SimpleNamespace(
        masks={"Cells": SimpleNamespace(representation="binary", source_type="Cells")}
    )
    (found,) = [f for f in inventory.files if f.mask_type == "Cells"]
    alone = plan_file(found, inventory.folder, root.resolve(), estimate).estimate
    gc.collect()
    tracemalloc.start()
    try:
        binary_refusals(description, inventory, root, memory_limit=alone)
        assert tracemalloc.get_traced_memory()[1] <= alone
    finally:
        tracemalloc.stop()


def _stack_layout(tmp_path, layout):
    """One mask of 16 planes of 256 x 256 noise, stored so that one plane's read decodes all."""
    side, planes = 256, 16
    stack = np.random.default_rng(3).integers(0, 256, (planes, side, side)).astype(np.uint8)
    root = tmp_path / "exp"
    if layout == "zarr":
        pytest.importorskip("zarr")
        from zarr_tree import write_labels, write_ngff

        blank = np.zeros((1, planes, side, side), np.uint8)
        image = write_ngff(root / "ctrl" / "a.ome.zarr", blank, "ctyx")
        write_labels(image, {"cells": stack}, "tyx", chunks=stack.shape)
        inventory = preflight(root, bind_headers=True).masks
        return root, inventory, "ctrl/a.ome.zarr", planes * side * side
    folder = tmp_path / "masks"
    root.mkdir(parents=True)
    (folder / "Cells").mkdir(parents=True)
    tifffile.imwrite(root / "a.tif", np.zeros(stack.shape, np.uint8), metadata={"axes": "ZYX"})
    path = folder / "Cells" / "a.tif"
    depth = {"volumetric": planes, "deep_tiles": 4 * planes}.get(layout)
    write = {} if depth is None else {"volumetric": True, "tile": (depth, 64, 64)}
    if layout == "truncated":  # one IFD for the whole contiguous stack
        write = {"truncate": True}
    if layout == "truncated_imagej":
        tifffile.imwrite(path, stack, imagej=True, truncate=True, metadata={"axes": "ZYX"})
    else:
        tifffile.imwrite(path, stack, metadata={"axes": "ZYX"}, **write)
    inventory = preflight(root, masks_folder=folder, bind_headers=True).masks
    # Volumetric tiles are decoded padded to their depth; the one IFD of a truncated stack is
    # read at its place in the file, and only the plane (issue #71).
    decoded = (depth or 1) * side * side
    return root, inventory, "a.tif", decoded


@pytest.mark.parametrize(
    "layout",
    ["pages", "volumetric", "deep_tiles", "truncated", "truncated_imagej", "zarr"],
)
def test_the_whole_plane_plan_counts_what_one_plane_read_decodes(tmp_path, layout):
    # Review of PR #670: a volumetric TIFF's tiles and an OME-Zarr chunk of many planes are
    # decoded whole for one plane; the plan counts it, so at a limit equal to the plan the
    # step stays within it (it measured 3 to 5.6 times over before).
    root, inventory, image, decoded = _stack_layout(tmp_path, layout)
    (found,) = inventory.files
    assert plane_read_pixels(found, inventory.folder, root.resolve()) == decoded
    estimate = _whole_plan(inventory, root, image)
    assert plan_reads(inventory, root.resolve(), estimate)[image].route == WHOLE_PLANE
    peak, report = _peak(inventory, root, estimate)
    assert peak <= estimate, (peak, estimate)
    assert report.images == 1
    # below the plan, the same mask is read by window (or refused), never whole
    seen = []
    try:
        seen.append(plan_reads(inventory, root.resolve(), estimate - 1)[image].route)
    except MaskStepMemoryRefused:
        seen.append("refused")
    assert seen[0] != WHOLE_PLANE


def test_a_plane_taken_from_a_tiff_read_whole_does_not_keep_the_stack(tmp_path):
    root, inventory, _, _ = _stack_layout(tmp_path, "volumetric")
    (found,) = inventory.files
    plane = whole_reads.read_mask_plane(found, inventory.folder, root.resolve(), z=3)
    assert plane.shape == (256, 256) and plane.base is None  # its own copy


def test_camera_size_masks_are_planned_whole_at_the_default_limit(tmp_path):
    # The plan's bound, from headers: 4096 x 4096 masks of 8 or 16 bits take the whole-plane
    # route under 1 GiB (two uint8 masks: at most 255 x 255 pairs; one uint16 mask: no pairs).
    def plan(shapes_dtypes):
        masks = {
            name: MaskFile(
                "a.tif", name, f"{name}/a.tif", FOLDER, shape, np.dtype(dtype), axes="YX"
            )
            for name, (shape, dtype) in shapes_dtypes.items()
        }
        planes = {name: math.prod(shape) for name, (shape, _) in shapes_dtypes.items()}
        return mask_scan_windows.whole_plane_estimate(masks, decoded=planes)

    big = (4096, 4096)
    assert plan({"A": (big, np.uint8), "B": (big, np.uint8)}) <= 1 << 30
    assert plan({"A": (big, np.uint16)}) <= 1 << 30
    assert (
        plan({"A": ((2048, 2048), np.uint16)} | {k: ((2048, 2048), np.uint16) for k in "BC"})
        <= 1 << 30
    )
    # two 4096 x 4096 uint16 masks can share a pair of labels per pixel: windowed
    assert plan({"A": (big, np.uint16), "B": (big, np.uint16)}) > 1 << 30


def test_the_masks_command_takes_the_memory_limit(tmp_path, capsys):
    from described_tree import main_described

    out, _, _, before = _first_report(tmp_path)
    capsys.readouterr()
    assert main_described(["masks", "--output", str(out), "--memory-limit", "4KiB"]) == 1
    printed = capsys.readouterr().out
    assert MASK_STEP_MEMORY in printed and "a band of one row needs about" in printed
    assert _outputs(out) == before
    assert main_described(["masks", "--output", str(out), "--memory-limit", "1GiB"]) == 0
