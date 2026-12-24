"""One row of tags for a repeat folder in every condition, and the units it refuses.

*Same order within each biological repeat folder* opens one row per repeat folder name and
channel count; Submit saves its tags for every condition's units of that repeat (technical
repeats included). Headers are checked per unit: a contradiction is listed and that unit is not
filled (:mod:`.repeat_tags`, :mod:`.notebook_channels_submit`).
"""

from __future__ import annotations

import pytest

from channel_images import write_channels, write_masks
from morphobricks_preprocessing.channel_labels import UnitLayout
from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from morphobricks_preprocessing.draft_answers import DraftAnswers, UnitAnswer
from morphobricks_preprocessing.repeat_tags import (
    pairing_collision,
    repeat_apart,
    repeat_fill,
    repeat_groups,
    repeat_lead,
    repeat_shown,
)

UNITS = [(c, b, t) for c in ("ctrl", "drug") for b in ("rep1", "rep2") for t in ("t1", "t2")]
TAGS = ("DNA", "ACTIN", "PHASE")
EXTRA = (*TAGS, "EXTRA")
KINDS4 = ["blobs", "filaments", "cells", "blobs"]


def _layout(key, count=3, names=None):
    return UnitLayout(key, "/".join(key) + "/a.tif", count, tuple(names or (None,) * count))


# --- the rows (pure) --------------------------------------------------------------------------


def test_c_a_row_holds_every_condition_and_technical_repeat_of_one_repeat_and_count():
    layouts = [_layout(k, 4 if k[1] == "rep2" and k[2] == "t2" else 3) for k in UNITS]
    groups = repeat_groups(layouts)
    assert list(groups) == [("rep1", 3), ("rep2", 3), ("rep2", 4)]
    assert [u.key for u in groups[("rep1", 3)]] == [k for k in sorted(UNITS) if k[1] == "rep1"]
    assert {u.key for u in groups[("rep2", 4)]} == {("ctrl", "rep2", "t2"), ("drug", "rep2", "t2")}


def test_a_unit_whose_header_contradicts_the_row_is_listed_not_filled():
    group = (
        _layout(("ctrl", "rep2", "t1"), names=("Hoechst", "Actin", "Ch3")),
        _layout(("drug", "rep2", "t1"), names=("Actin", "Hoechst", "Ch3")),
    )
    save, cells, refused = repeat_fill(DraftAnswers("absent", "0" * 40), group, TAGS, TAGS)
    assert list(save) == [("ctrl", "rep2", "t1")] and len(cells) == 3
    assert [d.index for d in refused[("drug", "rep2", "t1")]] == [0, 1]


def test_the_layout_leaves_out_colour_units_other_counts_and_units_tagged_on_their_own():
    from morphobricks_preprocessing.channel_matrix import layout_group

    colour, *rest = UNITS[:5]
    layouts = [UnitLayout(colour, "a.tif", 3, (None,) * 3, True), *(_layout(k) for k in rest[:3])]
    layouts.append(_layout(rest[3], 4))
    assert [u.key for u in layout_group(layouts, set())] == rest[:3]  # the first unit's count
    assert [u.key for u in layout_group(layouts, {rest[0]})] == rest[1:3]  # answered colour
    assert [u.key for u in layout_group(layouts, set(), {rest[1]})] == [rest[0], rest[2]]


