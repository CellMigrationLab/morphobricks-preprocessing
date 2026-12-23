"""Several folder renames stated together are one change of the published folders (#403)."""

from dataclasses import replace

import pytest

from morphobricks_preprocessing.description_reconcile import (
    FolderRename,
    RenameRefused,
    confirm_repeat,
    reconcile,
)
from morphobricks_preprocessing.description_removal import candidate, reconfirmations
from morphobricks_preprocessing.run.description_file import publish_description
from test_spec_reconcile import DAY, folder, model, published_in


def moved_folders(published, **names):
    """The folder of v33 with the condition, a repeat and a technical folder renamed."""
    seen = {}
    for k, count in folder(published).items():
        if k.condition == "control":
            repeat = names.get(k.source_repeat, k.source_repeat)
            k = replace(k, condition="ctl", source_repeat=repeat)
        seen[k] = count
    return seen


@pytest.mark.parametrize("backwards", [False, True])
def test_a_condition_and_a_member_folder_renamed_together_are_one_change(tmp_path, backwards):
    """The statements name published folders, in any order (#403)."""
    published = model("v33")
    old = next(k for k in folder(published) if k.condition == "control")
    seen = moved_folders(published, **{old.source_repeat: "day1"})
    statements = [
        FolderRename("condition", "control", "ctl", DAY),
        FolderRename("member", old.source_repeat, "day1", DAY, condition="control"),
    ]
    with pytest.raises(RenameRefused, match="is not in the experiment"):
        reconcile(published, seen, statements[1:])
    rec = reconcile(published, seen, statements[::-1] if backwards else statements)
    assert rec.new == () and rec.removed == ()
    draft = candidate(published, rec)
    assert draft.conditions["ctrl"].source_folder == "ctl"
    found = reconfirmations(published, draft, rec)
    assert found.open == () and {c.confirmed_on for c in found.accepted} == {DAY}
    for repeat in rec.reopened:
        draft = confirm_repeat(draft, repeat, DAY)
    output, base = published_in(tmp_path, published)
    publish_description(output, draft, base_sha256=base, confirmations=found.accepted)
    text = (output / "morphobricks.toml").read_text()
    assert 'source_folder = "ctl"' in text and "day1" in text
    assert reconcile(draft, seen).reopened == {}


def test_renames_stated_together_are_refused_when_a_folder_is_left_or_taken():
    published = model("v33")
    old = next(k for k in folder(published) if k.condition == "control")
    seen = moved_folders(published, **{old.source_repeat: "day1"})
    condition = FolderRename("condition", "control", "ctl", DAY)
    member = FolderRename("member", old.source_repeat, "day1", DAY, condition="control")
    left = {
        **seen,
        replace(old, condition="ctl"): seen[replace(old, condition="ctl", source_repeat="day1")],
    }
    with pytest.raises(RenameRefused, match="still in the experiment"):
        reconcile(published, left, [condition, member])
    with pytest.raises(RenameRefused, match="renamed twice"):
        reconcile(published, seen, [condition, member, replace(member, new="day2")])
    with pytest.raises(RenameRefused) as refused:
        reconcile(published, seen, [condition, replace(member, condition="ctl")])
    assert str(refused.value) == (
        f"no published folder {old.source_repeat!r} to rename (member) in the condition folder "
        "'ctl': that is the new name of the condition. Name its published (old) folder, 'control', "
        "as a repeat renamed together with its condition always does"
    )
    with pytest.raises(RenameRefused, match=r"Name the condition by its published \(old\) folder"):
        reconcile(published, seen, [replace(member, condition="ctl")])


def test_a_technical_and_a_condition_folder_renamed_together_are_one_change():
    published = model("v06")
    old = next(k for k in folder(published) if k.technical != "single")
    names = {old.technical: "renamed_acq"}
    seen = {
        replace(
            k,
            condition="renamed" if k.condition == old.condition else k.condition,
            technical=names.get(k.technical, k.technical),
        ): count
        for k, count in folder(published).items()
    }
    statements = [
        FolderRename("technical", old.technical, "renamed_acq", DAY),
        FolderRename("condition", old.condition, "renamed", DAY),
    ]
    rec = reconcile(published, seen, statements)
    assert rec.new == () and rec.removed == ()
    assert replace(rec, renames=()) == replace(
        reconcile(published, seen, statements[::-1]), renames=()
    )
