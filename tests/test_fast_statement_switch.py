"""The user's switch of a published file's mode survives an unanswered first unit (#507).

:func:`.fast_statement.with_statement` runs after every tag and tick. Ticked while the first
tagged unit's list is not answered yet, it must not record a state that reads back as the
other published mode: completing the list afterwards must still record ``switch_mode``.
"""

from __future__ import annotations

from dataclasses import replace

from morphobricks_preprocessing.channel_labels import UnitLayout
from morphobricks_preprocessing.draft_answers import DraftAnswers, LayoutAnswer, UnitAnswer
from morphobricks_preprocessing.fast_statement import published_fast, with_statement

KEY = ("ctrl", "rep1", "t1")
LAYOUT = UnitLayout(KEY, "ctrl/rep1/t1/a.tif", 2)
TAGS = ("DNA", "ACTIN")
DAY = "2026-12-15"
NOBODY: tuple = (set(), set(), set())


def _published(layout=None, tags=(None, None)):
    unit = UnitAnswer(tags, "channels", channels_from="experiment" if layout else None)
    return DraftAnswers("a" * 64, "0" * 40, units={KEY: unit}, channel_layout=layout)


def _state(answers, *, ticked):
    template = tuple(answers.units[KEY].channels)
    return with_statement(answers, [LAYOUT], LAYOUT, template, NOBODY, ticked=ticked, day=DAY)


def _tagged(answers, tags=TAGS):
    return replace(answers, units={KEY: replace(answers.units[KEY], channels=tags)})


def test_strict_to_fast_with_the_first_unit_untagged_keeps_the_switch():
    draft = _published()
    assert published_fast(draft) is False
    ticked = _state(draft, ticked=True)  # the user's tick, the first unit not tagged yet
    assert ticked.channel_layout is None
    assert published_fast(ticked) is False  # still the published file's mode
    done = _state(_tagged(ticked), ticked=True)  # the user then tags it
    assert done.channel_layout is not None and tuple(done.channel_layout.channels) == TAGS
    assert done.switch_mode  # the explicit strict -> fast switch is kept


def test_the_control_tag_first_then_tick_gives_the_same_draft():
    tagged_first = _state(_tagged(_published()), ticked=True)
    ticked_first = _state(_tagged(_state(_published(), ticked=True)), ticked=True)
    assert tagged_first == ticked_first


def test_fast_to_strict_and_back_with_an_unanswered_list_keeps_the_published_mode():
    stated = LayoutAnswer(TAGS, "channels", "2026-01-02")
    draft = _published(stated, TAGS)
    assert published_fast(draft) is True
    strict = _state(draft, ticked=False)
    assert strict.channel_layout is None and strict.switch_mode
    back = _state(_tagged(strict, (None, None)), ticked=True)  # ticked again, list unanswered
    assert published_fast(back) is True
    done = _state(_tagged(back), ticked=True)
    assert done.channel_layout is not None and not done.switch_mode  # no switch: still fast


def test_unticking_again_before_the_list_is_answered_records_no_switch():
    ticked = _state(_published(), ticked=True)
    unticked = _state(ticked, ticked=False)
    assert unticked.channel_layout is None and not unticked.switch_mode


def test_a_new_description_never_records_a_switch():
    fresh = replace(_published(), base_sha256="absent")
    assert not _state(fresh, ticked=True).switch_mode
    assert not _state(_tagged(fresh), ticked=True).switch_mode
