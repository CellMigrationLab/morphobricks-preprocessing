"""The metadata reader sees what Python sees, and one bad entry never hides a root (ADR 0009).

Review of #689: the reader parses ``entry_points.txt`` and finds metadata entries exactly as
CPython's ``importlib.metadata`` does (``Sectioned``, ``Lookup``), so no provider or consumer
that Python would load is hidden from discovery (P55 (i)); one unreadable metadata entry is an
unknown source naming that entry, not the whole root; a damaged zip is an unreadable root; a
huge size in a ``RECORD`` is refused as too large, and a run with no pick never fails.
"""

import importlib.metadata
import io
import os
import zipfile

import pytest

from consumer_tree import install_package, install_provider, manifest_text, snapshot_text
from morphobricks_preprocessing.consumer_check import first_check
from morphobricks_preprocessing.consumer_discovery import INVALID, discover
from morphobricks_preprocessing.consumer_metadata import entry_points

TEXTS = [
    "[morphobricks.consumers]\ntoolx = toolx\n",
    "[morphobricks.consumers]\n;toolx = toolx\n; c = d\n",
    "[[morphobricks.consumers]]\ntoolx = toolx\n",
    "stray line without equals\n[g]\na = b\n",
    "a = before any section\n[g]\na=b=c\n",
    "[ g ]\n  a  =  x:y  \n\n# comment\n   #indented comment\n[]\nempty = 1\n",
    "[g]\r\na = b\r\n[h]\r\na = b\r\na = c\r\n",
]


def _python(site):
    """Return Python's own view: (distribution folder, group, name, value) of every entry."""
    found = []
    for dist in importlib.metadata.distributions(path=[str(site)]):
        for point in dist.entry_points:
            found.append((point.group, point.name, point.value))
    return sorted(found)


@pytest.mark.parametrize("text", TEXTS)
def test_entry_points_are_parsed_as_python_parses_them(tmp_path, text):
    site = tmp_path / "site"
    info = site / "x-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Name: x\nVersion: 1.0\n\n", encoding="utf-8")
    (info / "entry_points.txt").write_bytes(text.encode("utf-8"))
    ours = sorted((d.group, d.name, d.value) for d in entry_points(text))
    assert ours == _python(site)


