"""The requirement closure of an entry's code identity (Spec ADR 0007 "The run record").

A conda environment installs ``setuptools`` as an ``.egg-info`` with no ``RECORD``; every entry
output written there was uncertain (never reused) because the closure, every extra included,
reached it. The installers pip, setuptools and wheel are left out of the closure (v0.10.1); any
other library without a ``RECORD`` stays uncertain (ADR 0007 (b)), and the refusal's fix names
that library instead of telling the user to reinstall the brick.
"""

from __future__ import annotations

import shutil

from code_identity_tree import FILES, install, install_egg_info
from morphobricks_preprocessing import entry_identity
from morphobricks_preprocessing.entry_errors import (
    UNCERTAIN_CODE,
    entry_identity_uncertain,
    uncertain_code_fix,
)
from morphobricks_preprocessing.entry_record import identity_warning
from morphobricks_preprocessing.lineage_schema import INSTALL_REPLACED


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


def test_the_fix_for_the_brick_itself_names_only_what_is_checked():
    """No installed file is hashed (ADR 0007, 25 December 2026): the fix does not ask for it."""
    assert uncertain_code_fix("fakepkg") == (
        "Install a released fakepkg with pip (not editable, with its RECORD file), or give "
        "another --output."
    )
    editable = uncertain_code_fix("fakepkg", ("lib", "1.0", "editable install"))
    assert editable.startswith("The library lib is an editable install; fakepkg itself")
    # A plain install of the same version would be "already satisfied": pip must reinstall.
    assert 'pip install --force-reinstall --no-deps "lib==1.0"' in editable


def test_a_brick_replaced_while_python_runs_is_told_to_restart_not_to_install(
    tmp_path, monkeypatch
):
    """The user has just installed it: installing it again is no advice (#539)."""
    site = tmp_path / "site"
    install(site)
    monkeypatch.syspath_prepend(str(site))
    assert entry_identity.brick_identity("fakepkg", "fake")["uncertain"] is None
    shutil.rmtree(site)
    install(site, {**FILES, "fakepkg/mod.py": b"Y = 222\n"})
    identity = entry_identity.brick_identity("fakepkg", "fake")
    assert identity["uncertain"] == f"fakepkg: {INSTALL_REPLACED}"
    assert entry_identity.uncertain_library(identity) is None
    fix = (
        "fakepkg was installed again while Python was running, and Python still uses the earlier "
        "code; the installation itself needs no change. Restart Python (in a notebook, restart "
        "the kernel), then run again. An output written before the restart is never reused when "
        "it was written with this warning: give another --output for it."
    )
    refused = entry_identity_uncertain("/out", identity["uncertain"], UNCERTAIN_CODE, "fakepkg")
    assert refused.fix == fix and refused.message.endswith(fix)
    warned = identity_warning({"brick": identity}, "/out")
    assert warned.endswith(fix) and "Install a released" not in warned


def test_an_uncertain_brick_comes_before_its_libraries():
    brick = {
        "uncertain": "demo: editable install",
        "code": {"verified": False},
        "libraries": {"eggy": {"version": "2.0", "uncertain": "RECORD missing"}},
    }
    assert entry_identity.uncertain_library(brick) is None
