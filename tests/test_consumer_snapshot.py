"""Verifying a consumer's ``[snapshot]`` (Spec ADR 0009, *Derived rules*, O4, P54-P55, P106-P108).

A derived rule (MorphoFeature's ``rgb_support``) is read as current only when the members it
was computed from are exactly the installed ones: same names, declaring distributions,
versions, values and member-file bytes, located without importing anything. A verified
snapshot is bound by the record (``snapshot_members_sha256``) and the check's fingerprint.
"""

import os

import pytest

from consumer_tree import (
    MEMBER_FILE,
    install_package,
    install_provider,
    manifest_text,
    snapshot_text,
    write_bundle,
)
from morphobricks_preprocessing.consumer_discovery import AVAILABLE, INVALID, Source, discover
from morphobricks_preprocessing.consumer_record import (
    canonical_sha256,
    members_sha256,
    recorded_consumer_check,
    state_sha256,
)
from morphobricks_preprocessing.consumer_request import ConsumerRequest


def _consumer(site, members, **rules):
    """Install the consumer with a snapshot of ``members``; return its manifest path."""
    return install_package(site, manifest_text(**rules) + snapshot_text(members), hashes=True)


def _chosen(*roots):
    return discover(path_entries=[str(root) for root in roots], meta_path=[]).consumers["toolx"]


def test_a_snapshot_of_the_installed_members_verifies(tmp_path):
    site = tmp_path / "site"
    first = install_provider(site)
    second = install_provider(site, "beta", distribution="Beta.Prov", package="betaprov")
    _consumer(site, [second, first])  # written out of name order: order is not semantic
    chosen = _chosen(site)
    assert chosen.outcome == AVAILABLE
    assert [m["name"] for m in chosen.snapshot_members] == ["beta", "objects"]
    assert chosen.snapshot_members[0]["distribution"] == "beta-prov"
    assert chosen.snapshot_members[1] == first


def test_an_empty_snapshot_verifies_only_with_no_member_installed(tmp_path):
    site = tmp_path / "site"
    _consumer(site, [])
    assert _chosen(site).outcome == AVAILABLE and _chosen(site).snapshot_members == ()
    install_provider(site)
    chosen = _chosen(site)
    assert chosen.outcome == INVALID and chosen.snapshot_members is None
    assert (
        "E_CONSUMER_SNAPSHOT_STALE: the [snapshot] of morphofeature.providers is stale: "
        "added objects (objects-provider 0.9.1)"
    ) in chosen.text()


def test_a_removed_member_makes_the_snapshot_stale(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site, distribution="gone", package="goneprov")
    _consumer(site, [member])
    for path in site.glob("gone*.dist-info"):
        for child in path.iterdir():
            child.unlink()
        path.rmdir()
    assert "is stale: removed objects" in _chosen(site).text()


@pytest.mark.parametrize(
    "key, installed",
    [
        ("version", {"version": "0.9.2"}),
        ("value", {"value": "objectsprov.new_provider:create_provider"}),
        ("file_sha256", {"content": b'{"rgb_support": false}\n'}),
    ],
)
def test_a_changed_member_names_both_values(tmp_path, key, installed):
    # P108 for the value: the bytes, distribution and version unchanged.
    site = tmp_path / "site"
    written = install_provider(tmp_path / "elsewhere")
    now = install_provider(site, **installed)
    _consumer(site, [written])
    text = _chosen(site).text()
    assert f"changed objects: {key} {written[key]!r} written, {now[key]!r} installed" in text


def test_every_difference_is_named_in_one_reason(tmp_path):
    site = tmp_path / "site"
    kept = install_provider(site, "kept", distribution="kept", package="keptprov")
    gone = install_provider(tmp_path / "x", "gone", distribution="gone", package="goneprov")
    install_provider(site, "new", distribution="new", package="newprov")
    _consumer(site, [kept, gone])
    (reason,) = [r for r in _chosen(site).candidates[0].reasons if "STALE" in r]
    assert reason.endswith("is stale: removed gone; added new (new 0.9.1)")


def test_one_member_declared_twice_in_one_distribution_is_refused(tmp_path):
    # P106: never deduplicated, even with identical values.
    site = tmp_path / "site"
    member = install_provider(site)
    points = site / "objects_provider-0.9.1.dist-info" / "entry_points.txt"
    points.write_text(points.read_text() + f"objects = {member['value']}\n", encoding="utf-8")
    _consumer(site, [member])
    text = _chosen(site).text()
    assert "E_CONSUMER_ENTRY_POINT: member objects is declared more than once in one " in text
    assert "entry_points.txt line 2" in text and "entry_points.txt line 3" in text
    assert "STALE" not in text  # a refused member is reported with its own reason only


