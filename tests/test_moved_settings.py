"""MovedSettings: old names refused with the line to write, read under today's names in a record."""

from __future__ import annotations

import json
import tomllib

import pytest

from morphobricks_preprocessing import ENTRY_FILENAME, EntryError, MovedSettings

MOVED = MovedSettings(
    {
        "run.channels": "common.channel_ids",
        "run.seed": "entry.seed",
        "run.masks": "entry.masks",
        "cell.mask_id": "entry.mask_id",
        "entry.channels": "common.channel_ids",
    },
    hint="`brick settings -o FILE` writes a new file to fill.",
    kept=("cell",),
    unrecorded={"entry.format": "csv"},
)


def _lines(source, **options) -> list[str]:
    return MOVED.message(MOVED.problems(source, **options)).splitlines()


def test_every_old_key_is_named_with_the_line_to_write():
    old = {
        "run": {"channels": ["DNA"], "seed": 3, "masks": [{"mask_id": "Cells"}], "colour": 1},
        "cell": {"mask_id": "Cells", "size": 4},  # [cell] stays: only its moved key is refused
        "entry": {"channels": ["DNA"], "seed": 1},
    }
    assert _lines(old) == [
        'run.channels: channels is now common.channel_ids. Write `channel_ids = ["DNA"]` in '
        "[common].",
        "run.seed: seed is now entry.seed. Write `seed = 3` in [entry].",
        "run.masks: masks is now entry.masks. Write each [[run.masks]] table as [[entry.masks]].",
        "run.colour: it is not a setting. Remove it. The keys of [run] were channels, seed, masks.",
        'cell.mask_id: mask_id is now entry.mask_id. Write `mask_id = "Cells"` in [entry].',
        "entry.channels: channels is now common.channel_ids. Write `channel_ids = "
        '["DNA"]` in [common]. `brick settings -o FILE` writes a new file to fill.',
    ]


@pytest.mark.parametrize("empty", [{}, 3, []])
def test_an_old_section_without_keys_is_refused_only_when_it_is_gone(empty):
    (line,) = _lines({"run": empty, "cell": empty, "entry": empty})
    assert line.startswith("run: the section [run] is now [entry]. Rename or remove [run]. `brick")


def test_the_command_line_gets_the_set_to_write(monkeypatch):
    old = {"run": {"masks": [{"mask_id": "Cells", "keep": True}], "seed": 3}}
    with monkeypatch.context() as patch:  # POSIX quoting; Windows' is tested below
        patch.setattr("os.name", "posix")
        lines = _lines(old, command_line=True)
    assert lines == [
        "run.masks: masks is now entry.masks. Write --set 'entry.masks="
        '[{mask_id = "Cells", keep = true}]\' instead.',
        "run.seed: seed is now entry.seed. Write --set entry.seed=3 instead.",
    ]
    with pytest.raises(EntryError, match="ENTRY_SETTING_INVALID: run.seed") as refused:
        MOVED.refuse(old, command_line=True)
    assert refused.value.subjects == ("run.masks", "run.seed")


@pytest.mark.parametrize(
    ("value", "advice"),
    [
        ("parquet", "\"entry.seed='parquet'\""),  # the prompt keeps single quotes in the word
        (["DNA", "my dye"], "\"entry.seed=['DNA', 'my dye']\""),
        (2, "entry.seed=2"),
    ],
)
def test_the_set_to_write_is_quoted_for_a_windows_shell(monkeypatch, value, advice):
    with monkeypatch.context() as patch:
        patch.setattr("os.name", "nt")
        (line,) = _lines({"run": {"seed": value}}, command_line=True)
    assert line.endswith(f"Write --set {advice} instead.")
    assert tomllib.loads(advice.strip('"').split(".", 1)[1])["seed"] == value


def test_a_value_no_windows_quoting_keeps_is_given_apart(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr("os.name", "nt")
        lines = _lines({"run": {"seed": "it's"}}, command_line=True)
    assert lines[1].endswith('entry.seed="it\'s"')


@pytest.mark.parametrize("name", ["used.toml", "used.json"])
def test_a_file_is_read_and_an_outputs_own_file_names_its_folder(tmp_path, name):
    path = tmp_path / name
    path.write_text('{"run": {"seed": 3}}' if name.endswith("json") else "[run]\nseed = 3\n")
    assert "To repeat" not in _lines(path)[-1]
    (tmp_path / ENTRY_FILENAME).write_text("{}")
    assert _lines(str(path))[-1].endswith(
        f"To repeat the run of {tmp_path}, give that folder as the settings instead of this file."
    )


def test_what_uses_no_old_name_or_cannot_be_read_is_left_to_the_next_reader(tmp_path):
    broken = tmp_path / "broken.toml"
    broken.write_bytes(b"[run\n\xff")
    listed = tmp_path / "list.json"
    listed.write_text("[1]")
    new = {"settings_version": 1, "common": {"channel_ids": ["DNA"]}, "cell": {"size": 4}}
    for source in (new, broken, listed, tmp_path, tmp_path / "none.toml", None, ["run.seed=3"]):
        assert MOVED.problems(source) == []
        MOVED.refuse(source)


def test_an_earlier_outputs_settings_are_read_under_todays_names():
    recorded = {"run.seed": 3, "run.channels": ["DNA"], "common.sigma": 1.0}
    today = {
        "entry.format": "csv",
        "entry.seed": 3,
        "common.channel_ids": ["DNA"],
        "common.sigma": 1.0,
    }
    assert MOVED.renamed(recorded) == today
    assert MOVED.renamed({**recorded, "entry.format": "parquet"})["entry.format"] == "parquet"
    file = {
        "settings_version": 1,
        "run": {"seed": 3, "channels": ["DNA"]},
        "common": {"sigma": 1.0},
    }
    assert MOVED.renamed_sections(file) == {
        "settings_version": 1,
        "entry": {"format": "csv", "seed": 3},
        "common": {"channel_ids": ["DNA"], "sigma": 1.0},
    }


@pytest.mark.parametrize("value", [True, 1.5e-05, 'a "b" µ', [1, 2], {"a": {"b": [False]}}, []])
def test_the_line_to_write_is_toml_that_gives_the_value_back(value):
    (line,) = _lines({"run": {"seed": value}})
    assert tomllib.loads(line.split("`")[1])["seed"] == value, json.dumps(value)


def test_a_value_no_settings_file_can_hold_is_shown_as_text():
    assert "Write `seed = None` in [entry]." in _lines({"run": {"seed": None}})[0]
