"""What the report counts and advises: whole stacks, harmless files, masks too large to read."""

from __future__ import annotations

import re

import numpy as np
import pytest

from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.cli_run_options import parse_size
from morphobricks_preprocessing.mask_scan import MaskReport, MaskTypeSummary
from morphobricks_preprocessing.mask_scan_windows import (
    MaskStepMemoryRefused,
    limit_text,
    plan_reads,
    refuse,
)
from morphobricks_preprocessing.mask_text import (
    mask_report_summary,
    mask_type_rows,
    stack_objects,
)
from morphobricks_preprocessing.report_page_model import About, Action
from morphobricks_preprocessing.report_page_sections import is_note
from morphobricks_preprocessing.report_page_unread import title_of
from morphobricks_preprocessing.whole_objects import ImageObjects, PlaneObjects, VolumeLabels
from test_mask_step_windows_route import _one_image

ONLY_IF = texts("mask_text")("only_if")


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
    ("code", "note"), [("files_beside_images", True), ("empty_folder", True), ("else", False)]
)
def test_harmless_files_are_a_note_and_any_other_warning_to_check(code, note):
    assert is_note(Action("", "", (), About(code))) is note
    assert not is_note(Action("", "", (), About(code), error=True))
    assert "tiff" not in title_of(code).lower()


def test_masks_already_read_in_parts_are_not_told_to_change_format():
    plain = refuse("a.tif", "too large")
    assert "OME-Zarr" in str(plain) and "OME-Zarr" in plain.action
    other = refuse("a.zarr", "too large", advice=": at least 2.0 GiB")
    assert "OME-Zarr" not in str(other)
    assert other.action == "Allow more memory: at least 2.0 GiB."


def test_the_memory_named_can_be_typed_as_it_is_and_is_enough(tmp_path):
    side = 3072
    labels = np.zeros((side, side), np.uint16)
    labels[100:900, 100:900] = 1
    root, inventory = _one_image(tmp_path, {"Cells": labels}, tile=(1024, 1024), compression="zlib")
    with pytest.raises(MaskStepMemoryRefused) as refused:
        plan_reads(inventory, root, 16 * 2**20)
    typed = re.search(r"at least (\S+), and more is faster", refused.value.action).group(1)
    assert re.fullmatch(r"[0-9]+MiB", typed)
    (plan,) = plan_reads(inventory, root, parse_size(typed)).values()
    assert plan.rows >= 1
    assert [limit_text(n) for n in (1, 2**20, 2**20 + 1)] == ["1MiB", "1MiB", "2MiB"]


def test_the_printed_count_of_a_stack_says_when_it_is_not_the_number_of_objects():
    kinds = {n: MaskTypeSummary(n, "instances", 1, k, 1.0) for n, k in (("A", 9), ("B", 4))}
    flat = ImageObjects("i", "B", (PlaneObjects(4, 0),))
    deep = mask_report_summary(
        MaskReport(1, kinds, objects=(ImageObjects("i", "A", None, (5,)), flat))
    )
    assert "5 different labels in the whole Z-stacks" in deep and "in 3-D" not in deep
    assert deep.count(ONLY_IF) == 1
    assert ONLY_IF not in mask_report_summary(MaskReport(1, {"B": kinds["B"]}, objects=(flat,)))
