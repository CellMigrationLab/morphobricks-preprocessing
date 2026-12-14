"""The windowed mask step equals the whole-plane mask step exactly (roadmap B5).

Every quantity the mask step computes is summed over full-width bands of rows
(:mod:`morphobricks_preprocessing.mask_stream`) and must equal the whole plane's: the pieces of
every label (a streamed union over the bands' seams), the pair counts, the label checks and
their messages, the binary rule's distinct values, and the report's bytes. The bands' height is
a test parameter here (``forced``), so that every structure crosses many band borders.
"""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import mask_scan_windows, pair_counts, piece_counts, preflight
from morphobricks_preprocessing.mask_representation import KEPT_VALUES, _distinct
from morphobricks_preprocessing.mask_rules import (
    MaskContradictsRepresentationError,
    binary_values_broken,
    check_binary_values,
)
from morphobricks_preprocessing.mask_scan import mask_thresholds, scan_masks, write_mask_report
from morphobricks_preprocessing.mask_scan_windows import ImageReads, _pair_counts
from morphobricks_preprocessing.mask_stream import (
    LabelRange,
    PairStream,
    PieceStream,
    Tally,
    label_sizes,
)
from morphobricks_preprocessing.masks import check_labels
from test_mask_pieces import DTYPES, random_mask
from test_mask_scan import hierarchy_masks, write_experiment

ROWS = (1, 2, 3, 5, 8, 1000)
HUGE = 1 << 40


def bands(mask, rows):
    return [mask[y : y + rows] for y in range(0, mask.shape[0], rows)]


@pytest.fixture
def forced(monkeypatch):
    """Return a setter forcing the windowed route with bands of ``rows`` rows."""
    planned = mask_scan_windows.plan_image

    def force(rows):
        def plan(image, masks, folder, root, limit):
            planned(image, masks, folder, root, HUGE)  # the headers are still opened and checked
            return ImageReads(mask_scan_windows.WINDOWED, rows, 0, HUGE)

        monkeypatch.setattr(mask_scan_windows, "plan_image", plan)

    return force


# --- the kernels ------------------------------------------------------------------------------


@pytest.mark.parametrize("dtype", DTYPES)
def test_streamed_pieces_equal_piece_counts_for_every_band_height(dtype):
    rng = np.random.default_rng(5)
    for _ in range(150):
        mask = random_mask(rng, dtype)
        labels, counts = piece_counts(mask)
        for rows in ROWS:
            stream = PieceStream()
            for band in bands(mask, rows):
                stream.add(band)
            found_labels, found_counts = stream.counts()
            assert found_labels.tolist() == labels.astype(np.int64).tolist(), rows
            assert found_counts.dtype == counts.dtype
            assert found_counts.tobytes() == counts.tobytes(), rows


def test_pieces_joined_only_across_seams_far_apart_are_one_piece():
    # A U shape: its two arms meet only in the last row, many bands below their tops.
    mask = np.zeros((40, 9), np.uint8)
    mask[:, 0] = mask[:, 8] = mask[39, :] = 3
    mask[5:30:2, 4] = 3  # a dotted line, every dot its own piece
    mask[10, 2:4] = 3  # touches the dotted line at a corner only
    for rows in ROWS:
        stream = PieceStream()
        for band in bands(mask, rows):
            stream.add(band)
        assert stream.counts()[1].tolist() == piece_counts(mask)[1].tolist()


def _pair_sums(child, parent, rows):
    names = ("child", "parent")
    sizes = {name: Tally() for name in names}
    stream = PairStream()
    for c, p in zip(bands(child, rows), bands(parent, rows), strict=True):
        sizes["child"].add(*label_sizes(c))
        sizes["parent"].add(*label_sizes(p))
        stream.add(c, p)
    return _pair_counts(names, sizes, {names: stream}, mask_thresholds())


def test_streamed_pair_counts_equal_pair_counts_both_ways():
    rng = np.random.default_rng(7)
    for _ in range(120):
        dtype = DTYPES[rng.integers(len(DTYPES))]
        child = random_mask(rng, dtype)
        parent = random_mask(rng, DTYPES[rng.integers(len(DTYPES))])
        parent = np.resize(parent, child.shape)
        for rows in ROWS[:4]:
            found = _pair_sums(child, parent, rows)
            assert found[("child", "parent")] == pair_counts(child, parent), rows
            assert found[("parent", "child")] == pair_counts(parent, child), rows


@pytest.mark.parametrize(
    "plane",
    [
        np.array([[0, 1], [2, -3]], np.int16),
        np.array([[0, 2**31], [1, 2]], np.uint32),
        np.array([[0, 1.5], [1, 2]], np.float32),
        np.array([[True, False]]),
        np.array([[0, 5], [7, 2**31 - 1]], np.int64),
        np.array([[-1, -7], [2**31, 0]], np.int64),
    ],
)
def test_the_label_check_on_the_bands_extremes_is_the_whole_planes(plane):
    for rows in (1, 2):
        found = LabelRange()
        for band in bands(plane, rows):
            found.add(band)
        try:
            check_labels(plane, "the mask x")
        except ValueError as exc:
            assert not found.valid()
            with pytest.raises(ValueError) as again:
                check_labels(found.extremes(), "the mask x")
            assert str(again.value) == str(exc)
        else:
            assert found.valid()
            check_labels(found.extremes(), "the mask x")


