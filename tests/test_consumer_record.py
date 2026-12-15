"""The ``consumer_check`` record, read strictly (Spec ADR 0009, *The record*).

Exactly two forms, each a closed field set with exact types: anything else is refused
(:class:`ConsumerRecordError`), never dropped or defaulted.
"""

import copy

import pytest

from morphobricks_preprocessing.consumer_record import (
    ConsumerRecordError,
    checked_record,
    normalized_distribution,
    recorded_consumer_check,
    unchecked_record,
)

DIMENSIONS = {
    "multichannel_support": True,
    "rgb_support": True,
    "time_support": False,
    "volume_support": "none",
    "mixed_volume_support": False,
    "requires_calibration": [],
}


def _checked():
    return checked_record(
        "toolx",
        "Tool X",
        "a" * 64,
        [
            {"kind": "package", "distribution": "tool-x", "version": "1.0"},
            {"kind": "bundled", "path": "/apps/x/morphobricks_consumer.toml"},
        ],
        DIMENSIONS,
        "b" * 64,
    )


def _changed(path, value):
    record = copy.deepcopy(_checked())
    *parents, last = path
    target = record
    for key in parents:
        target = target[key]
    if value is ...:
        del target[last]
    else:
        target[last] = value
    return record


def test_the_two_forms_read_back_exactly():
    record = _checked()
    assert list(record) == [
        "consumer",
        "display_name",
        "schema_version",
        "manifest_sha256",
        "sources",
        "dimensions",
        "snapshot_members_sha256",
        "state_sha256",
        "outcome",
    ]
    assert recorded_consumer_check(record) == record and record["outcome"] == "passed"
    assert unchecked_record(["b", "a"]) == {"consumer": None, "available": ["a", "b"]}
    assert recorded_consumer_check({"consumer": None, "available": []})["available"] == []


@pytest.mark.parametrize(
    "path, value, match",
    [
        (("extra",), 1, "exactly the keys"),
        (("outcome",), ..., "exactly the keys"),
        (("dimensions",), ..., "exactly the keys"),
        (("consumer",), "Tool X", "not a Token"),
        (("display_name",), "", "display_name"),
        (("display_name",), "   ", "display_name"),
        (("display_name",), 3, "display_name"),
        (("schema_version",), True, "the integer 1"),
        (("schema_version",), 2, "the integer 1"),
        (("schema_version",), "1", "the integer 1"),
        (("manifest_sha256",), "A" * 64, "manifest_sha256 is a SHA-256"),
        (("manifest_sha256",), "a" * 63, "manifest_sha256 is a SHA-256"),
        (("state_sha256",), "a" * 65, "state_sha256 is a SHA-256"),
        (("snapshot_members_sha256",), "x", "snapshot_members_sha256"),
        (("outcome",), "refused", '"passed"'),
        (("sources",), [], "non-empty list"),
        (("sources",), "tool-x", "non-empty list"),
        (("sources", 0), "tool-x", "is an object"),
        (("sources", 0, "kind"), "wheel", "not a consumer_check source"),
        (("sources", 0, "extra"), "x", "not a consumer_check source"),
        (("sources", 0, "version"), "", "empty text"),
        (("sources", 1, "path"), 7, "empty text"),
        (("sources", 0, "distribution"), "Tool_X", "normalized distribution"),
        (("dimensions",), [], "dimensions is an object"),
        (("dimensions", "extra"), True, "unknown \\['extra'\\]"),
        (("dimensions", "time_support"), ..., "missing \\['time_support'\\]"),
        (("dimensions", "rgb_support"), 1, "booleans"),
        (("dimensions", "volume_support"), "stacks", "none/planes/volumes"),
        (("dimensions", "requires_calibration"), ["t"], "lists x, y, z"),
        (("dimensions", "requires_calibration"), ["x", "x"], "duplicates"),
        (("dimensions", "min_channels"), 0, "min_channels is an integer >= 1"),
        (("dimensions", "max_channels"), True, "max_channels is an integer >= 1"),
    ],
)
def test_a_checked_record_is_refused_unless_exact(path, value, match):
    with pytest.raises(ConsumerRecordError, match=match):
        recorded_consumer_check(_changed(path, value))


def test_unsorted_or_repeated_sources_are_refused():
    record = _checked()
    with pytest.raises(ConsumerRecordError, match="unique, package before bundled"):
        recorded_consumer_check({**record, "sources": record["sources"][::-1]})
    with pytest.raises(ConsumerRecordError, match="unique, package before bundled"):
        recorded_consumer_check({**record, "sources": [record["sources"][0]] * 2})


@pytest.mark.parametrize(
    "rules",
    [
        {"rgb_support": False, "min_channels": 3, "max_channels": 2},
        {"rgb_support": False, "multichannel_support": False, "min_channels": 2},
        {"mixed_volume_support": True, "volume_support": "none"},
    ],
)
def test_contradicting_dimensions_are_refused(rules):
    with pytest.raises(ConsumerRecordError, match="rule contradiction"):
        recorded_consumer_check({**_checked(), "dimensions": {**DIMENSIONS, **rules}})


@pytest.mark.parametrize(
    "rules",
    [
        {"rgb_support": True, "min_channels": 3, "max_channels": 2},
        {"multichannel_support": False, "min_channels": 1},
        {"mixed_volume_support": True, "volume_support": "planes"},
    ],
)
def test_satisfiable_dimensions_are_read(rules):
    dimensions = {**DIMENSIONS, **rules}
    assert recorded_consumer_check({**_checked(), "dimensions": dimensions})["dimensions"] == (
        dimensions
    )


@pytest.mark.parametrize(
    "value, match",
    [
        ({"consumer": None, "available": [], "extra": 1}, "exactly consumer and available"),
        ({"consumer": None}, "exactly consumer and available"),
        ({"consumer": None, "available": "toolx"}, "list of consumer IDs"),
        ({"consumer": None, "available": [1]}, "list of consumer IDs"),
        ({"consumer": None, "available": ["Tool X"]}, "not a Token"),
        ({"consumer": None, "available": ["b", "a"]}, "unique and sorted"),
        ({"consumer": None, "available": ["a", "a"]}, "unique and sorted"),
        (["toolx"], "not a JSON object"),
    ],
)
def test_an_unchecked_record_is_refused_unless_exact(value, match):
    with pytest.raises(ConsumerRecordError, match=match):
        recorded_consumer_check(value)


def test_normalized_distribution_names():
    assert normalized_distribution("Tool_X") == "tool-x"
    assert normalized_distribution("a.-_b") == "a-b"
    assert normalized_distribution("tool-x") == "tool-x"
