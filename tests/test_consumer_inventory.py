"""Protected files: the ``RECORD`` inventory and the safe reading (Spec ADR 0009, I2, B4).

A consumer's manifest and ``__init__.py`` are read only when their distribution's inventory
vouches for them: listed once, unambiguous, owned by no other distribution, its ``sha256`` and
size matched; and they are read below the root with no symbolic link on the way, even one
that appears while they are read (P109, P110, P112).
"""

import os

import pytest

from consumer_tree import install_package, manifest_text, record_row
from morphobricks_preprocessing import consumer_files, consumer_inventory
from morphobricks_preprocessing.consumer_discovery import AVAILABLE, INVALID, discover

needs_links = pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symbolic links")


def _chosen(*roots):
    return discover(path_entries=[str(root) for root in roots], meta_path=[]).consumers["toolx"]


def _record(site, rows):
    record = site / "tool_x-1.0.dist-info" / "RECORD"
    record.write_text("\n".join(rows) + "\n", encoding="utf-8")


def _opened(monkeypatch):
    """Record every path the reader opens (its own ``_open``)."""
    seen = []
    real = consumer_files._open

    def recording(path, flags, *args, **kwargs):
        seen.append(os.fspath(path))
        return real(path, flags, *args, **kwargs)

    monkeypatch.setattr(consumer_files, "_open", recording)
    return seen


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
    assert f"{path}: its SHA-256 differs from" in chosen.text()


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
    assert f"{site / 'toolx/__init__.py'}: its size differs from" in chosen.text()


@pytest.mark.parametrize(
    "rows, reason",
    [
        (
            ["toolx/__init__.py,,", "toolx/morphobricks_consumer.toml,md5=abc,"],
            "unsupported inventory hash md5 for toolx/morphobricks_consumer.toml",
        ),
        (
            [
                "toolx/__init__.py,,",
                "toolx/morphobricks_consumer.toml,,",
                "toolx/./morphobricks_consumer.toml,sha256=" + "A" * 43 + ",1",
            ],
            "ambiguous inventory entry: toolx/morphobricks_consumer.toml and "
            "toolx/./morphobricks_consumer.toml",
        ),
        (
            ["toolx/__init__.py,,", "toolx/morphobricks_consumer.toml,"],
            "malformed inventory: row 2 is not path,hash,size",
        ),
        (
            ["toolx/__init__.py,,", "toolx/morphobricks_consumer.toml,sha256 x,"],
            "malformed inventory: row 2 has a malformed hash or size",
        ),
        (
            ["toolx/__init__.py,,-1", "toolx/morphobricks_consumer.toml,,"],
            "malformed inventory: row 1 has a malformed hash or size",
        ),
        (["", "toolx/__init__.py,,"], "malformed inventory: row 1"),
    ],
)
def test_an_inventory_refusal_comes_before_the_manifest_is_opened(
    tmp_path, monkeypatch, rows, reason
):
    site = tmp_path / "site"
    manifest = install_package(site, manifest_text())
    _record(site, rows)
    opened = _opened(monkeypatch)
    chosen = _chosen(site)
    assert chosen.outcome == INVALID and reason in chosen.text()
    assert "E_CONSUMER_SOURCE_UNSAFE" in chosen.text()
    assert not any(path.endswith(manifest.name) for path in opened)


