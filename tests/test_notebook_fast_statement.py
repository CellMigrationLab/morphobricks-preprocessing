"""The notebook writes fast mode by default and keeps a published file's mode (Spec ADR 0006).

Conformance plan P40 (a)-(d) on the notebook route: a new description is published as a
fast-mode file (FC1), the list being the tagged unit's tags and the date the day of the user's
action; submitted per repeat, it is strict (no ``channel_layout``, no ``channels_from``);
a published file reopens in its own mode (experiment-v1 section 10) and is switched only by the
user's Submit, recorded as ``switch_mode`` and accepted by publication only then.
"""

from __future__ import annotations

from datetime import date

import pytest

from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from test_notebook_check_save import TAGS, answer_all
from test_notebook_check_save import exp as folders  # noqa: F401

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from guide_driver import set_row, set_types, tag_whole  # noqa: E402
from test_notebook_channels import open_screen, set_labels, tree  # noqa: E402
from test_notebook_row_fold import stepper  # noqa: E402


def _published(out):
    return description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())


def _markers(description):
    return {
        u.channels_from
        for r in description.repeats.values()
        for m in r.members.values()
        for u in m.technical_repeats.values()
    }


def test_p40a_a_new_description_is_published_in_fast_mode_by_default(folders):  # noqa: F811
    nb = stepper(*folders)
    assert nb.channel_grid.same_channels  # FC1
    answer_all(nb)
    assert nb.save_experiment()
    published = _published(folders[2])
    layout = published.channel_layout
    assert layout is not None and layout.confirmed_on == date.today().isoformat()
    first = sorted(
        (c.source_folder, m.source_repeat, u)
        for r in published.repeats.values()
        for cid, m in r.members.items()
        for c in [published.conditions[cid]]
        for u in m.technical_repeats.values()
    )[0][2]
    assert layout.channels == first.channels  # the order of the tagged unit
    assert _markers(published) == {"experiment"}


def _strict(nb):
    """Submit the tags per biological repeat: a strict description."""
    nb.channel_labels.confirmed or set_labels(nb, TAGS)
    for repeat in ("rep1", "rep2"):
        assert set_row(nb, (repeat, 3), TAGS)


def test_p40b_c_submitted_per_repeat_the_file_is_strict_and_reopens_strict(folders):  # noqa: F811
    nb = stepper(*folders)
    _strict(nb)
    answer_all(nb)
    assert nb.save_experiment()
    published = _published(folders[2])
    assert published.channel_layout is None and _markers(published) == {None}
    again = stepper(*folders)
    assert not again.channel_grid.same_channels
    assert again.draft_answers is None or again.draft_answers.channel_layout is None


def test_10_a_published_fast_file_reopens_fast_and_is_switched_only_by_the_user(folders):  # noqa: F811
    nb = stepper(*folders)
    answer_all(nb)
    assert nb.save_experiment()
    again = stepper(*folders)
    assert again.channel_grid.same_channels  # its own mode, not the default
    _strict(again)  # the user's switch
    answers = again.draft_answers
    assert answers.channel_layout is None and answers.switch_mode
    answer_all(again)
    assert again.save_experiment()
    assert _published(folders[2]).channel_layout is None


def test_headers_naming_the_labels_in_another_order_are_listed_and_never_tagged(tmp_path):
    """Re-review of #362: only the user's action makes a unit "tagged on its own" (section 10)."""
    other = ("drug", "rep1", "single")
    odd = lambda f: ["ACTIN", "DNA", "PHASE"] if f == "drug/rep1" else list(TAGS)  # noqa: E731
    nb = open_screen(tree(tmp_path, odd), tmp_path / "out")
    set_labels(nb, TAGS)
    assert not nb.draft_answers.units  # nothing tagged from a header on opening
    assert tag_whole(nb, TAGS)
    rows = nb.channel_grid.by_repeat
    assert set(rows.listed()) == {other} and not any(nb.draft_answers.units[other].channels)
    rows.override.buttons[other].click()
    for index, tag in enumerate(("ACTIN", "DNA", "PHASE")):
        rows.override.cells[(other, index)].value = tag
    assert rows.override.confirm()
    units = nb.draft_answers.units
    assert units[other].channels_from == "unit"
    assert {u.channels_from for k, u in units.items() if k != other} == {"experiment"}


