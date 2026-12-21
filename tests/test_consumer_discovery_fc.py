"""Consumer discovery gaps found by ChatGPT review fc (v0.11.1): B1-B3, M1-M3.

- B1: an ``.egg`` alias of a root keeps Python's ``EGG-INFO`` search rule, whatever it
  resolves to and in whichever order the aliases come.
- B2: ``METADATA`` headers are matched without regard to case; a missing or malformed name or
  version is never an invented identity; a folder whose two names disagree still makes its
  folder name ambiguous.
- B3: an unsupported ``sys.path`` entry and a stored class name are never asked anything.
- M1: a ``RECORD`` is one row per line, with real digests and decimal sizes.
- M2: an incomplete scan verifies no snapshot; a bundle declared stays named when it cannot be
  opened or discovery fails.
- M3: a blank display name is refused by the file; a mapping of bundles is refused.
"""

import importlib.metadata
from dataclasses import replace

import pytest

from consumer_tree import install_package, install_provider, manifest_text
from morphobricks_preprocessing import consumer_discovery
from morphobricks_preprocessing.consumer_discovery import AVAILABLE, INVALID, discover
from morphobricks_preprocessing.consumer_inventory import Inventories, parse_record
from morphobricks_preprocessing.consumer_manifest import read_manifest_bytes
from morphobricks_preprocessing.consumer_metadata import metadata_headers, scan
from morphobricks_preprocessing.consumer_request import request_from
from morphobricks_preprocessing.consumer_snapshot import verify

POINTS = "[morphobricks.consumers]\ntoolx = toolx\n"


def _chosen(*roots, bundles=()):
    found = discover(bundles, path_entries=[str(root) for root in roots], meta_path=[])
    return found.consumers.get("toolx"), found


def _egg_info_folder(tmp_path):
    """An ordinary folder holding ``EGG-INFO`` (indexed only through an ``.egg`` path)."""
    plain = tmp_path / "plain"
    (plain / "EGG-INFO").mkdir(parents=True)
    (plain / "EGG-INFO" / "PKG-INFO").write_text("Name: tool_x\nVersion: 1.0\n\n", encoding="utf-8")
    (plain / "EGG-INFO" / "entry_points.txt").write_text(POINTS, encoding="utf-8")
    alias = tmp_path / "tool_x-1.0.egg"
    alias.symlink_to(plain, target_is_directory=True)
    return plain, alias


# B1 ------------------------------------------------------------------------------------------


def test_python_indexes_egg_info_under_an_egg_alias_only(tmp_path):
    plain, alias = _egg_info_folder(tmp_path)
    found = lambda root: [  # noqa: E731
        p.name for d in importlib.metadata.distributions(path=[str(root)]) for p in d.entry_points
    ]
    assert found(plain) == [] and found(alias) == ["toolx"]


@pytest.mark.parametrize("order", ["alias first", "plain first", "alias only"])
def test_an_egg_alias_of_a_root_is_searched_as_an_egg(tmp_path, order):
    plain, alias = _egg_info_folder(tmp_path)
    roots = {"alias first": [alias, plain], "plain first": [plain, alias]}.get(order, [alias])
    chosen, _ = _chosen(*roots)
    assert chosen is not None and chosen.outcome == INVALID
    assert "unsupported metadata source" in chosen.text()


