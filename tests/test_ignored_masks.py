"""ignored_masks.toml: the strict reader, the canonical text and the manifest entry (v0.10.1)."""

from __future__ import annotations

import sys

import pytest

from morphobricks_preprocessing.ignored_masks import (
    IGNORED_FILENAME,
    IgnoredMasks,
    IgnoredMasksError,
    ignored_text,
    parse_ignored,
    read_ignored,
    recorded_ignored,
)
from morphobricks_preprocessing.mask_declare import ignore_masks


def test_the_text_is_canonical_and_reads_back():
    text = ignored_text(["b", "a", 'q"uote', "b"])
    assert text.endswith('version = 1\nignore = ["a", "b", "q\\"uote"]\n')
    assert parse_ignored(text.encode()) == ("a", "b", 'q"uote')


@pytest.mark.parametrize(
    ("data", "said"),
    [
        (b"version = 1\n", "keys version and ignore only"),
        (b'version = 1\nignore = ["a"]\nextra = 1\n', "keys version and ignore only"),
        (b'version = 2\nignore = ["a"]\n', "reads version 1"),
        (b'version = true\nignore = ["a"]\n', "reads version 1"),
        (b'version = 1\nignore = "a"\n', "list of names"),
        (b'version = 1\nignore = ["a", "a"]\n', "listed twice"),
        (b'version = 1\nignore = [" a"]\n', "without leading or trailing spaces"),
        (b'version = 1\nignore = ["a/b"]\n', "without '/'"),
        (b"\xff", "not UTF-8 TOML"),
        (b"version = [", "not UTF-8 TOML"),
    ],
)
def test_the_reader_refuses_anything_else(data, said):
    with pytest.raises(IgnoredMasksError, match=said.replace("'", ".")):
        parse_ignored(data)


@pytest.mark.skipif(sys.platform == "win32", reason="symbolic links need privileges on Windows")
def test_no_file_is_nothing_ignored_and_a_link_is_refused(tmp_path):
    assert read_ignored(tmp_path) == IgnoredMasks()
    target = tmp_path / "elsewhere.toml"
    target.write_text('version = 1\nignore = ["a"]\n')
    (tmp_path / IGNORED_FILENAME).symlink_to(target)
    with pytest.raises(IgnoredMasksError, match="link"):
        read_ignored(tmp_path)


def test_ignore_masks_adds_removes_declared_and_writes_only_on_change(tmp_path):
    assert ignore_masks(tmp_path, ["b", "a"]) == (("a", "b"), True)
    assert ignore_masks(tmp_path, ["a"]) == (("a", "b"), False)
    assert ignore_masks(tmp_path, (), declared=["a"]) == (("b",), True)
    with pytest.raises(IgnoredMasksError, match="declared"):
        ignore_masks(tmp_path, ["b"], declared=["b"])
    assert ignore_masks(tmp_path, (), declared=["b"]) == ((), True)
    assert not (tmp_path / IGNORED_FILENAME).exists()
    with pytest.raises(IgnoredMasksError, match="does not exist"):
        ignore_masks(tmp_path / "none", ["a"])


def test_the_manifest_entry_is_checked_as_written_and_read():
    sha = "a" * 64
    assert IgnoredMasks().to_manifest() is None
    assert recorded_ignored(None) is None
    entry = IgnoredMasks(("a", "b"), sha).to_manifest()
    assert recorded_ignored(entry) == {"types": ["a", "b"], "file_sha256": sha}
    for bad in (
        {"types": ["b", "a"], "file_sha256": sha},
        {"types": ["a"], "file_sha256": "x"},
        {"types": ["a"]},
        {"types": ["a"], "file_sha256": sha, "more": 1},
        ["a"],
    ):
        with pytest.raises(ValueError, match="ignored_masks"):
            recorded_ignored(bad)