@pytest.mark.parametrize(
    ("swapped", "said"),
    [
        (["Actin", "Hoechst", "Ch3"], ("C0", "C1")),  # the first unit's names in another order
        (["PHASE", "Actin", "Ch3"], ("C0",)),  # a name equal to another label
        (["Hoechst", "Phalloidin", "Ch3"], ("C1",)),  # another name
    ],
)
def test_submit_lists_a_header_that_contradicts_the_whole_dataset_s_row(tmp_path, swapped, said):
    odd = ("ctrl", "rep2", "t1")
    names = lambda k: swapped if k == odd else ["Hoechst", "Actin", "Ch3"]  # noqa: E731
    nb = opened(*_experiment(tmp_path, names=names))
    set_labels(nb, list(TAGS))
    assert tag_whole(nb, TAGS)
    grid = nb.channel_grid
    units = nb.draft_answers.units
    assert not any(units[odd].channels) and not grid.complete  # never filled
    assert all(units[k].channels == TAGS for k in UNITS if k != odd)
    listed = grid.by_repeat.listed()
    assert list(listed) == [odd]
    shown = repr(grid.widget)
    assert all(f"{c}: header ‘" in shown for c in said)
    own = ("ACTIN", "DNA", "PHASE")  # nothing reordered for the user: their tags
    grid.by_repeat.override.buttons[odd].click()
    for index, tag in enumerate(own):
        grid.by_repeat.override.cells[(odd, index)].value = tag
    assert grid.by_repeat.override.confirm()
    assert nb.draft_answers.units[odd].channels == own
    assert grid.complete and not grid.by_repeat.listed()


def test_d_a_row_shows_saved_tags_only_when_every_unit_holds_them():
    from dataclasses import replace

    from morphobricks_preprocessing.draft_answers import UnitAnswer

    group = tuple(_layout(k) for k in UNITS if k[1] == "rep2")
    answers = DraftAnswers("absent", "0" * 40)
    assert repeat_shown(answers, group) is None
    units = {u.key: UnitAnswer(TAGS, "channels") for u in group}
    assert repeat_shown(replace(answers, units=units), group) == TAGS
    units[group[0].key] = UnitAnswer(("ACTIN", "DNA", "PHASE"), "channels")
    assert repeat_shown(replace(answers, units=units), group) is None


def test_4_one_folder_name_paired_into_different_repeats_is_a_collision():
    from dataclasses import replace

    group = tuple(_layout(k) for k in UNITS if k[1] == "rep2")
    answers = DraftAnswers("absent", "0" * 40)
    assert pairing_collision(answers, group) is None
    paired = replace(answers, pairing={("drug", "rep2"): "repX"})
    assert pairing_collision(paired, group) == {"ctrl": "rep2", "drug": "repX"}


# --- the notebook -----------------------------------------------------------------------------

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from guide_driver import answer, set_row, set_types, tag_unit, tag_whole  # noqa: E402
from test_notebook_channels import set_labels  # noqa: E402
from test_notebook_check_save import answer_all, opened  # noqa: E402


def _experiment(tmp_path, extra=(), names=None):
    """Write the 2 x 2 x 2 design; rep2 has a fourth channel in the conditions ``extra``."""
    root, masks = tmp_path / "exp", tmp_path / "masks"
    for i, key in enumerate(UNITS):
        four = key[0] in extra and key[1] == "rep2"
        kinds = KINDS4 if four else KINDS4[:3]
        named = None if names is None else names(key)
        write_channels(root.joinpath(*key, "a.tif"), named, kinds, seed=i + 1)
        write_masks(masks, {"/".join(key) + "/a.tif": i + 1}, {"Nuclei": "labels"})
    return root, masks, tmp_path / "out"


def test_b_strict_mode_one_row_fills_every_condition_of_the_repeat(tmp_path):
    root, masks, out = _experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    set_row(nb, ("rep2", 3), TAGS)
    units = nb.draft_answers.units
    assert {k for k, u in units.items() if u.channels == TAGS} == {
        k for k in UNITS if k[1] == "rep2"
    }
    assert not any(
        units[k].channels != (None,) * 3 for k in UNITS if k[1] == "rep1"
    )  # another repeat: untouched
    assert all(u.channels_from is None for u in units.values())  # strict: no marker


