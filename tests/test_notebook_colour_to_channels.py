"""A folder set from colour (RGB) to separate channels is confirmed again (issue #430).

Owner decision of 24 November 2026, option (a): any change of a unit from colour to separate
channels needs a fresh confirmation of its channels, whatever its history. The refusals of *Tag
channels* are kept in the draft file, which publishing deletes: a unit refused, set to colour and
published was taken for a new one in the next session, and tagged from the aliases saved when
another unit was confirmed. The change itself now holds the unit back, so nothing has to be
remembered across a publication. Checked on both layouts of the notebook: the step-by-step one
(the shipped notebook) and the stacked pages.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing.channel_answers import with_override, with_type
from morphobricks_preprocessing.channel_labels import UnitLayout
from morphobricks_preprocessing.draft_answers import (
    ChannelAnswer,
    DraftAnswers,
    DraftIncomplete,
    UnitAnswer,
    type_words,
)
from morphobricks_preprocessing.draft_format import answers_from_bytes
from morphobricks_preprocessing.repeat_review import Override, RefusedUnit, TagReview
from morphobricks_preprocessing.run.draft_file import publish_draft

KEY = ("drug", "rep2", "single")
LAYOUT = UnitLayout(KEY, "drug/rep2/a.tif", 3, ("P", "Q", "Ch3"))


def _answers(unit, review=None):
    channels = {"DNA": ChannelAnswer(None, ("P",))}
    answers = DraftAnswers("absent", "0" * 40, channels=channels, units={KEY: unit})
    return replace(answers, tag_review=review)


COLOUR = UnitAnswer(("R", "G", "B"), "rgb")

# --- the rule (pure) --------------------------------------------------------------------------


def test_colour_to_channels_holds_the_unit_back_with_no_evidence():
    review = with_type(_answers(COLOUR), LAYOUT, "channels").tag_review
    # no tags, and no alias another unit's confirmation saved: nothing speaks for its channels
    assert review.refused == {KEY: RefusedUnit((), KEY, {})} and not review.confirmed


def test_colour_to_channels_drops_an_earlier_confirmation_and_keeps_an_earlier_refusal():
    earlier = RefusedUnit(("DNA", "ACTIN", "PHASE"), ("ctrl", "rep2", "single"), {"DNA": ("X",)})
    held = Override(("DNA", "ACTIN", "PHASE"), ("P", "Q", "Ch3"))
    review = with_type(
        _answers(COLOUR, TagReview({KEY: earlier}, {KEY: held})), LAYOUT, "channels"
    ).tag_review
    assert review == TagReview({KEY: earlier}, {})


@pytest.mark.parametrize(
    ("unit", "to"),
    [(UnitAnswer((None,) * 3), "channels"), (UnitAnswer((None,) * 3), "rgb"), (COLOUR, "rgb")],
)
def test_no_other_image_type_answer_holds_a_unit_back(unit, to):
    assert with_type(_answers(unit), LAYOUT, to).tag_review is None


# --- the notebook -----------------------------------------------------------------------------

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

import test_notebook_channel_step_acceptance as step  # noqa: E402
from morphobricks_preprocessing.description_file import DRAFT_FILENAME  # noqa: E402
from morphobricks_preprocessing.notebook_channels_guide import SAME_QUESTION  # noqa: E402
from morphobricks_preprocessing.notebook_channels_view import save_change  # noqa: E402
from test_notebook_channels import set_labels  # noqa: E402
from test_notebook_check_save import answer_all  # noqa: E402
from test_notebook_check_save import opened as opened_pages  # noqa: E402
from test_notebook_tag_by_repeat import TAGS as PAGE_TAGS  # noqa: E402
from test_notebook_tag_by_repeat_oneclick import GONE, OTHER, _confirm, _strict  # noqa: E402

TAGS = step.TAGS3
CONFIRMED, REFUSED = ("drug", "rep1", "single"), KEY


def _odd(key, n):
    """Two folders name their channels otherwise; no label says what P and Q are."""
    return ["P", "Q", "Ch3"] if key in (CONFIRMED, REFUSED) else ["X", "Y", "Ch3"]


def _set_type(nb, key, value):
    """Set one folder's type in the step-by-step notebook: its row, Validate, Replace them."""
    line = nb.type_line
    line.per_folder.selected_index = 0
    nb.channel_types.radios[key].value = value
    line.apply.click()
    line.replace_yes.click()
    assert nb.channel_types.saved(key) == value


def _submit_repeats(nb):
    """Submit one row per biological repeat, each with the same tags."""
    guide = nb.channel_grid.guide
    guide.same.value, guide.narrow.value = "no", "repeat"
    for repeat in ("rep1", "rep2", "rep3"):
        step.choose(nb, ("repeat", repeat, 3), TAGS)
    assert guide.submit()


