"""Run every local check a pull request must pass: Ruff, the code rules and pytest.

Usage:

- ``python tools/check.py``: everything a pull request must pass; exits non-zero when any
  check fails, after running all of them so one run lists every problem. As in the pull
  request CI, the release-only test (the Cellpose notebook's ``RELEASE_REF`` holds the code
  it runs) skips: the notebooks are pinned in the release pull request (owner, 24 November
  2026);
- ``python tools/check.py --release``: the same with ``MORPHOBRICKS_RELEASE_RUN=1``, as the
  release CI: the release-only test runs, and a missing Git history fails it;
- ``python tools/check.py --rules``: only the code rules against their baseline (CI);
- ``python tools/check.py --update-baseline``: lower the baseline to the current code. It
  never adds or raises an entry: new violations must be fixed.
- ``python tools/check.py --rename OLD=NEW``: re-key the baseline entries of code moved from
  ``OLD`` to ``NEW`` (a file, or a function as ``path name``), for a pull request that only
  moves code; then ``--update-baseline`` drops what the move removed. Nothing is added or
  raised: an entry whose new key already exists keeps the smaller size.

The code rules are the shared ``tools/gates/code_rules.py`` (vendored from MorphoBricks-Spec
with the ADR 0014 gates, pinned in ``tools/gates.PIN``), configured in ``pyproject.toml``
under ``[tool.morphobricks.code-rules]`` (owner, package, layers, baseline file). The ADR 0014
gates (``tools/gates/gates.py``) run after them, with their register
``tools/gates_register.toml`` and baseline ``tools/gates_baseline.json``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "gates"))  # the vendored Spec tools

import gates  # noqa: E402
from code_rules import (  # noqa: E402
    check_source,
    compare_with_baseline,
    duplicate_bodies,
    import_cycles,
    layer_problems,
    missing_private_docstrings,
    noqa_counts,
    read_baseline,
    reserved_name_problems,
    shrunk_baseline,
)

ROOT = Path(__file__).resolve().parents[1]
GATES_PYTHON = (3, 11)
"""The Python the gates' baseline is measured on (their G5 sizes vary with it, Spec #103)."""
RELEASE_SWITCH = "MORPHOBRICKS_RELEASE_RUN"
"""Set to ``1`` for pytest by ``--release`` (``tests/release_run.py``)."""
LINTED = ("src", "tests", "tools")
TESTS = "tests/"
"""Tests are exempt from the annotation and docstring rules (owner decision, 1 November
2026): Ruff ignores ``ANN`` and ``D`` there (``pyproject.toml``), and the private-docstring
rule leaves them out here. Every other rule applies."""


def config() -> dict:
    """Return this repository's code-rules settings from ``pyproject.toml``."""
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return data["tool"]["morphobricks"]["code-rules"]


def _python_files() -> list[Path]:
    """Return the repository's checked Python files.

    The guard fixtures are deliberately bad, ``spec_fixtures`` holds byte-exact copies of Spec
    files (the reference validator among them) and ``tools/gates`` is the vendored Spec copy.
    """
    files = [path for folder in LINTED for path in sorted((ROOT / folder).rglob("*.py"))]
    vendored = ROOT / "tools" / "gates"
    return [
        path
        for path in files
        if not {"guard_fixtures", "spec_fixtures"} & set(path.parts)
        and vendored not in path.parents
    ]


def _module_name(path: Path, package_dir: Path) -> str:
    """Return the dotted module name of a file of the package."""
    parts = path.relative_to(package_dir.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def code_rule_problems() -> tuple[list[str], dict[str, int]]:
    """Return every code-rule violation in the repository and the ``# noqa`` counts."""
    settings = config()
    package_dir = ROOT / settings["package"]
    layers = settings.get("layers", {})
    sources = [
        (str(path.relative_to(ROOT).as_posix()), path.read_text(encoding="utf-8"))
        for path in _python_files()
    ]
    problems = []
    for name, text in sources:
        problems += check_source(text, name)
        if not name.startswith(TESTS):
            problems += missing_private_docstrings(text, name)
        problems += reserved_name_problems(text, name, settings["owner"])
        path = ROOT / name
        if package_dir in path.parents:
            problems += layer_problems(text, name, layers.get(_module_name(path, package_dir)))
    problems += duplicate_bodies(sources)
    problems += import_cycles(package_dir)
    return problems, noqa_counts(sources)


def baseline_problems() -> list[str]:
    """Return what breaks the code-rules baseline (empty when the code matches it)."""
    problems, noqa = code_rule_problems()
    baseline = read_baseline(ROOT / config()["baseline"])
    return compare_with_baseline(problems, noqa, baseline)


def update_baseline() -> Path:
    """Lower the baseline file to the current code, never raising an entry."""
    problems, noqa = code_rule_problems()
    path = ROOT / config()["baseline"]
    lowered = shrunk_baseline(problems, noqa, read_baseline(path))
    path.write_text(json.dumps(lowered, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def rename_baseline(renames: list[str]) -> Path:
    """Re-key baseline entries for moved code, as ``OLD=NEW`` key prefixes."""
    path = ROOT / config()["baseline"]
    baseline = read_baseline(path)
    problems = {}
    for key, size in baseline.get("problems", {}).items():
        for rename in renames:
            old, new = rename.split("=", 1)
            if key.startswith(old):
                key = new + key[len(old) :]
        problems[key] = min(size, problems.get(key, size))
    baseline["problems"] = dict(sorted(problems.items()))
    path.write_text(json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def pytest_environment(argv: list[str]) -> dict[str, str]:
    """Return the environment for pytest: with ``--release``, a release run."""
    environment = dict(os.environ)
    if "--release" in argv:
        environment[RELEASE_SWITCH] = "1"
    return environment


def main(argv: list[str]) -> int:
    """Run the checks and return the process exit code."""
    if "--rename" in argv:
        renames = [argv[i + 1] for i, arg in enumerate(argv) if arg == "--rename"]
        print(f"Baseline re-keyed: {rename_baseline(renames)}")
        return 0
    if "--update-baseline" in argv:
        print(f"Baseline lowered: {update_baseline()}")
        return 0
    failed = False
    if "--rules" not in argv:
        commands = (
            [sys.executable, "-m", "ruff", "check", "."],
            [sys.executable, "-m", "ruff", "format", "--check", "."],
            [sys.executable, "-m", "pytest", "-q"],
        )
        environment = pytest_environment(argv)
        if RELEASE_SWITCH in environment:
            print(f"{RELEASE_SWITCH}={environment[RELEASE_SWITCH]}", flush=True)
        for command in commands:
            print("$", " ".join(command[2:]), flush=True)
            run = subprocess.run(command, cwd=ROOT, env=environment, check=False)
            failed |= run.returncode != 0
    print("$ code rules", flush=True)
    problems = baseline_problems()
    for problem in problems:
        print(problem)
    if sys.version_info[:2] != GATES_PYTHON:
        print(
            f"WARNING: the ADR 0014 gates run on Python {GATES_PYTHON[0]}.{GATES_PYTHON[1]} "
            f"(their G5 sizes depend on the version, Spec issue #103); this is Python "
            f"{sys.version_info[0]}.{sys.version_info[1]}, so G5 may report false problems.",
            file=sys.stderr,
            flush=True,
        )
    print("$ ADR 0014 gates", flush=True)  # the shared tools/gates/gates.py, its own baseline (G2)
    failed |= gates.run(["--root", str(ROOT)]) != 0
    return 1 if failed or problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