def test_one_member_name_in_two_distributions_is_refused(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    install_provider(site, distribution="copycat", package="copycat")
    _consumer(site, [member])
    text = _chosen(site).text()
    assert "member objects is a provider ID declared by more than one distribution" in text
    assert "copycat 0.9.1" in text and "objects-provider 0.9.1" in text


@pytest.mark.parametrize("value", ["foo:bar:baz", "objectsprov.provider", "pkg:f [extra]"])
def test_a_member_value_that_is_not_module_attribute_is_an_entry_point_error(tmp_path, value):
    site = tmp_path / "site"
    written = install_provider(tmp_path / "elsewhere")  # the file itself is valid
    install_provider(site, value=value)
    _consumer(site, [written])
    text = _chosen(site).text()
    assert f"E_CONSUMER_ENTRY_POINT: member objects: {value!r} is not MODULE:ATTRIBUTE" in text
    assert "STALE" not in text


def test_a_value_naming_a_package_the_distribution_does_not_install_is_unsafe(tmp_path):
    # P55 (a): os:system parses, then no inventory lists os/<member_file>.
    site = tmp_path / "site"
    member = install_provider(site, value="os:system")
    _consumer(site, [member])
    assert (
        f"E_CONSUMER_SOURCE_UNSAFE: member objects: os/{MEMBER_FILE}, os/__init__.py not "
        "listed exactly once"
    ) in _chosen(site).text()


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symbolic links")
def test_a_linked_member_file_is_unsafe(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    path = site / "objectsprov" / MEMBER_FILE
    (tmp_path / "real.json").write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(tmp_path / "real.json")
    _consumer(site, [member])
    assert f"member objects: {path} is a symbolic link" in _chosen(site).text()


def test_a_member_file_that_differs_from_its_inventory_is_unsafe(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    (site / "objectsprov" / MEMBER_FILE).write_bytes(b'{"rgb_support": TRUE}\n')  # same size
    _consumer(site, [member])
    assert "member objects: " in _chosen(site).text()
    assert "its SHA-256 differs from" in _chosen(site).text()


def test_an_ambiguous_member_distribution_is_unsafe(tmp_path):
    site, other = tmp_path / "site", tmp_path / "other"
    member = install_provider(site)
    install_provider(other, "unrelated")  # the same distribution, read twice
    _consumer(site, [member])
    assert "member objects: ambiguous distribution objects-provider" in (
        _chosen(site, other).text()
    )


def test_a_member_distribution_whose_metadata_disagrees_with_its_folder_is_unsafe(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    metadata = site / "objects_provider-0.9.1.dist-info" / "METADATA"
    metadata.write_text("Name: objects_provider\nVersion: 0.9.2\n\n", encoding="utf-8")
    _consumer(site, [member])
    assert (
        "E_CONSUMER_SOURCE_UNSAFE: member objects: ambiguous distribution "
        f"{site / 'objects_provider-0.9.1.dist-info'}"
    ) in _chosen(site).text()


def test_an_egg_info_declaring_the_group_is_an_unsupported_source(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    _consumer(site, [member])
    egg = site / "legacy-1.0.egg-info"
    egg.mkdir()
    (egg / "entry_points.txt").write_text("[morphofeature.providers]\nold = old:f\n")
    other = site / "tools-1.0.egg-info"
    other.mkdir()
    (other / "entry_points.txt").write_text("[console_scripts]\nt = t:main\n")
    found = discover(path_entries=[str(site)], meta_path=[])
    assert (
        f"E_CONSUMER_SOURCE_UNSAFE: unsupported metadata source {egg} declares the members "
        "old of morphofeature.providers"
    ) in found.consumers["toolx"].text()
    assert found.notes == (f"irrelevant metadata source {other}",)


def test_a_bundled_snapshot_is_verified_against_the_installed_members(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    manifest = _consumer(site, [member])
    bundle = write_bundle(tmp_path / "app", manifest.read_text(encoding="utf-8"))
    found = discover([("toolx", str(bundle))], path_entries=[str(site)], meta_path=[])
    chosen = found.consumers["toolx"]
    assert chosen.outcome == AVAILABLE
    assert chosen.sources == (Source.package("tool-x", "1.0"), Source.bundled(str(bundle)))
    install_provider(site, "late", distribution="late", package="lateprov")
    stale = discover([("toolx", str(bundle))], path_entries=[str(site)], meta_path=[])
    assert stale.consumers["toolx"].outcome == INVALID  # P54 (d): no copy is ever current


def test_the_record_and_the_fingerprint_bind_the_verified_members(tmp_path):
    from morphobricks_preprocessing.consumer_check import CheckState, first_check, recheck
    from morphobricks_preprocessing.consumer_rules import ImageFacts

    site = tmp_path / "site"
    member = install_provider(site)
    _consumer(site, [member])
    state = CheckState((ImageFacts("c/b/t/a", "c/a.tif", {"T": 2}, "channel"),))
    request = ConsumerRequest("toolx")
    outcome = first_check(request, state, path_entries=[str(site)], meta_path=[])
    record = outcome.record
    assert record["snapshot_members_sha256"] == canonical_sha256([member])
    assert record["snapshot_members_sha256"] == members_sha256((member,))
    assert recorded_consumer_check(record) == record
    assert outcome.pin.snapshot_members == (member,)
    again = first_check(request, state, path_entries=[str(site)], meta_path=[]).pin
    assert again.state == outcome.pin.state  # deterministic
    plain = state_sha256(
        "toolx", record["manifest_sha256"], record["sources"], state.images, (), None
    )
    assert plain != record["state_sha256"]  # the members are part of the fingerprint
    assert recheck(request, outcome.pin, state, path_entries=[str(site)], meta_path=[]) == []
    install_provider(site, "late", distribution="late", package="lateprov")
    (refused,) = recheck(request, outcome.pin, state, path_entries=[str(site)], meta_path=[])
    assert refused.code == "R_CONSUMER_MANIFEST_INVALID"
    assert "E_CONSUMER_SNAPSHOT_STALE" in refused.message


def test_members_sha256_is_null_without_a_snapshot():
    assert members_sha256(None) is None
    two = [{"name": "b"}, {"name": "a"}]
    assert members_sha256(two) == canonical_sha256([{"name": "a"}, {"name": "b"}])
