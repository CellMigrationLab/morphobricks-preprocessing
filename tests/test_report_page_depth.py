"""Copied slices, and objects cut by the first or last slice, on the page of a run with Z-stacks."""

from __future__ import annotations

import re
from dataclasses import replace

import numpy as np

from morphobricks_preprocessing.mask_image_sums import ImageSums
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.report_page_depth import copies_card, copies_text, ends_card
from morphobricks_preprocessing.run import report_step
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.whole_objects import ImageObjects, PlaneObjects, VolumeLabels
from test_report_page_volumes import A, B, page_of, section, stack, text

COPIED = "Neighbouring slices are the same image in 1 Z-stack"


def test_copied_slices_are_named_and_kept_by_the_mask_step(tmp_path):
    images = {A: stack((5, 32, 32)), B: stack((5, 32, 32), 1)}
    images[A][3] = images[A][2]
    masks = {path: np.ones((5, 32, 32), np.uint16) for path in images}
    out, page = page_of(tmp_path, images, masks=masks)
    for _ in range(2):
        assert COPIED in text(page) and "slices 3 and 4" in text(page)
        assert "In 1 Z-stack, 1 of 4 slices have exactly the pixels of the" in text(page)
        assert "exactly the same pixels: in 1 Z-stack" in section(page, "stacks")
        assert describe_masks(prepare_mask_step(tmp_path / "exp", out)).report
        page = (out / "report.html").read_text(encoding="utf-8")


def test_stacks_without_copies_say_so_and_an_older_page_says_not_known(tmp_path, monkeypatch):
    kept, real = [], report_step.render_report
    monkeypatch.setattr(report_step, "render_report", lambda *a: kept.append(a) or real(*a))
    _, page = page_of(tmp_path, {A: stack((3, 16, 16))})
    assert "exactly the same pixels: in no Z-stack" in section(page, "stacks")
    ((inputs, _),) = kept
    older = replace(inputs, stacks=replace(inputs.stacks, copies=None))
    assert copies_card(inputs) == copies_card(older) == []
    assert "is not known" in copies_text(older)


def boxes(*spans):
    """Return a mask of 10 slices with one object in each ``(first, last)`` range of slices."""
    mask = np.zeros((10, 64, 64), np.uint16)
    for label, (first, last) in enumerate(spans, 1):
        mask[first : last + 1, 6 * label : 6 * label + 3, 10:20] = label
    return mask


def after_masks(tmp_path, masks):
    images = {path: stack((10, 64, 64), i) for i, path in enumerate(masks)}
    out, _ = page_of(tmp_path, images, masks=masks)
    assert describe_masks(prepare_mask_step(tmp_path / "exp", out)).report
    return text((out / "report.html").read_text(encoding="utf-8"))


def test_objects_on_an_end_slice_have_a_card_with_count_and_share(tmp_path):
    told = after_masks(
        tmp_path, {A: boxes((0, 3), (0, 9), (2, 5), (4, 9)), B: boxes((1, 8), (2, 4))}
    )
    assert "Objects cut by the first or last slice: Nuclei, 3 of 6" in told
    assert re.search(r"Nuclei \S+ 4 3 75 % 2 2 Nuclei \S+ 2 0 0 % 0 0", told)
    assert "the first or last slice cuts 3 of 6 (50 %)" in told
    assert "only if an object keeps its label from slice to slice" in told


def test_a_small_share_is_a_line_and_no_card(tmp_path, monkeypatch):
    kept, real = [], report_step.render_report
    monkeypatch.setattr(report_step, "render_report", lambda *a: kept.append(a[0]) or real(*a))
    inside = [(2, 5)] * 9
    told = after_masks(tmp_path, {A: boxes((0, 3), *inside[1:]), B: boxes(*inside)})
    assert "Objects cut by the first or last slice" in told  # 1 of 9 in one condition: 11 %
    assert "the first or last slice cuts 1 of 18 (6 %)" in told
    limits = ReportLimits(cut_objects_limit=0.12)
    assert ends_card(kept[-1]) and ends_card(replace(kept[-1], limits=limits)) == []
    for limit, said in ((0.105, "10.5 %"), (0.005, "0.5 %")):
        (card,) = ends_card(replace(kept[-1], limits=ReportLimits(cut_objects_limit=limit)))
        assert f"Shown from {said} of the objects" in card.body
    clean = after_masks(tmp_path / "clean", {A: boxes(*inside), B: boxes(*inside)})
    assert "The first or last slice cuts objects" not in clean
    assert "the first or last slice cuts 0 of 18 (0 %)" in clean


def test_each_time_point_has_its_own_ends_and_the_record_keeps_them():
    volume = VolumeLabels(2)
    for labels in ([1, 2], [], [2, 3], [5], [3], [5, 6]):  # two time points, three slices
        volume.add({"cells": np.array(labels, np.int64)})
    assert volume.counts() == {"cells": (3, 2)}
    assert volume.ends("cells") == ((2, 1, 3), (0, 2, 2))
    objects = (
        ImageObjects("a.tif", "cells", None, (3, 2), volume.ends("cells")),
        ImageObjects("a.tif", "flat", (PlaneObjects(3, 1),)),
    )
    sums = ImageSums({}, {}, {}, objects, ())
    assert ImageSums.from_dict("a.tif", sums.to_dict()) == sums


def test_nothing_is_said_without_masks_of_z_stacks(tmp_path, monkeypatch):
    kept, real = [], report_step.render_report
    monkeypatch.setattr(report_step, "render_report", lambda *a: kept.append(a) or real(*a))
    page_of(tmp_path, {A: stack((3, 16, 16))})
    assert ends_card(kept[0][0]) == []
