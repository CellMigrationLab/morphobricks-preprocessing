"""Tag by repeat: an explicit action on a refused unit is the only release (review am, 23 Nov).

The owner rule: a refused unit is never tagged, counted, unlisted or saveable without an
explicit action on that unit (its editor's Confirm, a one-click confirmation, or a Submit whose
row fits it). A header or an alias that
matches never releases a refusal on its own, and only a unit removed from the folder drops its
record.
"""

from __future__ import annotations

import shutil

import pytest

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from channel_images import write_channels  # noqa: E402
from guide_driver import row, set_row, tag_unit  # noqa: E402
from test_notebook_channels import set_labels  # noqa: E402
from test_notebook_check_save import answer_all, opened  # noqa: E402
from test_notebook_tag_by_repeat import (  # noqa: E402
    KINDS4,
    TAGS,
    UNITS,
    _experiment,
    _mixed_experiment,
)
from test_notebook_tag_by_repeat_atomic import _before_the_click  # noqa: E402
from test_notebook_tag_by_repeat_drafts import _review  # noqa: E402
from test_notebook_tag_by_repeat_lapses import _untagged  # noqa: E402
from test_notebook_tag_by_repeat_oneclick import GONE, OTHER, _confirm, _fast, _strict  # noqa: E402
from test_notebook_tag_by_repeat_recheck import _recheck  # noqa: E402

# The Check-and-save button after the last confirmation ----------------------------------------


def test_the_save_button_opens_right_after_the_last_confirmation(tmp_path):
    nb, _, where = _before_the_click(tmp_path, False, b_tagged=True)
    rows = nb.channel_grid.by_repeat
    set_row(nb, ("rep1", 3), TAGS)
    row(nb, *where, tags=TAGS)
    answer_all(nb)
    assert set(rows.listed()) == {GONE, OTHER} and nb.save_button.disabled
    for key in (GONE, OTHER):  # each confirmed with the tags it holds: nothing else is asked
        assert nb.save_button.disabled
        rows.override.buttons[key].click()
        for index, tag in enumerate(("ACTIN", "DNA", "PHASE")):
            rows.override.cells[(key, index)].value = tag
        rows.override.confirm_button.click()
    assert not rows.listed()
    # at 7e9daf4 the confirmation was noted after the save had refreshed the button: disabled
    assert not nb.save_button.disabled


# BLOCKER 1: a tagged refused unit and the aliases another unit's confirmation saves -----------


def _header_changed(tmp_path, fast):
    """Every rep2 unit tagged by its row; GONE's and OTHER's headers change; the row refuses them.

    Both keep their complete old tags; neither is confirmed.
    """
    old, new = ["X", "Y", "Ch3"], ["P", "Q", "Ch3"]
    root, masks, out = _experiment(
        tmp_path, names=lambda k: old if fast or k[1] == "rep2" else None
    )
    nb = opened(root, masks, out)
    where = ("whole", 3) if fast else ("repeat", "rep2", 3)
    set_labels(nb, list(TAGS))
    row(nb, *where, tags=TAGS)
    rows = nb.channel_grid.by_repeat
    assert not rows.listed()
    for key in (GONE, OTHER):
        write_channels(root.joinpath(*key, "a.tif"), new, KINDS4[:3], seed=UNITS.index(key) + 1)
    _recheck(nb)
    row(nb, *where, tags=TAGS)  # the row again: the changed headers contradict it
    assert set(rows.listed()) == {GONE, OTHER}
    assert nb.draft_answers.units[GONE].channels == TAGS  # complete old tags
    return nb, root, masks, out


def _gone_blocks_the_save(nb, out):
    rows = nb.channel_grid.by_repeat
    answer_all(nb)
    assert GONE in rows.listed() and GONE in rows.refused
    review = _review(out)
    assert GONE in review.refused and GONE not in review.confirmed  # on disk, unconfirmed
    assert nb.save_button.disabled
    assert "row did not fill" in nb.save_blocker.value
    assert not nb.save_experiment()


@pytest.mark.parametrize("action", ["override", "hand"])
@pytest.mark.parametrize("fast", [True, False])
def test_b1_a_tagged_refused_unit_stays_listed_after_another_unit_adds_matching_aliases(
    tmp_path, fast, action
):
    nb, root, masks, out = _header_changed(tmp_path, fast)
    rows = nb.channel_grid.by_repeat
    assert nb.channel_grid.same_channels == fast
    _confirm(nb, rows, OTHER, "override", None)  # OTHER: P, Q saved as aliases of its labels
    # at 7e9daf4 GONE left listed() (the live aliases fit it) and the save opened
    _gone_blocks_the_save(nb, out)
    fresh = opened(root, masks, out)  # a restart on the saved draft
    again = fresh.channel_grid.by_repeat
    assert fresh.channel_grid.same_channels == fast
    _gone_blocks_the_save(fresh, out)
    if action == "override":
        _confirm(fresh, again, GONE, "override", None)  # the explicit action on GONE
    else:  # a row of its own, its header named P, Q as OTHER was confirmed
        assert tag_unit(fresh, GONE, TAGS)
    assert not again.listed()
    review = _review(out)  # recorded with its tags, in the same write
    assert GONE in review.confirmed if action == "override" else GONE not in review.refused
    assert GONE not in opened(root, masks, out).channel_grid.by_repeat.listed()  # a restart


