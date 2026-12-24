"""A published description's mode is switched only by a Submit, and the switch is published (#507).

Publish a strict description; reopen it and submit *Yes*: the user's switch must reach
publication (``switch_mode``) and the published file is fast. An answer nobody submitted is only
in the form: it survives a new check of the folder in the same notebook (owner decision 20 of 15
December 2026), and never changes the mode.
"""

from __future__ import annotations

import pytest

from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from test_notebook_check_save import TAGS, answer_all
from test_notebook_check_save import exp as folders  # noqa: F401

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from guide_driver import set_row, tag_whole  # noqa: E402
from test_notebook_channels import set_labels  # noqa: E402
from test_notebook_row_fold import stepper  # noqa: E402
from test_notebook_tag_by_repeat_recheck import _recheck  # noqa: E402


def _published(out):
    return description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())


def _strict_published(folders):  # noqa: F811
    nb = stepper(*folders)
    set_labels(nb, TAGS)
    for repeat in ("rep1", "rep2"):
        assert set_row(nb, (repeat, 3), TAGS)
    answer_all(nb)
    assert nb.save_experiment()
    assert _published(folders[2]).channel_layout is None
    again = stepper(*folders)
    assert not again.channel_grid.same_channels
    return again


def test_submitting_yes_on_a_strict_file_publishes_a_fast_file(folders):  # noqa: F811
    nb = _strict_published(folders)
    assert tag_whole(nb, TAGS)
    answers = nb.draft_answers
    assert answers.channel_layout is not None and answers.switch_mode
    answer_all(nb)
    assert nb.save_experiment()
    assert _published(folders[2]).channel_layout is not None


def test_an_unsubmitted_yes_survives_a_new_check_and_changes_no_mode(folders):  # noqa: F811
    nb = _strict_published(folders)
    grid, before = nb.channel_grid, nb.draft_answers
    grid.guide.same.value = "yes"
    _recheck(nb)  # the folder checked again
    assert grid.guide.same.value == "yes" and not grid.same_channels
    answers = nb.draft_answers
    assert answers.channel_layout is None and not answers.switch_mode
    assert answers.units == before.units
    assert tag_whole(nb, TAGS)
    answer_all(nb)
    assert nb.draft_answers.channel_layout is not None and nb.draft_answers.switch_mode
    assert nb.save_experiment()
    assert _published(folders[2]).channel_layout is not None


def test_a_notebook_opened_again_shows_the_published_mode(folders):  # noqa: F811
    nb = _strict_published(folders)
    nb.channel_grid.guide.same.value = "yes"  # kept by this page only, never in the draft file
    again = stepper(*folders)
    assert not again.channel_grid.same_channels and again.channel_grid.guide.same.value == "no"
