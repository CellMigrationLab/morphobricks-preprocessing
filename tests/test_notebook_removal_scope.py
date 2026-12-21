"""A "Yes, remove" answers the folders it named, never others found later (issue #549).

The answer was kept by condition ID alone: after a click, more folders of the same condition
removed on disk (or another output folder whose same condition lost other folders) were taken
as confirmed with the earlier day, without a fresh click.
"""

import shutil

import pytest

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from test_notebook_check_save import add_folder, answer_all, opened, saved_nb  # noqa: E402

FOLDERS = ["ctrl/rep1", "ctrl/rep2", "ctrl/rep3", "drug/rep1", "drug/rep2", "drug/rep3"]


@pytest.fixture
def exp3(tmp_path):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    for i, folder in enumerate(FOLDERS):
        add_folder(root, masks, folder, i + 1)
    return root, masks, tmp_path / "out"


def _remove(root, masks, folder):
    shutil.rmtree(root / folder)
    shutil.rmtree(masks / "Nuclei" / folder)


def _recheck(nb):
    nb.check_button.click()
    nb.preview_checked.set(True)
    nb.show_preview()
    nb.confirm_button.click()


def test_a_click_does_not_confirm_folders_removed_after_it(exp3):
    root, masks, out = exp3
    saved_nb(exp3)
    _remove(root, masks, "ctrl/rep2")
    nb = opened(root, masks, out)
    answer_all(nb)
    (row,) = nb.removals_box.children
    row.children[1].click()  # Yes, remove ctrl/rep2; not saved
    assert not nb.save_button.disabled, nb.checks.value
    _remove(root, masks, "ctrl/rep3")
    _recheck(nb)
    answer_all(nb)
    (row,) = nb.removals_box.children
    assert "ctrl/rep3" in row.children[0].value
    assert not row.children[1].disabled  # asked again: the click named ctrl/rep2 only
    assert "removed on" not in row.children[0].value
    assert "Yes, remove" in nb.todo.value and nb.save_button.disabled
    row.children[1].click()
    assert not nb.save_button.disabled, nb.checks.value


def test_a_recheck_that_changes_nothing_keeps_the_answer(exp3):
    root, masks, out = exp3
    saved_nb(exp3)
    _remove(root, masks, "ctrl/rep2")
    nb = opened(root, masks, out)
    answer_all(nb)
    (row,) = nb.removals_box.children
    row.children[1].click()
    _recheck(nb)
    answer_all(nb)
    (row,) = nb.removals_box.children
    assert row.children[1].disabled and "removed on" in row.children[0].value
    assert not nb.save_button.disabled, nb.checks.value