def test_a_units_image_type_answered_by_the_user_is_never_replaced_by_the_list(tmp_path):
    """Third review of #362: an image type the user picks for one unit is the user's action.

    drug/rep1 answered ``rgb`` while the list's type is ``channels``:
    it is marked ``unit`` and published with its own answer, never materialised to the list's
    type (FC4: a different image type is refused, never adjusted; section 3.3).
    """
    from morphobricks_preprocessing.draft_answers import fast_units

    other = ("drug", "rep1", "single")
    nb = open_screen(tree(tmp_path, lambda f: None), tmp_path / "out")
    set_labels(nb, TAGS)
    assert tag_whole(nb, TAGS)
    assert nb.draft_answers.units[other].channels_from == "experiment"
    set_types(nb, {other: "rgb"})  # the user's type, no cell clicked
    assert tag_whole(nb, TAGS)
    answers = nb.draft_answers
    assert answers.units[other].image_type == "rgb"
    assert answers.units[other].channels_from == "unit"
    kept = fast_units(nb._draft_base, answers).units[other]
    assert kept.image_type == "rgb"  # not replaced by the list's type


def test_a_user_s_save_notes_the_units_it_changed():
    from dataclasses import replace

    from morphobricks_preprocessing.draft_answers import DraftAnswers, UnitAnswer
    from morphobricks_preprocessing.notebook_channels_view import save_change, user_units

    class Store:
        def __init__(self):
            self.saved = DraftAnswers("absent", "0" * 40)

        def answers(self):
            return self.saved

        def update(self, new):
            self.saved = new
            return True

    store, key = Store(), ("c", "r", "t")
    unit = UnitAnswer(("DNA",), "channels")
    store.update(replace(store.saved, units={key: unit}))  # the statement's own save
    assert user_units(store, "tags") == user_units(store, "type") == frozenset()
    save_change(store, lambda a: replace(a, units={key: replace(unit, image_type="rgb")}))
    assert user_units(store, "type") == {key} and user_units(store, "tags") == frozenset()


def _published_then_renamed(folders, *, fast):  # noqa: F811
    """Publish (fast or strict), rename drug's channel 1 to Hoechst, reopen, change a reference.

    The reference change is an answer to save; the renamed header contradicts the saved list.
    """
    from channel_images import write_channels
    from test_notebook_check_save import FOLDERS, KINDS, opened

    first = opened(*folders)
    if not fast:
        _strict(first)
    answer_all(first)
    assert first.save_experiment()
    published = (folders[2] / DESCRIPTION_FILENAME).read_bytes()
    for seed, folder in enumerate(FOLDERS[2:]):
        names = ["Hoechst", "Actin", "Ch3"]
        write_channels(folders[0] / folder / "a.tif", names, KINDS, seed=seed)
    nb = opened(*folders)
    nb.reference_boxes["drug"].value = ""  # a change to save: compared against nothing
    nb._refresh_check_save()
    return nb, published


def test_owner_20_nov_fast_mode_saves_the_draft_but_refuses_to_publish_a_contradiction(
    folders,  # noqa: F811
):
    """Owner decision of 20 November 2026 (ADR 0006 section 10)."""
    from morphobricks_preprocessing.description_file import DRAFT_FILENAME

    nb, before = _published_then_renamed(folders, fast=True)
    assert nb._check is not None and nb._check.can_save  # a valid description
    assert nb._check.fast_refusals and not nb._check.can_publish
    assert nb.save_button.disabled and not nb.save_experiment()
    shown = nb.save_note.value
    assert "Not publishable in fast mode yet" in shown and "Hoechst" in shown
    assert (folders[2] / DESCRIPTION_FILENAME).read_bytes() == before  # nothing published
    assert b'"reference": ""' in (folders[2] / DRAFT_FILENAME).read_bytes()  # the draft saved


def test_owner_20_nov_strict_mode_keeps_saving_with_the_runs_refusal_named(
    folders,  # noqa: F811
):
    """Strict mode is unchanged (owner, 10 November 2026): it saves, the run will stop."""
    nb, _ = _published_then_renamed(folders, fast=False)
    assert not nb._check.fast_refusals and nb._check.can_publish
    assert "You can save, but the run will stop" in nb.save_note.value
    assert nb.save_experiment()
