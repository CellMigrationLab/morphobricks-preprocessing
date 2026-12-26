"""Finding and classifying consumer manifests (Spec ADR 0009, *Discovery*, O2, F1, F3).

Packages are found as data (``*.dist-info``, ``entry_points.txt``, ``RECORD``) and bundles as
declared ``(ID, path)`` pairs; each ID is a conflict, invalid or available, never chosen by
source or order, and the bundled copy never wins.
"""

import os
import shutil
from dataclasses import replace
from types import SimpleNamespace

import pytest

from consumer_tree import install_package, install_provider, manifest_text, write_bundle
from morphobricks_preprocessing import consumer_discovery, consumer_metadata
from morphobricks_preprocessing.consumer_check import first_check
from morphobricks_preprocessing.consumer_discovery import (
    AVAILABLE,
    CONFLICT,
    INVALID,
    Source,
    discover,
)
from morphobricks_preprocessing.consumer_manifest import read_manifest_bytes
from morphobricks_preprocessing.consumer_metadata import scan
from morphobricks_preprocessing.consumer_request import ConsumerRequest, request_from
from morphobricks_preprocessing.consumer_snapshot import verify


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


@pytest.mark.parametrize("axes", ['["x"]', '["x", "y", "z"]'])
def test_p72_a_consumer_that_needs_a_calibration_is_available(tmp_path, axes):
    path = write_bundle(tmp_path, manifest_text(requires_calibration=axes))
    chosen = discover([("toolx", path)], path_entries=[]).consumers["toolx"]
    assert chosen.outcome == AVAILABLE, chosen.text()


def test_a_search_that_fails_makes_every_consumer_unavailable(tmp_path):
    path = write_bundle(tmp_path, manifest_text())
    found = discover([("toolx", path)], path_entries=[3])
    assert found.consumers["toolx"].outcome == INVALID
    assert len(found.unknown) == 1 and "completeness unknown" in found.consumers["toolx"].text()


def test_an_invalid_file_names_its_errors(tmp_path):
    path = write_bundle(tmp_path, manifest_text(rgb_support=1))
    chosen = discover([("toolx", path)], path_entries=[]).consumers["toolx"]
    assert chosen.outcome == INVALID and "E_TYPE at dimensions.rgb_support" in chosen.text()


def test_bundles_are_a_list_of_pairs_never_a_mapping():
    with pytest.raises(TypeError, match="never a mapping"):
        ConsumerRequest(manifests={"toolx": "a.toml"})
    with pytest.raises(ValueError, match="not both"):
        ConsumerRequest("toolx", no_consumer=True)


# --- review fixes of PR #684 ---------------------------------------------------------------


@pytest.mark.parametrize("version", ["1.0", "2.0"])
def test_one_distribution_in_two_roots_is_ambiguous(tmp_path, version):
    first, second = tmp_path / "a", tmp_path / "b"
    install_package(first, manifest_text())
    install_package(second, manifest_text(), version=version)
    chosen = discover(path_entries=[str(first), str(second)]).consumers["toolx"]
    assert chosen.outcome == INVALID
    assert "E_CONSUMER_SOURCE_UNSAFE: ambiguous distribution tool-x" in chosen.text()
    assert str(first) in chosen.text() and str(second) in chosen.text()


