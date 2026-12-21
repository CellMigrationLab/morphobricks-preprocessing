"""A "Yes, remove" answers the folders it named, never others found later (issue #549).

The answer was kept by condition ID alone: after a click, more folders of the same condition
removed on disk (or another output folder whose same condition lost other folders) were taken
as confirmed with the earlier day, without a fresh click.
"""

import shutil

import pytest

from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from test_notebook_check_save import add_folder, answer_all, exp, opened, saved_nb  # noqa: E402, F401
from test_notebook_tag_by_repeat_recheck import _recheck  # noqa: E402


@pytest.fixture
def exp3(exp):  # noqa: F811
    """The experiment of ``test_notebook_check_save`` with a third repeat in each condition."""
    root, masks, _ = exp
    for i, folder in enumerate(("ctrl/rep3", "drug/rep3")):
        add_folder(root, masks, folder, 10 + i)
    return exp


def _remove(root, masks, folder):
    shutil.rmtree(root / folder)
    shutil.rmtree(masks / "Nuclei" / folder)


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


def test_a_click_does_not_carry_over_to_another_published_file(exp3):
    # The same folders of the same condition, but the published file is no longer the one the
    # click was given for (published again, or another output folder's): asked again.
    root, masks, out = exp3
    saved_nb(exp3)
    _remove(root, masks, "ctrl/rep2")
    nb = opened(root, masks, out)
    answer_all(nb)
    (row,) = nb.removals_box.children
    row.children[1].click()
    assert not nb.save_button.disabled, nb.checks.value
    published = out / DESCRIPTION_FILENAME
    published.write_bytes(published.read_bytes() + b"# published again\n")
    _recheck(nb)
    answer_all(nb)
    (row,) = nb.removals_box.children
    assert "ctrl/rep2" in row.children[0].value
    assert not row.children[1].disabled and "removed on" not in row.children[0].value
    assert "Yes, remove" in nb.todo.value and nb.save_button.disabled
