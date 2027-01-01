"""Cell 1 checks the installed requirements against the release's pins, not their names (#533).

Before #533 cell 1 ran pip only when an import name was missing: an importable ipywidgets 9, a
normalization of another version or commit, or a package without its metadata was used as it
was, while the release declares other versions. Now each requirement the release declares for
the extras cell 1 installs is checked: its version in its range, and a direct reference
(normalization's Git pin) installed from the same URL at the same commit, as pip recorded it.
A mismatch is installed; one pip leaves is refused with the command that replaces it.
"""

import importlib.metadata
import json
import sys
from types import SimpleNamespace

import pytest
from packaging.requirements import Requirement

from installed_record import NORMALIZATION, git_record, release_requirements
from test_notebook_setup import INSTALL, KERNEL_STATE, NOTEBOOK, RELEASE_REF, checkout_at
from test_notebook_setup import setup_environment as cell_1  # noqa: F401

PINNED = "morphobricks-preprocessing[notebook] @ git+"


def _installed_target(state):
    (command,) = state.installs
    assert command[-1].startswith(PINNED) and command[-1].endswith(f"@{RELEASE_REF}")
    assert "--force-reinstall" not in command and "--no-deps" not in command


def test_the_matching_release_installs_nothing(cell_1, capsys):  # noqa: F811
    state = cell_1
    state.start(INSTALL)
    assert state.installs == []
    assert "Ready: preprocessing 0.13.0a1" in capsys.readouterr().out


def test_normalization_of_another_version_is_installed_at_the_pin(cell_1, monkeypatch, capsys):  # noqa: F811
    state = cell_1
    monkeypatch.delitem(sys.modules, "morphobricks_normalization", raising=False)  # no restart
    url, commit = state.normalization
    state.versions[NORMALIZATION] = "0.11.0"
    state.direct_urls[NORMALIZATION] = git_record("3" * 40, url)
    state.start(INSTALL)
    _installed_target(state)
    assert NORMALIZATION in capsys.readouterr().out.split("Installing notebook requirements")[1]
    assert state.direct_urls[NORMALIZATION] == git_record(commit, url)


FORK = "https://github.com/someone/fork.git"
WRONG_SOURCE = {
    "another commit": lambda url, commit: git_record("3" * 40, url),
    "another repository": lambda url, commit: git_record("3" * 40, FORK),
    "another repository at the same commit": lambda url, commit: git_record(commit, FORK),
    "no pip record (a local or editable copy)": lambda url, commit: None,
}
REPAIR = f'"{sys.executable}" -m pip install --force-reinstall --no-deps '
"""The command cell 1 prints: never numpy or pyarrow under the kernel that loaded them."""


@pytest.mark.parametrize("record", WRONG_SOURCE.values(), ids=WRONG_SOURCE)
def test_normalization_of_the_pinned_version_from_another_source_is_refused(cell_1, record):  # noqa: F811
    # pip keeps an installed package of the version it builds: the install changes nothing.
    state = cell_1
    url, commit = state.normalization
    state.direct_urls[NORMALIZATION] = record(url, commit)
    with pytest.raises(RuntimeError, match="do not match the release") as stop:
        state.start(INSTALL)
    _installed_target(state)
    message = str(stop.value)
    assert f"{NORMALIZATION} needs git+{url}@{commit}" in message
    assert f'{REPAIR}"{NORMALIZATION} @ git+{url}@{commit}"' in message
    assert "in a terminal, or in a new notebook cell with ! in front of it" in message
    assert "restart the kernel, then run this cell again" in message
    assert "\n" not in message
    assert state.namespace["SETUP_RECORD"] == {}


def test_an_importable_version_outside_the_range_is_installed(cell_1, monkeypatch, capsys):  # noqa: F811
    state = cell_1
    monkeypatch.delitem(sys.modules, "tifffile", raising=False)  # not loaded: no restart
    state.versions["tifffile"] = "2020.1.1"  # importable, but the release needs >=2023.7.10
    state.start(INSTALL)
    _installed_target(state)
    assert "tifffile" in capsys.readouterr().out.split("Installing notebook requirements")[1]
    assert state.versions["tifffile"] == "2023.7.10"
    assert state.namespace["SETUP_RECORD"]["preprocessing_commit"] == RELEASE_REF


def test_a_requirement_without_its_metadata_is_installed(cell_1, monkeypatch):  # noqa: F811
    state = cell_1
    monkeypatch.delitem(sys.modules, "tifffile", raising=False)
    del state.versions["tifffile"]  # importable (find_spec finds it), but not installed by pip
    state.start(INSTALL)
    _installed_target(state)
    assert state.versions["tifffile"] == "2023.7.10"


def test_a_loaded_dependency_pip_replaces_needs_a_restart(cell_1, monkeypatch):  # noqa: F811
    import ipywidgets  # loaded in this kernel, as on Colab

    state = cell_1
    monkeypatch.setitem(sys.modules, "ipywidgets", ipywidgets)
    state.versions["ipywidgets"] = "9.0.0"  # importable, outside the notebook extra's <9
    with pytest.raises(RuntimeError, match="pip changed ipywidgets while this kernel had") as stop:
        state.start(INSTALL)
    assert "Restart the kernel, then run this cell again" in str(stop.value)
    _installed_target(state)
    with pytest.raises(RuntimeError, match="Restart the kernel"):
        state.start(INSTALL, fresh=False)
    assert len(state.installs) == 1
    getattr(sys, KERNEL_STATE).clear()  # the restart: the installed version is loaded
    monkeypatch.setattr(ipywidgets, "__version__", state.versions["ipywidgets"])
    state.start(INSTALL)
    assert len(state.installs) == 1
    assert state.namespace["SETUP_RECORD"]["preprocessing_commit"] == RELEASE_REF


