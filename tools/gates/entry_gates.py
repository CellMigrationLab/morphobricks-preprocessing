"""Gates G11-G14 (ADR 0014 amendment S10, accepted by the owner on 6 December 2026).

Shared by every brick (ADR 0014 S9) and vendored with the other gates; ``gates.all_findings`` adds
their findings, which a brick baselines like any other (G2).

- G11 :func:`default_findings`: an ``entry_settings.json`` ``default`` only from the Spec's closed
  list (ADR 0007 RE5/E5), with its ``spec`` citation, name, type and value (``spec_defaults.toml``).
- G12 :func:`shared_key_findings`: a shared setting a brick declares has the type, identity flag,
  ``required`` and (no) default the Spec gives it (``shared_keys.toml``), and is declared in
  ``[common]`` (ADR 0013, accepted 6 December 2026).
- G13 :func:`refusal_code_findings`: every ``ENTRY_*`` / ``RUN_FOLDER_*`` code written in the package
  or the register is one the accepted ADRs define (``refusal_codes.toml``); a superseded code is named.
- G14 :func:`comparison_findings`: each route row has a test that compares through the shared
  ``equivalence`` helpers (``assert_routes_identical``, or ``route_differences`` asserted empty),
  and every output a ``Volatile(files=...)`` leaves out is in the register with a ``why``.

What these static checks cannot prove (S10): that a route test fed the routes the same input, that
the entry applies only the declared defaults at run time, or a code built at run time
(``f"ENTRY_{x}"``). Functional tests remain the evidence for those.

Standard library only, Python 3.11 or newer.
"""

from __future__ import annotations

import ast
import json
import re
import tomllib
from collections.abc import Iterable, Mapping
from pathlib import Path

import scan
from scan import Finding, Unit

HERE = Path(__file__).resolve().parent
CODE = re.compile(r"^(ENTRY|RUN_FOLDER)_[A-Z0-9_]*[A-Z0-9]$")
"""A string that is, as a whole, a refusal code of the namespaces G13 covers."""
COMPARE = "equivalence.assert_routes_identical"
DIFFERENCES = "equivalence.route_differences"


def _data(name: str) -> dict:
    """Return one of the gates' Spec data files."""
    return tomllib.loads((HERE / name).read_text(encoding="utf-8"))


def entry_declarations(root: Path, units: Iterable[Unit], source: str) -> dict[str, dict]:
    """Return each ``entry_settings.json`` of the package, by its path relative to the brick."""
    found = {}
    for path in sorted((root / source).rglob("entry_settings.json")):
        found[path.relative_to(root).as_posix()] = json.loads(path.read_text(encoding="utf-8"))
    return found


# --- G11 -----------------------------------------------------------------------------------


def default_findings(declarations: Mapping[str, Mapping[str, Mapping]]) -> list[Finding]:
    """G11: return each declared default that is not a closed-list row with its citation, name, type and value."""
    rows = _data("spec_defaults.toml")["defaults"]
    findings = []
    for file, settings in sorted(declarations.items()):
        for key, field in sorted(settings.items()):
            if not isinstance(field, Mapping) or "default" not in field:
                continue
            name, problems = key.rsplit(".", 1)[-1], []
            row = rows.get(name)
            if row is None:
                problems.append(f"{name} is not in the Spec's closed list of defaults")
            elif row.get("scope") == "notebook_only":
                problems.append(f"{name} has a default only in the notebook card ({row['source']})")
            else:
                if field.get("type") != row["type"]:
                    problems.append(f"type {field.get('type')!r} is not the closed list's {row['type']!r}")
                if field["default"] != row["value"] or type(field["default"]) is not type(row["value"]):
                    problems.append(f"default {field['default']!r} is not the closed list's {row['value']!r}")
            if not str(field.get("spec", "")).strip():
                problems.append("the default has no spec citation")
            findings += [Finding("G11", file, key, "default", 1, f"{file}: {key}: {problem}") for problem in problems[:1]]
    return findings


# --- G12 -----------------------------------------------------------------------------------


def shared_key_findings(declarations: Mapping[str, Mapping[str, Mapping]]) -> list[Finding]:
    """G12: return each shared setting declared outside ``[common]``, or against the Spec's constraints."""
    keys = _data("shared_keys.toml")["keys"]
    findings = []
    for file, settings in sorted(declarations.items()):
        for key, field in sorted(settings.items()):
            name = key.rsplit(".", 1)[-1]
            rule = keys.get(name)
            if rule is None or not isinstance(field, Mapping):
                continue
            if key != f"common.{name}":
                findings.append(Finding("G12", file, key, "section", 1,
                                        f"{file}: {key}: a shared setting goes in [common], as common.{name} (ADR 0013)"))
            if field.get("type") != rule["type"]:
                findings.append(Finding("G12", file, key, "type", 1,
                                        f"{file}: {key}: type {field.get('type')!r}, the Spec's is {rule['type']!r}"))
            if "affects_values" in rule and field.get("affects_values", True) != rule["affects_values"]:
                findings.append(Finding("G12", file, key, "affects_values", 1,
                                        f"{file}: {key}: affects_values must be {rule['affects_values']} ({rule['source']})"))
            if "required" in rule and field.get("required") != rule["required"]:
                findings.append(Finding("G12", file, key, "required", 1,
                                        f"{file}: {key}: required must be {rule['required']!r} ({rule['source']})"))
            if rule.get("default") is False and "default" in field:
                findings.append(Finding("G12", file, key, "default", 1,
                                        f"{file}: {key}: has no default ({rule['source']})"))
    return findings


