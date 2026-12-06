#!/usr/bin/env python3
"""Execute every notebook of a brick, top to bottom, in a fresh kernel (MorphoBricks-Spec ADR 0014 G9).

Shared by every brick (ADR 0014 S9), vendored with the gates. G9 requires every notebook to be
executed in CI; this is the one runner, as a command and as a library for a brick's own tests.

Usage, from the brick's root::

    python tools/gates/notebooks.py                 # every notebook of the brick
    python tools/gates/notebooks.py --only notebooks/01_single_image.ipynb

A notebook fails on any error output (except in a cell whose ``raises-exception`` tag the
register allows), on a timeout, when a replacement the register declares no
longer matches its source (a speed-up that silently stopped applying), when it installs or
uninstalls a package (the kernel refuses pip, and the installed distributions are compared before
and after: morphobricks-preprocessing issue #614), when it writes into the checkout, or when a
cell carries nbclient's ``skip-execution`` or ``raises-exception`` tag the register does not
allow. A notebook the brick ships but does not run is listed under ``[[notebooks.excluded]]``
with a ``why``; anything else not run fails (G1). The notebook file is never changed: a copy runs.

How it runs, by default: the working folder is the notebook's own folder (a setup cell that
looks for the checkout from there finds it); ``PYTHONPATH`` starts with the package's source
folder; ``MORPHOBRICKS_NOTEBOOK_WORK`` names a fresh temporary folder for the notebook's outputs.
In ``replace``, ``inject``, ``env`` and ``cwd`` values, ``{root}`` (the checkout), ``{work}`` (that
temporary folder) and ``{notebook_dir}`` are replaced before the run.

The register's ``[notebooks]`` table (``tools/gates_register.toml``)::

    [notebooks]
    timeout = 600                     # seconds per cell
    kernel = "python3"

    [[notebooks.run]]
    path = "notebooks/03_optimize_parameters.ipynb"
    replace = { "N_TRIALS = 25" = "N_TRIALS = 1" }   # each must match at least once
    inject = [{ after = "first", source = "import sys; sys.path.insert(0, '{root}/tests')" },
              { after = "Settings", source = "DATA = '{root}/tests/data'" }]  # "first", a title or an index
    env = { MPLBACKEND = "Agg" }
    allow_tags = []                   # nbclient tags allowed in this notebook (skip-execution, raises-exception)

    [[notebooks.excluded]]
    path = "notebooks/colab_gpu.ipynb"
    why = "needs a GPU; owner decision of ..."

Colab-only code stays behind ``if "google.colab" in sys.modules:`` in the notebook itself, so
the same file runs here. Requires ``nbclient``, ``nbformat`` and ``ipykernel``: without them the
runner fails, it does not skip (G1).
"""

from __future__ import annotations

import argparse
import copy
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

DEFAULT_TIMEOUT = 600
WORK_VARIABLE = "MORPHOBRICKS_NOTEBOOK_WORK"
NBCLIENT_TAGS = ("skip-execution", "raises-exception")
"""Cell tags with which nbclient skips a cell or lets it fail: allowed only where the register says so."""

KERNEL_GUARD = r'''
import re as _re, subprocess as _subprocess
from pathlib import Path as _Path


class PipRefused(BaseException):
    """The notebook started pip install or uninstall: it would change the environment testing it."""


def _changes_environment(command):
    if isinstance(command, (str, bytes)):
        text = command.decode(errors="replace") if isinstance(command, bytes) else command
        return _re.search(r"(^|[\s/\\])pip(\d+(\.\d+)*)?(\.exe)?\s+(.*\s)?(un)?install\b", text) is not None
    words = [str(word) for word in command]
    for index, word in enumerate(words):
        pip = (index > 0 and words[index - 1] == "-m" and word == "pip") or (
            index == 0 and _re.fullmatch(r"pip(\d+(\.\d+)*)?(\.exe)?", _Path(word).name, _re.IGNORECASE))
        if pip:
            return any(later in ("install", "uninstall") for later in words[index + 1:])
    return False


class _NoPipPopen(_subprocess.Popen):
    def __init__(self, args, *arguments, **options):
        if _changes_environment(args):
            raise PipRefused(f"the notebook started pip, which would change the environment testing it: {args!r}")
        super().__init__(args, *arguments, **options)


_subprocess.Popen = _NoPipPopen
del _NoPipPopen
'''
"""The first cell of every run: the kernel refuses pip install and uninstall (from preprocessing's
``tests/no_pip.py``). ``PipRefused`` is a ``BaseException``, so a setup cell's ``except OSError``
cannot turn it into its usual message."""


