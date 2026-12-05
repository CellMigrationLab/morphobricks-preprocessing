"""The ADR 0014 gates (``tools/adr0014_gates.py``) catch what they are for, and pass the code."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import adr0014_gates as gates  # noqa: E402


def _call(text: str) -> ast.Call:
    return ast.parse(text).body[0].value


def test_g4_names_the_statistical_primitives():
    for text, said in [
        ("stats.ttest_ind(a, b)", "stats.ttest_ind"),
        ("np.std(x, ddof=1)", "np.std(ddof=...)"),
        ("np.median(np.abs(x - m))", "median of absolute deviations"),
        ("np.log(a / b)", "log of a ratio"),
        ("rng.permutation(x)", "random draw permutation"),
    ]:
        assert gates._primitive(_call(text), ()) == said
    assert gates._primitive(_call("np.mean(x)"), ()) is None


def test_g5_sees_one_body_with_other_names_as_the_same():
    first = ast.parse("def f(a):\n    b = a + 1\n    return b * 2\n").body[0]
    second = ast.parse("def g(x):\n    y = x + 7\n    return y * 9\n").body[0]
    assert gates._shape(first) == gates._shape(second)


def test_g9_refuses_definitions_and_loops_in_a_wrapper():
    tree = ast.parse("def cmd(a):\n    def inner():\n        pass\n    return [x for x in a]\n")
    assert gates._thin_problems(tree.body[0]) == ["defines a function or class", "loops"]


def test_g2_a_baseline_only_shrinks():
    baseline = {"entries": {"G4 a:f: calls x": {"size": 1}, "G4 b:g: calls y": {"size": 1}}}
    found = [{"key": "G4 a:f: calls x", "size": 2}, {"key": "G4 c:h: calls z", "size": 1}]
    problems = gates.baseline_problems(found, baseline)
    assert "new finding: G4 c:h: calls z" in problems
    assert any(p.startswith("grown: G4 a:f") for p in problems)
    assert any("can shrink" in p and "b:g" in p for p in problems)


def test_the_code_passes_its_gates_against_the_baseline():
    assert gates.main([]) == 0