# --- G13 -----------------------------------------------------------------------------------


def refusal_code_findings(units: Iterable[Unit], register: Mapping, register_name: str) -> list[Finding]:
    """G13: return the codes the package or the register writes that no accepted ADR defines.

    A code is a string constant that is, as a whole, ``ENTRY_...`` or ``RUN_FOLDER_...``; a
    docstring or a message that mentions one is not, nor a name the module binds or imports (``__all__``). A
    code built at run time is not seen.
    """
    catalogue = _data("refusal_codes.toml")
    codes, superseded = catalogue["codes"], catalogue["superseded"]

    def problem(code: str) -> str | None:
        if code in codes:
            return None
        if code in superseded:
            return f"superseded code {code} (now {superseded[code]})"
        return f"unknown code {code}"

    findings: dict[str, Finding] = {}
    for unit in units:
        names = {name for node in ast.walk(unit.tree) for name in scan._bound_names(node)}
        names |= {node.name for node in ast.walk(unit.tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        names |= {(alias.asname or alias.name).split(".")[0] for node in ast.walk(unit.tree)
                  if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}
        for node in ast.walk(unit.tree):  # a module's own name in ``__all__`` is a name, not a code
            if (isinstance(node, ast.Constant) and isinstance(node.value, str) and CODE.match(node.value)
                    and node.value not in names):
                what = problem(node.value)
                if what:
                    key = f"{unit.name}::{what}"
                    found = findings.get(key)
                    findings[key] = Finding("G13", unit.name, "<codes>", what, (found.size if found else 0) + 1,
                                            f"{unit.name}: {what}: not in the Spec's catalogue (tools/gates/refusal_codes.toml)")
    for refusal in register.get("refusals", []):
        what = problem(refusal["code"]) if CODE.match(refusal["code"]) else None
        if what:
            findings[f"{register_name}::{what}"] = Finding("G13", register_name, "<refusals>", what, 1,
                                                           f"{register_name}: [[refusals]] {what}")
    return sorted(findings.values(), key=lambda finding: finding.key)


# --- G14 -----------------------------------------------------------------------------------


def _is(node: ast.AST, aliases: Mapping[str, str], name: str) -> bool:
    """Return whether a call target is ``name`` (a shared helper), read through the imports."""
    called = scan.dotted(node, aliases)
    return called == name or called.endswith("." + name)


def compares(nodes: Iterable[ast.AST], aliases: Mapping[str, str]) -> bool:
    """Return whether these nodes compare routes through the shared helpers, the result never discarded.

    ``assert_routes_identical(...)`` asserts itself; ``route_differences(...)`` counts only inside an
    ``assert`` (``assert not route_differences(...)``, ``assert route_differences(...) == []``).
    """
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Call) and _is(inner.func, aliases, COMPARE):
                return True
            if isinstance(inner, ast.Assert) and any(isinstance(n, ast.Call) and _is(n.func, aliases, DIFFERENCES)
                                                     for n in ast.walk(inner.test)):
                return True
    return False


def excluded_outputs(nodes: Iterable[ast.AST], aliases: Mapping[str, str]) -> tuple[set[str], bool]:
    """Return ``(patterns, readable)``: the ``Volatile(files=...)`` patterns these nodes give, and
    whether every one is a literal (a computed pattern cannot be checked against the register)."""
    patterns, readable = set(), True
    for node in nodes:
        for call in ast.walk(node):
            if not (isinstance(call, ast.Call) and _is(call.func, aliases, "equivalence.Volatile")):
                continue
            given = [k.value for k in call.keywords if k.arg == "files"] + call.args[2:3]
            for value in given:
                if isinstance(value, (ast.List, ast.Tuple, ast.Set)) and all(
                        isinstance(e, ast.Constant) and isinstance(e.value, str) for e in value.elts):
                    patterns |= {e.value for e in value.elts}
                else:
                    readable = False
    return patterns, readable


def comparison_findings(rows: Iterable[Mapping], register: Mapping, register_name: str,
                        reached: Mapping[str, tuple[list[ast.AST], Mapping[str, str]]]) -> list[Finding]:
    """G14: return each route row no test of which compares, and each output left out without a ``why``.

    ``reached`` maps a test key to the nodes it runs (itself, the helpers, fixtures and tables of
    its file G10 follows) and its file's imports.
    """
    declared = {entry["pattern"]: entry for entry in register.get("excluded_outputs", [])}
    findings = []
    for row in rows:
        tests = [reached[test] for test in row.get("tests", []) if test in reached]
        if not any(compares(nodes, aliases) for nodes, aliases in tests):
            findings.append(Finding("G14", register_name, "<routes>", f"route {row['name']} not compared", 1,
                                    f"{row['name']}: no test of the row compares the routes through equivalence"))
        for nodes, aliases in tests:
            patterns, readable = excluded_outputs(nodes, aliases)
            if not readable:
                findings.append(Finding("G14", register_name, "<routes>", f"route {row['name']} exclusion unreadable", 1,
                                        f"{row['name']}: a Volatile(files=...) pattern is computed; give it literally"))
            for pattern in sorted(patterns):
                if not str(declared.get(pattern, {}).get("why", "")).strip():
                    findings.append(Finding("G14", register_name, "<routes>", f"route {row['name']} excludes {pattern}", 1,
                                            f"{row['name']}: leaves {pattern!r} out of the comparison without an "
                                            "[[excluded_outputs]] row and its why"))
    return findings