class NotebookError(Exception):
    """A notebook could not be prepared or did not run cleanly."""


TITLE = re.compile(r"^\s*#\s*@title\b\s*(.*?)\s*$")
"""A Colab form title, ``# @title`` or ``#@title``: a code cell's stable name."""


def _cell_title(source: str) -> str | None:
    """Return a cell's ``# @title`` (without its form arguments), else None."""
    for line in source.splitlines():
        found = TITLE.match(line)
        if found:
            return re.sub(r"\s*\{.*\}\s*$", "", found.group(1))
    return None


def fill(text: str, places: Mapping[str, str]) -> str:
    """Return ``text`` with ``{root}``, ``{work}`` and ``{notebook_dir}`` replaced (no other braces touched)."""
    for name, value in places.items():
        text = text.replace("{" + name + "}", value)
    return text


def prepare(notebook: Any, replace: Mapping[str, str] = {}, inject: Sequence[Mapping[str, Any]] = (),
            allow_tags: Sequence[str] = (), places: Mapping[str, str] = {}) -> Any:
    """Return a copy of a notebook with the replacements applied and the cells injected.

    Every replacement must match at least once, every ``after`` must name one code cell (``"first"``,
    its ``# @title`` or its position among the code cells), and no cell may carry an nbclient tag
    that ``allow_tags`` does not name; otherwise :class:`NotebookError`.
    """
    import nbformat

    prepared = copy.deepcopy(notebook)
    code = [cell for cell in prepared.cells if cell.cell_type == "code"]
    tagged = sorted({tag for cell in code for tag in cell.get("metadata", {}).get("tags", [])
                     if tag in NBCLIENT_TAGS and tag not in allow_tags})
    if tagged:
        raise NotebookError(f"cells tagged {tagged} would be skipped or allowed to fail; allow_tags them "
                            "in the register (with the owner's decision) or remove the tags")
    for old, new in replace.items():
        if not sum(cell.source.count(old) for cell in code):
            raise NotebookError(f"the replacement {old!r} matches nothing: the notebook changed; update the register")
        for cell in code:
            cell.source = cell.source.replace(old, fill(new, places))
    for item in inject:
        after = item["after"]
        added = nbformat.v4.new_code_cell(fill(item["source"], places))
        added.metadata["tags"] = ["injected"]
        if after == "first":
            prepared.cells.insert(0, added)
            continue
        matches = [cell for index, cell in enumerate(code)
                   if (isinstance(after, int) and index == after) or _cell_title(cell.source) == after]
        if len(matches) != 1:
            raise NotebookError(f"inject after {after!r}: {len(matches)} code cells match, not 1")
        prepared.cells.insert(prepared.cells.index(matches[0]) + 1, added)
    return prepared


def installed() -> dict[str, str]:
    """Return every installed distribution with its version and install record (PEP 610)."""
    from importlib.metadata import distributions

    found = {}
    for dist in distributions():
        record = dist.read_text("direct_url.json") or ""
        found[f"{(dist.metadata['Name'] or '').lower()} @ {dist.locate_file('')}"] = f"{dist.version} {record}"
    return found


def checkout_state(root: Path) -> list[str]:
    """Return what ``git status`` reports in ``root`` (every file, ignored ones included), else a listing."""
    done = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--ignored"],
                          capture_output=True, text=True, check=False)
    if done.returncode == 0:
        return sorted(line for line in done.stdout.splitlines() if "__pycache__" not in line)
    return sorted(f"{p.relative_to(root)} {p.stat().st_size} {p.stat().st_mtime_ns}" for p in root.rglob("*")
                  if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts)