def test_the_requirements_of_extras_not_installed_are_not_checked(cell_1):  # noqa: F811
    state = cell_1
    for name in ("pytest", "scikit-image", "zarr"):  # dev, he-mask, and zarr outside Colab
        del state.versions[name]
    state.start(INSTALL)
    assert state.installs == []


def test_a_checkout_is_checked_against_its_own_pyproject(cell_1, tmp_path, monkeypatch):  # noqa: F811
    state = cell_1
    checkout = checkout_at(tmp_path / "checkout")
    pyproject = checkout / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8") + 'dependencies = ["numpy>=99"]\n'
    pyproject.write_text(text, encoding="utf-8")
    monkeypatch.chdir(checkout)
    with pytest.raises(RuntimeError, match="numpy needs >=99") as stop:
        state.start(INSTALL)
    assert state.installs[0][-2:] == ["-e", f"{checkout}[notebook]"]  # tried first
    assert "do not match this checkout" in str(stop.value)


def test_a_pin_to_a_tag_is_met_by_the_tag_pip_was_asked_for(cell_1):  # noqa: F811
    # A release pins normalization by its tag; pip then records the tag and the commit it found.
    state = cell_1
    url, commit = state.normalization
    state.requires = [text.replace(f"@{commit}", "@v0.11.0") for text in state.requires]
    record = {"vcs": "git", "requested_revision": "v0.11.0", "commit_id": commit}
    state.direct_urls[NORMALIZATION] = json.dumps({"url": url, "vcs_info": record})
    state.start(INSTALL)
    assert state.installs == []


@pytest.mark.parametrize("pinned", [True, False], ids=["pin has .git", "record has .git"])
def test_the_same_repository_with_and_without_dot_git_is_the_same(cell_1, pinned):  # noqa: F811
    state = cell_1
    url, commit = state.normalization
    bare = url.removesuffix(".git")
    assert bare != url
    if pinned:
        state.direct_urls[NORMALIZATION] = git_record(commit, bare)
    else:
        state.requires = [text.replace(url, bare) for text in state.requires]
    state.start(INSTALL)
    assert state.installs == []


@pytest.mark.parametrize("loaded", [True, False], ids=["loaded", "not loaded"])
def test_a_refused_requirement_needs_a_restart_only_when_the_kernel_loaded_it(
    cell_1,  # noqa: F811
    monkeypatch,
    loaded,
):
    state = cell_1
    url, commit = state.normalization
    state.direct_urls[NORMALIZATION] = git_record("3" * 40, url)
    module = SimpleNamespace(__file__=str(state.site / "morphobricks_normalization/__init__.py"))
    if loaded:
        monkeypatch.setitem(sys.modules, "morphobricks_normalization", module)
    with pytest.raises(RuntimeError, match="do not match the release"):
        state.start(INSTALL)
    assert bool(getattr(sys, KERNEL_STATE).get("restart")) is loaded
    state.direct_urls[NORMALIZATION] = git_record(commit, url)  # the printed command was run
    if loaded:
        with pytest.raises(RuntimeError, match=f"old {NORMALIZATION} loaded. Restart the kernel"):
            state.start(INSTALL, fresh=False)
        assert state.namespace["SETUP_RECORD"] == {}
    else:
        state.start(INSTALL, fresh=False)
        assert state.namespace["SETUP_RECORD"]["preprocessing_commit"] == RELEASE_REF


def test_a_package_folder_without_metadata_is_not_installed(cell_1, monkeypatch, capsys):  # noqa: F811
    # An interrupted pip leaves a .dist-info folder without METADATA: version() returns None.
    state = cell_1
    monkeypatch.delitem(sys.modules, "tifffile", raising=False)
    versions = importlib.metadata.version  # the fixture's double
    monkeypatch.setattr(
        importlib.metadata,
        "version",
        lambda name: None if name == "tifffile" and not state.installs else versions(name),
    )
    state.start(INSTALL)
    _installed_target(state)
    assert "tifffile needs >=2023.7.10, it is not installed" in capsys.readouterr().out
    assert state.namespace["SETUP_RECORD"]["preprocessing_commit"] == RELEASE_REF


def test_after_the_repair_what_normalization_requires_is_still_checked(cell_1, monkeypatch):  # noqa: F811
    # The printed command installs no dependency: the rerun finds one normalization cannot use.
    state = cell_1
    monkeypatch.delitem(sys.modules, "pyarrow", raising=False)
    state.versions["pyarrow"] = "17.0.0"
    state.start(INSTALL)
    _installed_target(state)
    assert state.versions["pyarrow"] == "18"


def test_preprocessing_requires_at_least_what_normalization_requires():
    # Cell 1 checks only preprocessing's requirements: they must cover normalization's own.
    own = [Requirement(text) for text in release_requirements(NOTEBOOK.parents[1])]
    declared = {wanted.name: wanted.specifier for wanted in own if wanted.marker is None}
    needed = [Requirement(text) for text in importlib.metadata.requires(NORMALIZATION)]
    core = [wanted for wanted in needed if wanted.marker is None]
    assert {wanted.name for wanted in core} >= {"numpy", "pyarrow"}
    for wanted in core:
        (lowest,) = declared[wanted.name]  # one ">=" each: its floor is the lowest accepted
        assert lowest.operator == ">=" and {spec.operator for spec in wanted.specifier} == {">="}
        assert wanted.specifier.contains(lowest.version), wanted
