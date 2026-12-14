"""Finding and classifying consumer manifests (Spec ADR 0009, *Discovery*, O2, F1, F3).

Packages are found as data (``*.dist-info``, ``entry_points.txt``, ``RECORD``) and bundles as
declared ``(ID, path)`` pairs; each ID is a conflict, invalid or available, never chosen by
source or order, and the bundled copy never wins.
"""

import os

import pytest

from consumer_tree import install_package, manifest_text, write_bundle
from morphobricks_preprocessing.consumer_discovery import (
    AVAILABLE,
    CONFLICT,
    INVALID,
    Source,
    discover,
)
from morphobricks_preprocessing.consumer_request import ConsumerRequest


def test_a_package_is_found_through_its_inventory(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    found = discover(path_entries=[str(site)])
    chosen = found.consumers["toolx"]
    assert chosen.outcome == AVAILABLE and found.available == ("toolx",)
    assert chosen.sources == (Source.package("tool-x", "1.0"),)
    assert chosen.sources[0].to_record() == {
        "kind": "package",
        "distribution": "tool-x",
        "version": "1.0",
    }


def test_nothing_installed_is_no_consumer(tmp_path):
    found = discover(path_entries=[str(tmp_path), str(tmp_path / "missing")])
    assert found.consumers == {} and found.available == () and found.unknown == ()


def test_a_package_file_not_in_its_inventory_is_unsafe(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(), record=False)
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID
    assert "E_CONSUMER_SOURCE_UNSAFE" in chosen.text()


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symbolic links")
def test_a_linked_package_file_is_unsafe(tmp_path):
    site = tmp_path / "site"
    manifest = install_package(site, manifest_text())
    real = tmp_path / "elsewhere.toml"
    real.write_bytes(manifest.read_bytes())
    manifest.unlink()
    manifest.symlink_to(real)
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID and "symbolic link" in chosen.text()


def test_a_bundle_is_read_and_its_id_must_be_the_files(tmp_path):
    path = write_bundle(tmp_path, manifest_text())
    assert discover([("toolx", path)], path_entries=[]).consumers["toolx"].outcome == AVAILABLE
    other = discover([("tooly", path)], path_entries=[]).consumers["tooly"]
    assert other.outcome == INVALID and "E_CONSUMER_ID_MISMATCH" in other.text()


def test_a_missing_bundle_is_invalid_beside_a_valid_package(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    found = discover([("toolx", tmp_path / "gone.toml")], path_entries=[str(site)])
    chosen = found.consumers["toolx"]
    assert chosen.outcome == INVALID  # P113: invalid, never available and never a conflict
    assert [c.state for c in chosen.candidates] == ["read", "unreadable"]


def test_package_and_bundle_with_other_bytes_are_a_conflict(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    path = write_bundle(tmp_path, manifest_text(time_support=False))
    chosen = discover([("toolx", path)], path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == CONFLICT  # O2: the bundled file never wins
    assert "bundled file never wins" in chosen.text()


def test_identical_copies_are_one_consumer_with_every_source(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    path = write_bundle(tmp_path, manifest_text())
    chosen = discover([("toolx", path)], path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == AVAILABLE
    assert [s.to_record()["kind"] for s in chosen.sources] == ["package", "bundled"]


def test_two_bundles_with_other_bytes_are_a_conflict(tmp_path):
    one = write_bundle(tmp_path, manifest_text(), "one.toml")
    two = write_bundle(tmp_path, manifest_text(rgb_support=False), "two.toml")
    found = discover([("toolx", one), ("toolx", two)], path_entries=[])
    assert found.consumers["toolx"].outcome == CONFLICT
    again = discover([("toolx", one), ("toolx", one)], path_entries=[])
    assert again.consumers["toolx"].outcome == AVAILABLE and len(again.notes) == 1


def test_ids_that_differ_only_by_case_are_a_conflict(tmp_path):
    one = write_bundle(tmp_path, manifest_text("toolx"), "one.toml")
    two = write_bundle(tmp_path, manifest_text("ToolX"), "two.toml")
    found = discover([("toolx", one), ("ToolX", two)], path_entries=[])
    assert {k: v.outcome for k, v in found.consumers.items()} == {
        "toolx": CONFLICT,
        "ToolX": CONFLICT,
    }


def test_a_rule_not_yet_in_effect_makes_the_consumer_unavailable(tmp_path):
    path = write_bundle(tmp_path, manifest_text(requires_calibration='["x"]'))
    chosen = discover([("toolx", path)], path_entries=[]).consumers["toolx"]
    assert chosen.outcome == INVALID and "E_CONSUMER_RULE_NOT_IN_EFFECT" in chosen.text()


def test_an_unread_root_makes_every_consumer_unavailable(tmp_path):
    path = write_bundle(tmp_path, manifest_text())
    zipped = tmp_path / "packages.zip"
    zipped.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    found = discover([("toolx", path)], path_entries=[str(zipped), 3])
    assert found.consumers["toolx"].outcome == INVALID
    assert len(found.unknown) == 2 and "completeness unknown" in found.consumers["toolx"].text()


def test_an_invalid_file_names_its_errors(tmp_path):
    path = write_bundle(tmp_path, manifest_text(rgb_support=1))
    chosen = discover([("toolx", path)], path_entries=[]).consumers["toolx"]
    assert chosen.outcome == INVALID and "E_TYPE at dimensions.rgb_support" in chosen.text()


def test_bundles_are_a_list_of_pairs_never_a_mapping():
    with pytest.raises(TypeError, match="never a mapping"):
        ConsumerRequest(manifests={"toolx": "a.toml"})
    with pytest.raises(ValueError, match="not both"):
        ConsumerRequest("toolx", no_consumer=True)