def test_a_protected_file_listed_by_another_distribution_of_the_root_is_unsafe(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    other = site / "intruder-2.0.dist-info"
    other.mkdir()
    (other / "METADATA").write_text("Name: intruder\nVersion: 2.0\n\n", encoding="utf-8")
    (other / "RECORD").write_text("toolx/__init__.py,,\n", encoding="utf-8")
    chosen = _chosen(site)
    assert chosen.outcome == INVALID
    assert f"{site / 'toolx/__init__.py'} is listed by another distribution: intruder 2.0" in (
        chosen.text()
    )


def test_the_same_path_listed_in_another_root_is_not_a_conflict_by_text(tmp_path):
    site, other = tmp_path / "site", tmp_path / "other"
    install_package(site, manifest_text())
    install_package(other, manifest_text(consumer="tooly"), distribution="tool_y", consumer="tooly")
    found = discover(path_entries=[str(site), str(other)], meta_path=[])
    assert found.available == ("toolx", "tooly")


@needs_links
def test_another_distribution_reaching_the_same_file_through_a_link_is_unsafe(tmp_path):
    site, other = tmp_path / "site", tmp_path / "other"
    install_package(site, manifest_text())
    other.mkdir()
    (other / "alias").symlink_to(site / "toolx", target_is_directory=True)
    info = other / "alias_dist-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Name: alias_dist\nVersion: 1.0\n\n", encoding="utf-8")
    (info / "RECORD").write_text("alias/morphobricks_consumer.toml,,\n", encoding="utf-8")
    chosen = _chosen(site, other)
    assert chosen.outcome == INVALID
    assert "is listed by another distribution: alias-dist 1.0" in chosen.text()


@needs_links
def test_another_distribution_listing_a_file_link_under_another_name_is_unsafe(tmp_path):
    """Owner decision 27 of 15 December 2026: every row is examined, whatever its name."""
    site, other = tmp_path / "site", tmp_path / "other"
    install_package(site, manifest_text())
    info = other / "alias_dist-1.0.dist-info"
    info.mkdir(parents=True)
    (other / "renamed.txt").symlink_to(site / "toolx" / "__init__.py")  # one hard link only
    (info / "METADATA").write_text("Name: alias_dist\nVersion: 1.0\n\n", encoding="utf-8")
    (info / "RECORD").write_text("unrelated.txt,,\nrenamed.txt,,\n", encoding="utf-8")
    chosen = _chosen(site, other)
    assert chosen.outcome == INVALID
    assert f"{site / 'toolx/__init__.py'} is listed by another distribution: alias-dist 1.0" in (
        chosen.text()
    )


@needs_links
def test_a_row_of_the_same_distribution_linking_to_a_protected_file_is_ambiguous(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    (site / "toolx" / "renamed.txt").symlink_to(site / "toolx" / "morphobricks_consumer.toml")
    _record(
        site,
        ["toolx/__init__.py,,", "toolx/morphobricks_consumer.toml,,", "toolx/renamed.txt,,"],
    )
    chosen = _chosen(site)
    assert chosen.outcome == INVALID
    assert "toolx/morphobricks_consumer.toml and toolx/renamed.txt" in chosen.text()


def test_every_row_is_examined_once_for_all_the_protected_files(tmp_path, monkeypatch):
    """Exhaustive, and not once per protected file: the cost stays one look per row."""
    site = tmp_path / "site"
    install_package(site, manifest_text())
    info = site / "big-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Name: big\nVersion: 1.0\n\n", encoding="utf-8")
    names = [f"big/{n}.py" for n in range(20)]  # most need not exist: each is still looked at
    (info / "RECORD").write_text("".join(f"{n},,\n" for n in names), encoding="utf-8")
    seen = []
    real = consumer_inventory._identity
    monkeypatch.setattr(
        consumer_inventory, "_identity", lambda path: (seen.append(path), real(path))[1]
    )
    assert _chosen(site).outcome == AVAILABLE
    assert sorted(p for p in seen if "big" in p.parts) == sorted(site / n for n in names)


@pytest.mark.skipif(not hasattr(os, "link"), reason="no hard links")
def test_a_hard_link_under_another_name_is_the_same_file(tmp_path):
    site = tmp_path / "site"
    manifest = install_package(site, manifest_text())
    (site / "copy").mkdir()
    os.link(manifest, site / "copy" / "renamed.toml")
    info = site / "copy_dist-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Name: copy_dist\nVersion: 1.0\n\n", encoding="utf-8")
    (info / "RECORD").write_text("copy/renamed.toml,,\n", encoding="utf-8")
    chosen = _chosen(site)
    assert chosen.outcome == INVALID and "listed by another distribution: copy-dist" in (
        chosen.text()
    )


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


