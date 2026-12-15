"""An answer of the guided channel step that is not submitted stays when the folder is checked
again (owner decision D59 of 15 December 2026, as the fast tick of #688 in the per-unit grid).

Nothing is saved before Submit, so the answer has no effect on anything until it is submitted.
It is dropped, with a line in the card, only when the images read now no longer fit it (other
channels or image type), and for another draft.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from channel_images import write_channels
from test_notebook_channel_step_acceptance import (
    KINDS,
    LABELS4,
    TAGS3,
    UNITS,
    choose,
    draft,
    experiment,
    folder,
    opened,
)

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

WHOLE_ROW = ("whole", 3)


def _check_again(nb, layouts=None):
    """Open the grid on the units as another check reads them (equal, read again)."""
    grid = nb.channel_grid
    grid.open(tuple(layouts if layouts is not None else list(grid.layouts)), grid.labels, None)


def _answered(tmp_path):
    exp = experiment(tmp_path)
    nb = opened(*exp, LABELS4)
    guide = nb.channel_grid.guide
    guide.same.value = "yes"
    choose(nb, WHOLE_ROW, TAGS3)
    return exp, nb, guide


def test_the_unsubmitted_answer_and_rows_stay_when_the_folder_is_checked_again(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    before = draft(exp[2])
    _check_again(nb)
    assert guide.same.value == "yes" and guide.values() == {WHOLE_ROW: TAGS3}
    assert "dropped" not in guide.draft_note.value
    assert draft(exp[2]) == before  # nothing was saved by choosing, or by opening again
    assert guide.submit()  # and Submit still works from what stayed


def test_a_narrower_unsubmitted_answer_stays_too(tmp_path):
    exp = experiment(tmp_path)
    nb = opened(*exp, LABELS4)
    guide = nb.channel_grid.guide
    guide.same.value, guide.narrow.value = "no", "repeat"
    _check_again(nb)
    assert (guide.same.value, guide.narrow.value) == ("no", "repeat")


def test_rows_of_another_channel_count_are_dropped_and_said(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    four = [replace(u, channels=4, names=(None,) * 4) for u in nb.channel_grid.layouts]
    _check_again(nb, four)
    assert guide.same.value == "yes" and guide.pending == {}  # the answer fits, the row did not
    assert "no longer fit" in guide.draft_note.value and "dropped" in guide.draft_note.value


def test_an_answer_for_images_that_cannot_be_tagged_now_is_dropped_and_said(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    gone = [replace(u, channels=0, problem="no readable image") for u in nb.channel_grid.layouts]
    _check_again(nb, gone)
    assert guide.same.value is None and guide.pending == {}
    assert "no longer fit" in guide.draft_note.value


def test_a_pre_answered_draft_is_not_mistaken_for_an_unsubmitted_answer(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    assert guide.submit()
    nb2 = opened(*exp, [], typed=False)
    assert nb2.channel_grid.guide.unsubmitted() is None


def test_an_answer_that_still_fits_is_not_reported_dropped(tmp_path):
    exp = experiment(tmp_path)
    nb = opened(*exp, LABELS4)
    guide = nb.channel_grid.guide
    guide.same.value = "no"  # the narrower question is not answered yet
    _check_again(nb)
    assert guide.same.value == "no" and "dropped" not in guide.draft_note.value
    guide.narrow.value = "repeat"
    _check_again(nb)
    assert (guide.same.value, guide.narrow.value) == ("no", "repeat")
    assert "dropped" not in guide.draft_note.value


def test_rows_chosen_under_yes_survive_switching_to_no_and_a_check(tmp_path):
    exp, nb, guide = _answered(tmp_path)  # Yes, the whole-dataset row filled
    guide.same.value, guide.narrow.value = "no", "repeat"
    _check_again(nb)
    assert guide.pending == {WHOLE_ROW: TAGS3} and "dropped" not in guide.draft_note.value


def test_the_answer_survives_a_second_check(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    _check_again(nb)
    _check_again(nb)  # still the user's, still unsubmitted
    assert guide.same.value == "yes" and guide.values() == {WHOLE_ROW: TAGS3}


def test_a_submitted_answer_is_not_called_unsubmitted_later(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    assert guide.submit()
    assert guide.unsubmitted() is None
    gone = [replace(u, channels=0, problem="no readable image") for u in nb.channel_grid.layouts]
    _check_again(nb, gone)
    assert "not submitted yet" not in guide.draft_note.value


def test_a_label_that_is_gone_drops_the_rows_that_use_it(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    grid = nb.channel_grid
    grid.open(tuple(list(grid.layouts)), ["DNA", "ACTIN", "EXTRA"], None)  # PHASE is gone
    assert guide.pending == {} and "no longer fit" in guide.draft_note.value
    assert guide.same.value == "yes"


def test_the_real_check_button_keeps_the_answer(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    before = draft(exp[2])
    write_channels(exp[0] / folder(UNITS[0]) / "a.tif", None, KINDS[:3], seed=99)  # changed image
    opens = []
    real = nb.channel_grid.open
    nb.channel_grid.open = lambda *a, **k: (opens.append(1), real(*a, **k))[1]
    nb.check_button.click()
    nb.preview_checked.set(True)
    nb.show_preview()
    nb.confirm_button.click()
    nb._stepper.go(2)
    assert opens and guide.same.value == "yes" and guide.values() == {WHOLE_ROW: TAGS3}
    assert "dropped" not in guide.draft_note.value and draft(exp[2]) == before


def test_files_that_became_colour_while_the_draft_says_channels_keep_the_answer(tmp_path):
    exp, nb, guide = _answered(tmp_path)
    colour = [replace(u, rgb=True) for u in nb.channel_grid.layouts]
    _check_again(nb, colour)  # the image type is the draft's answer, not the layout's
    assert guide.same.value == "yes" and guide.values() == {WHOLE_ROW: TAGS3}
    assert "dropped" not in guide.draft_note.value
    assert guide.submit()  # Submit accepts it


def test_rows_of_a_narrower_answer_survive_a_check(tmp_path):
    exp = experiment(tmp_path)
    nb = opened(*exp, LABELS4)
    guide = nb.channel_grid.guide
    guide.same.value, guide.narrow.value = "no", "repeat"
    row = ("repeat", "rep1", 3)
    choose(nb, row, TAGS3)
    guide.same.value = "yes"  # switched back: the repeat row is not the current answer's
    _check_again(nb)
    assert guide.pending[row] == TAGS3 and "dropped" not in guide.draft_note.value
