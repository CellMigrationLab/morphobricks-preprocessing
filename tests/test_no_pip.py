"""No test changes the environment that runs it (issue #614).

The notebook tests ran cell 1 in a real kernel, and cell 1 pip-installed the released package
(and its pinned normalization) into the environment running the suite. These tests check the
guards of ``no_pip``: pip refused in the tests' process and in every test kernel, and the
installed distributions the same after the notebook tests as before them.
"""

import subprocess
import sys

import pytest

import no_pip
from test_notebook_file import (
    INSTALL,
    RUN,
    _errors,
    _execute,
    _kernel_modules,
    _kernel_notebook,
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
