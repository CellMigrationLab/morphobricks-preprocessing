"""A strict-to-fast switch made while the first unit is incomplete is published (#507).

Publish a strict description; reopen it, take back a tag of the first unit, tick *same channels
in the same order* while that unit is incomplete, tag it again and publish. The user's switch
must reach publication (``switch_mode``): the published file is fast. Without the tick, the
reopened file stays strict.
"""

from __future__ import annotations

import pytest

from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from test_notebook_check_save import answer_all
from test_notebook_check_save import exp as folders  # noqa: F401

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from test_notebook_row_fold import stepper  # noqa: E402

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
