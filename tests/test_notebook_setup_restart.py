"""Cell 1 keeps refusing, until the kernel restarts, once pip changed code it had loaded (#532).

pip replacing a package the kernel already imported changes the files, not the module in
memory. Cell 1 then stops and asks for a restart; run again without one, pip's record already
names the release and the module's path is unchanged, so before #532 the cell said "Ready" while
the old code ran. The restart it asked for is kept for the kernel's life (``KERNEL_STATE``), and
the copy cell 1 loaded is bound to its commit and files, not to its path alone.
"""

import importlib
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from installed_record import git_record
from test_notebook_setup import (
    INSTALL,
    KERNEL_STATE,
    OTHER_COMMIT,
    RELEASE_REF,
    REPOSITORY,
    RUN,
    checkout_at,
    run_cell_with_override,
)
from test_notebook_setup import setup_environment as cell_1  # noqa: F401

MAIN = "de3f7a476da8a3dc49c81b20935a9a1a4831a435"
PACKAGE = "morphobricks_preprocessing"


def _restart(monkeypatch):
    """Do what a kernel restart does to cell 1's view: nothing loaded, nothing remembered."""
    monkeypatch.delitem(sys.modules, PACKAGE, raising=False)
    getattr(sys, KERNEL_STATE).clear()


def _imports_into_sys_modules(monkeypatch, module_file):
    """Make the fixture's import of the package load (once) a module from ``module_file``."""
    imported = importlib.import_module  # the fixture's double

    def load(name):
        found = imported(name)
        if name != PACKAGE:
            return found
        if PACKAGE not in sys.modules:
            loaded = SimpleNamespace(__file__=str(module_file))
            monkeypatch.setitem(sys.modules, PACKAGE, loaded)  # undone after the test (#802)
        return sys.modules[PACKAGE]

    monkeypatch.setattr(importlib, "import_module", load)


def test_a_rerun_after_a_restart_refusal_refuses_until_the_kernel_restarts(cell_1, monkeypatch):  # noqa: F811
    state = cell_1
    state.direct_url = git_record(MAIN, REPOSITORY)  # another commit of the same version
    old = SimpleNamespace(__file__=str(state.site / PACKAGE / "__init__.py"))
    monkeypatch.setitem(sys.modules, PACKAGE, old)  # loaded before cell 1 ran
    with pytest.raises(RuntimeError, match="already has another copy loaded. Restart the kernel"):
        state.start(INSTALL)
    assert len(state.installs) == 2  # pip replaced the files; the old module stays loaded

    # Run again without a restart: pip's record names the release, the path is the same.
    for _ in range(2):
        with pytest.raises(RuntimeError, match="Restart the kernel") as stop:
            state.start(INSTALL, fresh=False)
        assert "already has another copy loaded" in str(stop.value)
        assert "\n" not in str(stop.value)
    assert len(state.installs) == 2 and state.imports == []
    assert state.namespace["SETUP_RECORD"] == {}
    with pytest.raises(RuntimeError, match=r"run cell 1 \(Install MorphoBricks preprocessing\)"):
        state.start(RUN, fresh=False)  # cell 3 refuses too: cell 1 recorded nothing
    assert state.apps == []

    _restart(monkeypatch)
    state.start(INSTALL)
    assert len(state.installs) == 2  # nothing more to install
    assert state.namespace["SETUP_RECORD"]["preprocessing_commit"] == RELEASE_REF


def test_the_restart_is_kept_when_pip_fails_after_changing_loaded_code(cell_1, monkeypatch):  # noqa: F811
    # pip stopped part-way (or failed) after replacing the loaded copy: the kernel's code is
    # unknown, and a rerun must not take pip's record for what runs.
    state = cell_1
    state.direct_url = git_record(MAIN, REPOSITORY)
    monkeypatch.setitem(sys.modules, PACKAGE, SimpleNamespace(__file__="/site/x/__init__.py"))
    install = subprocess.run  # the fixture's double

    def replace_then_fail(command, *, check):
        install(command, check=check)
        if "--force-reinstall" not in command:
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", replace_then_fail)
    with pytest.raises(RuntimeError, match="could not install its requirements"):
        state.start(INSTALL)
    monkeypatch.setattr(subprocess, "run", install)
    with pytest.raises(RuntimeError, match="Restart the kernel"):
        state.start(INSTALL, fresh=False)
    _restart(monkeypatch)
    state.start(INSTALL)
    assert state.namespace["SETUP_RECORD"]["preprocessing_commit"] == RELEASE_REF