def test_a_owner_case_one_repeat_with_an_extra_channel_publishes(tmp_path):
    root, masks, out = _experiment(tmp_path, extra=("ctrl", "drug"))
    nb = opened(root, masks, out)
    set_labels(nb, list(EXTRA))
    assert set_row(nb, ("rep1", 3), TAGS)
    assert set_row(nb, ("rep2", 4), EXTRA)  # one row, one action, for ctrl and drug
    answer_all(nb)
    units = nb.draft_answers.units
    assert all(units[k].channels == (EXTRA if k[1] == "rep2" else TAGS) for k in UNITS)
    assert nb.save_experiment()
    published = description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())
    assert published.channel_layout is None  # strict: each unit keeps its own list


def _contradicting(key):
    """drug/rep2/t1's header names its channels in another order than every other unit."""
    return (
        ["Actin", "Hoechst", "Ch3"]
        if key == ("drug", "rep2", "t1")
        else ["Hoechst", "Actin", "Ch3"]
    )


def test_1_5_the_list_is_the_current_state_and_publishing_waits_for_it(tmp_path):
    root, masks, out = _experiment(tmp_path, names=_contradicting)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    rows = nb.channel_grid.by_repeat
    set_row(nb, ("rep2", 3), TAGS)
    odd = ("drug", "rep2", "t1")
    assert list(rows.listed()) == [odd] and "not filled" in rows.message
    nb.channel_grid.refresh()  # shown again on every redraw while it holds
    assert "drug / rep2 / t1" in rows.message
    set_row(nb, ("rep1", 3), TAGS)  # another row: never a release
    assert list(rows.listed()) == [odd]
    _override(nb, odd, ("ACTIN", "DNA", "PHASE"))  # the user confirms its own tags
    assert not rows.listed()
    nb.channel_grid.refresh()
    assert "not filled" not in rows.message  # no stale contradiction
    answer_all(nb)
    assert nb.save_experiment()


def test_1_5_publishing_is_refused_while_a_unit_is_listed(tmp_path):
    odd = ("drug", "rep2", "t1")
    names = lambda k: ["P", "Q", "Ch3"] if k == odd else ["X", "Y", "Ch3"]  # noqa: E731
    root, masks, out = _experiment(tmp_path, names=names)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    own = ("ACTIN", "DNA", "PHASE")
    assert tag_unit(nb, odd, own)  # a row of its own, before the row below
    set_row(nb, ("rep1", 3), TAGS)
    set_row(nb, ("rep2", 3), TAGS)  # the row contradicts the unit's header: listed
    rows = nb.channel_grid.by_repeat
    assert list(rows.listed()) == [odd]
    assert nb.draft_answers.units[odd].channels == own  # as it was
    answer_all(nb)
    nb._refresh_check_save()
    assert nb.save_button.disabled and not nb.save_experiment()
    assert "row did not fill: see Channels" in nb.save_blocker.value
    assert not (out / DESCRIPTION_FILENAME).exists()


@pytest.mark.parametrize("drug_rep2", [3, 4])  # 4: no row holds both conditions
def test_4_a_folder_name_paired_into_different_repeats_flags_its_row_and_fills_nothing(
    tmp_path, drug_rep2
):
    from dataclasses import replace

    root, masks, out = _experiment(tmp_path, extra=("drug",) if drug_rep2 == 4 else ())
    nb = opened(root, masks, out)
    set_labels(nb, list(EXTRA))
    set_types(nb)
    assert nb._answer(replace(nb.draft_answers, pairing={("drug", "rep2"): "repX"}))
    nb.channel_grid.refresh()
    guide = nb.channel_grid.guide
    answer(nb, "repeat")
    assert ("repeat", "rep2", drug_rep2) in guide.drops
    for drops in guide.drops.values():
        for drop, tag in zip(drops, EXTRA, strict=False):
            drop.value = tag
    assert not guide.submit()
    assert "ctrl → rep2, drug → repX" in guide.message.value
    assert not any(any(u.channels) for u in nb.draft_answers.units.values())


