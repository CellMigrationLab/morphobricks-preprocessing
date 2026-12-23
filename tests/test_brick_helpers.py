"""Small additions the other bricks asked for: #583, #600, #601, #616, #636 and #815."""

from __future__ import annotations

import inspect
import shlex

import numpy as np
import pytest
from morphobricks_normalization.settings import DEFAULT_PERCENTILE

from morphobricks_preprocessing import (
    MissingSetting,
    RunInputs,
    entry_setting_missing,
    missing_pixel_size_message,
)
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.entry_declaration import DeclarationError, read_declaration
from morphobricks_preprocessing.entry_errors import EntryError
from morphobricks_preprocessing.entry_settings import resolve_settings
from morphobricks_preprocessing.open_checks import OPEN_PHASES
from morphobricks_preprocessing.report import group_summaries
from morphobricks_preprocessing.testing import make_clean_run

# --- #583: RunInputs.open says what it is checking


def test_an_open_tells_its_progress_and_gives_the_same_run(tmp_path):
    made = make_clean_run(tmp_path, mask_types=("Cells",))
    told = []
    opened = RunInputs.open(made.output, progress=lambda *what: told.append(what))
    plain = RunInputs.open(made.output)
    assert (opened.manifest, opened.files) == (plain.manifest, plain.files)
    assert tuple(dict.fromkeys(phase for phase, *_ in told)) == OPEN_PHASES
    assert [done for phase, done, _, _ in told if phase == "images"] == [0, 1, 2, 3, 4]


# --- #601: make_clean_run writes masks of each representation


@pytest.mark.parametrize(
    ("representation", "values"),
    [("instances", [0, 1, 2]), ("binary", [0, 1]), ("parent_labels", [0, 1, 2])],
)
def test_a_clean_run_declares_and_writes_the_asked_representation(tmp_path, representation, values):
    made = make_clean_run(tmp_path, mask_types={"Cells": "instances", "Other": representation})
    run = RunInputs.open(made.output)
    declared = run.mask_semantics()
    assert declared["Cells"].representation == "instances"
    assert declared["Other"].representation == representation
    fov = run.fovs()[0]
    assert np.unique(run.read_mask(fov, "Other")).tolist() == values
    assert run.mask_check_status("Other", fov) == "checked"


def test_an_unknown_representation_is_refused(tmp_path):
    with pytest.raises(ValueError, match="representation is one of"):
        make_clean_run(tmp_path, mask_types={"Cells": "labels"})
    assert not list(tmp_path.iterdir())


# --- #616: a setting required when a list contains a value

DEFAULTS = {
    "settings_version": 1,
    "common": {},
    "run": {"models": {"unit": "", "help": "The models."}},
    "dino": {"size": {"unit": "px", "help": "Its input size."}},
}


def _declared(when, models="list[string]"):
    settings = {
        "run.models": {"type": models},
        "dino.size": {"type": "integer", "required": {"when": when}},
    }
    return read_declaration("demo", DEFAULTS, settings)


def test_a_setting_is_required_when_the_list_contains_the_value():
    declaration = _declared({"setting": "run.models", "contains": "dino"})
    without = resolve_settings(declaration, {"run": {"models": ["dinov2"]}})
    assert "dino.size" not in without.values
    with pytest.raises(EntryError) as raised:
        resolve_settings(declaration, {"run": {"models": ["cells", "dino"]}})
    assert (raised.value.code, raised.value.subjects) == ("ENTRY_SETTING_MISSING", ("dino.size",))
    given = {"run": {"models": ["dino"]}, "dino": {"size": 224}}
    assert resolve_settings(declaration, given).values["dino.size"] == 224


@pytest.mark.parametrize(
    ("when", "models"),
    [
        ({"setting": "run.models", "contains": "dino"}, "string"),
        ({"setting": "run.other", "contains": "dino"}, "list[string]"),
        ({"setting": "run.models", "contains": "dino", "equals": 1}, "list[string]"),
    ],
)
def test_a_contains_that_names_no_list_setting_is_refused(when, models):
    with pytest.raises(DeclarationError, match="dino.size: required"):
        _declared(when, models)


# --- #636: a brick's own settings command in the fix


def test_a_brick_names_its_own_settings_command():
    missing = [MissingSetting("a.b", ("x", "y"))]
    usual = entry_setting_missing("demo", missing)
    named = entry_setting_missing("demo", missing, writes="demo settings -o FILE")
    assert "demo settings -o FILE --run-folder RUN writes one to fill" in usual.fix
    assert "; demo settings -o FILE writes one to fill)." in named.fix and named.fix in str(named)
    assert named.subjects == usual.subjects and named.code == usual.code


# --- #600: normalization's percentiles are the default


def test_the_default_percentiles_are_normalizations():
    default = inspect.signature(group_summaries).parameters["percentiles"].default
    assert default == DEFAULT_PERCENTILE == (1.0, 99.8)


# --- #815: one text for images without a pixel size


def test_a_run_with_sizes_has_no_message(tmp_path):
    made = make_clean_run(tmp_path)
    assert missing_pixel_size_message(RunInputs.open(made.output), "MorphoRelate") is None


def test_the_message_counts_the_images_and_its_commands_state_the_size(tmp_path, capsys):
    made = make_clean_run(tmp_path / "my data", pixel_size=None, mask_types=("Cells",))
    text = missing_pixel_size_message(RunInputs.open(made.output), "MorphoRelate")
    assert text.startswith("4 of 4 images have no pixel size in micrometres along X, Y or both.")
    assert "MorphoRelate's lengths and areas for them are in pixels" in text
    assert text.isascii() and "MorphoRelate with a new --output:" in text
    commands = [line.strip() for line in text.splitlines()[1:]]
    assert [shlex.split(c)[1] for c in commands] == ["calibrate", "run", "masks"]
    for command in commands:
        assert main(shlex.split(command.replace("SIZE", "0.5"))[1:]) == 0
    capsys.readouterr()
    after = RunInputs.open(made.output)
    assert missing_pixel_size_message(after, "MorphoRelate") is None
    assert after.mask_check_status("Cells", after.fovs()[0]) == "checked"


def test_images_stated_in_pixels_are_not_counted(tmp_path, capsys):
    made = make_clean_run(tmp_path, pixel_size=None)
    output = ["--output", str(made.output)]
    experiment = str(RunInputs.open(made.output).experiment_root)
    assert main(["calibrate", experiment, *output, "--pixels", "ctrl", "XY"]) == 0
    assert main(["run", experiment, *output]) == 0
    text = missing_pixel_size_message(RunInputs.open(made.output), "MorphoObjects")
    assert text.startswith("2 of 4 images have no pixel size")