def test_a_copy_cell_1_loaded_is_refused_once_pip_replaced_it_in_place(cell_1, monkeypatch):  # noqa: F811
    # The copy cell 1 loaded and checked, then replaced at the same path (pip run by hand in
    # another cell): its files changed, and the kernel still runs the old ones.
    state = cell_1
    module_file = state.site / PACKAGE / "__init__.py"
    module_file.parent.mkdir(parents=True)
    module_file.write_text("RELEASE = 1\n", encoding="utf-8")
    _imports_into_sys_modules(monkeypatch, module_file)
    monkeypatch.delitem(sys.modules, PACKAGE, raising=False)
    state.start(INSTALL)
    state.start(INSTALL, fresh=False)  # nothing changed: accepted again
    assert "restart" not in getattr(sys, KERNEL_STATE)

    module_file.write_text("RELEASE = 'replaced'\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="changed after this kernel loaded it"):
        state.start(INSTALL, fresh=False)
    assert state.namespace["SETUP_RECORD"] == {}
    with pytest.raises(RuntimeError, match="Restart the kernel"):
        state.start(INSTALL, fresh=False)  # and stays refused
    assert state.installs == []
    _restart(monkeypatch)
    state.start(INSTALL)
    assert state.namespace["SETUP_RECORD"]["preprocessing_commit"] == RELEASE_REF


def _loaded_checkout(state, tmp_path, monkeypatch):
    """Load a local checkout with the override (another commit) and return its module file."""
    checkout = checkout_at(tmp_path / "checkout")
    monkeypatch.chdir(checkout)
    state.git.commit, state.git.dirty = OTHER_COMMIT, True
    module_file = checkout / "src" / PACKAGE / "__init__.py"
    _imports_into_sys_modules(monkeypatch, module_file)
    run_cell_with_override(state)
    run_cell_with_override(state)  # unchanged: accepted again
    return module_file


def test_an_edited_checkout_at_the_same_path_is_refused_until_a_restart(
    cell_1,  # noqa: F811
    tmp_path,
    monkeypatch,
):
    state = cell_1
    module_file = _loaded_checkout(state, tmp_path, monkeypatch)
    module_file.write_text("x = 'edited after the kernel loaded it'\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="changed after this kernel loaded it"):
        run_cell_with_override(state)
    with pytest.raises(RuntimeError, match="Restart the kernel"):
        run_cell_with_override(state)
    _restart(monkeypatch)
    assert run_cell_with_override(state)["SETUP_RECORD"]["checkout_commit"] == OTHER_COMMIT


def test_a_checkout_moved_to_another_commit_is_refused_until_a_restart(
    cell_1,  # noqa: F811
    tmp_path,
    monkeypatch,
):
    state = cell_1
    module_file = _loaded_checkout(state, tmp_path, monkeypatch)
    state.git.commit = "4" * 40  # checked out another commit: same path, same file times
    stat = module_file.stat()
    os.utime(module_file, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    with pytest.raises(RuntimeError, match="changed after this kernel loaded it"):
        run_cell_with_override(state)


def test_a_new_bytecode_cache_is_not_a_change(cell_1, tmp_path, monkeypatch):  # noqa: F811
    # Cell 3 imports further modules, and Python writes their bytecode next to them.
    state = cell_1
    module_file = _loaded_checkout(state, tmp_path, monkeypatch)
    cache = module_file.parent / "__pycache__"
    cache.mkdir()
    (cache / "notebook_ui.cpython-311.pyc").write_bytes(b"\0")
    assert run_cell_with_override(state)["SETUP_RECORD"]["checkout_commit"] == OTHER_COMMIT


@pytest.mark.parametrize("installed", ["nothing", "an older release"])
def test_every_loaded_package_pip_changes_needs_a_restart(cell_1, monkeypatch, installed):  # noqa: F811
    # What the release requires is not known before pip installs it: no preprocessing, or an
    # older one that did not require scipy. pip upgraded scipy under the kernel that had it.
    state = cell_1
    release = list(state.requires)
    state.requires = []
    if installed == "nothing":
        del state.versions["morphobricks-preprocessing"]
        state.direct_url = None
    else:
        state.versions["morphobricks-preprocessing"] = "0.3.4"
        state.direct_url = git_record(MAIN, REPOSITORY)
    monkeypatch.setitem(sys.modules, "scipy", SimpleNamespace(__version__="1.10.0"))
    state.versions["scipy"] = "1.10.0"
    install = subprocess.run  # the fixture's double

    def install_release(command, *, check):
        state.requires = release
        install(command, check=check)

    monkeypatch.setattr(subprocess, "run", install_release)
    with pytest.raises(RuntimeError, match="pip changed scipy while this kernel had") as stop:
        state.start(INSTALL)
    assert "Restart the kernel" in str(stop.value)
    assert state.versions["scipy"] == "1.13"
    with pytest.raises(RuntimeError, match="Restart the kernel"):
        state.start(INSTALL, fresh=False)
    assert state.namespace["SETUP_RECORD"] == {}


def test_a_package_loaded_under_another_module_name_is_watched(cell_1, monkeypatch):  # noqa: F811
    state = cell_1
    state.available.remove("matplotlib")
    state.versions["pillow"] = "8.0"
    state.modules["pillow"] = "PIL"
    monkeypatch.setitem(sys.modules, "PIL", SimpleNamespace())
    install = subprocess.run  # the fixture's double

    def upgrade_pillow(command, *, check):
        install(command, check=check)
        state.versions["pillow"] = "11.0"

    monkeypatch.setattr(subprocess, "run", upgrade_pillow)
    with pytest.raises(RuntimeError, match="pip changed pillow while this kernel had"):
        state.start(INSTALL)


@pytest.mark.parametrize("name", ["ipywidgets", "scipy", "morphobricks_normalization"])
def test_a_loaded_version_other_than_the_installed_one_needs_a_restart(cell_1, monkeypatch, name):  # noqa: F811
    # pip run by hand in another cell, after the kernel loaded the package.
    state = cell_1
    old = SimpleNamespace(__version__="0.1", __file__=str(state.site / name / "__init__.py"))
    monkeypatch.setitem(sys.modules, name, old)
    with pytest.raises(RuntimeError, match="Restart the kernel") as stop:
        state.start(INSTALL)
    assert f"{name.replace('_', '-')} 0.1" in str(stop.value)
    assert state.installs == [] and state.namespace["SETUP_RECORD"] == {}


def test_normalization_loaded_from_outside_the_install_is_refused(cell_1, monkeypatch, tmp_path):  # noqa: F811
    state = cell_1
    local = tmp_path / "src/morphobricks_normalization/__init__.py"
    module = SimpleNamespace(__version__="0.12.1", __file__=str(local))
    monkeypatch.setitem(sys.modules, "morphobricks_normalization", module)
    with pytest.raises(RuntimeError, match="imports morphobricks-normalization from") as stop:
        state.start(INSTALL)
    assert str(local) in str(stop.value)
    assert state.namespace["SETUP_RECORD"] == {}


def test_saving_another_file_of_the_checkout_is_not_a_change(cell_1, tmp_path, monkeypatch):  # noqa: F811
    # JupyterLab saves the open notebook: the tree has changes, the loaded package has none.
    state = cell_1
    monkeypatch.chdir(checkout_at(tmp_path / "checkout"))
    _imports_into_sys_modules(monkeypatch, tmp_path / "checkout/src" / PACKAGE / "__init__.py")
    run_cell_with_override(state)
    state.git.dirty = True
    record = run_cell_with_override(state)["SETUP_RECORD"]
    assert record["checkout_has_uncommitted_changes"] is True


@pytest.mark.parametrize(
    ("loaded", "installed"),
    [("7.7.1", "7.7.1+computecanada"), ("8.1.0-dev1", "8.1.0.dev1"), ("8.1.0.DEV1", "8.1.0.dev1")],
)
def test_a_loaded_version_spelled_differently_is_the_installed_one(
    cell_1,  # noqa: F811
    monkeypatch,
    loaded,
    installed,
):
    # Issue #696: compared as text, these asked for a restart that never helps (a cluster's
    # local label, a development build's spelling) when the kernel preloads the package.
    state = cell_1
    state.versions["ipywidgets"] = installed
    module = SimpleNamespace(__version__=loaded, __file__=str(state.site / "ipywidgets/x.py"))
    monkeypatch.setitem(sys.modules, "ipywidgets", module)
    state.start(INSTALL)
    assert state.namespace["SETUP_RECORD"] != {}


@pytest.mark.parametrize("loaded", ["7.7.1+other", "7.7.2", "not a version", "7.7.1, patched"])
def test_a_loaded_version_that_is_another_still_needs_a_restart(cell_1, monkeypatch, loaded):  # noqa: F811
    # A local label the module states is compared; a __version__ that is not a version is
    # compared as text and gives the same one-line message.
    state = cell_1
    state.versions["ipywidgets"] = "7.7.1+computecanada"
    module = SimpleNamespace(__version__=loaded, __file__=str(state.site / "ipywidgets/x.py"))
    monkeypatch.setitem(sys.modules, "ipywidgets", module)
    with pytest.raises(RuntimeError, match="Restart the kernel") as stop:
        state.start(INSTALL)
    assert f"ipywidgets {loaded} (installed: 7.7.1+computecanada)" in str(stop.value)
    assert "\n" not in str(stop.value)
