"""A channel-move or lost-header confirmation is never carried to another published file (#513).

The user confirms, on Channels, the moved channels of the description published in one output
folder. Switching the notebook to another output folder whose published file shows the very
same change must ask again: the click was for the first file only. Within one file, a refresh
keeps the click.
"""

import shutil

import pytest

from test_notebook_channel_moves import _retag_swapped
from test_notebook_check_save import exp  # noqa: F401
from test_notebook_prerelease import KEY, UNIT, _repeat_of

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from morphobricks_preprocessing import notebook_style as ui  # noqa: E402

pytestmark = pytest.mark.usefixtures("legacy_grid")


def _retag(nb):
    for index in (0, 1):
        nb.channel_grid.cells[(KEY, index)].value = None
    nb.channel_grid.cells[(KEY, 0)].value = "ACTIN"
    nb.channel_grid.cells[(KEY, 1)].value = "DNA"


def test_a_confirmation_is_not_carried_to_another_output_folder(exp, monkeypatch):  # noqa: F811
    root, masks, out = exp
    other = out.parent / "other_out"
    nb = _retag_swapped(exp, monkeypatch)  # saved in ``out``, then a header swap re-tagged
    shutil.copytree(out, other)  # an independent output with the same published file and draft
    nb.moves_confirm.button.click()  # confirmed for ``out`` only, not saved
    assert nb.moves_confirm.value and nb._moves_clicked
    nb.output.value = str(other)
    nb.check_button.click()
    nb.quick_confirm.click()
    _retag(nb)  # the very same change, against the other folder's published file
    assert ui.is_visible(nb.moves_box)
    assert not nb.moves_confirm.value and not nb._moves_clicked  # asked again
    nb.same_way[_repeat_of(nb, UNIT)].button.click()
    assert nb._moves_open()
    assert {i.code for i in nb._check.refusals} == {"R_CONFIRMED_ID_CHANGED"}
    assert nb.save_button.disabled and not nb.save_experiment()


def test_a_confirmation_is_dropped_when_the_published_file_changes(exp, monkeypatch):  # noqa: F811
    nb = _retag_swapped(exp, monkeypatch)
    nb.moves_confirm.button.click()
    assert nb._confirmed()
    published = exp[2] / "morphobricks.toml"
    published.write_bytes(published.read_bytes() + b"\n")  # another published file (SHA-256)
    nb._forget_published()
    assert not nb._confirmed() and nb._moves_open()


def test_a_refresh_of_the_same_file_keeps_the_confirmation(exp, monkeypatch):  # noqa: F811
    nb = _retag_swapped(exp, monkeypatch)
    nb.moves_confirm.button.click()
    nb._forget_published()  # read again: the same file, the same folders
    nb._refresh_channel_moves()
    assert nb.moves_confirm.value and nb._confirmed() and not nb._moves.open()


def test_another_experiment_folder_with_the_same_output_drops_the_confirmation(exp, monkeypatch):  # noqa: F811
    root = exp[0]
    nb = _retag_swapped(exp, monkeypatch)
    copy = root.parent / "exp_copy"
    shutil.copytree(root, copy)
    nb.moves_confirm.button.click()
    assert nb._confirmed()
    nb.folder.value = str(copy)  # the same output folder, typed explicitly
    assert not nb._confirmed()  # no re-check needed
    nb.check_button.click()
    nb.quick_confirm.click()
    _retag(nb)
    assert not nb._confirmed() and not nb.moves_confirm.value


def test_the_scope_names_the_checked_experiment_folder(exp, monkeypatch):  # noqa: F811
    """The folder is part of the scope, also where no step clears the check in between.

    In the notebook, editing the experiment folder clears the check, so the clicks are dropped
    on the way (the test above). The scope itself must still name the folder checked: a
    check of another folder with the same output and the same published file is another scope.
    """
    nb = _retag_swapped(exp, monkeypatch)
    nb.moves_confirm.button.click()
    assert nb._confirmed()
    nb._checked_folder = str(exp[0].parent / "another_experiment")  # as a check of it sets it
    assert not nb._confirmed()
