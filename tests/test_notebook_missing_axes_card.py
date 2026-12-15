"""The missing-axes card follows the roles as edited (#516).

An image lacking some of the experiment's dimensions is read as having one plane along them
only once the user confirms it. The card asking that question must show, for the roles as
they are now, exactly the images the axis check refuses without the answer; an answer given
for some images and roles is asked again when they change.
"""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.axis_review import lacking_axes, review_axes
from morphobricks_preprocessing.metadata import inspect_images
from tiff_tree import write_data


def _tree(root):
    write_data(root / "a/a.tif", np.zeros((2, 8, 8), np.uint8), axes="QYX")  # Q: no known role
    write_data(root / "b/b.tif", np.zeros((8, 8), np.uint8), axes="YX")
    return root


def _codes(review):
    return [i.code for i in review.issues]


def test_lacking_axes_names_exactly_the_images_the_review_refuses(tmp_path):
    root = _tree(tmp_path / "exp")
    report = inspect_images(root, ["a/a.tif", "b/b.tif"])
    for roles in ("-YX", "TYX", "ZYX", "CYX"):
        mapping = AxisMapping("QYX", roles)
        refused = {
            p
            for i in review_axes(report, mapping).issues
            if i.code == "missing_axes"
            for p in i.paths
        }
        assert set(lacking_axes(report.files, mapping)) == refused == {"b/b.tif"}
    assert lacking_axes(report.files, AxisMapping("QYX", "TYX")) == {"b/b.tif": "T"}
    assert lacking_axes(report.files, AxisMapping("QYX", "-YX")) == {"b/b.tif": ""}


pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from morphobricks_preprocessing.notebook_style import is_visible  # noqa: E402
from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook  # noqa: E402


def _checked(root):
    nb = PreprocessingNotebook(str(root))
    nb.axis_step()
    nb.check_button.click()
    assert nb.mapping is not None and nb.mapping.axes == "QYX"
    return nb


def test_assigning_a_role_shows_the_card_for_the_images_now_lacking_it(tmp_path):
    nb = _checked(_tree(tmp_path / "exp"))
    nb.role_dropdowns[0].value = "-"
    assert is_visible(nb.missing_card)  # the check refuses b.tif without the answer
    assert "missing_axes" in nb.axis_status.value or "lack some" in nb.axis_status.value
    nb.role_dropdowns[0].value = "T"
    assert is_visible(nb.missing_card)
    assert "b/b.tif" in nb.missing_note.value and "T (time)" in nb.missing_note.value
    nb.missing_as_singleton.button.click()  # the user's answer, for b.tif lacking T
    assert nb.missing_as_singleton.value
    assert "lack some of the dimensions" not in nb.axis_status.value


def test_an_answer_is_asked_again_when_the_roles_lacked_change(tmp_path):
    nb = _checked(_tree(tmp_path / "exp"))
    nb.role_dropdowns[0].value = "T"
    nb.missing_as_singleton.button.click()
    assert nb.missing_as_singleton.value
    nb.role_dropdowns[0].value = "Z"  # b.tif now lacks Z, which the user never confirmed
    assert not nb.missing_as_singleton.value
    assert is_visible(nb.missing_card) and "Z (depth)" in nb.missing_note.value
    assert "lack some of the dimensions" in nb.axis_status.value
    nb.missing_as_singleton.button.click()
    nb.role_dropdowns[1].value = "Y"  # an edit that changes nothing lacked keeps the answer
    assert nb.missing_as_singleton.value


def test_the_card_is_hidden_and_its_text_cleared_when_nothing_is_lacking(tmp_path):
    nb = _checked(_tree(tmp_path / "exp"))
    nb.role_dropdowns[0].value = "T"
    assert is_visible(nb.missing_card) and "b/b.tif" in nb.missing_note.value
    other = tmp_path / "other"
    write_data(other / "a/a.tif", np.zeros((2, 8, 8), np.uint8), axes="QYX")
    write_data(other / "b/b.tif", np.zeros((3, 8, 8), np.uint8), axes="QYX")
    nb.folder.value = str(other)
    nb.check_button.click()  # another folder, where no image lacks an axis
    nb.role_dropdowns[0].value = "T"
    assert not is_visible(nb.missing_card) and nb.missing_note.value == ""


def test_a_new_check_keeps_the_recorded_answer_for_its_roles(tmp_path):
    from described_tree import run_described
    from morphobricks_preprocessing import prefill_mapping

    recorded = tmp_path / "recorded"
    write_data(recorded / "a/a.tif", np.zeros((2, 1, 8, 8), np.uint8), axes="TCYX")
    write_data(recorded / "b/b.tif", np.zeros((2, 8, 8), np.uint8), axes="TYX")  # lacks C
    assert run_described(recorded, prefill_mapping("TCYX"), missing_as_singleton=True).written
    nb = PreprocessingNotebook(str(_tree(tmp_path / "exp")))
    for step in (nb.welcome, nb.folder_step, nb.axis_step, nb.run_step, nb.results_step):
        step()
    nb.check_button.click()
    nb.role_dropdowns[0].value = "T"  # asked about b.tif lacking T, not answered
    assert not nb.missing_as_singleton.value
    nb.folder.value = str(recorded)
    nb.check_button.click()  # the earlier run's answer, for its images lacking C
    assert nb.mapping.roles == ("T", "C", "Y", "X")
    assert nb.missing_as_singleton.value
