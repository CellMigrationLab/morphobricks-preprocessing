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
            sys.modules[PACKAGE] = SimpleNamespace(__file__=str(module_file))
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
