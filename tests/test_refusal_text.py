"""A refusal as text for a person (``refusal_text``), and what the shared messages say to do."""

from __future__ import annotations

import json

import pytest

from morphobricks_preprocessing import (
    InvalidSetting,
    MissingSetting,
    entry_error_json,
    entry_setting_invalid,
    entry_setting_missing,
    refusal_text,
)
from morphobricks_preprocessing.entry_settings import read_declaration, resolve_settings
from morphobricks_preprocessing.mask_rules import NO_MASKS_FIX, unchecked_message
from morphobricks_preprocessing.run_inputs_refusals import scope_refusal


def test_each_problem_is_followed_by_its_own_fix():
    error = entry_setting_invalid(
        [
            InvalidSetting("common.channel_ids", "empty. It names none", "Name one. Or all."),
            InvalidSetting("common.device", "'gpu' is not allowed", 'Give common.device = "cpu".'),
            InvalidSetting("common.sizes", "empty", "Name one. Or all."),  # the JSON says it once
        ]
    )
    assert refusal_text(entry_error_json(error)).splitlines() == [
        "Refused: ENTRY_SETTING_INVALID",
        "common.channel_ids: empty. It names none.",
        "Fix: Name one. Or all.",
        "common.device: 'gpu' is not allowed.",
        'Fix: Give common.device = "cpu".',
        "common.sizes: empty.",
        "Fix: Name one. Or all.",
    ]


def test_a_fix_in_the_middle_of_the_message_is_shown_once_as_the_fix():
    error = entry_setting_missing("demo", [MissingSetting("common.backend", ("numpy", "numba"))])
    problem, fix = refusal_text(entry_error_json(error)).splitlines()[1:]
    assert problem.endswith("common.backend (numpy | numba). Nothing was read or written.")
    assert fix == f"Fix: {error.fix}"


def test_a_fix_the_message_does_not_hold_comes_last_and_an_error_without_a_code_is_its_message():
    refusal = json.dumps({"code": "A_X", "message": "A_X: no.\nNot at all.", "fix": "Do it."})
    assert refusal_text(refusal) == "Refused: A_X\nno.\nNot at all.\nFix: Do it."
    assert refusal_text(entry_error_json(OSError("disk full"))) == "Refused.\ndisk full"


@pytest.mark.parametrize(("kind", "has"), [("mask", ["Cells", "Nuclei"]), ("channel", ["DNA"])])
def test_a_name_no_image_has_is_answered_with_the_names_they_have(kind, has):
    found = scope_refusal("cells", kind, ["a.tif", "b.tif"], 2, has=has)
    assert found.files == ("a.tif", "b.tif")
    assert found.message == (
        f"The {kind} 'cells' is present in 0 of 2 images. They have: {', '.join(has)}. "
        "Use one of these names (A_SCOPE_INCOMPLETE)."
    )


def test_a_run_without_masks_says_so_with_the_commands():
    message = scope_refusal("Cells", "mask", ["a.tif"], 1).message
    assert "They have no masks. " + NO_MASKS_FIX in message
    for command in ("declare-masks --output", "run EXPERIMENT --masks", "masks --output"):
        assert f"morphobricks-preprocessing {command}" in message


class _NoMasks:
    def fovs(self):
        return ()

    def description(self):
        return self

    masks: dict = {}


def test_a_mask_setting_on_a_run_without_masks_says_so():
    declared = {"common.sets": {"type": "list[string]", "allowed": {"from_folder": "mask_ids"}}}
    defaults = {"settings_version": 1, "common": {"sets": {"unit": "", "help": "The masks."}}}
    with pytest.raises(ValueError, match="'Cells' cannot be used: this run has no masks") as found:
        resolve_settings(
            read_declaration("demo", defaults, declared),
            {"common": {"sets": ["Cells"]}},
            inputs=_NoMasks(),
        )
    assert found.value.fix == NO_MASKS_FIX + "."


def test_the_mask_check_is_given_as_a_command():
    assert "morphobricks-preprocessing masks --output FOLDER" in unchecked_message("Cells", "(x)")
