"""Resolver contract versions as a range within one major (owner decision R1, 21 December 2026)."""

from __future__ import annotations

import pytest

import morphobricks_preprocessing as package
from morphobricks_preprocessing.resolver_versions import (
    resolver_supported,
    resolver_version,
    resolver_version_text,
)
from morphobricks_preprocessing.run_inputs_request import (
    RESOLVER_CONTRACT_VERSION,
    RESOLVER_VERSION,
)


def test_the_integer_version_is_the_major_and_reads_as_minor_zero():
    assert RESOLVER_VERSION == 5 and RESOLVER_CONTRACT_VERSION == (5, 0)
    assert resolver_version(RESOLVER_VERSION) == (5, 0)
    assert resolver_version_text(RESOLVER_VERSION) == "5.0"
    assert RESOLVER_VERSION in frozenset({5})  # what today's consumers compare


@pytest.mark.parametrize(
    ("given", "parsed"),
    [("5.1", (5, 1)), ("5", (5, 0)), ("5.10", (5, 10)), ((5, 2), (5, 2)), (6, (6, 0)), (0, (0, 0))],
)
def test_a_version_is_read_as_major_and_minor(given, parsed):
    assert resolver_version(given) == parsed


@pytest.mark.parametrize(
    "bad", [5.1, 5.0, True, -1, "5.1.0", " 5.1", "05.1", "+5", "5.", "", (5,), (5, -1), (5, 1.0)]
)
def test_anything_else_is_not_a_version(bad):
    with pytest.raises(ValueError, match="not a resolver contract version"):
        resolver_version(bad)


@pytest.mark.parametrize(
    ("minimum", "found", "supported"),
    [
        ("5.0", "5.0", True),  # the minimum itself
        ("5.0", "5.3", True),  # a later minor of the same major
        ("5.2", "5.2", True),
        ("5.2", "5.1", False),  # an older minor
        ("5.0", "6.0", False),  # another major, even a later one
        ("5.0", "4.9", False),
        (5, 5, True),  # integers are majors with minor 0
        ("5.1", 5, False),
        (5, (5, 7), True),
    ],
)
def test_a_consumer_accepts_its_minimum_and_later_minors_of_its_major(minimum, found, supported):
    assert resolver_supported(minimum, found) is supported


def test_the_installed_resolver_is_checked_by_default():
    assert resolver_supported("5.0") and resolver_supported(5)
    assert not resolver_supported("5.1")


def test_the_helpers_are_a_public_namespace():
    namespace = package.resolver_versions
    assert "resolver_versions" in package.__all__
    for name in (
        "RESOLVER_CONTRACT_VERSION",
        "RESOLVER_VERSION",
        "resolver_supported",
        "resolver_version",
        "resolver_version_text",
    ):
        assert name in namespace.__all__ and hasattr(namespace, name), name
    assert namespace.RESOLVER_CONTRACT_VERSION is RESOLVER_CONTRACT_VERSION
    assert namespace.RESOLVER_VERSION == package.RESOLVER_VERSION == 5
