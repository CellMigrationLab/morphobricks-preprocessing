"""No test changes the Python environment that runs it (issue #614).

The notebooks' cell 1 installs the released package with this interpreter's pip when the code it
finds is not the release it pins. Run by a test, that replaced the package under test (and its
pinned normalization) in the environment running the suite, and every later test ran the old
release. Two guards keep the environment as it is:

- :func:`install` makes this process refuse to start pip's ``install`` or ``uninstall``: the
  session does it for pytest's process (``conftest.py``), and every notebook a test runs in a
  real kernel runs :data:`KERNEL_GUARD` first (``test_notebook_file._execute``). A refused pip
  raises :class:`PipRefused`, which no notebook cell catches, so the test fails with its name;
- :func:`stub` (in a kernel: :func:`kernel_stub`) replaces each such pip command with a Python
  that does nothing and succeeds, and records the command it replaced: a test runs cell 1's
  install as shipped, sees what it would install, and nothing is installed;
- :func:`snapshot` is the environment's installed distributions, compared before and after.

This file runs in a kernel through ``runpy.run_path`` (:data:`KERNEL_GUARD`): standard library
only, and nothing imported from the tests' folder.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from importlib.metadata import distributions
from pathlib import Path

PIP_COMMANDS = frozenset({"install", "uninstall"})
PIP_PROGRAM = re.compile(r"pip(\d+(\.\d+)*)?(\.exe)?", re.IGNORECASE)
PIP_IN_TEXT = re.compile(r"(^|[\s/\\])pip(\d+(\.\d+)*)?(\.exe)?\s+(.*\s)?(un)?install\b")


class PipRefused(BaseException):
    """A test started pip to install or uninstall: it would change the environment running it.

    A ``BaseException``: the notebooks' cell 1 catches ``OSError`` and
    ``subprocess.CalledProcessError`` around pip, and this must not become its usual message.
    """


def changes_environment(command) -> bool:
    """Return whether ``command`` (``Popen``'s first argument) runs pip install or uninstall."""
    if isinstance(command, str | bytes):
        text = command.decode(errors="replace") if isinstance(command, bytes) else command
        return PIP_IN_TEXT.search(text) is not None
    words = [str(word) for word in command]
    for index, word in enumerate(words):
        if index > 0 and words[index - 1] == "-m" and word == "pip":
            pip_at = index
        elif PIP_PROGRAM.fullmatch(Path(word).name) and index == 0:
            pip_at = index
        else:
            continue
        return any(later in PIP_COMMANDS for later in words[pip_at + 1 :])
    return False


class _NoPipPopen(subprocess.Popen):
    """``subprocess.Popen`` that refuses pip install and uninstall (every ``subprocess`` helper)."""

    def __init__(self, args, *arguments, **options):
        if changes_environment(args):
            raise PipRefused(
                f"A test started pip, which would change the environment running the tests "
                f"(issue #614): {args!r}"
            )
        super().__init__(args, *arguments, **options)


def install() -> None:
    """Make this process's ``subprocess`` refuse pip install and uninstall from now on.

    ``subprocess.run``, ``call``, ``check_call`` and ``check_output`` look ``Popen`` up when they
    run, so all of them are refused; a module that bound ``Popen`` earlier keeps the real one.
    """
    if not issubclass(subprocess.Popen, _NoPipPopen):
        subprocess.Popen = _NoPipPopen


class _StubPipPopen(subprocess.Popen):
    """``subprocess.Popen`` that records pip install and uninstall and runs nothing in their place.

    The command is appended to :attr:`record` (one JSON list per line); a Python that does
    nothing runs instead, so the caller sees pip succeed and the environment is unchanged.
    """

    record: Path

    def __init__(self, args, *arguments, **options):
        if changes_environment(args):
            words = [args] if isinstance(args, str | bytes) else list(args)
            with _StubPipPopen.record.open("a", encoding="utf-8") as file:
                file.write(json.dumps([str(word) for word in words]) + "\n")
            args, options["shell"] = [sys.executable, "-c", "pass"], False
        super().__init__(args, *arguments, **options)


def stub(record: str) -> None:
    """Make this process's ``subprocess`` record pip install and uninstall in ``record`` and run
    nothing in their place (:class:`_StubPipPopen`)."""
    _StubPipPopen.record = Path(record)
    subprocess.Popen = _StubPipPopen


def stubbed_commands(record: Path) -> list[list[str]]:
    """Return the pip commands :func:`stub` recorded in ``record``, in order."""
    if not record.exists():
        return []
    return [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]


def snapshot() -> dict[str, tuple[str, str]]:
    """Return every installed distribution: its version and pip's PEP 610 record (or "")."""
    found = {}
    for dist in distributions():
        name = (dist.metadata["Name"] or "").lower().replace("_", "-")
        record = dist.read_text("direct_url.json") or ""
        try:
            record = json.dumps(json.loads(record), sort_keys=True) if record else ""
        except ValueError:
            pass
        found[f"{name} @ {dist.locate_file('')}"] = (dist.version, record)
    return found


def differences(before: dict, after: dict) -> list[str]:
    """Return what changed between two :func:`snapshot` results, one line per distribution."""
    return [
        f"{name}: {before.get(name, 'not installed')} -> {after.get(name, 'not installed')}"
        for name in sorted(before.keys() | after.keys())
        if before.get(name) != after.get(name)
    ]


KERNEL_GUARD = f"import runpy\nrunpy.run_path({str(Path(__file__).resolve())!r})['install']()\n"
"""A notebook cell that makes the kernel refuse pip install and uninstall (run before the rest)."""


def kernel_stub(record: Path) -> str:
    """Return a notebook cell making the kernel stub pip install and uninstall (:func:`stub`)."""
    here = str(Path(__file__).resolve())
    return f"import runpy\nrunpy.run_path({here!r})['stub']({str(record)!r})\n"
