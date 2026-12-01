"""The command line's ``settings`` (Spec ADR 0011): write the effective settings.

The defaults written load back equal; ``--from`` merges a partial file; an unknown section or key
is refused with nothing written; an existing file is kept without ``--overwrite``; the standard
output; ``--section``; and no experiment read.
"""

from __future__ import annotations

import json
import tomllib

import pytest

from morphobricks_preprocessing import settings
from morphobricks_preprocessing.cli import main


def test_the_help_names_the_command_and_its_options(capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["--help"])
    assert stopped.value.code == 0
    assert "settings" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["settings", "--help"])
    text = capsys.readouterr().out
    for part in ("-o FILE", "--from FILE", "--section NAME", "--overwrite"):
        assert part in text


@pytest.mark.parametrize("name", ["preprocessing.toml", "preprocessing.json"])
def test_it_writes_the_defaults_and_the_file_loads_back_equal(tmp_path, capsys, name):
    path = tmp_path / name
    assert main(["settings", "-o", str(path)]) == 0
    assert str(path) in capsys.readouterr().out
    assert settings.load_settings(path) == settings.default_settings()
    text = path.read_text(encoding="utf-8")
    written = json.loads(text) if name.endswith(".json") else tomllib.loads(text)
    assert written == json.loads(json.dumps(settings.default_settings()))
    assert sorted(p.name for p in tmp_path.iterdir()) == [name]  # nothing else written


def test_from_a_partial_file_merges_it_onto_the_defaults(tmp_path):
    mine = tmp_path / "mine.toml"
    mine.write_text(
        'settings_version = 1\n\n[cellpose]\nbatch_size = 4\n\n[common]\nworkers = "auto"\n',
        encoding="utf-8",
    )
    out = tmp_path / "out.json"
    assert main(["settings", "--from", str(mine), "-o", str(out)]) == 0
    loaded = settings.load_settings(out)
    assert loaded == settings.load_settings(mine)
    assert loaded["cellpose"]["batch_size"] == 4 and loaded["common"]["workers"] == "auto"
    assert (
        loaded["cellpose"]["flow_threshold"]
        == settings.default_settings()["cellpose"]["flow_threshold"]
    )


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("[cellpose]\nflow = 0.4\n", "cellpose.flow is not a setting"),
        ("[segmentation]\nx = 1\n", "unknown sections"),
        ("[cellpose]\nbatch_size = 0\n", "batch size"),
    ],
)
def test_an_unknown_key_or_a_refused_value_is_refused_and_nothing_written(
    tmp_path, capsys, text, words
):
    mine = tmp_path / "mine.toml"
    mine.write_text(text, encoding="utf-8")
    out = tmp_path / "out.toml"
    assert main(["settings", "--from", str(mine), "-o", str(out)]) == 1
    message = capsys.readouterr().out
    assert message.startswith("Settings not written:") and words in message
    assert not out.exists()


def test_an_unknown_section_is_refused(tmp_path, capsys):
    out = tmp_path / "out.toml"
    assert main(["settings", "--section", "segmentation", "-o", str(out)]) == 1
    assert "unknown sections ['segmentation']" in capsys.readouterr().out
    assert not out.exists()


def test_a_missing_from_file_is_refused(tmp_path, capsys):
    assert main(["settings", "--from", str(tmp_path / "none.toml")]) == 1
    assert "Settings not written" in capsys.readouterr().out


def test_an_existing_file_is_kept_unless_overwrite_is_given(tmp_path, capsys):
    out = tmp_path / "out.toml"
    out.write_text("mine\n", encoding="utf-8")
    assert main(["settings", "-o", str(out)]) == 1
    assert "--overwrite" in capsys.readouterr().out
    assert out.read_text(encoding="utf-8") == "mine\n"
    assert main(["settings", "-o", str(out), "--overwrite"]) == 0
    assert settings.load_settings(out) == settings.default_settings()


def test_without_o_the_toml_goes_to_the_standard_output(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["settings"]) == 0
    text = capsys.readouterr().out
    assert tomllib.loads(text) == json.loads(json.dumps(settings.default_settings()))
    assert list(tmp_path.iterdir()) == []  # nothing written


def test_section_limits_the_output_to_common_and_the_sections_named(tmp_path, capsys):
    mine = tmp_path / "mine.toml"
    mine.write_text("[cellpose]\nbatch_size = 4\n", encoding="utf-8")
    assert main(["settings", "--section", "common"]) == 0
    assert set(tomllib.loads(capsys.readouterr().out)) == {"settings_version", "common"}
    assert main(["settings", "--from", str(mine), "--section", "cellpose"]) == 0
    written = tomllib.loads(capsys.readouterr().out)
    assert set(written) == {"settings_version", "common", "cellpose"}
    assert written["cellpose"]["batch_size"] == 4
    out = tmp_path / "common.json"
    assert main(["settings", "--from", str(mine), "--section", "common", "-o", str(out)]) == 0
    assert set(json.loads(out.read_text(encoding="utf-8"))) == {"settings_version", "common"}
