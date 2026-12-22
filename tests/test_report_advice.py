"""What the report counts and advises: whole stacks, harmless files, masks too large to read."""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing.mask_scan import MaskReport, MaskTypeSummary
from morphobricks_preprocessing.mask_scan_windows import refuse
from morphobricks_preprocessing.mask_text import mask_type_rows, stack_objects
from morphobricks_preprocessing.report_page_actions import _importance
from morphobricks_preprocessing.whole_objects import ImageObjects, PlaneObjects, VolumeLabels


def test_a_label_counts_once_in_a_stack_and_once_in_each_time_point():
    volume = VolumeLabels(times=2)
    planes = ([1, 2], [1], [2, 3], [1], [3], [])  # z0t0 z0t1 z1t0 z1t1 z2t0 z2t1
    for labels in planes:
        volume.add({"Nuclei": np.array(labels, np.uint16), "Empty": np.array([], np.uint16)})
    assert volume.counts() == {"Nuclei": (3, 1), "Empty": (0, 0)}


def test_planes_and_stacks_have_their_own_columns():
    kinds = {n: MaskTypeSummary(n, "instances", 1, k, 1.0) for n, k in (("A", 9), ("B", 4))}
    flat = ImageObjects("i", "B", (PlaneObjects(4, 0),))
    report = MaskReport(1, kinds, objects=(ImageObjects("i", "A", None, (3, 2)), flat))
    assert stack_objects(report, "A") == 5 and stack_objects(report, "B") is None
    assert [row[3:5] for row in mask_type_rows(report)[1:]] == [["5", "9"], ["4", "-"]]
    only = MaskReport(1, {"B": kinds["B"]}, objects=(flat,))
    assert mask_type_rows(only)[0][2:] == ["Images", "Objects", "Median pieces per label"]


@pytest.mark.parametrize(
    ("code", "paths", "kind"),
    [
        ("non_tiff_file", ["README.md", "make.py"], "know"),
        ("non_tiff_file", ["README.md", "slide.NDPI"], "check"),
        ("empty_folder", ["old"], "know"),
        ("anything_else", ["a.tif"], "check"),
    ],
)
def test_harmless_files_are_to_know_and_possible_images_to_check(code, paths, kind):
    found, title = _importance(code, [{"paths": paths}])
    assert found == kind and "tiff" not in title.lower()


def test_masks_already_read_in_parts_are_not_told_to_change_format():
    plain = refuse("a.tif", "too large")
    assert "OME-Zarr" in str(plain) and "OME-Zarr" in plain.action
    other = refuse("a.zarr", "too large", advice=": at least 2.0 GiB")
    assert "OME-Zarr" not in str(other)
    assert other.action == "Allow more memory: at least 2.0 GiB."
