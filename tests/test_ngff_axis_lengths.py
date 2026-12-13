"""Reordered OME-Zarr images are measured by role, not by axis letters (issues #388, #452)."""

import numpy as np
import pytest

from morphobricks_preprocessing import AxisMapping, check_mapping, inspect_image, review_axes
from morphobricks_preprocessing.axes import axis_length_ranges, plane_count_range
from tiff_tree import write_data
from zarr_tree import write_ngff

pytest.importorskip("zarr")


def ngff(tmp_path, name, shape, axes):
    store = write_ngff(tmp_path / name, np.zeros(shape, np.uint8), axes)
    return inspect_image(store, name)


def tiff(tmp_path, name, shape, axes):
    path = write_data(tmp_path / name, np.zeros(shape, np.uint8), axes=axes, imagej=True)
    return inspect_image(path, name)


def codes(issues):
    return [issue.code for issue in issues]


# Issue #452: the singleton-length check -----------------------------------------------------


def test_a_reordered_image_with_one_unassigned_plane_is_accepted(tmp_path):
    # T has one plane and no role; the store keeps C before T.
    reordered = ngff(tmp_path, "c.ome.zarr", (2, 1, 8, 8), "ctyx")
    review = review_axes([reordered], AxisMapping("TCYX", (None, "C", "Y", "X")))
    assert not review.issues
    assert review.file_mappings["c.ome.zarr"].roles == ("C", None, "Y", "X")


def test_reordered_and_same_order_images_together_are_accepted(tmp_path):
    files = [
        ngff(tmp_path, "c.ome.zarr", (2, 1, 8, 8), "ctyx"),
        ngff(tmp_path, "e.ome.zarr", (1, 2, 8, 8), "tcyx"),
        tiff(tmp_path, "t.tif", (2, 8, 8), "CYX"),  # no T axis, confirmed as one plane
    ]
    mapping = AxisMapping("TCYX", (None, "C", "Y", "X"))
    review = review_axes(files, mapping, missing_as_singleton=True)
    assert not review.issues
    assert set(review.file_mappings) == {"c.ome.zarr", "e.ome.zarr", "t.tif"}


def test_an_unassigned_axis_with_several_planes_is_still_refused(tmp_path):
    reordered = ngff(tmp_path, "c.ome.zarr", (2, 1, 8, 8), "ctyx")
    long_tiff = tiff(tmp_path, "t.tif", (3, 2, 8, 8), "TCYX")
    review = review_axes([reordered, long_tiff], AxisMapping("TCYX", (None, "C", "Y", "X")))
    (unassigned,) = [i for i in review.issues if i.code == "unassigned_axis"]
    assert unassigned.paths == ("t.tif",)


def test_a_reordered_image_with_several_unassigned_planes_is_still_refused(tmp_path):
    reordered = ngff(tmp_path, "c.ome.zarr", (2, 3, 8, 8), "ctyx")
    review = review_axes([reordered], AxisMapping("TCYX", (None, "C", "Y", "X")))
    assert "ome_zarr_axes_mismatch" in codes(review.issues)
    assert "c.ome.zarr" not in review.file_mappings


def test_check_mapping_still_refuses_an_unassigned_axis_with_several_planes(tmp_path):
    # Review of #452: an image that does not fit is still measured by its axis letters.
    same_order = ngff(tmp_path, "a.ome.zarr", (3, 2, 8, 8), "tcyx")
    issues = check_mapping(AxisMapping("TCYX", (None, "C", "Y", "X")), [same_order])
    assert codes(issues) == ["unassigned_axis"]
    assert issues[0].paths == ("a.ome.zarr",)


def test_roles_chosen_for_a_reordered_arrangement_still_refuse_an_unassigned_axis(tmp_path):
    # The notebook's scan checks roles chosen for the image's own arrangement this way.
    reordered = ngff(tmp_path, "b.ome.zarr", (2, 3, 8, 8), "ctyx")
    issues = check_mapping(AxisMapping("CTYX", ("C", None, "Y", "X")), [reordered])
    assert codes(issues) == ["unassigned_axis"]


# Issue #388: the axis-length summary ------------------------------------------------------


def test_axis_lengths_of_reordered_images_are_matched_by_role(tmp_path):
    files = [
        ngff(tmp_path, "a.ome.zarr", (1, 2, 6, 8), "tcyx"),
        ngff(tmp_path, "b.ome.zarr", (2, 7, 6, 8), "ctyx"),
    ]
    mapping = AxisMapping("TCYX", "TCYX")
    assert axis_length_ranges(mapping, files) == [(1, 7), (2, 2), (6, 6), (8, 8)]
    assert plane_count_range(mapping, files) == (2, 14)


def test_axis_lengths_of_tiffs_and_reordered_images_together(tmp_path):
    files = [
        tiff(tmp_path, "t.tif", (3, 2, 6, 8), "TCYX"),
        ngff(tmp_path, "b.ome.zarr", (2, 5, 6, 8), "ctyx"),
        ngff(tmp_path, "n.ome.zarr", (2, 6, 8), "cyx"),  # no T: one time point
    ]
    mapping = AxisMapping("TCYX", "TCYX")
    assert axis_length_ranges(mapping, files) == [(1, 5), (2, 2), (6, 6), (8, 8)]
    assert plane_count_range(mapping, files) == (2, 10)


def test_an_image_whose_declaration_does_not_fit_is_left_out(tmp_path):
    files = [
        ngff(tmp_path, "a.ome.zarr", (1, 2, 6, 8), "tcyx"),
        ngff(tmp_path, "z.ome.zarr", (4, 2, 6, 8), "zcyx"),  # Z is not an experiment role
    ]
    mapping = AxisMapping("TCYX", "TCYX")
    assert axis_length_ranges(mapping, files) == [(1, 1), (2, 2), (6, 6), (8, 8)]
    assert plane_count_range(mapping, files) == (2, 2)