@needs_links
def test_a_package_folder_swapped_for_a_link_while_opening_is_refused(tmp_path, monkeypatch):
    # P112 on a dir_fd platform: the swap happens after the inventory checks, just before the
    # component is opened; O_NOFOLLOW refuses it and nothing is read from outside.
    if not consumer_files.DIR_FD:
        pytest.skip("no directory descriptors")
    site = tmp_path / "site"
    install_package(site, manifest_text())
    outside = tmp_path / "outside"
    real = consumer_files._open

    def swapping(path, flags, *args, **kwargs):
        if path == "toolx" and not outside.exists():
            (site / "toolx").rename(outside)
            (site / "toolx").symlink_to(outside, target_is_directory=True)
        return real(path, flags, *args, **kwargs)

    monkeypatch.setattr(consumer_files, "_open", swapping)
    chosen = _chosen(site)
    assert outside.exists() and chosen.outcome == INVALID
    assert f"{site / 'toolx'} is a symbolic link" in chosen.text()


@needs_links
def test_without_descriptors_a_component_changed_while_read_is_refused(tmp_path, monkeypatch):
    # P112 on the identity re-check path (Windows): the swap happens after the first lstat.
    site = tmp_path / "site"
    install_package(site, manifest_text())
    monkeypatch.setattr(consumer_files, "DIR_FD", False)
    real = consumer_files._open
    swapped = []

    def swapping(path, flags, *args, **kwargs):
        # Swapped just before it is opened: Windows renames no file that is open.
        if str(path).endswith("morphobricks_consumer.toml") and not swapped:
            swapped.append(path)
            (site / "toolx" / "morphobricks_consumer.toml").rename(tmp_path / "old.toml")
            (site / "toolx" / "morphobricks_consumer.toml").write_bytes(b"other")
        return real(path, flags, *args, **kwargs)

    monkeypatch.setattr(consumer_files, "_open", swapping)
    chosen = _chosen(site)
    assert swapped and chosen.outcome == INVALID
    assert "morphobricks_consumer.toml changed while read" in chosen.text()


def test_without_descriptors_an_unchanged_package_is_read(tmp_path, monkeypatch):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    monkeypatch.setattr(consumer_files, "DIR_FD", False)
    assert _chosen(site).outcome == AVAILABLE


@needs_links
def test_without_descriptors_a_linked_package_folder_is_refused(tmp_path, monkeypatch):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    (site / "toolx").rename(tmp_path / "real")
    (site / "toolx").symlink_to(tmp_path / "real", target_is_directory=True)
    monkeypatch.setattr(consumer_files, "DIR_FD", False)
    assert f"{site / 'toolx'} is a symbolic link" in _chosen(site).text()


def test_without_a_stable_file_id_containment_cannot_be_established(tmp_path, monkeypatch):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    monkeypatch.setattr(consumer_files, "DIR_FD", False)
    real = os.lstat

    def no_id(path, *args, **kwargs):
        found = real(path, *args, **kwargs)
        if "toolx" not in os.fspath(path):
            return found
        values = list(found)
        values[1] = 0  # st_ino
        return os.stat_result(values)

    monkeypatch.setattr(consumer_files.os, "lstat", no_id)
    chosen = _chosen(site)
    assert chosen.outcome == INVALID and "containment cannot be established" in chosen.text()


def test_a_protected_file_over_its_recorded_size_is_too_large(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    (site / "toolx" / "__init__.py").write_bytes(b"x" * 10)
    _record(site, ["toolx/__init__.py,,4", "toolx/morphobricks_consumer.toml,,"])
    assert "__init__.py is too large (more than 4 bytes)" in _chosen(site).text()