def _listed_unit(tmp_path):
    """Open the contradicting design and click rep2's row: drug/rep2/t1 is listed."""
    root, masks, out = _experiment(tmp_path, names=_contradicting)
    nb = opened(root, masks, out)
    set_labels(nb, list(EXTRA))  # one more label, to change a tag without a duplicate
    set_row(nb, ("rep2", 3), TAGS)
    odd = ("drug", "rep2", "t1")
    assert list(nb.channel_grid.by_repeat.listed()) == [odd]
    return nb, odd


def _override(nb, unit, tags):
    """Confirm a listed unit with its own tags, in its editor."""
    editor = nb.channel_grid.by_repeat.override
    editor.buttons[unit].click()
    for index, tag in enumerate(tags):
        editor.cells[(unit, index)].value = tag
    editor.confirm_button.click()


def test_5_a_listed_unit_leaves_the_list_when_a_row_of_its_own_fits_its_header(tmp_path):
    nb, odd = _listed_unit(tmp_path)
    rows = nb.channel_grid.by_repeat
    tag_unit(nb, odd, ("ACTIN", "DNA", "PHASE"))  # the header's own order: answered
    assert not rows.listed()
    nb.channel_grid.refresh()
    assert "not filled" not in rows.message


def test_5_a_change_of_the_image_type_alone_keeps_the_unit_listed(tmp_path):
    from dataclasses import replace

    nb, odd = _listed_unit(tmp_path)
    rows = nb.channel_grid.by_repeat
    answers = nb.draft_answers
    units = dict(answers.units)
    units[odd] = replace(units.get(odd) or UnitAnswer((None,) * 3), image_type="channels")
    assert nb._answer(replace(answers, units=units))  # same tags, another image type
    nb.channel_grid.refresh()
    assert list(rows.listed()) == [odd]  # its tags did not change: still not answered


def test_5_a_unit_tagged_to_its_header_before_the_click_is_listed_until_an_action_on_it(tmp_path):
    root, masks, out = _experiment(tmp_path, names=_contradicting)
    nb = opened(root, masks, out)
    set_labels(nb, list(EXTRA))
    odd = ("drug", "rep2", "t1")
    tag_unit(nb, odd, ("ACTIN", "DNA", "PHASE"))  # the header's own order, before any click
    set_row(nb, ("rep2", 3), TAGS)  # the row contradicts the header, but the unit fits it
    rows = nb.channel_grid.by_repeat
    # refused by the click: a tag saved before it is no action on the refusal (review am)
    assert odd in rows.listed()
    tag_unit(nb, odd, ("ACTIN", "DNA", "PHASE"))
    assert odd not in rows.listed()


# --- #366: mixed units, collisions across counts, refusals after a failed save ------------------


def _layout_mixed(key, uniform=True, agree=True):
    return UnitLayout(
        key, "/".join(key) + "/a.tif", 3, (None,) * 3, uniform=uniform, counts_agree=agree
    )


def test_b3_a_row_never_fills_a_unit_whose_images_disagree_pure():
    odd, short = ("ctrl", "rep2", "t1"), ("drug", "rep2", "t1")
    group = (
        _layout_mixed(odd, uniform=False),
        _layout_mixed(short, uniform=False, agree=False),
        _layout_mixed(("drug", "rep2", "t2")),
    )
    save, cells, refused = repeat_fill(DraftAnswers("absent", "0" * 40), group, TAGS, TAGS)
    assert list(save) == [("drug", "rep2", "t2")] and len(cells) == 3
    assert refused == {}  # the mixed units are named by repeat_apart, not by a header difference
    assert set(repeat_apart(group)) == {odd, short}


def test_b3_the_reference_of_a_row_is_never_a_unit_whose_images_disagree():
    from dataclasses import replace

    names = ("Ch1", "Ch2", "Ch3")
    mixed = replace(_layout(("ctrl", "rep2", "t1"), names=names), uniform=False)
    group = (
        mixed,
        _layout(("ctrl", "rep2", "t2"), names=("n1", "n2", "n3")),
        _layout(("drug", "rep2", "t2"), names=("n1", "n2", "n3")),
    )
    assert repeat_lead(group).key == ("ctrl", "rep2", "t2")
    save, cells, refused = repeat_fill(DraftAnswers("absent", "0" * 40), group, TAGS, TAGS)
    assert list(save) == [("ctrl", "rep2", "t2"), ("drug", "rep2", "t2")] and not refused
    assert repeat_lead(group[:1]) is None  # all apart: nothing to compare, nothing filled
    assert repeat_fill(DraftAnswers("absent", "0" * 40), group[:1], TAGS, TAGS)[0] == {}


