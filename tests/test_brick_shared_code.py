"""The code the bricks shared as copies: the guard, the moved settings and the definition hash."""

from __future__ import annotations

import hashlib
import importlib
import json
import sys
from enum import Enum

import pytest

from consumer_tree import manifest_text
from morphobricks_preprocessing import (
    ENTRY_FILENAME,
    ConsumerDimensionsNotAllowedError,
    InvalidSetting,
    RunInputs,
    check_consumer_run,
    definition_sha256,
    renamed_channels_problems,
    shipped_consumer,
    written_settings,
)
from morphobricks_preprocessing.consumer_manifest import FILENAME
from morphobricks_preprocessing.testing import make_clean_run

# --- the guard from the shipped manifest


@pytest.fixture
def ship(tmp_path, monkeypatch):
    """Return a function that makes an importable package shipping a manifest."""
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    made = []

    def make(name: str, text: str) -> str:
        folder = tmp_path / "site" / name
        folder.mkdir(parents=True)
        (folder / "__init__.py").write_text("", encoding="utf-8")
        (folder / FILENAME).write_text(text, encoding="utf-8")
        made.append(name)
        importlib.invalidate_caches()
        return name

    yield make
    for name in made:
        sys.modules.pop(name, None)
    shipped_consumer.cache_clear()


def test_the_guard_uses_the_rules_of_the_shipped_manifest(ship, tmp_path):
    inputs = RunInputs.open(make_clean_run(tmp_path / "run", pixel_size=None).output)
    plain = ship("guard_plain", manifest_text("guard_plain"))
    assert check_consumer_run(inputs, plain) is inputs
    strict = ship("guard_strict", manifest_text("guard_strict", requires_calibration='["x"]'))
    with pytest.raises(ConsumerDimensionsNotAllowedError) as found:
        check_consumer_run(inputs, strict)
    with pytest.raises(ConsumerDimensionsNotAllowedError) as direct:
        inputs.check_consumer(
            "guard_strict",
            volume_support="none",
            mixed_volume_support=False,
            requires_calibration=["x"],
        )
    assert str(found.value) == str(direct.value)
    assert all(fov.relative_path in str(found.value) for fov in inputs.fovs())


def test_a_manifest_that_breaks_a_file_rule_is_refused_by_name(ship):
    broken = ship("guard_broken", manifest_text("guard_broken", volume_support='"some"'))
    with pytest.raises(ValueError, match="guard_broken.*E_ENUM at dimensions.volume_support"):
        shipped_consumer(broken)


# --- the settings at their old place


@pytest.mark.parametrize(
    ("name", "text"),
    [("s.toml", '[common]\nchannels = ["DNA"]\n'), ("s.json", '{"common": {"channels": ["DNA"]}}')],
)
def test_a_settings_file_is_read_with_the_output_it_lies_in(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    assert written_settings(path) == ({"common": {"channels": ["DNA"]}}, "")
    (tmp_path / ENTRY_FILENAME).write_text("{}", encoding="utf-8")
    assert written_settings(str(path)) == ({"common": {"channels": ["DNA"]}}, str(tmp_path))


def test_a_mapping_is_itself_and_what_cannot_be_read_gives_nothing(tmp_path):
    given = {"entry": {}}
    assert written_settings(given)[0] is given
    for source in (None, 3, ["common.channels=1"], tmp_path, tmp_path / "absent.toml"):
        assert written_settings(source) == ({}, "")
    for name, data in (("a.toml", b"= 1"), ("b.toml", b"\xff"), ("c.json", b"[1]")):
        (tmp_path / name).write_bytes(data)
        assert written_settings(tmp_path / name) == ({}, "")


def test_the_old_channel_key_is_refused_in_both_sections():
    settings = {"common": {"channels": ["DNA"]}, "entry": {"channels": 1, "t": 0}, "other": 2}
    assert renamed_channels_problems(settings, lambda value: f"Write {value!r}.") == [
        InvalidSetting(
            "common.channels", "channels is now channel_ids, in [common]", "Write ['DNA']."
        ),
        InvalidSetting("entry.channels", "channels is now channel_ids, in [common]", "Write 1."),
    ]
    assert renamed_channels_problems({"common": {"channel_ids": []}, "entry": 1}, str) == []


# --- the hash of a definition


class Kind(Enum):
    """A plain enum, which JSON cannot write by itself."""

    LENGTH = "length"


def test_a_definition_is_hashed_as_canonical_json():
    content = {"key": "area", "cases": ("é", Kind.LENGTH), "n": None, "deep": [("a", 1.5)]}
    text = '{"cases":["é","length"],"deep":[["a",1.5]],"key":"area","n":null}'
    assert definition_sha256(content) == hashlib.sha256(text.encode()).hexdigest()
    assert definition_sha256(json.loads(text)) == definition_sha256(content)
    with pytest.raises(TypeError, match="cannot hold a set"):
        definition_sha256({"key": {1}})
