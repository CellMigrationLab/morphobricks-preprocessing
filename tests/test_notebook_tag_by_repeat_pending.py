"""A repeat row shows, saves and describes exactly what it shows (#510).

*Tag this repeat folder (all conditions)* keeps the user's unsaved choice of a row. That choice
must never diverge from the saved answers or the visible dropdowns: a row the user has not
edited shows what every unit holds now, a label removed from the list is not chosen (and not
saved), and the row says "every unit already holds these tags" only when it does.
"""

from __future__ import annotations

import pytest

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from test_notebook_channels import set_labels  # noqa: E402
from test_notebook_check_save import opened  # noqa: E402
from test_notebook_tag_by_repeat import TAGS, UNITS, _experiment, _tag  # noqa: E402

pytestmark = pytest.mark.usefixtures("legacy_grid", "statement_off")

ROW = ("rep1", 3)
REP1 = [k for k in UNITS if k[1] == "rep1"]
HOLDS = "every unit already holds these tags"


def _row_text(rows):
    return repr(rows.box.children)


def test_a_row_not_edited_shows_the_tags_every_unit_was_given_since(tmp_path):
    root, masks, out = _experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    rows = nb.channel_grid.by_repeat
    assert [d.value for d in rows.drops[ROW]] == [None, None, None]  # nothing saved yet
    for unit in REP1:  # each unit tagged on its own, not through the row
        _tag(nb, unit, TAGS)
    nb.channel_grid.refresh()
    assert [d.value for d in rows.drops[ROW]] == list(TAGS)
    assert HOLDS in _row_text(rows)
    rows.buttons[ROW].click()
    assert not rows.listed()
    assert "Tag every channel" not in rows.message


def test_a_label_removed_from_the_list_is_neither_shown_nor_saved(tmp_path):
    root, masks, out = _experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    rows = nb.channel_grid.by_repeat
    for drop, tag in zip(rows.drops[ROW], TAGS, strict=True):
        drop.value = tag  # chosen, not saved
    card = nb.channel_labels
    card.confirm.button.click()  # change the labels: ACTIN is no longer one
    ids = [r.id_box.value for r in card.rows]
    card.rows[ids.index("ACTIN")].id_box.value = "EXTRA"
    card.confirm.button.click()
    assert card.confirmed and "ACTIN" not in nb.channel_grid.labels
    nb.channel_grid.refresh()
    assert [d.value for d in rows.drops[ROW]] == ["DNA", None, "PHASE"]
    rows.buttons[ROW].click()
    units = nb.draft_answers.units if nb.draft_answers else {}
    assert not any("ACTIN" in (units[k].channels if k in units else ()) for k in REP1)
    assert "Tag every channel of the row" in rows.message


def test_a_choice_that_differs_from_the_saved_tags_is_not_called_saved(tmp_path):
    root, masks, out = _experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    rows = nb.channel_grid.by_repeat
    for drop, tag in zip(rows.drops[ROW], TAGS, strict=True):
        drop.value = tag  # chosen, not saved
    other = ("ACTIN", "DNA", "PHASE")
    for unit in REP1:  # every unit then tagged otherwise, on its own
        _tag(nb, unit, other)
    nb.channel_grid.refresh()
    assert [d.value for d in rows.drops[ROW]] == list(TAGS)  # the user's choice is kept
    assert HOLDS not in _row_text(rows)
    assert "not saved yet" in _row_text(rows)
    rows.buttons[ROW].click()  # the explicit action saves what the row shows
    assert all(nb.draft_answers.units[k].channels == TAGS for k in REP1)
    nb.channel_grid.refresh()
    assert HOLDS in _row_text(rows)


def test_a_choice_is_kept_only_for_the_units_it_was_made_for(tmp_path):
    root, masks, out = _experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    rows = nb.channel_grid.by_repeat
    for drop, tag in zip(rows.drops[ROW], TAGS, strict=True):
        drop.value = tag  # chosen for every rep1 unit, not saved
    group = next(g for k, g in rows._rows().items() if k == ROW)
    assert rows.visible(ROW, group) == list(TAGS)
    fewer = group[:-1]  # the row now has other units: the choice was not made for them
    assert rows.visible(ROW, fewer) == [None, None, None]
    assert ROW not in rows.pending and ROW not in rows.edited
    assert rows.visible(ROW, group) == [None, None, None]  # dropped, not hidden


def test_after_a_save_that_fills_every_unit_the_row_follows_the_saved_tags(tmp_path):
    root, masks, out = _experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    rows = nb.channel_grid.by_repeat
    for drop, tag in zip(rows.drops[ROW], TAGS, strict=True):
        drop.value = tag
    rows.buttons[ROW].click()  # fills every rep1 unit
    assert all(nb.draft_answers.units[k].channels == TAGS for k in REP1)
    assert ROW not in rows.pending
    other = ("ACTIN", "DNA", "PHASE")
    for unit in REP1:  # every unit then tagged otherwise, on its own
        _tag(nb, unit, (None, None, None))
        _tag(nb, unit, other)
    assert all(nb.draft_answers.units[k].channels == other for k in REP1)
    nb.channel_grid.refresh()
    assert [d.value for d in rows.drops[ROW]] == list(other)
    assert HOLDS in _row_text(rows)
