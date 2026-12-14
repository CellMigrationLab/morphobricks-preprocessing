"""No test changes the environment that runs it (issue #614).

The notebook tests ran cell 1 in a real kernel, and cell 1 pip-installed the released package
(and its pinned normalization) into the environment running the suite. These tests check the
guards of ``no_pip``: pip refused in the tests' process and in every test kernel, and the
installed distributions the same after the notebook tests as before them.
"""

import json
import subprocess
import sys
from importlib.metadata import distribution

import pytest

import no_pip
from installed_record import forced_then_installed
from notebook_pin import install_setting
from test_notebook_file import (
    INSTALL,
    NOTEBOOK,
    RUN,
    _errors,
    _execute,
    _kernel_modules,
    _kernel_notebook,
    _setting,
    _text,
)


@pytest.mark.parametrize(
    "command",
    [
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "x"],
        [sys.executable, "-m", "pip", "install", "--force-reinstall", "--no-deps", "x"],
        [sys.executable, "-m", "pip", "uninstall", "-y", "x"],
        ["pip", "install", "x"],
        ["/usr/bin/pip3.13", "install", "-e", ".[notebook]"],
        "pip install x",
        "python -m pip install x",
    ],
)
def test_pip_install_and_uninstall_change_the_environment(command):
    assert no_pip.changes_environment(command)


@pytest.mark.parametrize(
    "command",
    [
        ["git", "-C", ".", "rev-parse", "HEAD"],
        [sys.executable, "-m", "pip", "list"],
        [sys.executable, "-m", "pytest", "install"],
        [sys.executable, "-c", "print('pip install')"],
        "git status --porcelain",
    ],
)
def test_other_commands_are_left_alone(command):
    assert not no_pip.changes_environment(command)


def test_the_tests_process_refuses_pip_install():
    # The session's guard (conftest.py): every subprocess helper goes through Popen.
    command = [sys.executable, "-m", "pip", "install", "morphobricks-not-a-package"]
    for helper in (subprocess.run, subprocess.check_call, subprocess.check_output):
        with pytest.raises(no_pip.PipRefused, match="issue #614"):
            helper(command)
    assert subprocess.check_output([sys.executable, "-c", "print(1)"], text=True) == "1\n"


def test_a_test_kernel_refuses_pip_install():
    nbformat = _kernel_modules()
    cell = nbformat.v4.new_code_cell(
        "import subprocess, sys\n"
        "subprocess.run([sys.executable, '-m', 'pip', 'install', 'morphobricks-not-a-package'])\n"
    )
    notebook = nbformat.v4.new_notebook(cells=[cell])
    before = no_pip.snapshot()
    _execute(notebook, allow_errors=True)

    (error,) = _errors(cell)
    assert error.ename == "PipRefused"
    assert notebook.cells == [cell]  # the guard cell is taken out again
    assert no_pip.differences(before, no_pip.snapshot()) == []


@pytest.mark.parametrize("override", [True, False])
def test_cell_1_in_a_kernel_leaves_the_environment_as_it_was(override):
    # The two runs of cell 1 that installed the release before #614: loading this checkout
    # (then running the app) and refusing it as shipped. Neither installs anything now.
    nbformat = _kernel_modules()
    roles = (INSTALL, RUN) if override else (INSTALL,)
    notebook, cells = _kernel_notebook(nbformat, roles=roles, override=override)
    before = no_pip.snapshot()
    _execute(notebook, allow_errors=not override)

    assert no_pip.differences(before, no_pip.snapshot()) == []
    install = cells[0]
    assert "Installing notebook requirements" not in _text(install)
    if override:
        assert not [error for cell in cells for error in _errors(cell)]
        assert "Ready: preprocessing" in _text(install)
    else:
        (error,) = _errors(install)
        assert error.ename == "CellStop"
        assert "is not the release this notebook pins" in error.evalue


def _pip_freeze():
    return subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True)


def _installed_preprocessing():
    """Return pip's record of the preprocessing this environment has installed (PEP 610)."""
    record = distribution("morphobricks-preprocessing").read_text("direct_url.json")
    return json.loads(record or "{}")


def test_cell_1_as_shipped_with_this_checkout_ahead_of_its_pin_installs_nothing(tmp_path):
    # #614: the checkout's version ahead of the notebook's (between releases) made cell 1
    # install the release into the environment running the tests. Cell 1 runs as shipped here,
    # but for its version, set behind the checkout's; its pip commands are recorded and replaced
    # by a Python that does nothing, so the cell's own logic runs to its end.
    nbformat = _kernel_modules()
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    install = next(cell for cell in notebook.cells if cell.cell_type == "code")
    shipped = f'current_version = "{install_setting(install.source, "current_version")}"'
    assert install.source.count(shipped) == 1
    install.source = install.source.replace(shipped, 'current_version = "0.0.0"')
    notebook.cells = [install]
    record = tmp_path / "pip.jsonl"
    before, freeze = no_pip.snapshot(), _pip_freeze()
    _execute(notebook, allow_errors=True, pip_guard=no_pip.kernel_stub(record))

    assert _pip_freeze() == freeze
    assert no_pip.differences(before, no_pip.snapshot()) == []
    commands, errors = no_pip.stubbed_commands(record), _errors(install)
    installed = _installed_preprocessing()
    if installed.get("dir_info", {}).get("editable"):  # the checkout: refused, never replaced
        assert commands == []
        assert "is not the release this notebook pins" in errors[0].evalue
    elif installed.get("vcs_info", {}).get("commit_id") == _setting("RELEASE_REF"):
        assert commands == [] and errors == []
    else:  # another commit: cell 1 installs the release, which the stub left out
        ref, repository = _setting("RELEASE_REF"), _setting("REPOSITORY")
        target = f"morphobricks-preprocessing[notebook] @ git+{repository}@{ref}"
        forced_then_installed(commands, target)
        assert "Installing notebook requirements" in _text(install)
        (error,) = errors
        assert error.ename == "CellStop"
        assert "pip kept another MorphoBricks preprocessing" in error.evalue