def test_a_semicolon_line_is_an_entry_point_not_a_comment(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    points = site / "tool_x-1.0.dist-info" / "entry_points.txt"
    points.write_text(TEXTS[1] + "toolx = toolx\n", encoding="utf-8")
    found = discover(path_entries=[str(site)], meta_path=[])
    assert ";toolx" in found.consumers  # Python declares it: never hidden
    assert found.consumers[";toolx"].outcome == INVALID


def test_a_double_bracket_section_declares_its_group(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    points = site / "tool_x-1.0.dist-info" / "entry_points.txt"
    points.write_text(TEXTS[2], encoding="utf-8")
    assert discover(path_entries=[str(site)], meta_path=[]).available == ("toolx",)


def test_a_snapshot_member_in_a_double_bracket_section_is_not_hidden(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    install_package(site, manifest_text() + snapshot_text([member]), hashes=True)
    install_provider(site, "hidden", distribution="hidden", package="hiddenprov")
    points = site / "hidden-0.9.1.dist-info" / "entry_points.txt"
    points.write_text(points.read_text().replace("[", "[[").replace("]", "]]"))
    assert "hidden" in str(_python(site))
    text = discover(path_entries=[str(site)], meta_path=[]).consumers["toolx"].text()
    assert "added hidden (hidden 0.9.1)" in text


def test_lines_before_the_first_section_are_ignored_not_unreadable(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    points = site / "tool_x-1.0.dist-info" / "entry_points.txt"
    points.write_text("no equals here\n" + points.read_text(), encoding="utf-8")
    found = discover(path_entries=[str(site)], meta_path=[])
    assert found.unknown == () and found.available == ("toolx",)


@pytest.mark.parametrize("name", ["EGG-INFO", "egg-info", "Egg-Info"])
def test_an_egg_roots_egg_info_is_found_in_any_case_as_python_does(tmp_path, name):
    egg = tmp_path / "tool_x-1.0.egg"
    (egg / name).mkdir(parents=True)
    (egg / name / "PKG-INFO").write_text("Name: tool_x\nVersion: 1.0\n\n", encoding="utf-8")
    (egg / name / "entry_points.txt").write_text(TEXTS[0], encoding="utf-8")
    assert _python(egg) == [("morphobricks.consumers", "toolx", "toolx")]
    chosen = discover(path_entries=[str(egg)], meta_path=[]).consumers["toolx"]
    assert chosen.outcome == INVALID and f"unsupported metadata source {egg / name}" in (
        chosen.text()
    )


def test_repeated_name_and_version_headers_take_the_first(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    metadata = site / "tool_x-1.0.dist-info" / "METADATA"
    metadata.write_text(
        "Name: tool_x\nVersion: 1.0\nName: other\nVersion: 2.0\n\n", encoding="utf-8"
    )
    assert importlib.metadata.PathDistribution(metadata.parent).version == "1.0"
    assert discover(path_entries=[str(site)], meta_path=[]).available == ("toolx",)


# --- one bad entry is that entry's problem, not the root's -----------------------------------


def test_a_regular_file_named_dist_info_is_irrelevant(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    (site / "junk.dist-info").write_text("not a folder", encoding="utf-8")
    found = discover(path_entries=[str(site)], meta_path=[])
    assert found.unknown == () and found.available == ("toolx",)
    assert found.notes == (f"irrelevant metadata source {site / 'junk.dist-info'}",)


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symbolic links")
def test_a_dist_info_link_loop_is_unreadable_metadata_naming_it(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    loop = site / "loop-1.0.dist-info"
    loop.symlink_to(loop)
    found = discover(path_entries=[str(site)], meta_path=[])
    (unknown,) = found.unknown
    assert unknown.startswith(f"unreadable metadata {loop}")
    assert found.consumers["toolx"].outcome == INVALID  # incomplete, but the root was read


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads every folder"
)
def test_a_dist_info_that_cannot_be_entered_is_unreadable_metadata_naming_it(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    closed = site / "closed-1.0.dist-info"
    closed.mkdir()
    closed.chmod(0)
    try:
        found = discover(path_entries=[str(site)], meta_path=[])
    finally:
        closed.chmod(0o755)
    (unknown,) = found.unknown
    assert unknown.startswith(f"unreadable metadata {closed}")
    assert "toolx" in found.consumers  # the rest of the root was read


def test_a_damaged_zip_is_an_unreadable_root(tmp_path):
    zipped = tmp_path / "libs.zip"
    with zipfile.ZipFile(zipped, "w") as archive:
        archive.writestr("x-1.0.dist-info/METADATA", "Name: x\n")
    data = bytearray(zipped.read_bytes())
    start = data.rfind(b"PK\x01\x02")
    data[start : start + 4] = b"XXXX"  # the central directory is damaged
    zipped.write_bytes(bytes(data))
    assert zipfile.is_zipfile(zipped)
    (unknown,) = discover(path_entries=[str(zipped)], meta_path=[]).unknown
    assert unknown.startswith(f"unreadable root {zipped}")


# --- huge sizes in a RECORD --------------------------------------------------------------------


@pytest.mark.parametrize("size", ["999999999999", "9" * 5000, "16777217"])
def test_a_huge_recorded_size_is_too_large_and_a_run_without_pick_goes_on(tmp_path, size):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    record = site / "tool_x-1.0.dist-info" / "RECORD"
    record.write_text(f"toolx/__init__.py,,{size}\ntoolx/morphobricks_consumer.toml,,\n")
    outcome = first_check(None, None, path_entries=[str(site)], meta_path=[])
    assert outcome.issues == () and outcome.record == {"consumer": None, "available": []}
    text = discover(path_entries=[str(site)], meta_path=[]).consumers["toolx"].text()
    assert f"{site / 'toolx/__init__.py'} is too large" in text
    assert "more than 16777216" in text


def test_a_huge_recorded_member_size_is_too_large(tmp_path):
    site = tmp_path / "site"
    member = install_provider(site)
    record = site / "objects_provider-0.9.1.dist-info" / "RECORD"
    rows = record.read_text().splitlines()
    rows[0] = rows[0].rpartition(",")[0] + ",999999999999"
    record.write_text("\n".join(rows) + "\n")
    install_package(site, manifest_text() + snapshot_text([member]), hashes=True)
    text = discover(path_entries=[str(site)], meta_path=[]).consumers["toolx"].text()
    assert "member objects: " in text and "is too large" in text


def test_a_small_recorded_size_is_read_and_checked(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    record = site / "tool_x-1.0.dist-info" / "RECORD"
    record.write_text("toolx/__init__.py,,0\ntoolx/morphobricks_consumer.toml,,\n")
    assert discover(path_entries=[str(site)], meta_path=[]).available == ("toolx",)


# --- finders: the remaining mutants of the review ------------------------------------------


class _Plain:
    pass


def test_a_dict_slot_taken_from_another_class_is_not_the_interpreters_own():
    def find_spec(self, fullname, path=None, target=None):
        return None

    stolen = type("Stolen", (), {"__dict__": _Plain.__dict__["__dict__"], "find_spec": find_spec})
    assert stolen.__dict__["__dict__"].__objclass__ is _Plain
    (unknown,) = discover(path_entries=[], meta_path=[stolen.__new__(stolen)]).unknown
    assert unknown.endswith("Stolen: defines __dict__")


class _OnAnIoBase(io.BytesIO):
    def find_spec(self, fullname, path=None, target=None):
        return None


def test_a_python_finder_on_a_base_not_defined_in_python_is_unknown():
    (unknown,) = discover(path_entries=[], meta_path=[_OnAnIoBase()]).unknown
    assert unknown.endswith("_OnAnIoBase: is not a class defined in Python source")
