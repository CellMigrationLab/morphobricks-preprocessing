"""The requirement closure of an entry's code identity (Spec ADR 0007 "The run record").

A conda environment installs ``setuptools`` as an ``.egg-info`` with no ``RECORD``; every entry
output written there was uncertain (never reused) because the closure, every extra included,
reached it. The installers pip, setuptools and wheel are left out of the closure (v0.10.1); any
other library without a ``RECORD`` stays uncertain (ADR 0007 (b)), and the refusal's fix names
that library instead of telling the user to reinstall the brick.
"""

from __future__ import annotations

from code_identity_tree import install, install_egg_info
from morphobricks_preprocessing import entry_identity
from morphobricks_preprocessing.entry_errors import (
    UNCERTAIN_CODE,
    entry_identity_uncertain,
    uncertain_code_fix,
)


def test_a_conda_setuptools_egg_info_no_longer_makes_the_identity_uncertain(tmp_path, monkeypatch):
    site = tmp_path / "site"
    install(site, requires=("setuptools>=60", 'wheel; extra == "build"', "pip"))
    install_egg_info(site, "setuptools", "65.6.3", requires=("eggy",))
    install_egg_info(site, "wheel", "0.41.0")
    install_egg_info(site, "pip", "24.0")
    monkeypatch.syspath_prepend(str(site))
    # The fake egg-info is what metadata finds: without the exclusion it would be uncertain.
    assert entry_identity.library_identity("setuptools")["uncertain"] == "RECORD missing"
    identity = entry_identity.brick_identity("fakepkg", "fake")
    assert identity["uncertain"] is None
    assert not {"setuptools", "wheel", "pip", "eggy"} & set(identity["libraries"])
    assert entry_identity.uncertain_library(identity) is None


def test_an_installer_the_caller_names_is_still_identified(tmp_path, monkeypatch):
    site = tmp_path / "site"
    install(site)
    install_egg_info(site, "setuptools", "65.6.3")
    monkeypatch.syspath_prepend(str(site))
    identity = entry_identity.brick_identity("fakepkg", "fake", libraries=["setuptools"])
    assert identity["uncertain"] == "setuptools: RECORD missing"


def test_another_egg_info_library_stays_uncertain_and_the_fix_names_it(tmp_path, monkeypatch):
    site = tmp_path / "site"
    install(site, requires=("eggy>=2",))
    install_egg_info(site, "eggy", "2.0")
    monkeypatch.syspath_prepend(str(site))
    identity = entry_identity.brick_identity("fakepkg", "fake")
    assert identity["code"]["verified"] is True  # the brick itself is a released install
    assert identity["uncertain"] == "eggy: RECORD missing"
    library = entry_identity.uncertain_library(identity)
    assert library == ("eggy", "2.0", "RECORD missing")
    error = entry_identity_uncertain(
        "/out", identity["uncertain"], UNCERTAIN_CODE, "fakepkg", library=library
    )
    assert "Install a released fakepkg" not in error.message
    assert "(eggy: RECORD missing)" in error.message
    assert error.fix == (
        "The library eggy 2.0 is installed without a RECORD file (conda and setup.py installs "
        "write none), so its files cannot be identified; fakepkg itself needs no change. "
        'Reinstall eggy with pip (pip install --force-reinstall --no-deps "eggy==2.0"), or give '
        "another --output."
    )


def test_the_fix_for_the_brick_itself_is_the_adrs():
    assert uncertain_code_fix("fakepkg") == (
        "Install a released fakepkg (not editable, its files as its RECORD lists them), or give "
        "another --output."
    )
    editable = uncertain_code_fix("fakepkg", ("lib", "1.0", "editable install"))
    assert editable.startswith("The library lib is an editable install; fakepkg itself")
    # A plain install of the same version would be "already satisfied": pip must reinstall.
    assert 'pip install --force-reinstall --no-deps "lib==1.0"' in editable


def test_an_uncertain_brick_comes_before_its_libraries():
    brick = {
        "uncertain": "demo: editable install",
        "code": {"verified": False},
        "libraries": {"eggy": {"version": "2.0", "uncertain": "RECORD missing"}},
    }
    assert entry_identity.uncertain_library(brick) is None
