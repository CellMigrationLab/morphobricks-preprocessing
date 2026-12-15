"""The consumer manifest's file rules (Spec ADR 0009, *The file*): phases, codes, contradictions.

Validated in the phases of experiment-v1 section 6, stopping after the first phase with an
error and reporting every error of that phase with its table path and value.
"""

import hashlib

import pytest

from consumer_tree import manifest_text
from morphobricks_preprocessing.consumer_manifest import read_manifest_bytes


def _read(text: str):
    return read_manifest_bytes(text.encode("utf-8"))


def _codes(text: str) -> set[str]:
    return {issue.code for issue in _read(text).errors}


def test_a_valid_manifest_is_read_as_written_with_its_sha256():
    text = manifest_text(min_channels=1, max_channels=3)
    found = _read(text)
    assert found.ok and found.phase == 5
    assert found.sha256 == hashlib.sha256(text.encode()).hexdigest()
    manifest = found.manifest
    assert (manifest.consumer, manifest.display_name) == ("toolx", "Tool X")
    assert dict(manifest.dimensions) == {
        "multichannel_support": True,
        "rgb_support": True,
        "time_support": True,
        "volume_support": "none",
        "mixed_volume_support": False,
        "requires_calibration": [],
        "min_channels": 1,
        "max_channels": 3,
    }


def test_the_adr_example_is_valid():
    text = manifest_text(
        "opticalflow3d",
        "OpticalFlow3D Profiler",
        multichannel_support=False,
        rgb_support=False,
        volume_support='"volumes"',
        requires_calibration='["x", "y", "z"]',
    )
    assert _read(text).ok


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"\xef\xbb\xbfschema = 1\n", "E_FILE_ENCODING"),
        (b"schema = \xff\n", "E_FILE_ENCODING"),
        (b"schema = \n", "E_TOML_SYNTAX"),
        (b"a = 1\na = 2\n", "E_DUPLICATE_KEY"),
    ],
)
def test_phase_1_decode(data, code):
    found = read_manifest_bytes(data)
    assert found.phase == 1 and {i.code for i in found.errors} == {code}


@pytest.mark.parametrize(
    ("replace", "code"),
    [
        (('schema = "morphobricks-consumer"', 'schema = "morphobricks-experiment"'), "E_SCHEMA_ID"),
        (('schema = "morphobricks-consumer"', "schema = 1"), "E_TYPE"),
        (("schema_version = 1", "schema_version = 2"), "E_SCHEMA_VERSION_UNSUPPORTED"),
        (("schema_version = 1", "schema_version = true"), "E_TYPE"),
        (("schema_version = 1", ""), "E_SCHEMA_VERSION_MISSING"),
    ],
)
def test_phase_2_header_stops_validation(replace, code):
    text = manifest_text(rgb_support=1).replace(*replace)  # a phase-3 error is not reached
    found = _read(text)
    assert found.phase == 2 and {i.code for i in found.errors} == {code}


@pytest.mark.parametrize(
    ("rules", "code", "path"),
    [
        ({"rgb_support": 1}, "E_TYPE", "dimensions.rgb_support"),
        ({"time_support": '"true"'}, "E_TYPE", "dimensions.time_support"),
        ({"volume_support": "false"}, "E_TYPE", "dimensions.volume_support"),
        ({"volume_support": '"None"'}, "E_ENUM", "dimensions.volume_support"),
        ({"requires_calibration": "[1]"}, "E_TYPE", "dimensions.requires_calibration[0]"),
        ({"requires_calibration": '["X"]'}, "E_ENUM", "dimensions.requires_calibration[0]"),
        ({"min_channels": "true"}, "E_TYPE", "dimensions.min_channels"),
        ({"max_channels": 0}, "E_VALUE_RANGE", "dimensions.max_channels"),
        ({"pixel_types": '["uint8"]'}, "E_UNKNOWN_FIELD", "dimensions.pixel_types"),
        ({"calibration": "true"}, "E_UNKNOWN_FIELD", "dimensions.calibration"),
        ({"time_support": None}, "E_MISSING_FIELD", "dimensions.time_support"),
    ],
)
def test_phase_3_structure(rules, code, path):
    found = _read(manifest_text(**rules))
    assert found.phase == 3
    assert [(i.code, i.path) for i in found.errors] == [(code, path)]


