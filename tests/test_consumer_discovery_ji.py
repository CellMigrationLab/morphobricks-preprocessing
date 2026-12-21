"""Same-name metadata that declares nothing still shadows a distribution (ChatGPT ji B2).

Python's global ``importlib.metadata.entry_points()`` keeps only the first distribution of each
name on ``sys.path``, before it looks at any group: a same-name ``*.egg-info``, zip entry,
linked ``*.dist-info`` or ``EGG-INFO`` with no consumer entry point decides which distribution
Python treats as installed. Discovery tracks that identity apart from relevance: such a
consumer, or snapshot member, is an ambiguous distribution in either root order, never
available. Unrelated legacy metadata stays irrelevant.
"""

import importlib.metadata
import sys
import zipfile

import pytest

from consumer_tree import install_package, install_provider, manifest_text, snapshot_text
from morphobricks_preprocessing.consumer_discovery import AVAILABLE, GROUP, INVALID, discover

ORDERS = ["shadow first", "consumer first"]


def _found(roots):
    return discover(path_entries=[str(root) for root in roots], meta_path=[])


def _egg_info_folder(root):
    (root / "tool_x-2.0.egg-info").mkdir(parents=True)
    (root / "tool_x-2.0.egg-info" / "PKG-INFO").write_text("Name: tool_x\nVersion: 2.0\n\n")
    return root


def _egg_info_file(root):
    root.mkdir(parents=True)  # case and separator variant of the name
    (root / "Tool.X-2.0.egg-info").write_text(
        "Metadata-Version: 1.1\nName: Tool.X\nVersion: 2.0\n\n"
    )
    return root


def _zip(root):
    root.mkdir(parents=True)
    archive = root / "shadow.zip"
    with zipfile.ZipFile(archive, "w") as out:
        out.writestr("TOOL-X-2.0.dist-info/METADATA", "Name: TOOL-X\nVersion: 2.0\n\n")
    return archive


def _linked(root, metadata="Name: tool_x\nVersion: 2.0\n\n"):
    target = root.parent / "elsewhere" / "tool_x-2.0.dist-info"
    target.mkdir(parents=True)
    (target / "METADATA").write_text(metadata)
    root.mkdir(parents=True)
    (root / "tool_x-2.0.dist-info").symlink_to(target, target_is_directory=True)
    return root


def _linked_malformed(root):
    return _linked(root, "Version: 2.0\n\n")  # no Name: indexed by its folder name still


def _upper_case_suffix(root):
    (root / "Shadow-2.0.EGG-INFO").mkdir(parents=True)
    # Indexed as "shadow"; the suffix is not exactly ".egg-info": kept first under its Name.
    (root / "Shadow-2.0.EGG-INFO" / "PKG-INFO").write_text("Name: tool_x\nVersion: 2.0\n\n")
    return root


def _nameless_folder(root):
    (root / "-2.0.egg-info").mkdir(parents=True)  # no name before "-": kept under its Name
    (root / "-2.0.egg-info" / "PKG-INFO").write_text("Name: tool_x\nVersion: 2.0\n\n")
    return root


def _egg_alias(root):
    plain = root.parent / "plain"
    (plain / "EGG-INFO").mkdir(parents=True)
    # Indexed as "other" (the .egg's name), kept first under "tool-x" (its PKG-INFO's Name).
    (plain / "EGG-INFO" / "PKG-INFO").write_text("Name: tool-x\nVersion: 2.0\n\n")
    alias = root.parent / "other-2.0.egg"
    alias.symlink_to(plain, target_is_directory=True)
    return alias


SHADOWS = {
    "egg-info folder": _egg_info_folder,
    "egg-info file": _egg_info_file,
    "zip": _zip,
    "linked dist-info": _linked,
    "linked malformed dist-info": _linked_malformed,
    "upper-case suffix": _upper_case_suffix,
    "nameless folder": _nameless_folder,
    "EGG-INFO under an .egg alias": _egg_alias,
}