def _published_with_the_refused_unit_as_colour(tmp_path):
    exp = step.experiment(tmp_path, names=_odd)
    nb = step.opened(*exp, [])
    set_labels(nb, TAGS)  # only these: no label is a header name
    _submit_repeats(nb)
    rows = nb.channel_grid.by_repeat
    assert set(rows.listed()) == {CONFIRMED, REFUSED}  # both headers contradict the row
    rows.override.buttons[CONFIRMED].click()
    rows.override.confirm_button.click()  # saves P and Q as names of its labels
    assert set(rows.listed()) == {REFUSED}
    _set_type(nb, REFUSED, "rgb")
    step.finish(nb)
    assert nb.save_experiment()
    assert not (exp[2] / DRAFT_FILENAME).exists()  # the refusal went with the draft
    return exp


def test_step_by_step_a_refused_folder_back_from_colour_after_a_restart_is_not_tagged(tmp_path):
    exp = _published_with_the_refused_unit_as_colour(tmp_path)
    nb = step.opened(*exp, [], typed=False)  # a new session on the published description
    _set_type(nb, REFUSED, "channels")
    rows = nb.channel_grid.by_repeat
    why = rows.listed().get(REFUSED, "")
    _submit_repeats(nb)
    # before: tagged by the row of its repeat, from the names saved for the other folder
    assert not any(nb.draft_answers.units[REFUSED].channels)
    assert "colour" in why  # said why at once, not that a row refused it
    assert set(rows.listed()) == {REFUSED} and not nb.save_experiment()
    nb = step.opened(*exp, [], typed=False)  # another restart: the draft holds it
    rows = nb.channel_grid.by_repeat
    assert set(rows.listed()) == {REFUSED}
    rows.override.buttons[REFUSED].click()
    for index, tag in enumerate(TAGS):
        rows.override.cells[(REFUSED, index)].value = tag
    rows.override.confirm_button.click()  # the fresh confirmation
    assert not rows.listed() and list(nb.draft_answers.units[REFUSED].channels) == TAGS
    step.finish(nb)
    assert nb.save_experiment()


def test_step_by_step_all_folders_back_from_colour_take_one_submit(tmp_path):
    exp = step.experiment(tmp_path)
    nb = step.opened(*exp, TAGS)
    for value in ("rgb", "channels"):  # colour for every folder by mistake, and back
        nb.type_line.choice.value = value
        nb.type_line.apply.click()
        nb.type_line.replace_yes.click()
    rows = nb.channel_grid.by_repeat
    assert set(rows.listed()) == set(step.UNITS)
    _submit_repeats(nb)  # the user's confirmation of every folder it fills
    assert not rows.listed()
    step.finish(nb)
    assert nb.save_experiment()


def test_pages_a_refused_folder_back_from_colour_after_a_restart_is_not_tagged(
    tmp_path, statement_off
):
    nb, _, rows = _strict(tmp_path, statement_off)  # GONE and OTHER refused by their row
    _confirm(nb, rows, GONE, "override", None)
    nb.channel_grid.types.radios[OTHER].value = "rgb"
    answer_all(nb)
    out = tmp_path / "out"
    assert nb.save_experiment() and not (out / DRAFT_FILENAME).exists()
    nb = opened_pages(tmp_path / "exp", tmp_path / "masks", out)
    nb.channel_grid.types.radios[OTHER].value = "channels"
    nb.channel_grid.same_channels.value = True  # fast mode: headers are read with no click
    # before: tagged from the names saved for GONE
    assert not any(nb.draft_answers.units[OTHER].channels)
    rows = nb.channel_grid.by_repeat
    assert set(rows.listed()) == {OTHER} and "colour" in rows.listed()[OTHER]
    assert not nb.save_experiment()
    saved = answers_from_bytes((out / DRAFT_FILENAME).read_bytes()).tag_review
    assert set(saved.refused) == {OTHER} and not saved.confirmed
    rows.override.buttons[OTHER].click()
    for index, tag in enumerate(PAGE_TAGS):
        rows.override.cells[(OTHER, index)].value = tag
    rows.override.confirm_button.click()
    assert not rows.listed() and nb.draft_answers.units[OTHER].channels == PAGE_TAGS


def test_colour_to_no_answer_holds_the_unit_back_too():
    review = with_type(_answers(COLOUR), LAYOUT, None).tag_review
    assert review.refused == {KEY: RefusedUnit((), KEY, {})} and not review.confirmed