def _execute(notebook: Any, folder: Path, timeout: int, kernel: str) -> None:
    """Execute with nbclient: IPC sockets (no port shared between parallel runs), an unlimited receive
    queue, and up to three attempts while only the kernel's output channel is lost (the transport of
    CellPatcher's and preprocessing's notebook tests)."""
    import nbclient
    from jupyter_client.manager import KernelManager

    for attempt in range(3):
        manager = KernelManager(kernel_name=kernel)
        sockets = tempfile.mkdtemp(prefix="nbk-") if os.name == "posix" else None
        if sockets is not None and len(os.path.join(sockets, "k")) < 80:
            manager.transport, manager.ip = "ipc", os.path.join(sockets, "k")
        _unlimited_queue(manager)
        client = nbclient.NotebookClient(notebook, km=manager, timeout=timeout, iopub_timeout=120,
                                         raise_on_iopub_timeout=True, kernel_name=kernel,
                                         resources={"metadata": {"path": str(folder)}})
        try:
            client.execute()
            return
        except (RuntimeError, TimeoutError) as error:
            if "IOPub" not in str(error) or attempt == 2:
                raise
        finally:
            if manager.has_kernel:
                manager.shutdown_kernel(now=True)
            if sockets is not None:
                shutil.rmtree(sockets, ignore_errors=True)


def _unlimited_queue(manager: Any) -> None:
    """Make the kernel client the manager creates read its sockets without a queue limit."""
    import zmq

    make = manager.client

    def client(**options: Any) -> Any:
        made = make(**options)
        made.context.setsockopt(zmq.RCVHWM, 0)
        return made

    manager.client = client


def run_notebook(path: Path, *, root: Path | None = None, source: str = "src", cwd: Path | str | None = None,
                 replace: Mapping[str, str] = {}, inject: Sequence[Mapping[str, Any]] = (),
                 env: Mapping[str, Any] = {}, allow_tags: Sequence[str] = (),
                 timeout: int = DEFAULT_TIMEOUT, kernel: str = "python3") -> Any:
    """Execute a copy of the notebook at ``path``; return it executed, or raise :class:`NotebookError`.

    ``root`` is the checkout (default: the notebook's git top level, else its folder); it gets no
    new or changed file. ``cwd`` defaults to the notebook's folder; its placeholders are filled
    (``"{work}"`` runs the notebook in its temporary folder) and a relative one is read from ``root``.
    """
    try:
        import nbclient
        import nbformat
    except ImportError as error:
        raise NotebookError(f"{error.name} is not installed; G9's notebook execution cannot run, so it fails") from error
    path = Path(path).resolve()
    root = Path(root).resolve() if root else _top_level(path.parent)
    with tempfile.TemporaryDirectory(prefix="notebook_work_") as work:
        places = {"root": str(root), "work": work, "notebook_dir": str(path.parent)}
        guard = {"after": "first", "source": KERNEL_GUARD}
        notebook = prepare(nbformat.read(path, as_version=4), replace, [*inject, guard], allow_tags, places)
        variables = {WORK_VARIABLE: work, **{k: fill(str(v), places) for k, v in env.items()}}
        variables["PYTHONPATH"] = os.pathsep.join(
            p for p in (str(root / source), variables.get("PYTHONPATH", os.environ.get("PYTHONPATH", ""))) if p)
        saved = {key: os.environ.get(key) for key in variables}
        before, files_before = installed(), checkout_state(root)
        os.environ.update(variables)  # the kernel inherits the environment
        try:
            folder = root / fill(str(cwd), places) if cwd else path.parent  # an absolute one stays as is
            _execute(notebook, folder, timeout, kernel)
        except nbclient.exceptions.CellTimeoutError as error:
            raise NotebookError(f"{path.name}: a cell ran longer than {timeout} s") from error
        except nbclient.exceptions.CellExecutionError as error:
            raise NotebookError(f"{path.name}: a cell failed: {str(error).strip().splitlines()[-1]}") from error
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        changed = sorted(set(installed().items()) ^ set(before.items()))
        if changed:
            raise NotebookError(f"{path.name} changed the installed packages: {sorted({name for name, _ in changed})}")
        errors = [line for cell in notebook.cells if "raises-exception" not in cell.get("metadata", {}).get("tags", [])
                  for line in error_outputs(nbformat.v4.new_notebook(cells=[cell]))]
        if errors:
            raise NotebookError(f"{path.name}: error output {errors[:3]}")
        written = sorted(set(checkout_state(root)) ^ set(files_before))
        if written:
            raise NotebookError(f"{path.name} wrote into the checkout (use {WORK_VARIABLE}): {written[:10]}")
    return notebook


