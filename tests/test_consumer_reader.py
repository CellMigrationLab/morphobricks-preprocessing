"""The metadata reader of consumer discovery (Spec ADR 0009, reader steps 1-4, O11).

Every place Python's metadata search could find a distribution is accounted for: folder and
zip roots, ``pathlib`` entries, ``*.egg-info`` and linked metadata (read for relevance only),
and every ``sys.meta_path`` finder, which is never called. Whatever cannot be accounted for
makes every consumer unavailable, and a run with no consumer named is unaffected.
"""

import importlib.metadata
import io
import os
import pathlib
import sys
import types
import zipfile

import pytest

from consumer_tree import install_package, manifest_text, write_bundle
from morphobricks_preprocessing.consumer_discovery import AVAILABLE, INVALID, discover

POINTS = "[morphobricks.consumers]\ntoolx = toolx\n"


def _found(site, **options):
    options.setdefault("meta_path", [])
    return discover(path_entries=[str(site)], **options)


def _zip(path, members):
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in members.items():
            archive.writestr(name, text)
    return path


# --- step 1: roots ---------------------------------------------------------------------------


def test_a_zip_root_without_a_consumer_is_read_and_contributes_nothing(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    zipped = _zip(tmp_path / "libs.zip", {"other-1.0.dist-info/METADATA": "Name: other\n"})
    found = discover(path_entries=[str(zipped), str(site)], meta_path=[])
    assert found.unknown == () and found.consumers["toolx"].outcome == AVAILABLE
    assert found.notes == (f"irrelevant metadata source {zipped}/other-1.0.dist-info",)


def test_a_zip_root_declaring_a_consumer_is_an_unsupported_source(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    zipped = _zip(tmp_path / "libs.zip", {"tool_x-2.0.dist-info/entry_points.txt": POINTS})
    chosen = discover(path_entries=[str(site), str(zipped)], meta_path=[]).consumers["toolx"]
    assert chosen.outcome == INVALID  # never available, and the package never wins
    assert f"unsupported metadata source {zipped}/tool_x-2.0.dist-info" in chosen.text()


def test_a_zip_entry_points_file_over_the_bound_is_unreadable_metadata(tmp_path):
    big = "[other]\n" + "# padding\n" * (110 * 1024)
    zipped = _zip(tmp_path / "libs.zip", {"x-1.0.dist-info/entry_points.txt": big})
    found = discover(path_entries=[str(zipped)], meta_path=[])
    assert found.unknown == (f"unreadable metadata {zipped}/x-1.0.dist-info: too large",)


def test_a_regular_file_that_is_not_a_zip_contributes_nothing(tmp_path):
    plain = tmp_path / "notes.txt"
    plain.write_text("not an archive", encoding="utf-8")
    found = discover(path_entries=[str(plain)], meta_path=[])
    assert found.unknown == () and found.consumers == {}


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads every file")
def test_a_zip_root_that_cannot_be_read_is_an_unknown_source(tmp_path):
    zipped = _zip(tmp_path / "libs.zip", {"x-1.0.dist-info/METADATA": "Name: x\n"})
    zipped.chmod(0)
    try:
        found = discover(path_entries=[str(zipped)], meta_path=[])
    finally:
        zipped.chmod(0o644)
    assert len(found.unknown) == 1 and found.unknown[0].startswith(f"unreadable root {zipped}")


def test_a_concrete_pathlib_root_is_searched_as_python_does(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    found = discover(path_entries=[pathlib.Path(site)], meta_path=[])
    assert found.unknown == () and found.consumers["toolx"].outcome == AVAILABLE


class _MyPath(type(pathlib.Path())):
    """A ``pathlib`` subclass: its methods could be anything, so it is never used."""


@pytest.mark.parametrize(
    "entry, kind", [(b"/usr/lib", "bytes"), (3, "int"), ("subclass", "_MyPath")]
)
def test_an_entry_that_is_not_exactly_text_or_a_concrete_path_is_unknown(tmp_path, entry, kind):
    if entry == "subclass":
        entry = _MyPath(tmp_path)
    bundle = write_bundle(tmp_path, manifest_text())
    found = discover([("toolx", bundle)], path_entries=[str(tmp_path), entry], meta_path=[])
    assert found.unknown == (f"unsupported sys.path entry 1 ({kind})",)
    assert found.consumers["toolx"].outcome == INVALID


def test_sys_path_and_meta_path_must_be_lists(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    found = discover(path_entries=(str(site),), meta_path=())
    assert found.unknown == (
        "sys.meta_path is not a list: its finders cannot be accounted for",
        "sys.path is not a list: its roots cannot be accounted for",
    )


# --- step 2: metadata entries ----------------------------------------------------------------


@pytest.mark.parametrize("name", ["tool_x-1.0.egg-info", "Tool_X-1.0.EGG-INFO"])
def test_an_egg_info_declaring_a_consumer_is_an_unsupported_source(tmp_path, name):
    site = tmp_path / "site"
    (site / name).mkdir(parents=True)
    (site / name / "entry_points.txt").write_text(POINTS, encoding="utf-8")
    chosen = _found(site).consumers["toolx"]
    assert chosen.outcome == INVALID and chosen.candidates[0].state == "unsafe"
    assert f"unsupported metadata source {site / name}" in chosen.text()


def test_egg_info_that_declares_nothing_relevant_is_named_irrelevant(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    (site / "old-1.0.egg-info").mkdir()
    (site / "old-1.0.egg-info" / "entry_points.txt").write_text("[console_scripts]\na = b:c\n")
    (site / "single-1.0.egg-info").write_text("Metadata-Version: 1.0\n", encoding="utf-8")
    found = _found(site)
    assert found.consumers["toolx"].outcome == AVAILABLE and found.unknown == ()
    assert found.notes == (
        f"irrelevant metadata source {site / 'old-1.0.egg-info'}",
        f"irrelevant metadata source {site / 'single-1.0.egg-info'}",
    )


def test_the_egg_info_of_an_egg_root_is_read_for_relevance(tmp_path):
    egg = tmp_path / "tool_x-1.0.egg"
    (egg / "EGG-INFO").mkdir(parents=True)
    (egg / "EGG-INFO" / "entry_points.txt").write_text(POINTS, encoding="utf-8")
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "EGG-INFO").mkdir()  # only an *.egg root's EGG-INFO is metadata
    (tmp_path / "site" / "EGG-INFO" / "entry_points.txt").write_text(POINTS, encoding="utf-8")
    assert _found(tmp_path / "site").consumers == {}
    chosen = _found(egg).consumers["toolx"]
    assert chosen.outcome == INVALID and f"unsupported metadata source {egg}" in chosen.text()


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symbolic links")
@pytest.mark.parametrize("linked", ["folder", "entry_points.txt"])
def test_linked_dist_info_metadata_is_never_read_as_a_distribution(tmp_path, linked):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    info = site / "tool_x-1.0.dist-info"
    real = tmp_path / "real"
    if linked == "folder":
        info.rename(real)
        info.symlink_to(real, target_is_directory=True)
    else:
        (info / "entry_points.txt").rename(real)
        (info / "entry_points.txt").symlink_to(real)
    chosen = _found(site).consumers["toolx"]
    assert chosen.outcome == INVALID  # the link is followed only to see what it declares
    assert f"unsupported metadata source {info}" in chosen.text()


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes")
def test_a_named_pipe_is_never_waited_on(tmp_path):
    site = tmp_path / "site"
    (site / "x-1.0.egg-info").mkdir(parents=True)
    os.mkfifo(site / "x-1.0.egg-info" / "entry_points.txt")
    found = _found(site)
    assert found.unknown == (
        f"unreadable metadata {site / 'x-1.0.egg-info'}: "
        f"{site / 'x-1.0.egg-info' / 'entry_points.txt'} is not a regular file",
    )


def test_metadata_over_the_bound_is_unreadable_metadata(tmp_path):
    site = tmp_path / "site"
    (site / "x-1.0.egg-info").mkdir(parents=True)
    big = site / "x-1.0.egg-info" / "entry_points.txt"
    big.write_bytes(b"[a]\n" + b"#" * (1024 * 1024))
    (found,) = _found(site).unknown
    assert found.startswith("unreadable metadata") and "too large" in found


@pytest.mark.parametrize(
    "points, metadata",
    [
        ("[morphobricks.consumers]\ntoolx\n", None),
        (b"[a]\n\xff\n", None),
        (None, b"Name: \xff\n\n"),
        (None, b"Name: tool_x\n" + b"Summary: s\n" * (110 * 1024)),
    ],
)
def test_a_dist_info_with_malformed_metadata_is_an_unknown_source(tmp_path, points, metadata):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    info = site / "tool_x-1.0.dist-info"
    if points is not None:
        data = points.encode() if isinstance(points, str) else points
        (info / "entry_points.txt").write_bytes(data)
    if metadata is not None:
        (info / "METADATA").write_bytes(metadata)
    found = _found(site)
    assert len(found.unknown) == 1 and found.unknown[0].startswith(f"unreadable metadata {info}")
    assert "toolx" not in found.consumers  # NOT_FOUND names the unknown source


def test_a_long_description_after_the_header_is_never_decoded(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    metadata = site / "tool_x-1.0.dist-info" / "METADATA"
    body = "é".encode() * (1024 * 1024)  # cut at the bound inside a character
    metadata.write_bytes(metadata.read_bytes() + body)
    assert _found(site).consumers["toolx"].outcome == AVAILABLE


def test_one_consumer_declared_twice_in_one_distribution_is_never_deduplicated(tmp_path):
    # P107: identical lines are still two declarations; each is named with its line.
    site = tmp_path / "site"
    install_package(site, manifest_text())
    points = site / "tool_x-1.0.dist-info" / "entry_points.txt"
    points.write_text(POINTS + "toolx = toolx\n", encoding="utf-8")
    chosen = _found(site).consumers["toolx"]
    assert chosen.outcome == INVALID and {c.state for c in chosen.candidates} == {"unsafe"}
    assert (
        f"E_CONSUMER_ENTRY_POINT: toolx declared more than once in one distribution "
        f"({site / 'tool_x-1.0.dist-info'}/entry_points.txt lines 2, 3)"
    ) in chosen.text()


# --- step 4: sys.meta_path -------------------------------------------------------------------


class _SpecOnly:
    """Like ``_distutils_hack``'s and setuptools' editable finders: ``find_spec`` only."""

    def find_spec(self, fullname, path=None, target=None):
        return None


class _Distributions(_SpecOnly):
    def find_distributions(self, context=None):
        raise AssertionError("a finder was called")


class _Dynamic(_SpecOnly):
    looked_up = []

    def __getattr__(self, name):
        self.looked_up.append(name)
        return None


class _Meta(type):
    def find_distributions(cls, context=None):
        raise AssertionError("a finder was called")


class _ByMetaclass(metaclass=_Meta):
    pass


class _Recording:
    """A key that records any call to its hash or equality (ADR 0009 P101)."""

    calls = []

    def __hash__(self):
        self.calls.append("__hash__")
        return 1

    def __eq__(self, other):
        self.calls.append("__eq__")
        return False


def test_finders_with_only_find_spec_are_ignored_like_an_ordinary_venv(tmp_path):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    finders = [_SpecOnly(), _SpecOnly, *sys.meta_path]
    found = _found(site, meta_path=finders)
    assert found.unknown == () and found.consumers["toolx"].outcome == AVAILABLE


def _finder_of(tmp_path, monkeypatch, file, *, as_class=False):
    """A ``find_spec``-only finder whose module says it was loaded from ``file``."""
    module = types.ModuleType("made_finder")
    if file is not None:
        module.__file__ = file
    monkeypatch.setitem(sys.modules, "made_finder", module)
    made = type("Made", (), {"__module__": "made_finder", "find_spec": lambda *a: None})
    return made if as_class else made()


@pytest.mark.parametrize("as_class", [False, True], ids=["instance", "class"])
@pytest.mark.parametrize("name", ["finder.so", "finder.pyc", "missing.py", "folder.py", None])
def test_a_finder_not_from_a_real_py_file_is_an_unknown_source(
    tmp_path, monkeypatch, name, as_class
):
    """Owner decision 32 of 15 December 2026: an extension's class may hide its lookup."""
    for made in ("finder.so", "finder.pyc"):
        (tmp_path / made).write_bytes(b"")
    (tmp_path / "folder.py").mkdir()
    file = None if name is None else str(tmp_path / name)
    finder = _finder_of(tmp_path, monkeypatch, file, as_class=as_class)
    (unknown,) = discover(path_entries=[], meta_path=[finder]).unknown
    assert unknown == (
        "a finder discovery does not run: sys.meta_path[0] made_finder.Made: "
        "does not come from a real .py file"
    )


@pytest.mark.parametrize("as_class", [False, True], ids=["instance", "class"])
def test_a_finder_from_a_real_py_file_is_ignored(tmp_path, monkeypatch, as_class):
    (tmp_path / "finder.py").write_text("", encoding="utf-8")
    finder = _finder_of(tmp_path, monkeypatch, str(tmp_path / "finder.py"), as_class=as_class)
    assert discover(path_entries=[], meta_path=[finder]).unknown == ()


def test_a_finder_whose_base_is_not_from_a_real_py_file_is_unknown(tmp_path, monkeypatch):
    base = _finder_of(tmp_path, monkeypatch, None, as_class=True)
    finder = type("Child", (base,), {})()  # itself from this test's file
    (unknown,) = discover(path_entries=[], meta_path=[finder]).unknown
    assert unknown.endswith(".Child: does not come from a real .py file")


@pytest.mark.parametrize("what", ["no module", "not a module", "path object", "trap module"])
def test_the_file_of_a_finder_is_read_as_data(tmp_path, monkeypatch, what):
    """No method of the module, of its ``__file__`` or of a key of ``sys.modules`` is called."""

    class Trap(types.ModuleType):
        def __getattribute__(self, name):
            raise AssertionError("a module was asked")

    (tmp_path / "finder.py").write_text("", encoding="utf-8")
    finder = _finder_of(tmp_path, monkeypatch, str(tmp_path / "finder.py"))
    if what == "no module":
        monkeypatch.delitem(sys.modules, "made_finder")
    elif what == "not a module":
        fake = types.SimpleNamespace(__file__=str(tmp_path / "finder.py"))
        monkeypatch.setitem(sys.modules, "made_finder", fake)
    elif what == "path object":
        sys.modules["made_finder"].__file__ = tmp_path / "finder.py"
    else:
        trap = Trap("made_finder")
        types.ModuleType.__setattr__(trap, "__file__", str(tmp_path / "finder.py"))
        monkeypatch.setitem(sys.modules, "made_finder", trap)
    unknown = discover(path_entries=[], meta_path=[finder]).unknown
    assert len(unknown) == (0 if what == "trap module" else 1)


def test_the_running_interpreters_finders_are_accounted_for():
    assert discover(path_entries=[]).unknown == ()


@pytest.mark.parametrize(
    "make, named",
    [
        (_Distributions, "_Distributions: defines find_distributions"),
        (_Dynamic, "_Dynamic: defines __getattr__"),
        (lambda: _ByMetaclass, "_ByMetaclass: defines find_distributions"),
        (lambda: _Distributions, "_Distributions: defines find_distributions"),
        (io.BytesIO, "BytesIO: is not a class defined in Python source"),
    ],
    ids=["find_distributions", "getattr", "metaclass", "class", "c-type"],
)
def test_a_finder_that_may_find_distributions_is_an_unknown_source(tmp_path, make, named):
    site = tmp_path / "site"
    install_package(site, manifest_text())
    _Dynamic.looked_up.clear()
    found = _found(site, meta_path=[_SpecOnly(), make()])
    (unknown,) = found.unknown
    assert unknown.startswith("a finder discovery does not run: sys.meta_path[1] ")
    assert unknown.endswith(named) and _Dynamic.looked_up == []
    assert found.consumers["toolx"].outcome == INVALID
    assert "candidate completeness unknown: a finder discovery does not run" in (
        found.consumers["toolx"].text()
    )


def test_a_find_distributions_set_on_the_instance_is_found(tmp_path):
    finder = _SpecOnly()
    finder.find_distributions = lambda context=None: []
    (unknown,) = discover(path_entries=[], meta_path=[finder]).unknown
    assert unknown.endswith("_SpecOnly: has find_distributions on the instance")


@pytest.mark.parametrize("where", ["class", "instance", "metaclass"])
def test_a_non_text_namespace_key_is_refused_before_any_lookup(where):
    _Recording.calls.clear()
    key = _Recording()  # building the trap hashes the key once: cleared below
    if where == "class":
        finder = type("Trap", (_SpecOnly,), {key: 1})()
    elif where == "metaclass":
        finder = type("TrapMeta", (type,), {key: 1})("Trap", (_SpecOnly,), {})
    else:
        finder = _SpecOnly()
        finder.__dict__[key] = 1
    _Recording.calls.clear()
    found = discover(path_entries=[], meta_path=[finder])
    assert found.unknown == (
        "a finder discovery does not run: sys.meta_path[0] <class not inspected>: "
        "has a namespace key that is not text",
    )
    assert _Recording.calls == []


def test_a_finder_named_with_a_module_that_is_not_text_calls_nothing():
    _Recording.calls.clear()
    strange = type("Strange", (_SpecOnly,), {"find_distributions": None})
    type.__setattr__(strange, "__module__", _Recording())
    (unknown,) = discover(path_entries=[], meta_path=[strange()]).unknown
    assert unknown.endswith("<module not text>.Strange: defines find_distributions")
    assert _Recording.calls == []


def test_discovery_calls_no_importlib_metadata(tmp_path, monkeypatch):
    def trap(*args, **kwargs):
        raise AssertionError("importlib.metadata was used")

    for name in ("distributions", "entry_points", "version", "distribution", "metadata"):
        monkeypatch.setattr(importlib.metadata, name, trap)
    site = tmp_path / "site"
    install_package(site, manifest_text())
    assert _found(site, meta_path=[_SpecOnly(), *sys.meta_path]).available == ("toolx",)


@pytest.mark.parametrize("stage", ["scan", "package_candidates", "Inventories", "classify"])
def test_a_failure_anywhere_in_discovery_is_an_unknown_source_never_an_error(
    tmp_path, monkeypatch, stage
):
    from morphobricks_preprocessing import consumer_discovery
    from morphobricks_preprocessing.consumer_check import first_check

    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    site = tmp_path / "site"
    install_package(site, manifest_text())
    monkeypatch.setattr(consumer_discovery, stage, broken)
    outcome = first_check(None, None, path_entries=[str(site)], meta_path=[])
    assert outcome.issues == () and outcome.record == {"consumer": None, "available": []}
    assert discover(path_entries=[str(site)]).unknown == ("discovery failed: RuntimeError: boom",)
