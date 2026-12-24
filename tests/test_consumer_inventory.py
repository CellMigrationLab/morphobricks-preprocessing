"""Protected files: the ``RECORD`` inventory and the safe reading (Spec ADR 0009, I2, B4).

A consumer's manifest and ``__init__.py`` are read only when their distribution's inventory
vouches for them: listed once, unambiguous, owned by no other distribution, its ``sha256`` and
size matched; and they are regular files with no symbolic link on the way (P109, P110).
"""

import os

import pytest

from consumer_tree import install_package, manifest_text, record_row
from morphobricks_preprocessing.consumer_discovery import AVAILABLE, INVALID, discover


def _chosen(*roots):
    return discover(path_entries=[str(root) for root in roots]).consumers["toolx"]


def _record(site, rows):
    record = site / "tool_x-1.0.dist-info" / "RECORD"
    record.write_text("\n".join(rows) + "\n", encoding="utf-8")


def test_matching_hashes_and_sizes_make_the_consumer_available(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    assert _chosen(site).outcome == AVAILABLE


@pytest.mark.parametrize("changed", ["toolx/morphobricks_consumer.toml", "toolx/__init__.py"])
def test_a_protected_file_that_differs_from_its_hash_is_unsafe(tmp_path, changed):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    path = site / changed
    path.write_bytes(path.read_bytes() + b"#")
    _record(site, [*_rows_with_size(site, changed), "tool_x-1.0.dist-info/RECORD,,"])
    chosen = _chosen(site)
    assert chosen.outcome == INVALID and chosen.candidates[0].state == "unsafe"
    assert f"{path} differs from the SHA-256" in chosen.text()


def _rows_with_size(site, changed):
    """Return hashed rows, the changed file's row with its old hash and its new size."""
    rows = []
    for relative in ("toolx/__init__.py", "toolx/morphobricks_consumer.toml"):
        row = record_row(site, relative)
        if relative == changed:
            path, digest, size = row.split(",")
            row = f"{path},sha256={'A' * 43},{size}"
        rows.append(row)
    return rows


def test_a_protected_file_that_differs_from_its_size_is_unsafe(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    _record(site, ["toolx/__init__.py,,7", "toolx/morphobricks_consumer.toml,,"])
    chosen = _chosen(site)
    assert chosen.outcome == INVALID
    assert f"{site / 'toolx/__init__.py'} differs from the size" in chosen.text()


@pytest.mark.parametrize(
    "row, reason",
    [
        ("toolx/morphobricks_consumer.toml,md5=abc,", "differs from the SHA-256"),
        ("toolx/morphobricks_consumer.toml,sha256 x,", "differs from the SHA-256"),
        ("toolx/morphobricks_consumer.toml,,x", "malformed RECORD"),
        ("toolx/morphobricks_consumer.toml,,,", "malformed RECORD"),
        (
            "toolx/morphobricks_consumer.toml,,\ntoolx/./morphobricks_consumer.toml,,",
            "is listed 2 times, not once",
        ),
    ],
)
def test_a_record_that_does_not_vouch_for_the_manifest_is_unsafe(tmp_path, row, reason):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    _record(site, ["toolx/__init__.py,,", row])
    chosen = _chosen(site)
    assert chosen.outcome == INVALID and reason in chosen.text()
    assert "E_CONSUMER_SOURCE_UNSAFE" in chosen.text()


def test_a_protected_file_listed_by_another_distribution_of_the_root_is_unsafe(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    other = site / "intruder-2.0.dist-info"
    other.mkdir()
    (other / "METADATA").write_text("Name: intruder\nVersion: 2.0\n\n", encoding="utf-8")
    (other / "RECORD").write_text("toolx/__init__.py,,\n", encoding="utf-8")
    chosen = _chosen(site)
    assert chosen.outcome == INVALID
    assert f"{site / 'toolx/__init__.py'} is listed by another distribution, intruder 2.0" in (
        chosen.text()
    )


def test_the_same_path_listed_in_another_root_is_not_a_conflict_by_text(tmp_path):
    site, other = tmp_path / "site", tmp_path / "other"
    install_package(site, manifest_text())
    install_package(other, manifest_text(consumer="tooly"), distribution="tool_y", consumer="tooly")
    found = discover(path_entries=[str(site), str(other)])
    assert found.available == ("toolx", "tooly")


@pytest.mark.parametrize("kind", ["deleted", "link", "folder"])
def test_a_missing_linked_or_folder_init_is_unsafe(tmp_path, kind):
    # P109: the manifest itself is a regular file; presence in RECORD is a claim, not proof.
    site = tmp_path / "site"
    install_package(site, manifest_text())
    init = site / "toolx" / "__init__.py"
    init.unlink()
    if kind == "link":
        if not hasattr(os, "symlink"):
            pytest.skip("no symbolic links")
        (tmp_path / "real.py").write_text("", encoding="utf-8")
        init.symlink_to(tmp_path / "real.py")
    elif kind == "folder":
        init.mkdir()
    chosen = _chosen(site)
    assert chosen.outcome == INVALID and str(init) in chosen.text()
    assert "E_CONSUMER_SOURCE_UNSAFE" in chosen.text()
    # A missing file is the system's own words: "No such file" or, on Windows, "cannot find".
    said = {"deleted": ("No such file", "cannot find the file"), "link": ("is a symbolic link",),
            "folder": ("not a regular",)}  # fmt: skip
    assert any(words in chosen.text() for words in said[kind])