def _roots(tmp_path, shadow, order):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    other = SHADOWS[shadow](tmp_path / "shadow")
    return [other, site] if order == "shadow first" else [site, other]


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("shadow", sorted(SHADOWS))
def test_same_name_metadata_declaring_nothing_makes_the_consumer_ambiguous(tmp_path, shadow, order):
    found = _found(_roots(tmp_path, shadow, order))
    chosen = found.consumers["toolx"]
    assert chosen.outcome == INVALID and found.unknown == ()
    assert "E_CONSUMER_SOURCE_UNSAFE: ambiguous distribution tool-x: " in chosen.text()
    assert not [note for note in found.notes if "irrelevant metadata source" in note]


@pytest.mark.parametrize("shadow", sorted(SHADOWS))
def test_python_keeps_the_shadow_and_drops_the_consumer(tmp_path, shadow, monkeypatch):
    roots = _roots(tmp_path, shadow, "shadow first")
    monkeypatch.setattr(sys, "path", [str(root) for root in roots])
    assert list(importlib.metadata.entry_points(group=GROUP)) == []
    monkeypatch.setattr(sys, "path", [str(root) for root in reversed(roots)])
    assert [p.name for p in importlib.metadata.entry_points(group=GROUP)] == ["toolx"]


@pytest.mark.parametrize("order", ORDERS)
def test_unrelated_legacy_metadata_leaves_the_consumer_available(tmp_path, order):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    legacy = tmp_path / "legacy"
    (legacy / "tool_xy-2.0.egg-info").mkdir(parents=True)
    (legacy / "tool_xy-2.0.egg-info" / "PKG-INFO").write_text("Name: tool_xy\nVersion: 2.0\n\n")
    roots = [legacy, site] if order == "shadow first" else [site, legacy]
    found = _found(roots)
    assert found.consumers["toolx"].outcome == AVAILABLE
    assert found.notes == (f"irrelevant metadata source {legacy / 'tool_xy-2.0.egg-info'}",)


@pytest.mark.parametrize("order", ORDERS)
def test_a_same_name_shadow_of_a_snapshot_member_proves_no_snapshot(tmp_path, order):
    site, shadow = tmp_path / "site", tmp_path / "shadow"
    member = install_provider(site)
    install_package(site, manifest_text() + snapshot_text([member]), hashes=True)
    (shadow / "Objects.Provider-1.0.egg-info").mkdir(parents=True)
    roots = [shadow, site] if order == "shadow first" else [site, shadow]
    chosen = _found(roots).consumers["toolx"]
    assert chosen.outcome == INVALID and chosen.snapshot_members is None
    assert "member objects: ambiguous distribution objects-provider: " in chosen.text()


def test_an_egg_info_whose_name_cannot_be_read_is_an_unknown_source(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    plain = tmp_path / "plain"
    (plain / "EGG-INFO").mkdir(parents=True)  # no PKG-INFO: Python cannot name it either
    alias = tmp_path / "other-2.0.egg"
    alias.symlink_to(plain, target_is_directory=True)
    found = _found([alias, site])
    assert found.consumers["toolx"].outcome == INVALID
    assert found.unknown == (
        f"unreadable metadata {plain / 'EGG-INFO'}: no METADATA or PKG-INFO states its "
        "distribution name",
    )


def test_an_egg_declaring_a_consumer_is_named_by_its_egg(tmp_path):
    plain = tmp_path / "plain"
    (plain / "EGG-INFO").mkdir(parents=True)
    (plain / "EGG-INFO" / "PKG-INFO").write_text("Name: tool-x\nVersion: 2.0\n\n")
    (plain / "EGG-INFO" / "entry_points.txt").write_text(f"[{GROUP}]\ntoolx = toolx\n")
    alias = tmp_path / "other-2.0.egg"
    alias.symlink_to(plain, target_is_directory=True)
    sources = _found([alias]).consumers["toolx"].sources
    assert [(source.key, source.version) for source in sources] == [("other", "2.0")]