def _top_level(folder: Path) -> Path:
    """Return the git top level holding ``folder``, else ``folder``."""
    done = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"], capture_output=True,
                          text=True, check=False)
    return Path(done.stdout.strip()) if done.returncode == 0 else folder


def error_outputs(notebook: Any) -> list[str]:
    """Return the error outputs of an executed notebook (``ename: evalue``)."""
    return [f"{output.get('ename')}: {output.get('evalue')}" for cell in notebook.cells if cell.cell_type == "code"
            for output in cell.get("outputs", []) if output.get("output_type") == "error"]


def brick_notebooks(root: Path, register: Mapping[str, Any]) -> list[str]:
    """Return every notebook of the brick: the register's ``[brick] notebooks`` globs, else every
    ``.ipynb`` git tracks (so a notebook outside ``notebooks/`` is not missed), else every one on disk."""
    patterns = register.get("brick", {}).get("notebooks")
    if patterns is None:
        done = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "*.ipynb"], capture_output=True,
                              check=False)
        if done.returncode == 0:
            return sorted(name for name in done.stdout.decode("utf-8").split("\0") if name)
        patterns = ["**/*.ipynb"]
    return sorted({p.relative_to(root).as_posix() for pattern in patterns for p in root.glob(pattern)
                   if ".ipynb_checkpoints" not in p.parts})


def plan(root: Path, register: Mapping[str, Any]) -> tuple[list[tuple[Path, dict]], list[str]]:
    """Return ``(notebooks to run with their settings, problems)`` from the register (G9, G1)."""
    settings = register.get("notebooks", {})
    found = brick_notebooks(root, register)
    runs = {item["path"]: item for item in settings.get("run", [])}
    excluded = {item["path"]: item for item in settings.get("excluded", [])}
    problems = [f"G9 register: [[notebooks.{kind}]] names {path}, which is not a notebook of the brick"
                for kind, table in (("run", runs), ("excluded", excluded)) for path in table if path not in found]
    problems += [f"G9 register: {path} is excluded from execution without a 'why'"
                 for path, item in excluded.items() if not str(item.get("why", "")).strip()]
    problems += [f"G9 register: {path} allows nbclient tags {item['allow_tags']} without a 'why'"
                 for path, item in runs.items() if item.get("allow_tags") and not str(item.get("why", "")).strip()]
    problems += [f"G9 register: {path} is both run and excluded" for path in set(runs) & set(excluded)]
    return [(root / path, runs.get(path, {})) for path in found if path not in excluded], problems


def main(argv: Sequence[str] | None = None) -> int:
    """Run the brick's notebooks; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--register", default="tools/gates_register.toml")
    parser.add_argument("--only", action="append", default=[], help="run only this notebook (repeatable)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    path = root / args.register
    if not path.is_file():
        print(f"G1: no register at {args.register}; the notebooks cannot be run, so this fails")
        return 1
    register = tomllib.loads(path.read_text(encoding="utf-8"))
    settings, source = register.get("notebooks", {}), register.get("brick", {}).get("source", "src")
    notebooks, problems = plan(root, register)
    if args.only:
        names = {p.relative_to(root).as_posix() for p, _ in notebooks}
        problems += [f"--only {name}: not a notebook to run" for name in args.only if name not in names]
        notebooks = [(p, s) for p, s in notebooks if p.relative_to(root).as_posix() in args.only]
    for notebook, item in notebooks:
        name = notebook.relative_to(root).as_posix()
        try:
            run_notebook(notebook, root=root, source=source, cwd=item.get("cwd"),
                         replace=item.get("replace", {}), inject=item.get("inject", []), env=item.get("env", {}),
                         allow_tags=item.get("allow_tags", []),
                         timeout=int(item.get("timeout", settings.get("timeout", DEFAULT_TIMEOUT))),
                         kernel=settings.get("kernel", "python3"))
            print(f"ran {name}")
        except NotebookError as error:
            problems.append(f"G9 {name}: {error}")
    for problem in problems:
        print(problem)
    print(f"ADR 0014 G9 notebooks: {len(notebooks)} to run, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