# BLOCKER 2: a unit whose images disagreed, once they agree -------------------------------------

MIXED = ("drug", "rep2", "t1")
"""Its two images name the third channel differently (``_mixed_experiment``)."""


def _mixed_refused(tmp_path):
    root, masks, out = _mixed_experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    set_row(nb, ("rep2", 3), TAGS)
    rows = nb.channel_grid.by_repeat
    assert MIXED in rows.listed() and rows.refused[MIXED].lead is None
    assert _review(out).refused[MIXED].reference is None
    return nb, root, masks, out


def test_b2_a_unit_whose_images_agree_again_keeps_its_refusal(tmp_path):
    nb, root, masks, out = _mixed_refused(tmp_path)
    write_channels(root / "drug/rep2/t1/b.tif", ["Hoechst", "Actin", "Ch3"], KINDS4[:3], seed=43)
    _recheck(nb)  # its images agree now; nothing was confirmed
    rows = nb.channel_grid.by_repeat
    # at 7e9daf4 the refusal was dropped here and the smaller review saved
    assert MIXED in rows.refused and MIXED in rows.listed()
    assert "agree again" in rows.listed()[MIXED]
    assert MIXED in _review(out).refused and _review(out).refused[MIXED].reference is not None
    fresh = opened(root, masks, out)  # a restart
    grid = fresh.channel_grid
    rows = grid.by_repeat
    assert _untagged(fresh, MIXED)  # never from its header
    assert MIXED in rows.listed() and MIXED in _review(out).refused
    assert not grid.complete and not fresh.save_experiment()
    rows.override.buttons[MIXED].click()  # its editor
    assert rows.override.drafts[MIXED] == [None] * 3  # it was in no row: no tags to start from
    for index, tag in enumerate(TAGS):
        rows.override.cells[(MIXED, index)].value = tag
    assert rows.override.confirm() and MIXED not in rows.listed()
    assert fresh.draft_answers.units[MIXED].channels == TAGS
    assert MIXED in _review(out).confirmed


def test_b2_removing_the_folder_of_a_unit_whose_images_disagreed_drops_its_record(tmp_path):
    nb, root, masks, out = _mixed_refused(tmp_path)
    shutil.rmtree(root.joinpath(*MIXED))
    shutil.rmtree(masks / "Nuclei" / "drug/rep2/t1", ignore_errors=True)
    _recheck(nb)
    rows = nb.channel_grid.by_repeat
    assert MIXED not in rows.refused and MIXED not in rows.listed()
    assert MIXED not in _review(out).refused


# The words: the list says what releases a refusal ---------------------------------------------


def test_the_list_says_only_an_action_on_the_unit_releases_it(tmp_path):
    from morphobricks_preprocessing import notebook_channels_repeat as repeat

    nb, _, rows = _strict(tmp_path)
    nb.channel_grid.refresh()
    # at 7e9daf4: "tag the first on their own", and "however it got there" in listed()
    assert "only by an action on it" in rows.message
    assert "a header or alias that fits later never releases it" in rows.message
    assert "however it got there" not in repeat.RepeatRows.listed.__doc__
    assert "a changed image header" not in repeat.Refusal.channels.__doc__


def _five_with_one_refused(tmp_path):
    """rep1's four units and GONE: one header (P, Q, Ch3), one tags; only GONE refused."""
    names = lambda k: ["P", "Q", "Ch3"] if k[1] == "rep1" else ["X", "Y", "Ch3"]  # noqa: E731
    root, masks, out = _experiment(tmp_path, names=names)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    set_row(nb, ("rep2", 3), TAGS)  # every rep2 unit tagged; X, Y saved as aliases
    write_channels(root.joinpath(*GONE, "a.tif"), ["P", "Q", "Ch3"], KINDS4[:3], seed=6)
    _recheck(nb)
    set_row(nb, ("rep2", 3), TAGS)  # GONE's new header contradicts the row: refused
    set_row(nb, ("rep1", 3), TAGS)  # rep1 (P, Q) tagged by its own row: not an action on GONE
    rows = nb.channel_grid.by_repeat
    assert set(rows.listed()) == {GONE} and nb.draft_answers.units[GONE].channels == TAGS
    assert GONE in _review(out).refused and not _review(out).confirmed
    return root, masks, out


def test_the_progress_line_counts_the_units_still_to_confirm(tmp_path):
    """Every channel was tagged, so it said finished while the save waited (#420)."""
    root, masks, out = _five_with_one_refused(tmp_path)
    nb = opened(root, masks, out)
    status = nb.channel_grid.status.value
    assert set(nb.channel_grid.by_repeat.listed()) == {GONE}
    assert "Not finished" in status and "1 folder(s) to confirm" in status


@pytest.mark.parametrize("fast", [True, False])
def test_the_same_row_submitted_again_neither_tags_nor_confirms_a_refused_unit(tmp_path, fast):
    nb, _, rows = _fast(tmp_path) if fast else _strict(tmp_path)
    where = ("whole", 3) if fast else ("repeat", "rep2", 3)
    _confirm(nb, rows, OTHER, "override", None)  # P, Q saved as aliases of DNA, ACTIN
    for _ in range(2):
        assert row(nb, *where, tags=TAGS)
        assert set(rows.listed()) == {GONE} and _untagged(nb, GONE)
        assert set(_review(tmp_path / "out").confirmed) == {OTHER}