@pytest.mark.parametrize("changed", [step.UNITS[:1], step.UNITS])
@pytest.mark.parametrize("tag", [False, True])
def test_step_by_step_a_type_the_saved_list_overrides_stops_the_save(tmp_path, changed, tag):
    # Issue #825: every folder saved as colour (one channel list, ADR 0006); a folder set to
    # separate channels was written back as colour while the notebook said "Saved".
    exp = step.experiment(tmp_path, rgb=lambda key: True)
    nb = step.opened(*exp, [])
    step.finish(nb)
    assert nb.save_experiment()
    published = (exp[2] / step.DESCRIPTION_FILENAME).read_bytes()
    nb = step.opened(*exp, [], typed=False)
    for key in changed:
        _set_type(nb, key, "channels")
    if tag:  # labels and a Submit do not make the change savable either
        set_labels(nb, TAGS)
        nb.channel_grid.guide.same.value = "yes"
        step.choose(nb, ("whole", 3), TAGS)
        assert nb.channel_grid.guide.submit()
    step.finish(nb)
    assert not nb.save_experiment()
    assert "Saved" not in nb.save_status.value
    said = nb.todo.value
    assert "ctrl / rep1 (answered separate channels, but the channel list is colour (RGB))" in said
    assert "the experiment was saved with one image type for every folder" in said
    assert "nothing is saved yet" not in said and "not declared" not in said
    with pytest.raises(DraftIncomplete, match=r"unit_type_not_kept: ctrl / rep1 / single \(answ"):
        publish_draft(exp[2], nb._draft_base, channel_counts=nb._channel_counts())  # Python
    assert (exp[2] / step.DESCRIPTION_FILENAME).read_bytes() == published
    draft = answers_from_bytes((exp[2] / DRAFT_FILENAME).read_bytes())
    assert all(draft.units[key].image_type == "channels" for key in changed)  # kept
    for key in changed:  # what the message says to do
        _set_type(nb, key, "rgb")
    step.finish(nb)
    assert nb.save_experiment()


def test_step_by_step_a_type_unlike_the_list_of_a_new_experiment_says_what_to_press(tmp_path):
    # Nothing was ever saved: the words of a saved experiment (a new output folder) are wrong.
    exp = step.experiment(tmp_path, rgb=lambda key: True)
    nb = step.opened(*exp, [])
    step.finish(nb)
    _set_type(nb, step.UNITS[0], "channels")
    step.finish(nb)
    assert not nb.save_experiment()
    said = nb.todo.value
    assert "nothing is saved yet" in said and SAME_QUESTION in said
    assert "give every folder the type colour (RGB) again" in said
    assert "was saved with" not in said and "new output folder" not in said
    set_labels(nb, TAGS)  # what the message says to press
    guide = nb.channel_grid.guide
    guide.same.value, guide.narrow.value = "no", "repeat"
    step.choose(nb, ("repeat", "rep1", 3), TAGS)
    assert guide.submit()
    step.finish(nb)
    assert nb.save_experiment()
    channels = step.unit_channels(step.published(exp[2]))
    assert channels["ctrl/rep1"][0] == TAGS and channels["drug/rep1"][0] == ["R", "G", "B"]


def test_a_type_wrong_for_every_folder_is_described_again_with_a_new_output_folder(tmp_path):
    # The way the message of a saved experiment advises, from start to end, on images whose
    # header does not say colour (three samples per pixel, the RGB header override).
    exp = step.experiment(tmp_path)
    for path in exp[0].rglob("*.tif"):
        pixels = np.random.default_rng(1).integers(0, 255, (64, 64, 3), np.uint8)
        tifffile.imwrite(path, pixels, photometric="minisblack", planarconfig="contig")
    nb = step.opened(*exp, [], typed=False)
    for key in step.UNITS:
        _set_type(nb, key, "rgb")

    def override(answers):
        for layout in nb.channel_types.layouts:
            answers = with_override(answers, layout, True)
        return answers

    assert save_change(nb.channel_types.store, override)
    step.finish(nb)
    assert nb.save_experiment()
    nb = step.opened(exp[0], exp[1], tmp_path / "again", TAGS)  # every folder separate channels
    nb.channel_grid.guide.same.value = "yes"
    step.choose(nb, ("whole", 3), TAGS)
    assert nb.channel_grid.guide.submit()
    step.finish(nb)
    assert nb.save_experiment()
    assert nb.run().written


def test_step_by_step_a_new_experiment_changed_to_channels_everywhere_saves_after_no(tmp_path):
    # "Yes" keeps the draft's colour list (header colour), so the message says to answer "No".
    exp = step.experiment(tmp_path, rgb=lambda key: True)
    nb = step.opened(*exp, [])
    step.finish(nb)
    for key in step.UNITS:
        _set_type(nb, key, "channels")
    set_labels(nb, TAGS)
    guide = nb.channel_grid.guide
    guide.same.value = "yes"
    step.choose(nb, ("whole", 3), TAGS)
    assert guide.submit()
    step.finish(nb)
    assert not nb.save_experiment() and SAME_QUESTION in nb.todo.value
    _submit_repeats(nb)  # "No", then one row per repeat folder
    step.finish(nb)
    assert nb.save_experiment()
    channels = step.unit_channels(step.published(exp[2]))
    assert [tags for tags, _ in channels.values()] == [TAGS] * len(step.UNITS)


@pytest.mark.parametrize(
    ("kind", "words"),
    [
        ("rgb", "colour (RGB)"),
        ("channels", "separate channels"),
        ("x", "x"),
        (None, "not answered"),
    ],
)
def test_an_image_type_always_has_words(kind, words):
    assert type_words(kind) == words
