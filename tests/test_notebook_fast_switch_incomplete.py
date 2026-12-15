"""A strict-to-fast switch made while the first unit is incomplete is published (#507).

Publish a strict description; reopen it, take back a tag of the first unit, tick *same channels
in the same order* while that unit is incomplete, tag it again and publish. The user's switch
must reach publication (``switch_mode``): the published file is fast. Without the tick, the
reopened file stays strict.

The draft holds no statement yet at that moment, so the tick is kept by the page: it survives
the folder being checked again in the same notebook (owner decision 20 of 15 December 2026).
"""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from test_notebook_check_save import add_folder, answer_all
from test_notebook_check_save import exp as folders  # noqa: F401

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from test_notebook_row_fold import stepper  # noqa: E402
from test_notebook_tag_by_repeat_recheck import _recheck  # noqa: E402

pytestmark = pytest.mark.usefixtures("legacy_grid")

FIRST = ("ctrl", "rep1", "single")


def _published(out):
    return description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())


def _strict_published(folders):  # noqa: F811
    nb = stepper(*folders)
    nb.channel_grid.same_channels.value = False
    answer_all(nb)
    assert nb.save_experiment()
    assert _published(folders[2]).channel_layout is None
    again = stepper(*folders)
    assert not again.channel_grid.same_channels.value
    again.channel_grid.cells[(FIRST, 0)].value = None  # the first unit is incomplete
    assert None in again.draft_answers.units[FIRST].channels
    return again


def test_ticking_fast_while_the_first_unit_is_incomplete_publishes_a_fast_file(folders):  # noqa: F811
    nb = _strict_published(folders)
    nb.channel_grid.same_channels.value = True  # the user's switch, the list not answered
    assert nb.draft_answers.channel_layout is None
    answer_all(nb)  # the first unit tagged again: the list is stated
    answers = nb.draft_answers
    assert answers.channel_layout is not None and answers.switch_mode
    assert nb.save_experiment()
    assert _published(folders[2]).channel_layout is not None


def test_without_the_tick_the_reopened_file_stays_strict(folders):  # noqa: F811
    nb = _strict_published(folders)
    answer_all(nb)
    assert nb.draft_answers.channel_layout is None and not nb.draft_answers.switch_mode
    assert nb.save_experiment()
    assert _published(folders[2]).channel_layout is None


def _reopen_grid(nb):
    """Open the grid on the units as another check reads them: equal, but read again."""
    grid = nb.channel_grid
    grid.open(tuple(list(grid.layouts)), grid.labels, grid.rows.thumbs)


def test_the_fast_tick_survives_a_grid_reopen_and_is_published(folders):  # noqa: F811
    nb = _strict_published(folders)
    grid = nb.channel_grid
    grid.same_channels.value = True
    before = nb.draft_answers
    _reopen_grid(nb)
    assert grid.same_channels.value  # still the user's tick, not the published file's mode
    assert nb.draft_answers == before  # the page's memory only: nothing is written for it
    add_folder(folders[0], folders[1], "drug/rep3", 9)
    layouts = grid.layouts
    _recheck(nb)  # the folder checked again, with one folder more
    assert grid.layouts is not layouts and grid.same_channels.value
    answer_all(nb)
    assert nb.draft_answers.channel_layout is not None and nb.draft_answers.switch_mode
    assert nb.save_experiment()
    assert _published(folders[2]).channel_layout is not None


def test_a_tick_taken_back_is_not_brought_back_by_a_grid_reopen(folders):  # noqa: F811
    nb = _strict_published(folders)
    nb.channel_grid.same_channels.value = True
    nb.channel_grid.same_channels.value = False
    _reopen_grid(nb)
    assert not nb.channel_grid.same_channels.value


def test_a_tick_belongs_to_its_draft_and_published_file(folders):  # noqa: F811
    nb = _strict_published(folders)
    grid = nb.channel_grid
    grid.same_channels.value = True
    store, published = grid.store, nb.draft_answers
    other = SimpleNamespace(
        answers=lambda: replace(published, base_sha256="1" * 64), draft_id=store.draft_id
    )
    grid.store = other  # another published file in the same place: its own mode
    grid.matrix.tick_for_mode()
    assert not grid.same_channels.value
    grid.store = store  # and the tick is not brought back afterwards
    grid.matrix.tick_for_mode()
    assert not grid.same_channels.value


def test_once_the_draft_holds_the_switch_the_draft_alone_says_the_mode(folders):  # noqa: F811
    nb = _strict_published(folders)
    strict = nb.draft_answers
    grid = nb.channel_grid
    grid.same_channels.value = True
    answer_all(nb)  # the list is stated: the draft records the switch
    assert nb.draft_answers.switch_mode
    grid.store = SimpleNamespace(answers=lambda: strict, draft_id=grid.store.draft_id)
    grid.matrix.tick_for_mode()  # a strict draft read again in the same place
    assert not grid.same_channels.value


def test_a_notebook_opened_again_shows_the_published_mode(folders):  # noqa: F811
    nb = _strict_published(folders)
    nb.channel_grid.same_channels.value = True  # kept by this page only, never in the draft file
    assert not stepper(*folders).channel_grid.same_channels.value