def test_phase_3_reports_every_error_of_the_phase():
    found = _read(manifest_text("toolx", "", rgb_support=1, extra="1"))
    assert found.phase == 3
    assert {(i.code, i.path) for i in found.errors} == {
        ("E_TEXT_EMPTY", "display_name"),
        ("E_TYPE", "dimensions.rgb_support"),
        ("E_UNKNOWN_FIELD", "dimensions.extra"),
    }


def test_an_unknown_top_level_field_and_a_missing_table():
    text = manifest_text().split("[dimensions]")[0] + 'channels = ["a"]\n'
    assert _codes(text) == {"E_UNKNOWN_FIELD", "E_MISSING_FIELD"}


@pytest.mark.parametrize(
    ("consumer", "codes"),
    [
        ("none", {"E_ID_TEXT"}),
        ("", {"E_ID_TEXT", "E_ID_SYNTAX"}),
        ("tool-x", {"E_ID_SYNTAX"}),
        (" toolx", {"E_ID_TEXT", "E_ID_SYNTAX"}),
        ("Café", {"E_ID_SYNTAX", "E_ID_NOT_NFC"}),
    ],
)
def test_phase_4_the_consumer_id_is_a_token(consumer, codes):
    found = _read(manifest_text(consumer))
    assert found.phase == 4 and {i.code for i in found.errors} == codes


@pytest.mark.parametrize(
    "rules",
    [
        {"rgb_support": False, "min_channels": 3, "max_channels": 2},
        {"rgb_support": False, "multichannel_support": False, "min_channels": 2},
        {"mixed_volume_support": True, "volume_support": '"none"'},
    ],
)
def test_phase_5_the_two_contradictions(rules):
    found = _read(manifest_text(**rules))
    assert found.phase == 5 and _codes(manifest_text(**rules)) == {"E_CONSUMER_RULE_CONTRADICTION"}


@pytest.mark.parametrize(
    "rules",
    [
        {"rgb_support": True, "min_channels": 3, "max_channels": 2},  # an RGB-only consumer
        {"multichannel_support": False, "max_channels": 4},  # one channel satisfies both
        {"requires_calibration": '["z"]', "volume_support": '"none"'},  # applies to no image
        {"mixed_volume_support": True, "volume_support": '"planes"'},
    ],
)
def test_what_is_not_a_contradiction(rules):
    assert _read(manifest_text(**rules)).ok


def test_phase_5_duplicate_values():
    found = _read(manifest_text(requires_calibration='["x", "y", "x"]'))
    assert found.phase == 5
    assert [(i.code, i.value) for i in found.errors] == [("E_DUPLICATE_VALUE", "x")]


SNAPSHOT = """
[snapshot]
entry_point_group = "morphofeature.providers"
member_file = "morphofeature_provider.json"
derives = ["rgb_support"]

[[snapshot.members]]
name = "morphoobjects"
distribution = "morphoobjects"
version = "0.9.1"
value = "morphoobjects.provider:create_provider"
file_sha256 = "{sha}"
"""


def test_a_snapshot_table_is_validated_closed():
    good = manifest_text() + SNAPSHOT.format(sha="a" * 64)
    assert _read(good).ok and _read(good).manifest.snapshot["derives"] == ["rgb_support"]
    bad = manifest_text() + SNAPSHOT.format(sha="A" * 64).replace(
        '"morphoobjects.provider:create_provider"', '"foo:bar:baz"'
    )
    assert {(i.code, i.path) for i in _read(bad).errors} == {
        ("E_VALUE_RANGE", "snapshot.members[0].value"),
        ("E_VALUE_RANGE", "snapshot.members[0].file_sha256"),
    }
    other = manifest_text() + SNAPSHOT.format(sha="a" * 64).replace(
        'derives = ["rgb_support"]', 'derives = ["time_support"]'
    )
    assert {i.code for i in _read(other).errors} == {"E_VALUE_RANGE"}
