"""Objects and those the image border cuts, counted while the mask step reads (contract §15.1).

What these tests hold: an object is one label of one plane, in however many pieces and however
small; the cut ones are those of the one border rule; bands of rows give the counts of the whole
plane; each time point is counted, depth slices are not; ``mask_relationships.json`` is the same.
"""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing import border_labels, preflight, scan_masks
from morphobricks_preprocessing.whole_objects import B_IN_SET, BorderLabels, PlaneObjects
from test_mask_pieces import DTYPES, random_mask
from test_mask_scan import write_experiment
from test_mask_step_windows import ROWS, bands, forced  # noqa: F401 (a fixture)
from tiff_tree import write_data

MASK = np.zeros((64, 64), np.uint16)
MASK[0, 5:9] = 1  # the first row
MASK[60:64, 20] = 2  # the last row
MASK[30:33, 0] = 3  # the first column
MASK[30:33, 63] = 4  # the last column
MASK[10:20, 10:20] = 5
MASK[40, 40] = 6  # one pixel
MASK[25, 25] = MASK[50, 50] = 7  # two pieces, both inside
MASK[1, 40] = 8  # beside the border, not on it
MASK[45, 30] = MASK[63, 30] = 9  # two pieces, one on the border


def scanned(root, folder, **options):
    inventory = preflight(root, masks_folder=folder, bind_headers=True).masks
    return scan_masks(inventory, root, **options)


@pytest.mark.parametrize("dtype", DTYPES)
def test_bands_give_the_labels_of_the_one_border_rule(dtype):
    rng = np.random.default_rng(11)
    for _ in range(60):
        mask = random_mask(rng, dtype)
        for rows in ROWS:
            border = BorderLabels()
            for band in bands(mask, rows):
                border.add(band)
            assert border.count() == len(border_labels(mask)), rows


def test_a_label_on_a_seam_between_bands_is_not_on_the_border():
    mask = np.zeros((9, 9), np.uint8)
    mask[2, 4] = mask[3, 4] = 1
    border = BorderLabels()
    for band in bands(mask, 3):
        border.add(band)
        assert border.count() == int(band[-1].any())  # the last row seen, until a band follows
    assert border.count() == 0


def test_the_labels_held_count_in_the_memory_of_the_sums():
    border = BorderLabels()
    assert border.nbytes == 0
    border.add(np.arange(1, 13, dtype=np.int32).reshape(3, 4))
    assert border.nbytes == B_IN_SET * (8 + 4)


@pytest.mark.parametrize("rows", [None, *ROWS])
def test_the_scan_counts_objects_and_cut_ones(tmp_path, forced, rows):  # noqa: F811
    root, folder = write_experiment(tmp_path, {"Cells": MASK, "Empty": np.zeros_like(MASK)})
    options = {}
    if rows is not None:
        forced(rows)
        options = {"memory_limit": 1}
    report = scanned(root, folder, **options)
    found = {(o.image, o.mask_type): o.planes for o in report.objects}
    assert found == {
        (image, name): (PlaneObjects(*counts),)
        for image in ("ctrl/a.tif", "drug/a.tif")
        for name, counts in (("Cells", (9, 5)), ("Empty", (0, 0)))
    }
    assert found["ctrl/a.tif", "Cells"][0].whole == 4


def test_the_counts_are_not_in_the_report_file(tmp_path):
    root, folder = write_experiment(tmp_path, {"Cells": MASK})
    report = scanned(root, folder).to_dict()
    assert set(report) == {
        "report_version", "thresholds", "images", "masks", "hierarchy", "same_objects",
        "relationships", "pairs", "versions",
    }  # fmt: skip
    assert set(report["masks"]["Cells"]) == {
        "kind", "images", "objects", "median_pieces_per_label",
    }  # fmt: skip


@pytest.mark.parametrize("windowed", [False, True])
@pytest.mark.parametrize(
    ("axes", "planes"),
    [("TYX", (PlaneObjects(9, 5), PlaneObjects(1, 0), PlaneObjects(0, 0))), ("ZYX", None)],
)
def test_each_time_point_is_counted_and_depth_slices_are_not(
    tmp_path, forced, axes, planes, windowed  # noqa: F811
):  # fmt: skip
    one = np.where(MASK == 5, MASK, 0)
    stack = np.stack([MASK, one, np.zeros_like(MASK)])
    root, folder = tmp_path / "exp", tmp_path / "masks"
    write_data(root / "ctrl/a.tif", np.zeros(stack.shape, np.uint8), axes=axes)
    write_data(folder / "Cells/ctrl/a.tif", stack, axes=axes)
    if windowed:
        forced(5)
    (found,) = scanned(root, folder, memory_limit=1 if windowed else None).objects
    assert found.planes == planes
