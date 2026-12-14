"""Cell 1 checks the installed requirements against the release's pins, not their names (#533).

Before #533 cell 1 ran pip only when an import name was missing: an importable ipywidgets 9, a
normalization of another version or commit, or a package without its metadata was used as it
was, while the release declares other versions. Now each requirement the release declares for
the extras cell 1 installs is checked: its version in its range, and a direct reference
(normalization's Git pin) installed from the same URL at the same commit, as pip recorded it.
A mismatch is installed; one pip leaves is refused with the command that replaces it.
"""

import sys

import pytest

from installed_record import NORMALIZATION, git_record
from test_notebook_setup import INSTALL, KERNEL_STATE, RELEASE_REF, checkout_at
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
    assert "Ready: preprocessing 0.10.1" in capsys.readouterr().out


def test_normalization_of_another_version_is_installed_at_the_pin(cell_1, monkeypatch, capsys):  # noqa: F811
    state = cell_1
    monkeypatch.delitem(sys.modules, "morphobricks_normalization", raising=False)  # no restart
    url, commit = state.normalization
    state.versions[NORMALIZATION] = "0.12.0"
    state.direct_urls[NORMALIZATION] = git_record("3" * 40, url)
    state.start(INSTALL)
    _installed_target(state)
    assert NORMALIZATION in capsys.readouterr().out.split("Installing notebook requirements")[1]
    assert state.direct_urls[NORMALIZATION] == git_record(commit, url)


WRONG_SOURCE = {
    "another commit": lambda url: git_record("3" * 40, url),
    "another repository": lambda url: git_record("3" * 40, "https://github.com/someone/fork.git"),
    "no pip record (a local or editable copy)": lambda url: None,
}


@pytest.mark.parametrize("record", WRONG_SOURCE.values(), ids=WRONG_SOURCE)
def test_normalization_of_the_pinned_version_from_another_source_is_refused(cell_1, record):  # noqa: F811
    # pip keeps an installed package of the version it builds: the install changes nothing.
    state = cell_1
    url, commit = state.normalization
    state.direct_urls[NORMALIZATION] = record(url)
    with pytest.raises(RuntimeError, match="do not match the release") as stop:
        state.start(INSTALL)
    _installed_target(state)
    message = str(stop.value)
    assert f"{NORMALIZATION} needs git+{url}@{commit}" in message
    assert f'-m pip install --force-reinstall "{NORMALIZATION} @ git+{url}@{commit}"' in message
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
    getattr(sys, KERNEL_STATE).clear()  # the restart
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