def test_a_tally_sums_exactly_in_int64():
    tally = Tally()
    big = np.int64(2**62)
    tally.add(np.array([5, 1, 5]), np.array([big, 1, 1]))
    tally.add(np.array([1]), np.array([-1]))
    assert tally.keys.tolist() == [1, 5]
    assert tally.values.tolist() == [0, 2**62 + 1]


# --- the scan ---------------------------------------------------------------------------------


def _scan(tmp_path, masks, images=("ctrl/a.tif", "drug/a.tif")):
    root, folder = write_experiment(tmp_path, masks, images)
    inventory = preflight(root, masks_folder=folder, bind_headers=True).masks
    assert inventory.ok, inventory.issues
    return root, inventory


def _report_bytes(report, path):
    return write_mask_report(report, path).read_bytes()


def test_the_windowed_scan_writes_the_whole_plane_report_byte_for_byte(tmp_path, forced):
    root, inventory = _scan(tmp_path, hierarchy_masks())
    whole = _report_bytes(scan_masks(inventory, root), tmp_path / "whole.json")
    for rows in ROWS:
        forced(rows)
        windowed = scan_masks(inventory, root, memory_limit=1)
        assert _report_bytes(windowed, tmp_path / f"{rows}.json") == whole, rows


def _random_set(rng, shape):
    """Masks of several kinds on one shape: labels, binary, classes, sparse, empty, full."""
    labels = np.kron(rng.integers(0, 9, (shape[0] // 3 + 1, shape[1] // 4 + 1)), np.ones((3, 4)))
    labels = labels[: shape[0], : shape[1]].astype(np.uint16)
    labels[rng.random(shape) < 0.05] = 0
    region = np.zeros(shape, bool)
    region[1:-1, 1:-1] = True
    return {
        "Labels": labels,
        "Binary": (rng.random(shape) < 0.4).astype(np.uint8) * 255,
        "Classes": rng.integers(0, 4, shape).astype(np.uint8),
        "Sparse": np.where(rng.random(shape) < 0.02, rng.integers(1, 2**31 - 1, shape), 0).astype(
            np.int32
        ),
        "Region": region,
        "Empty": np.zeros(shape, np.uint8),
        "Full": np.full(shape, 7, np.uint32),
    }


@pytest.mark.parametrize("shape", [(64, 64), (2, 30), (30, 2), (17, 23)])
def test_random_mask_sets_give_the_same_report_on_both_routes(tmp_path, forced, shape):
    import test_mask_scan

    rng = np.random.default_rng(sum(shape))
    masks = _random_set(rng, shape)
    original = test_mask_scan.SHAPE
    test_mask_scan.SHAPE = shape  # the images' shape in write_experiment
    try:
        root, inventory = _scan(tmp_path, masks)
    finally:
        test_mask_scan.SHAPE = original
    whole = scan_masks(inventory, root).to_dict()
    for rows in (1, 4, 9):
        forced(rows)
        assert scan_masks(inventory, root, memory_limit=1).to_dict() == whole, rows


def _stack_experiment(tmp_path, masks, axes):
    """One image of ``T`` time points with masks of the same planes."""
    root, folder = tmp_path / "exp", tmp_path / "masks"
    shape = next(iter(masks.values())).shape
    root.mkdir(parents=True)
    image = np.zeros(shape, np.uint8)
    tifffile.imwrite(root / "a.tif", image, photometric="minisblack", metadata={"axes": axes})
    for name, pixels in masks.items():
        (folder / name).mkdir(parents=True)
        path = folder / name / "a.tif"
        tifffile.imwrite(path, pixels, photometric="minisblack", metadata={"axes": axes})
    inventory = preflight(root, masks_folder=folder, bind_headers=True).masks
    assert inventory.ok, inventory.issues
    return root, inventory


def test_masks_with_time_points_are_scanned_plane_by_plane_on_both_routes(tmp_path, forced):
    rng = np.random.default_rng(3)
    cells = np.stack([np.kron(rng.integers(0, 5, (6, 6)), np.ones((5, 5))) for _ in range(3)])
    nuclei = np.where(rng.random(cells.shape) < 0.5, cells, 0)
    root, inventory = _stack_experiment(
        tmp_path, {"Cells": cells.astype(np.uint16), "Nuclei": nuclei.astype(np.uint16)}, "TYX"
    )
    whole = scan_masks(inventory, root).to_dict()
    for rows in (1, 7):
        forced(rows)
        assert scan_masks(inventory, root, memory_limit=1).to_dict() == whole


@pytest.mark.parametrize(
    "bad",
    [
        ("Second", -5, np.int16),  # the smallest is in a later band than the first negative
        ("Second", 2**31 + 3, np.uint32),
        ("First", -2, np.int32),
    ],
)
def test_a_label_refusal_has_the_whole_planes_message_and_order(tmp_path, forced, bad):
    name, value, dtype = bad
    first = np.ones((12, 6), dtype)
    second = np.ones((12, 6), dtype)
    target = first if name == "First" else second
    target[1, 1] = -1 if value < 0 else 2**31
    target[10, 4] = value
    root, inventory = _stack_experiment(tmp_path, {"First": first, "Second": second}, "YX")
    with pytest.raises(ValueError) as whole:
        scan_masks(inventory, root)
    for rows in (1, 3, 12):
        forced(rows)
        with pytest.raises(ValueError) as windowed:
            scan_masks(inventory, root, memory_limit=1)
        assert str(windowed.value) == str(whole.value)
    assert str(value) in str(whole.value)


# --- the binary rule's distinct values (Spec ADR 0005 BM11) -----------------------------------

BINARY_FILES = {
    "planes_3_then_7": np.stack([np.pad(np.full((2, 2), 3), 4), np.pad(np.full((2, 2), 7), 4)]),
    "3_and_7_in_far_bands": np.stack([np.r_[np.full((5, 10), 3), np.full((5, 10), 7)]] * 2),
    "negative_in_a_late_band": np.stack([np.r_[np.zeros((9, 10)), np.full((1, 10), -1)]] * 2),
    "one_value": np.stack([np.eye(10) * 9] * 2),
    "all_zero": np.zeros((2, 10, 10)),
    "many_values": np.stack([np.arange(100).reshape(10, 10)] * 2),
    "small_values_in_a_late_band": np.stack(
        [np.r_[np.arange(100, 150).reshape(5, 10), np.arange(1, 51).reshape(5, 10)]] * 2
    ),
    "eleven_values": np.stack([np.pad(np.arange(1, 12).reshape(1, 11), ((0, 9), (0, 0)))] * 2),
    "ten_values": np.stack([np.pad(np.arange(1, 11).reshape(1, 10), ((0, 9), (0, 0)))] * 2),
    "many_negatives_then_positives": np.stack(
        [np.r_[np.arange(1, 51).reshape(5, 10), -np.arange(1, 51).reshape(5, 10)]] * 2
    ),
}


BINARY_CASES = [
    (case, dtype)
    for case in sorted(BINARY_FILES)
    for dtype in (np.int16, np.uint8, np.int64)
    if not (np.dtype(dtype).kind == "u" and BINARY_FILES[case].min() < 0)
]


def _every_value_outcome(pixels: np.ndarray, path: str) -> str:
    """The binary rule's outcome on the union of every value, plane by plane (before B5)."""
    values: set[int] = set()
    for plane in pixels:
        values.update(int(v) for v in np.unique(plane))
        if binary_values_broken(values):
            break
    return _outcome(values, pixels.dtype, path)


def _outcome(values: set[int], dtype: np.dtype, path: str) -> str:
    try:
        check_binary_values(values, dtype=dtype, path=path)
    except MaskContradictsRepresentationError as exc:
        return str(exc)
    return "passes"


@pytest.mark.parametrize(("case", "dtype"), BINARY_CASES)
def test_the_binary_rule_decides_and_words_the_same_on_both_routes(tmp_path, case, dtype):
    # _distinct keeps only the smallest KEPT_VALUES values, so its set is compared on both
    # routes, and the rule's outcome (pass, or the exact message) against the rule on every
    # value of the file, as read before B5.
    pixels = BINARY_FILES[case].astype(dtype)
    root, inventory = _stack_experiment(tmp_path, {"Region": pixels}, "TYX")
    (found,) = inventory.files
    expected = _every_value_outcome(pixels, found.path)
    whole = _distinct(found, inventory.folder, root.resolve())
    assert len(whole[0]) <= KEPT_VALUES
    assert _outcome(*whole, found.path) == expected
    for rows in (1, 2, 3, 10):
        plan = ImageReads(mask_scan_windows.WINDOWED, rows, 0, HUGE)
        windowed = _distinct(found, inventory.folder, root.resolve(), plan)
        assert windowed == whole, rows
        assert _outcome(*windowed, found.path) == expected, rows


def test_ome_zarr_label_images_give_the_same_report_on_both_routes(tmp_path, forced):
    from zarr_tree import write_labels, write_ngff

    rng = np.random.default_rng(11)
    cells = np.kron(rng.integers(0, 6, (8, 9)), np.ones((5, 4), np.uint16)).astype(np.uint16)
    nuclei = np.where(rng.random(cells.shape) < 0.6, cells, 0).astype(np.uint16)
    root = tmp_path / "exp"
    image = write_ngff(root / "ctrl" / "a.ome.zarr", np.zeros((1, *cells.shape), np.uint8), "cyx")
    write_labels(image, {"cells": cells, "nuclei": nuclei}, "yx", chunks=(7, 6))
    inventory = preflight(root, bind_headers=True).masks
    assert inventory.ok and inventory.types == ("cells", "nuclei"), inventory.issues
    whole = scan_masks(inventory, root).to_dict()
    for rows in (1, 6, 13):
        forced(rows)
        assert scan_masks(inventory, root, memory_limit=1).to_dict() == whole, rows
