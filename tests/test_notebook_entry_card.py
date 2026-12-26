"""The notebook card "Run on a validated folder" (Spec ADR 0007), driven headless."""

from __future__ import annotations

import tomllib

import pytest

from spec_pin import fixtures

pytest.importorskip("ipywidgets")

from morphobricks_preprocessing import RunInputs  # noqa: E402
from morphobricks_preprocessing.entry_record import EntryResult  # noqa: E402
from morphobricks_preprocessing.entry_settings import (  # noqa: E402
    BRICK_DEFAULTS,
    SPEC_DEFAULTS,
    read_declaration,
    resolve_settings,
)
from morphobricks_preprocessing.notebook_entry_card import EntryCard, entry_card  # noqa: E402
from morphobricks_preprocessing.testing import make_described_run  # noqa: E402

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}
CITED = SPEC_DEFAULTS["keep_border_objects"].citation
DEFAULTS = {
    "settings_version": 1,
    "common": {
        "patch_size": {"default": 128, "unit": "px", "help": "Patch side."},
        "channels": {"unit": "", "help": "Channels."},
        "keep_border_objects": {"default": False, "unit": "", "help": "Keep border objects."},
        "device": {"unit": "", "help": "Device."},
        "channel_index": {"unit": "", "help": "Never asked."},
    },
}
DECLARED = {
    "common.patch_size": {"type": "integer"},
    "common.channels": {"type": "list[string]", "allowed": {"from_folder": "channel_ids"}},
    "common.keep_border_objects": {"type": "boolean", "default": False, "spec": CITED},
    "common.device": {
        "type": "string",
        "allowed": ["cpu", "cuda"],
        "default": None,
        "spec": SPEC_DEFAULTS["device"].citation,
    },
    "common.channel_index": {"type": "integer", "recorded_fact": "the resolver"},
}


@pytest.fixture
def card(tmp_path):
    run = make_described_run(tmp_path / "run", VALID["v01"].data)
    declaration = read_declaration("demo", DEFAULTS, DECLARED)
    calls = []

    def entry(folder, output, settings, check):
        inputs = RunInputs.open(folder)
        used = resolve_settings(declaration, settings, inputs=inputs, notebook_device="cpu")
        calls.append(check)
        record = {"settings": used.record()}
        return EntryResult(output, bool(check is False and len(calls) > 2), record)

    found = EntryCard(declaration, entry, notebook_device="cpu")
    found.folder.value = str(run.output)
    return found, run, calls


def test_the_card_opens_asks_checks_then_runs(card):
    found, run, calls = card
    assert found.run_button.disabled and "open a validated run folder" in found.run_blocked.value
    found.open_button.click()
    assert "validated: 43 images, 2 conditions, 2 biological repeats" in found.folder_status.value
    assert found.output.value.endswith("output__demo")
    assert set(found.controls) == {
        "common.patch_size",
        "common.channels",
        "common.keep_border_objects",
        "common.device",
    }  # a recorded fact is never shown
    assert found.controls["common.patch_size"].value == ""  # its default is said beside it
    assert any("Default: 128." in row.value for row in found.settings_box.children[2::3])
    assert found.controls["common.keep_border_objects"].value is False  # the Spec default
    assert found.controls["common.device"].value == "cpu"  # the notebook's
    found.check_button.click()
    assert "ENTRY_SETTING_MISSING" in found.result.value and found.run_button.disabled
    found.controls["common.channels"].value = ("DNA",)
    found.check_button.click()
    assert "Check passed" in found.result.value and not found.run_button.disabled
    assert "patch_size = 128" in found.result.value  # left empty: its default, listed
    found.controls["common.patch_size"].value = "64"
    found.check_button.click()
    assert "Check passed" in found.result.value and "patch_size" not in found.result.value
    found.controls["common.patch_size"].value = "32"  # changed since the check
    assert found.run_button.disabled and "press Check" in found.run_blocked.value
    found.check_button.click()
    found.run_button.click()
    assert calls == [True, True, True, False] and "Already computed" in found.result.value


def test_a_refused_folder_shows_its_code(card, tmp_path):
    found, _, _ = card
    found.folder.value = str(tmp_path / "nowhere")
    found.open_button.click()
    assert "RUN_FOLDER_NOT_A_RUN" in found.folder_status.value
    assert found.check_button.disabled and found.run_button.disabled


def test_the_settings_are_saved_once(card, tmp_path):
    found, _, _ = card
    found.open_button.click()
    found.controls["common.patch_size"].value = "64"
    found.save_path.value = str(tmp_path / "settings.toml")
    found.save_button.click()
    data = tomllib.loads((tmp_path / "settings.toml").read_text(encoding="utf-8"))
    assert data["common"] == {"patch_size": 64, "keep_border_objects": False, "device": "cpu"}
    found.save_button.click()
    assert "exists" in found.save_status.value


def test_the_settings_are_not_saved_through_a_dangling_link(card, tmp_path):
    found, _, _ = card
    found.open_button.click()
    path, outside = tmp_path / "settings.toml", tmp_path / "outside.toml"
    try:
        path.symlink_to(outside)
    except OSError:  # Windows: only with administrator rights or in developer mode
        pytest.skip("symbolic links cannot be made here")
    found.save_path.value = str(path)
    assert found.save() is None and "exists" in found.save_status.value
    assert path.is_symlink() and not outside.exists()


def test_the_card_builds(tmp_path):
    declaration = read_declaration("demo", DEFAULTS, DECLARED)
    assert entry_card(declaration, lambda *a: None).children


def test_a_default_cuda_is_shown_and_only_a_chosen_device_is_given(tmp_path):
    """An untouched card names no device, so a computer without a GPU can use the CPU."""
    run = make_described_run(tmp_path / "run", VALID["v01"].data)
    row = BRICK_DEFAULTS["fiberfeatures", "device"]
    device = {**DECLARED["common.device"], "default": row.value, "spec": row.citation}
    declaration = read_declaration("fiberfeatures", DEFAULTS, {**DECLARED, "common.device": device})
    replaced = {"execution": {"device_default": {"declared": "cuda", "reason": "no <GPU> here"}}}
    records = [replaced, replaced, {"execution": {}}]
    found = EntryCard(
        declaration,
        lambda _, output, *__: EntryResult(output, False, records.pop(0)),
        notebook_device="cpu",
    )
    found.folder.value = str(run.output)
    found.open_button.click()
    control = found.controls["common.device"]
    assert [label for label, _ in control.options] == [
        "default (cuda, or cpu without a usable GPU)",
        "cpu",
        "cuda",
    ]
    assert control.label == control.options[0][0] and "device" not in found.settings()["common"]
    control.value = "cuda"
    assert found.settings()["common"]["device"] == "cuda"
    said = "so the CPU is used: no &lt;GPU&gt; here"
    assert found.check() and said in found.result.value  # before the run starts
    found.run()
    assert said in found.result.value
    found.run()
    assert "the CPU is used" not in found.result.value