def test_one_root_reached_twice_is_one_distribution(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    found = discover(path_entries=[str(site), str(site) + "/.", str(site)])
    assert found.consumers["toolx"].outcome == AVAILABLE


def test_two_distributions_declaring_one_id_are_a_conflict(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    install_package(site, manifest_text(), distribution="other_tool", package="othertool")
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == CONFLICT
    assert "declared by more than one distribution: other-tool, tool-x" in chosen.text()


def test_a_bundle_over_one_mebibyte_is_unsafe(tmp_path):
    text = manifest_text() + "#" * (1024 * 1024) + "\n"
    bundle = write_bundle(tmp_path, text)
    chosen = discover([("toolx", str(bundle))], path_entries=[]).consumers["toolx"]
    assert chosen.outcome == INVALID and "too large (more than 1048576 bytes)" in chosen.text()
    exact = write_bundle(tmp_path, manifest_text().ljust(1024 * 1024 - 1) + "\n", "exact.toml")
    assert exact.stat().st_size == 1024 * 1024
    found = discover([("toolx", str(exact))], path_entries=[]).consumers["toolx"]
    assert found.outcome == AVAILABLE


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes")
def test_a_bundle_that_is_not_a_regular_file_is_unsafe_and_never_waited_on(tmp_path):
    pipe = tmp_path / "pipe.toml"
    os.mkfifo(pipe)
    chosen = discover([("toolx", str(pipe))], path_entries=[]).consumers["toolx"]
    assert chosen.outcome == INVALID and "is not a regular file" in chosen.text()


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symbolic links")
def test_a_linked_package_folder_is_unsafe(tmp_path):
    # The files themselves are regular: only the per-component check sees the link.
    site = tmp_path / "site"
    install_package(site, manifest_text())
    real = tmp_path / "real_toolx"
    (site / "toolx").rename(real)
    (site / "toolx").symlink_to(real, target_is_directory=True)
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID
    assert f"{site / 'toolx'} is a symbolic link" in chosen.text()


@pytest.mark.parametrize("value", ["toolx.sub", "toolx:main", "tool-x", "töolx"])
def test_an_entry_point_value_must_be_one_top_level_package(tmp_path, value):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    points = next(site.glob("*.dist-info")) / "entry_points.txt"
    points.write_text(f"[morphobricks.consumers]\ntoolx = {value}\n", encoding="utf-8")
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID
    assert f"E_CONSUMER_ENTRY_POINT: {value!r} is not one top-level package name" in chosen.text()


@pytest.mark.parametrize(
    "rows, missing",
    [
        (["toolx/morphobricks_consumer.toml,,"], "toolx/__init__.py"),
        (["toolx/__init__.py,,"], "toolx/morphobricks_consumer.toml"),
        (
            ["toolx/__init__.py,,", "toolx/morphobricks_consumer.toml,,"] * 2,
            "toolx/morphobricks_consumer.toml",
        ),
    ],
)
def test_the_inventory_lists_both_files_exactly_once(tmp_path, rows, missing):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    record = next(site.glob("*.dist-info")) / "RECORD"
    record.write_text("\n".join(rows) + "\n", encoding="utf-8")
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID
    assert f"{site / missing} is listed {len(rows) // 2} times, not once" in chosen.text()


def test_a_valid_snapshot_of_members_not_installed_makes_the_consumer_unavailable(tmp_path):
    from test_consumer_manifest import SNAPSHOT

    text = manifest_text() + SNAPSHOT.format(sha="a" * 64)
    bundle = write_bundle(tmp_path, text)
    chosen = discover([("toolx", str(bundle))], path_entries=[]).consumers["toolx"]
    assert chosen.candidates[0].reading.ok  # the file itself is valid
    assert chosen.outcome == INVALID and "E_CONSUMER_SNAPSHOT_STALE" in chosen.text()
    assert "is stale: removed morphoobjects" in chosen.text()


# --- metadata that is not a sound installed package ------------------------------------------


@pytest.mark.parametrize(
    "name, data",
    [
        ("entry_points.txt", b"[morphobricks.consumers]\ntoolx\n"),
        ("entry_points.txt", b"[a]\n\xff\n"),
        ("METADATA", b"Name: \xff\n\n"),
    ],
)
def test_malformed_metadata_is_an_unknown_source(tmp_path, name, data):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    info = site / "tool_x-1.0.dist-info"
    (info / name).write_bytes(data)
    bundle = write_bundle(tmp_path, manifest_text("other"))
    found = discover([("other", str(bundle))], path_entries=[str(site)])
    assert len(found.unknown) == 1 and found.unknown[0].startswith(f"unreadable metadata {info}")
    assert "toolx" not in found.consumers  # NOT_FOUND names the unknown source
    assert found.consumers["other"].outcome == INVALID


@pytest.mark.parametrize("text", ["Name: tool_x\n\n", "Version: 1.0\n\n", ""])
def test_a_missing_identity_is_never_available(tmp_path, text):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    (site / "tool_x-1.0.dist-info" / "METADATA").write_text(text, encoding="utf-8")
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID and "malformed distribution metadata" in chosen.text()


def test_one_consumer_declared_twice_in_one_distribution_is_never_deduplicated(tmp_path):
    # P107: identical lines are still two declarations.
    site = tmp_path / "site"
    install_package(site, manifest_text())
    points = site / "tool_x-1.0.dist-info" / "entry_points.txt"
    points.write_text("[morphobricks.consumers]\ntoolx = toolx\ntoolx = toolx\n", encoding="utf-8")
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID and [c.state for c in chosen.candidates] == ["unsafe"] * 2
    assert "toolx declared more than once in one distribution (tool-x 1.0 in" in chosen.text()


@pytest.mark.parametrize("order", [1, -1])
def test_same_name_metadata_declaring_nothing_makes_the_consumer_ambiguous(tmp_path, order):
    site, other = tmp_path / "site", tmp_path / "other"
    install_package(site, manifest_text())
    egg = other / "tool_x-2.0.egg-info"
    egg.mkdir(parents=True)
    (egg / "PKG-INFO").write_text("Name: tool_x\nVersion: 2.0\n\n", encoding="utf-8")
    chosen = discover(path_entries=[str(site), str(other)][::order]).consumers["toolx"]
    assert chosen.outcome == INVALID and "ambiguous distribution tool-x" in chosen.text()


def test_an_egg_info_declaring_a_consumer_is_unsafe(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    info = site / "tool_x-1.0.dist-info"
    (info / "METADATA").rename(info / "PKG-INFO")
    (info / "RECORD").rename(info / "SOURCES.txt")
    info.rename(site / "tool_x-1.0.egg-info")
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID and "has no RECORD of its files" in chosen.text()


# --- a search that is incomplete or fails ----------------------------------------------------


def test_an_incomplete_scan_verifies_no_snapshot(tmp_path):
    site = tmp_path / "site"
    install_provider(site)
    snapshot = {
        "entry_point_group": "morphofeature.providers",
        "member_file": "morphofeature_provider.json",
        "members": [],
    }
    empty = replace(scan([str(site)]), distributions=())
    assert verify(snapshot, empty).members == ()
    verified = verify(snapshot, replace(empty, unknown=("unreadable metadata /x: denied",)))
    assert verified.members is None
    assert verified.reasons == (
        "E_CONSUMER_SOURCE_UNSAFE: members not all known: unreadable metadata /x: denied",
    )


def test_a_bundle_path_the_system_cannot_open_stays_named(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(consumer="other"), consumer="other", hashes=True)
    found = discover([("toolx", "bad\0path.toml")], path_entries=[str(site)])
    chosen = found.consumers["toolx"]
    assert chosen.outcome == INVALID and "unreadable bundle" in chosen.text()
    assert found.consumers["other"].outcome == AVAILABLE and found.unknown == ()


@pytest.mark.parametrize("stage", ["scan", "package_candidates", "classify"])
def test_a_failure_anywhere_in_discovery_is_an_unknown_source_never_an_error(
    tmp_path, monkeypatch, stage
):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    site = tmp_path / "site"
    install_package(site, manifest_text())
    monkeypatch.setattr(consumer_discovery, stage, broken)
    outcome = first_check(None, None, path_entries=[str(site)])
    assert outcome.issues == () and outcome.record == {"consumer": None, "available": []}
    found = discover([("toolx", "b.toml")], path_entries=[str(site)])
    assert found.unknown == ("discovery failed: RuntimeError: boom",)
    if stage != "classify":  # a bundle declared stays named, unavailable
        assert found.consumers["toolx"].outcome == INVALID
        assert "discovery failed" in found.consumers["toolx"].text()


def test_a_display_name_of_spaces_only_is_refused_by_the_file():
    reading = read_manifest_bytes(manifest_text(display_name="   ").encode())
    assert reading.manifest is None
    assert [(e.code, e.path) for e in reading.errors] == [("E_TEXT_EMPTY", "display_name")]


def test_a_mapping_of_bundles_is_refused_by_request_from():
    with pytest.raises(TypeError, match="never a mapping"):
        request_from(consumer_manifests={"toolx": "a.toml"})


# --- one search per process ------------------------------------------------------------------


def _searches(monkeypatch):
    """Count the searches through the installed packages."""
    made, real = [], consumer_metadata.MetadataPathFinder.find_distributions
    finder = SimpleNamespace(find_distributions=lambda context: made.append(1) or real(context))
    monkeypatch.setattr(consumer_metadata, "MetadataPathFinder", finder)
    return made


def test_unchanged_packages_are_searched_once_and_their_files_checked_every_time(
    tmp_path, monkeypatch
):
    site, made = tmp_path / "site", _searches(monkeypatch)
    manifest = install_package(site, manifest_text(), hashes=True)
    first = discover(path_entries=[str(site)])
    assert discover(path_entries=[str(site)]) == first and len(made) == 1
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    chosen = discover(path_entries=[str(site)]).consumers["toolx"]
    assert chosen.outcome == INVALID and "differs from the size its RECORD" in chosen.text()
    assert len(made) == 1


@pytest.mark.parametrize("change", ["installed", "removed", "updated", "record"])
def test_a_changed_package_is_noticed(tmp_path, monkeypatch, change):
    site, made = tmp_path / "site", _searches(monkeypatch)
    install_package(site, manifest_text())
    assert discover(path_entries=[str(site)]).available == ("toolx",)
    info = site / "tool_x-1.0.dist-info"
    if change == "installed":
        text = manifest_text("tooly")
        install_package(site, text, distribution="tool_y", package="tooly", consumer="tooly")
    elif change == "removed":
        shutil.rmtree(info)
    elif change == "updated":  # in place, in the same folder
        (info / "METADATA").write_text("Name: tool_x\nVersion: 1.0.1\n\n", encoding="utf-8")
    else:
        (info / "RECORD").write_text("", encoding="utf-8")
    found = discover(path_entries=[str(site)])
    assert len(made) == 2
    if change == "updated":
        assert found.consumers["toolx"].sources == (Source.package("tool-x", "1.0.1"),)
    else:
        available = {"installed": ("toolx", "tooly"), "removed": (), "record": ()}
        assert found.available == available[change]