def _mixed_experiment(tmp_path):
    """rep2/t1 of ctrl and of drug each have two images that name different channels.

    (Two images of one unit with different channel counts are refused earlier, when the axis
    roles are confirmed, so that case is covered by the pure test above.)
    """
    root, masks, out = _experiment(tmp_path)
    write_channels(root / "ctrl/rep2/t1/a.tif", ["Hoechst", "Actin", "Ch3"], KINDS4[:3], seed=40)
    write_channels(root / "ctrl/rep2/t1/b.tif", ["Actin", "Hoechst", "Ch3"], KINDS4[:3], seed=41)
    write_channels(root / "drug/rep2/t1/a.tif", ["Hoechst", "Actin", "Ch3"], KINDS4[:3], seed=42)
    write_channels(root / "drug/rep2/t1/b.tif", ["Hoechst", "Actin", "Other"], KINDS4[:3], seed=43)
    write_masks(
        masks,
        {"ctrl/rep2/t1/b.tif": 40, "drug/rep2/t1/b.tif": 41},
        {"Nuclei": "labels"},
    )
    return root, masks, out


def test_b3_a_row_does_not_fill_a_unit_with_conflicting_headers_or_counts(tmp_path):
    root, masks, out = _mixed_experiment(tmp_path)
    nb = opened(root, masks, out)
    set_labels(nb, list(TAGS))
    set_row(nb, ("rep2", 3), TAGS)
    units = nb.draft_answers.units
    mixed = [("ctrl", "rep2", "t1"), ("drug", "rep2", "t1")]
    assert not any(any(units[k].channels) for k in mixed)
    assert units[("ctrl", "rep2", "t2")].channels == TAGS  # a uniform unit is filled
    rows = nb.channel_grid.by_repeat
    assert set(rows.listed()) == set(mixed)
    shown = rows.message
    assert "ctrl / rep2 / t1" in shown and "drug / rep2 / t1" in shown
    assert "its images do not all have one header" in shown  # the matrix's own reason
    assert "corrected or separated" in shown
    assert "in no row: their images disagree" in repr(nb.channel_grid.guide.rows_box.children)
    nb.channel_grid.refresh()
    assert set(rows.listed()) == set(mixed)  # still listed on every redraw


@pytest.mark.parametrize("how", ["stopped", "refused"])
def test_b5_a_failed_corrective_save_keeps_the_unit_listed_and_check_save_refusing(
    tmp_path, monkeypatch, how
):
    nb, odd = _listed_unit(tmp_path)
    out, grid, rows = tmp_path / "out", nb.channel_grid, nb.channel_grid.by_repeat
    own = ("ACTIN", "DNA", "PHASE")  # a corrective row that fits the header

    def failing(self, tags, cells, then=None):
        if how == "stopped":
            raise RuntimeError("the save failed")
        return False

    monkeypatch.setattr(type(grid), "commit", failing)
    if how == "stopped":
        with pytest.raises(RuntimeError):
            tag_unit(nb, odd, own)
    else:
        assert not tag_unit(nb, odd, own)
    monkeypatch.undo()
    assert list(rows.listed()) == [odd]  # nothing was saved: the contradiction is still there
    nb._refresh_check_save()
    assert nb.save_button.disabled and not nb.save_experiment()
    assert not (out / DESCRIPTION_FILENAME).exists()
    assert tag_unit(nb, odd, own)  # the same corrective save, now succeeding
    assert not rows.listed()