def test_the_same_root_twice_reads_each_distribution_once(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    alias = tmp_path / "alias"
    alias.symlink_to(site, target_is_directory=True)
    chosen, _ = _chosen(site, alias)
    assert chosen.outcome == AVAILABLE and len(chosen.candidates) == 1


def test_an_egg_alias_of_a_zip_is_searched_as_an_egg(tmp_path):
    import zipfile

    archive = tmp_path / "plain.zip"
    with zipfile.ZipFile(archive, "w") as out:
        out.writestr("EGG-INFO/PKG-INFO", "Name: tool_x\nVersion: 1.0\n\n")
        out.writestr("EGG-INFO/entry_points.txt", POINTS)
    alias = tmp_path / "tool_x-1.0.egg"
    alias.symlink_to(archive)
    assert _chosen(archive)[0] is None
    chosen, _ = _chosen(archive, alias)
    assert chosen.outcome == INVALID and "unsupported metadata source" in chosen.text()


# B2 ------------------------------------------------------------------------------------------


def _metadata(site, text, folder="tool_x-1.0.dist-info"):
    install_package(site, manifest_text(), hashes=True)
    info = site / "tool_x-1.0.dist-info"
    if folder != info.name:
        info.rename(site / folder)
        info = site / folder
    (info / "METADATA").write_text(text, encoding="utf-8")


def test_headers_are_matched_without_regard_to_case_first_kept():
    headers = metadata_headers(b"Metadata-Version: 2.1\nname: a\nNAME: b\nVERSION: 1\n\n")
    assert headers == {"name": "a", "version": "1"}


@pytest.mark.parametrize(
    "block",
    [
        b"Name: a\n b\nVersion: 1\n\n",
        b"Name: a\nnot a header\n\n",
        # jn-B2: a line of white space continues the header; only an empty line ends the block.
        b"Name: a\nVersion: 1\n \n\n",
        b"Name: a\r\n\t\r\nVersion: 1\r\n\r\n",
        b"Name: a\rVersion: 1\r \r\r",
        b"Name: a\nVersion: 1\n\x0b\n\n",
        b"Name: a\nVersion: 1\n\x0c\n\n",
    ],
)
def test_a_folded_name_or_a_line_not_a_header_is_refused(block):
    with pytest.raises(ValueError):
        metadata_headers(block)


def test_a_folded_header_other_than_name_and_version_is_read():
    data = b"Name: a\nVersion: 1\nLicense: MIT\n        more text\n\nbody"
    assert metadata_headers(data) == {"name": "a", "version": "1"}


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
def test_a_line_of_white_space_in_another_header_does_not_end_the_block(end):
    lines = ["License: MIT", " ", "\t", " more", "Name: a", "Version: 1", "", "Version: 2", ""]
    assert metadata_headers(end.join(lines).encode()) == {"name": "a", "version": "1"}


def test_a_version_folded_by_a_line_of_white_space_is_no_identity(tmp_path):
    """Python reads this version as "1.0\\n": the distribution is malformed, never ``1.0``."""
    site = tmp_path / "site"
    _metadata(site, "Name: tool_x\nVersion: 1.0\n \n\n")
    (folder,) = scan([str(site)], []).distributions
    assert "malformed distribution metadata" in folder.problem
    assert "folded over lines" in folder.problem


def test_lower_case_headers_are_read_as_python_reads_them(tmp_path):
    site = tmp_path / "site"
    _metadata(site, "metadata-version: 2.1\nname: tool_x\nversion: 1.0\n\n")
    assert importlib.metadata.PathDistribution(site / "tool_x-1.0.dist-info").version == "1.0"
    assert _chosen(site)[0].outcome == AVAILABLE


@pytest.mark.parametrize(
    ("text", "folder"),
    [
        ("Name: tool_x\n\n", "tool_x.dist-info"),  # no version anywhere: never ""
        ("Name: tool_x\nVersion: \n\n", "tool_x-.dist-info"),
        ("Name: -tool_x\nVersion: 1.0\n\n", "-tool_x-1.0.dist-info"),
        ("Name: tool x\nVersion: 1.0\n\n", "tool x-1.0.dist-info"),
    ],
)
def test_a_missing_or_malformed_identity_is_never_available(tmp_path, text, folder):
    site = tmp_path / "site"
    _metadata(site, text, folder)
    chosen, _ = _chosen(site)
    assert chosen.outcome == INVALID
    assert "malformed distribution metadata" in chosen.text()


@pytest.mark.parametrize(
    "text",
    [
        "Bad Key: junk\nName: tool_x\nVersion: 1.0\n\n",  # ji B3, reproduced
        "Metadata-Version: 2.1\nK\u00e9y: x\nName: tool_x\nVersion: 1.0\n\n",
        "Bad\tKey: junk\nName: tool_x\nVersion: 1.0\n\n",
        "Name: tool_x\nVersion: 1.0 \n\n",  # Python reads '1.0 ', not '1.0'
        "Name: tool_x \nVersion: 1.0\n\n",
    ],
)
def test_a_malformed_header_line_makes_the_metadata_malformed(tmp_path, text):
    """ji B3: Python's email parser stops its headers at a malformed field name, so the
    ``Name`` and ``Version`` after it are no identity; nor is one with trailing space."""
    site = tmp_path / "site"
    _metadata(site, text, "tool_x-1.0.dist-info")
    if not text.startswith("Name"):
        distribution = importlib.metadata.PathDistribution(site / "tool_x-1.0.dist-info")
        assert distribution.metadata["Name"] is None  # what Python reads: no name
    chosen, _ = _chosen(site)
    assert chosen.outcome == INVALID
    assert "malformed distribution metadata" in chosen.text()


def test_a_folder_named_like_a_consumer_distribution_makes_it_ambiguous(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    other = site / "tool_x-2.0.dist-info"
    other.mkdir()
    (other / "METADATA").write_text("Name: other\nVersion: 2.0\n\n", encoding="utf-8")
    chosen, _ = _chosen(site)
    assert chosen.outcome == INVALID and "ambiguous distribution tool-x" in chosen.text()


# B3 ------------------------------------------------------------------------------------------


class _Calls(list):
    pass


def _trap_entry(calls):
    class Meta(type):
        def __eq__(cls, other):
            calls.append("__eq__")
            return True

        __hash__ = type.__hash__

    class Entry(metaclass=Meta):
        def __str__(self):
            calls.append("__str__")
            return "."

        def __fspath__(self):
            calls.append("__fspath__")
            return "."

    return Entry()


def test_an_unsupported_entry_with_a_lying_metaclass_is_never_asked(tmp_path):
    calls = _Calls()
    found = scan([_trap_entry(calls)], [])
    assert calls == []
    assert found.unknown == ("unsupported sys.path entry 0 (_trap_entry.<locals>.Entry)",)


def test_a_stored_class_name_not_text_is_never_formatted(tmp_path):
    calls = _Calls()

    class Name(str):
        def __format__(self, spec):
            calls.append("__format__")
            return "x"

        def __str__(self):
            calls.append("__str__")
            return "x"

    class Entry:
        pass

    Entry.__qualname__ = Name("Entry")
    found = scan([Entry()], [])
    assert calls == [] and found.unknown == (
        "unsupported sys.path entry 0 (<class name not text>)",
    )

    class Finder:
        def find_distributions(self, *args):
            return []

    Finder.__qualname__ = Name("Finder")
    found = scan([], [Finder()])
    assert calls == [] and found.unknown and "<name not text>" in found.unknown[0]


def test_the_path_list_is_read_once(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    entries = [str(site)]
    assert [d.name for d in scan(entries, []).distributions] == ["tool-x"]


# M1 ------------------------------------------------------------------------------------------

SHA = "sha256=" + "A" * 43


@pytest.mark.parametrize(
    "text",
    [
        'a.py,"sha256=x\ny",1\n',  # a field over two lines
        'a.py,"sha256=' + "A" * 43 + '"x,1\n',  # text after a closing quote
        "a.py,sha256=,1\n",  # an empty digest
        "a.py,sha256=" + "A" * 42 + ",1\n",  # not a SHA-256's length
        "a.py,sha256=" + "A" * 43 + "=,1\n",  # padded
        "a.py,md5=a+b,1\n",  # not URL-safe base64
    ],
)
def test_a_malformed_record_row_is_refused(text):
    with pytest.raises(ValueError, match="malformed inventory"):
        parse_record(text)


def test_a_quoted_comma_and_crlf_rows_are_read():
    rows = parse_record(f'"a,b.py",{SHA},1\r\nc.py,,\r\n')
    assert [row.path for row in rows] == ["a,b.py", "c.py"]


def test_a_size_with_leading_zeros_is_its_decimal_value(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(), hashes=True)
    record = site / "tool_x-1.0.dist-info" / "RECORD"
    rows = record.read_text().splitlines()
    path, digest, size = rows[1].split(",")
    rows[1] = f"{path},{digest},{'0' * 30}{size}"
    record.write_text("\n".join(rows) + "\n", encoding="utf-8")
    assert _chosen(site)[0].outcome == AVAILABLE


# M2 ------------------------------------------------------------------------------------------


def test_an_incomplete_scan_verifies_no_snapshot(tmp_path):
    site = tmp_path / "site"
    install_provider(site)
    found = scan([str(site)], [])
    snapshot = {
        "entry_point_group": "morphofeature.providers",
        "member_file": "morphofeature_provider.json",
        "members": [],
    }
    complete = verify(snapshot, replace(found, distributions=()), Inventories(()), {})
    assert complete.members == ()
    incomplete = replace(found, distributions=(), unknown=("unreadable root /x: denied",))
    verified = verify(snapshot, incomplete, Inventories(()), {})
    assert verified.members is None
    assert verified.reasons == (
        "E_CONSUMER_SOURCE_UNSAFE: members not all known: unreadable root /x: denied",
    )


def test_a_bundle_path_the_system_cannot_open_stays_named(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text(consumer="other"), consumer="other", hashes=True)
    chosen, found = _chosen(site, bundles=[("toolx", "bad\0path.toml")])
    assert chosen.outcome == INVALID and "unreadable bundle" in chosen.text()
    assert found.consumers["other"].outcome == AVAILABLE and found.unknown == ()


def test_a_failed_discovery_keeps_the_bundles_named_unavailable(tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(consumer_discovery, "package_candidates", broken)
    chosen, found = _chosen(tmp_path, bundles=[("toolx", str(tmp_path / "b.toml"))])
    assert found.unknown == ("discovery failed: RuntimeError: boom",)
    assert chosen.outcome == INVALID and "discovery failed" in chosen.text()


def test_a_foreign_exception_text_is_never_asked_for(tmp_path, monkeypatch):
    calls = []

    class Odd(Exception):
        def __str__(self):
            calls.append("__str__")
            return "odd"

    def broken(*args, **kwargs):
        raise Odd()

    monkeypatch.setattr(consumer_discovery, "package_candidates", broken)
    found = discover(path_entries=[str(tmp_path)], meta_path=[])
    assert calls == [] and len(found.unknown) == 1
    assert found.unknown[0].startswith("discovery failed: ") and found.unknown[0].endswith(".Odd: ")


# M3 ------------------------------------------------------------------------------------------


def test_a_display_name_of_spaces_only_is_refused_by_the_file():
    reading = read_manifest_bytes(manifest_text(display_name="   ").encode())
    assert reading.manifest is None
    assert [(e.code, e.path) for e in reading.errors] == [("E_TEXT_EMPTY", "display_name")]


def test_a_mapping_of_bundles_is_refused_by_request_from():
    with pytest.raises(TypeError, match="never a mapping"):
        request_from(consumer_manifests={"toolx": "a.toml"})


# Review of #768 ------------------------------------------------------------------------------


@pytest.mark.parametrize("char", ["\x0c", "\x1c", "\x85", "\u2028", "\x0b"])
def test_a_line_break_other_than_cr_lf_stays_inside_its_header(char):
    data = f"Name: tool_x\nVersion: 1.0\nLicense: GPL{char}more\n\n".encode()
    assert metadata_headers(data) == {"name": "tool_x", "version": "1.0"}


def test_a_name_after_a_unicode_line_separator_is_not_a_header(tmp_path):
    data = "Name: foo\nVersion: 1.0\nSummary: x\u2028Name: evil\n\n".encode()
    assert metadata_headers(data) == {"name": "foo", "version": "1.0"}
    site = tmp_path / "site"
    _metadata(site, "Name: tool_x\nVersion: 1.0\nSummary: x\u2028Name: evil\n\n")
    info = site / "tool_x-1.0.dist-info"
    assert importlib.metadata.PathDistribution(info).metadata["Name"] == "tool_x"
    assert _chosen(site)[0].outcome == AVAILABLE


def test_a_trailing_slash_makes_an_egg_path_no_egg_as_for_python(tmp_path):
    plain, alias = _egg_info_folder(tmp_path)
    written = str(alias) + "/"
    assert [d for d in importlib.metadata.distributions(path=[written])] == []
    assert _chosen(written)[0] is None


@pytest.mark.parametrize(
    "text",
    [
        '"a\nb.py",,\nc.py,,\n',  # a quoted path holding a line break
        '"a.py"x,,\n',  # text after a closing quote in the path field
    ],
)
def test_a_record_path_field_is_one_strict_csv_field(text):
    with pytest.raises(ValueError, match="malformed inventory"):
        parse_record(text)


def _fail_with(monkeypatch, exc):
    def broken(*args, **kwargs):
        raise exc

    monkeypatch.setattr(consumer_discovery, "package_candidates", broken)


def test_a_builtin_exception_with_foreign_arguments_is_not_formatted(tmp_path, monkeypatch):
    calls = []

    class Arg:
        def __str__(self):
            calls.append("__str__")
            return "x"

        def __repr__(self):
            calls.append("__repr__")
            return "x"

    _fail_with(monkeypatch, RuntimeError(Arg()))
    found = discover(path_entries=[str(tmp_path)], meta_path=[])
    assert calls == [] and found.unknown == ("discovery failed: RuntimeError: ",)


def test_an_exception_class_with_a_module_property_is_never_asked(tmp_path, monkeypatch):
    calls = []

    class Meta(type):
        @property
        def __module__(cls):
            calls.append("__module__")
            return "builtins"

    class Odd(Exception, metaclass=Meta):
        pass

    Odd.__qualname__ = "RuntimeError"  # even named like a builtin, it is not one
    _fail_with(monkeypatch, Odd("text"))
    found = discover(path_entries=[str(tmp_path)], meta_path=[])
    assert calls == [] and found.unknown == ("discovery failed: RuntimeError: ",)


def test_scanning_a_zip_root_calls_no_finder_with_the_codec_cold(tmp_path):
    """ji B1: in a fresh process, a ZIP member name decoded as CP437 imports nothing."""
    import subprocess
    import sys
    import textwrap
    import zipfile

    archive = tmp_path / "root.zip"
    with zipfile.ZipFile(archive, "w") as out:
        out.writestr("x-1.0.dist-info/entry_points.txt", "[console_scripts]\nx = x:main\n")
    (tmp_path / "recorder.py").write_text(
        "calls = []\n\nclass Recorder:\n    @classmethod\n"
        "    def find_spec(cls, name, path=None, target=None):\n"
        "        calls.append(name)\n        return None\n",
        encoding="utf-8",
    )
    code = textwrap.dedent(
        f"""
        import sys
        sys.modules.pop("encodings.cp437", None)
        import codecs, encodings
        encodings._cache.pop("cp437", None)
        from morphobricks_preprocessing.consumer_metadata import scan
        sys.path.insert(0, {str(tmp_path)!r})
        import recorder
        sys.meta_path.insert(0, recorder.Recorder)
        scan([{str(archive)!r}], [])
        print(recorder.calls)
        """
    )
    found = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert found.returncode == 0, found.stderr
    assert found.stdout.strip() == "[]"
