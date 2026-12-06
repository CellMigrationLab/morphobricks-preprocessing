"""The code standards (spec §9): this brick's baseline, layers and Ruff guards.

The shared rules themselves are tested in MorphoBricks-Spec (tools/test_gates_shared.py).

``tests/guard_fixtures`` holds deliberately bad modules; Ruff skips them in normal runs
(``extend-exclude``) and these tests lint them explicitly to prove each rule fires.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARDS = Path(__file__).parent / "guard_fixtures"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "gates"))  # the vendored Spec copy (tools/gates.PIN)

import check  # noqa: E402


def test_the_repository_matches_its_baseline():
    """No new violation, none grown, and the baseline as small as the code allows."""
    assert check.baseline_problems() == []


def test_every_package_module_has_a_layer():
    layers = check.config()["layers"]
    package = ROOT / check.config()["package"]
    modules = {check._module_name(path, package) for path in package.rglob("*.py")}
    assert modules == set(layers)


def ruff_codes(path: Path) -> set[str]:
    result = subprocess.run(
        [
            sys.executable,
            *("-m", "ruff", "check", "--no-cache", "--output-format=concise"),
            # The fixtures live under tests/, whose ignores would hide the rules.
            *("--config", "lint.per-file-ignores = {}", str(path)),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = [line for line in result.stdout.splitlines() if ": " in line]
    return {line.split(": ", 1)[1].split(" ", 1)[0] for line in lines}


@pytest.mark.parametrize(
    ("fixture", "code"),
    [
        ("missing_annotation.py", "ANN001"),
        ("too_complex.py", "C901"),
        ("many_arguments.py", "PLR0913"),
        # A blanket noqa would hide every rule from the noqa ratchet.
        ("blanket_noqa.py", "PGH004"),
        ("missing_annotation.py", "I002"),
    ],
)
def test_ruff_guard_catches(fixture, code):
    assert code in ruff_codes(GUARDS / fixture)
