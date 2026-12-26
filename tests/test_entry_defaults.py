"""The defaults a run used: the list of ``check`` and the marks of ``settings_used.toml``."""

from __future__ import annotations

import tomllib

import pytest

from morphobricks_preprocessing import defaults_text, settings_used_text
from morphobricks_preprocessing._brick_settings import SettingsError

RECORD = {
    "common.channel_ids": {"value": ["DNA"], "source": "given"},
    "common.edge_fraction": {"value": 0.3, "source": "brick_default"},
    "common.keep_border_objects": {"value": False, "source": "spec_default"},
    "common.workers": {"value": 1, "source": "execution_default"},
    "cell.patch_size": {"value": "auto", "source": "brick_default"},
    "cell.patch_size_fitted": {"value": 96, "source": "fitted"},
    "entry.features": {"value": None, "source": "off"},
    "entry.table": {"value": {f"k{i}": i for i in range(9)}, "source": "brick_default"},
    "entry.t": {"value": 0, "source": "fixed"},
}


def test_every_default_is_listed_by_section_and_nothing_else():
    assert defaults_text(RECORD) == (
        "5 settings were left out, so their defaults are used. To change one, write it in the "
        "settings file.\n"
        "  [common] edge_fraction = 0.3, keep_border_objects = false, workers = 1\n"
        '  [cell] patch_size = "auto"\n'
        "  [entry] table = {9 values}\n"
        "  Long values are shortened here: settings -o FILE writes them in full."
    )


def test_a_run_without_a_default_says_nothing_and_one_is_singular():
    given = {"common.t": {"value": 0, "source": "given"}}
    assert defaults_text(given) == defaults_text({}) == ""
    one = defaults_text({"common.t": {"value": 0, "source": "brick_default"}})
    assert one.startswith("1 setting was left out, so its default is used.")


def test_many_defaults_are_a_few_lines_that_never_split_a_setting():
    many = {
        f"common.long_setting_{i}": {"value": "a value", "source": "brick_default"}
        for i in range(40)
    }
    lines = defaults_text(many).splitlines()
    assert len(lines) < 25 and all(len(line) <= 100 for line in lines)
    assert all(line.count(" = ") == line.count('"a value"') for line in lines)


def test_settings_used_is_the_same_settings_with_each_default_marked():
    text = settings_used_text(RECORD)
    read = tomllib.loads(text)
    assert read.pop("settings_version") == 1
    assert read == {
        "common": {
            "channel_ids": ["DNA"],
            "edge_fraction": 0.3,
            "keep_border_objects": False,
            "workers": 1,
        },
        "cell": {"patch_size": "auto"},
        "entry": {"table": {f"k{i}": i for i in range(9)}, "t": 0},
    }
    lines = text.splitlines()
    assert "edge_fraction = 0.3  # default" in lines
    assert 'channel_ids = ["DNA"]' in lines and "t = 0" in lines
    assert text.count("  # default") == 5 and lines[0].startswith("#")
    given = {"common.t": {"value": 0, "source": "given"}}
    assert settings_used_text(given) == "settings_version = 1\n\n[common]\nt = 0\n"


def test_a_value_toml_cannot_hold_is_refused():
    with pytest.raises(SettingsError):
        settings_used_text({"common.t": {"value": None, "source": "given"}})
