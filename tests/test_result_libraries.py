"""One rule for which libraries identify a brick's results (topology study F6).

MorphoFeature's cache key walks the same requirements with its own copy, which still follows the
installers. The expected names are written out from that copy, but for that difference.
"""

from __future__ import annotations

import json

import pytest

import morphobricks_preprocessing as package
from code_identity_tree import install, install_egg_info
from morphobricks_preprocessing import entry_identity


def _library(site, name, version="1.0", requires=(), direct=None):
    """Install a library the way pip does: a ``dist-info`` with a ``RECORD``."""
    info = site / f"{name.replace('-', '_')}-{version}.dist-info"
    info.mkdir(parents=True)
    lines = ["Metadata-Version: 2.1", f"Name: {name}", f"Version: {version}"]
    lines += [f"Requires-Dist: {requirement}" for requirement in requires]
    (info / "METADATA").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (info / "RECORD").write_text(f"{info.name}/METADATA,,\n", encoding="utf-8")
    if direct is not None:
        (info / "direct_url.json").write_text(json.dumps(direct), encoding="utf-8")


@pytest.fixture
def site(tmp_path, monkeypatch):
    """Only what the test installs is installed: this environment's own packages are not seen."""
    folder = tmp_path / "site"
    requires = ("Helper_Lib>=1", 'skan>=0.13; extra == "topology"', "pip", "absent-lib")
    install(folder, requires=requires)
    monkeypatch.setattr("sys.path", [str(folder)])
    return folder


def test_the_namespace_is_public_and_its_names_are_pinned():
    assert "entry_identity" in package.__all__
    assert set(entry_identity.__all__) == {
        "EDITABLE_INSTALL",
        "INSTALL_TOOLS",
        "RECORD_MISSING",
        "brick_identity",
        "direct_requirements",
        "library_identity",
        "result_libraries",
        "thread_setting",
    }
    assert package.brick_identity is entry_identity.brick_identity


def test_the_libraries_are_the_closure_the_callers_and_cuda_without_the_installers(site):
    _library(site, "helper-lib", requires=("Deep.Lib", "setuptools>=60", "fakepkg"))
    _library(site, "deep-lib")
    _library(site, "skan", "0.13")
    _library(site, "unrelated")
    _library(site, "nvidia-cufft-cu12", "11.0")
    install_egg_info(site, "setuptools", "65.6.3", requires=("eggy",))
    found = entry_identity.result_libraries("fakepkg", ["NumPy", "fakepkg"])
    assert found == ("absent-lib", "deep-lib", "helper-lib", "numpy", "nvidia-cufft-cu12", "skan")
    # The record of a run identifies exactly those: one rule, not two.
    identity = entry_identity.brick_identity("fakepkg", "fake", libraries=["NumPy", "fakepkg"])
    assert tuple(identity["libraries"]) == found
    # An installer is identified only when the caller names it, and is still not followed.
    named = entry_identity.result_libraries("fakepkg", ["setuptools"])
    assert "setuptools" in named and "eggy" not in named


def test_direct_requirements_are_the_distributions_own(site):
    _library(site, "helper-lib", requires=("numba",))
    assert entry_identity.direct_requirements("fakepkg") == {"helper-lib", "skan", "absent-lib"}
    assert entry_identity.direct_requirements("helper-lib") == {"numba"}
    assert entry_identity.direct_requirements("absent-lib") is None


def test_a_cache_key_of_versions_and_commits_can_be_built_from_the_rule(site):
    """MorphoFeature's key: a version, ``@commit`` for a Git install, null when absent."""
    _library(site, "helper-lib", "2.1", direct={"vcs_info": {"commit_id": "abc"}})
    _library(site, "skan", "0.13")
    key = {}
    for name in entry_identity.result_libraries("fakepkg"):
        library = entry_identity.library_identity(name)
        commit = library.get("vcs_commit")
        key[name] = library.get("version") and library["version"] + (f"@{commit}" if commit else "")
    assert key == {"absent-lib": None, "helper-lib": "2.1@abc", "skan": "0.13"}


def test_why_a_library_is_uncertain_is_a_public_constant(site):
    _library(site, "helper-lib", direct={"dir_info": {"editable": True}})
    install_egg_info(site, "skan", "0.13")
    uncertain = {n: entry_identity.library_identity(n)["uncertain"] for n in ("helper-lib", "skan")}
    assert uncertain == {
        "helper-lib": entry_identity.EDITABLE_INSTALL,
        "skan": entry_identity.RECORD_MISSING,
    }
