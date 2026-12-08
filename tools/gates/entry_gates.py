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
  ``equivalence`` helpers (``assert_routes_identical``, or ``route_differences`` asserted empty, never
  an assertion that requires a difference or one whose failure is expected),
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
from collections.abc import Iterable, Mapping, Sequence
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


NEUTRALISERS = frozenset({"raises", "assertRaises", "assertRaisesRegex", "suppress"})
"""G14: a context (or a call, ``pytest.raises(E, f, x)``) that turns a failed assertion into a pass when
it expects an ``AssertionError``; a comparison under it requires a difference."""
CAUGHT = frozenset({"AssertionError", "Exception", "BaseException"})
"""The exception names that catch an ``AssertionError``. A name the gate cannot resolve counts as one."""
STOPS = frozenset({"pytest.skip", "pytest.fail", "pytest.xfail", "pytest.exit"})
"""G14: calls after which the rest of a statement list never runs (each raises)."""
REPORTS = frozenset({"pytest.fail"})
"""G14: a stop that still reports a failure, as a ``raise`` does (``except AssertionError: pytest.fail(...)``)."""
EMPTY_CHECKS = frozenset({"assertFalse"})
EQUAL_CHECKS = frozenset({"assertEqual", "assertListEqual", "assertSequenceEqual"})
CONSUMERS = frozenset({"list", "tuple", "set", "sorted", "next", "any", "all", "sum", "dict"})
"""G14: the builtins that iterate their argument: a generator handed to one runs."""
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
UNKNOWN = object()
COMPARISONS = {ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
               ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
               ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b,
               ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}


def _folded(node: ast.AST) -> object:
    """Return a condition's value when it is built of literals only (``not True``, ``1 == 2``), else UNKNOWN."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        value = _folded(node.operand)
        return UNKNOWN if value is UNKNOWN else not value
    if isinstance(node, ast.BoolOp):
        values = [_folded(v) for v in node.values]
        if UNKNOWN in values:
            return UNKNOWN
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.Compare):
        operands = [_folded(v) for v in [node.left, *node.comparators]]
        if UNKNOWN in operands or not all(type(op) in COMPARISONS for op in node.ops):
            return UNKNOWN
        try:
            return all(COMPARISONS[type(op)](a, b) for op, a, b in zip(node.ops, operands, operands[1:]))
        except TypeError:
            return UNKNOWN
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return UNKNOWN


def _is_generator(function: ast.AST) -> bool:
    """Return whether a function's own body yields (a call then only builds the generator)."""
    stack = list(getattr(function, "body", []))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.Yield, ast.YieldFrom)):
            return True
        if not isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))
    return False


class _Reader:
    """What G14 reads of one route test: the functions, assignments and imports of the nodes G10 follows."""

    def __init__(self, nodes: Sequence[ast.AST], aliases: Mapping[str, str]) -> None:
        self.aliases = aliases
        self.functions = {node.name: node for node in nodes if isinstance(node, FUNCTIONS)}
        self.values: dict[str, list[ast.AST]] = {}
        self.tables: dict[str, ast.AST] = {}
        for node in nodes:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                for name in scan._bound_names(node):
                    self.tables[name] = node
            for inner in ast.walk(node):
                if isinstance(inner, ast.Assign) and len(inner.targets) == 1 and isinstance(inner.targets[0], ast.Name):
                    self.values.setdefault(inner.targets[0].id, []).append(inner.value)
                elif isinstance(inner, ast.AnnAssign) and isinstance(inner.target, ast.Name) and inner.value:
                    self.values.setdefault(inner.target.id, []).append(inner.value)

    def _last(self, node: ast.AST) -> str:
        return scan.dotted(node, self.aliases).rsplit(".", 1)[-1]

    def exceptions(self, node: ast.AST | None, depth: int = 0) -> set[str]:
        """Return the exception names an ``except`` clause or a ``raises`` argument stands for; ``?`` if unknown."""
        if node is None:
            return {"BaseException"}
        if depth > 8:
            return {"?"}
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return set().union(*(self.exceptions(e, depth + 1) for e in node.elts)) if node.elts else set()
        if isinstance(node, ast.Starred):
            return self.exceptions(node.value, depth + 1)
        if isinstance(node, ast.Name) and node.id in self.values:
            return set().union(*(self.exceptions(v, depth + 1) for v in self.values[node.id]))
        if isinstance(node, (ast.Name, ast.Attribute)):
            return {self._last(node)}
        return {"?"}

    def catches(self, nodes: Iterable[ast.AST | None]) -> bool:
        """Return whether these exception expressions catch an ``AssertionError`` (an unknown one does)."""
        return any(self.exceptions(node) & (CAUGHT | {"?"}) for node in nodes)

    def expects_failure(self, node: ast.AST, depth: int = 0) -> bool:
        """Return whether a context or call is ``pytest.raises`` / ``assertRaises`` / ``suppress`` of an
        ``AssertionError``, directly or through a name bound to one (``cm = pytest.raises(...)``)."""
        if isinstance(node, ast.Name) and node.id in self.values and depth < 8:
            return any(self.expects_failure(value, depth + 1) for value in self.values[node.id])
        if not (isinstance(node, ast.Call) and self._last(node.func) in NEUTRALISERS):
            return False
        if self._last(node.func) == "suppress":
            given = [*node.args]
        else:
            given = node.args[:1] + [k.value for k in node.keywords if k.arg in {"expected_exception", "exception"}]
        return self.catches(given) if given else True

    def _call_name(self, statement: ast.stmt) -> str | None:
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
            return scan.dotted(statement.value.func, self.aliases)
        return None

    def stops(self, statement: ast.stmt) -> bool:
        """Return whether nothing after this statement in its list runs (a jump, a raise, ``pytest.skip``)."""
        return (isinstance(statement, (ast.Return, ast.Raise, ast.Break, ast.Continue))
                or self._call_name(statement) in STOPS)

    def ends(self, statements: list[ast.stmt]) -> str:
        """Return how a statement list ends at its own level: ``raise`` (a failure goes on), ``jump`` or ``on``."""
        for statement in statements:
            if isinstance(statement, ast.Raise) or self._call_name(statement) in REPORTS:
                return "raise"
            if self.stops(statement):
                return "jump"
        return "on"

    def live(self, root: ast.AST) -> list[ast.AST]:
        """Return the nodes of a function that run with their failures reported.

        Not followed: a statement after a ``return``, ``raise``, ``break``, ``continue`` or ``pytest.skip``
        / ``fail`` / ``xfail`` / ``exit`` of its list; the body under an expected or swallowed
        ``AssertionError`` (``with pytest.raises`` or ``suppress``, by name too; an ``except`` that catches
        it and does not raise again; a ``finally`` that returns, breaks or continues); the arguments of
        ``pytest.raises(E, f, ...)``; a branch a literal condition excludes (``if not True``, ``1 == 2``);
        a lambda; a nested function or class (:func:`compares` follows one that runs).
        """
        found: list[ast.AST] = []

        def swallowing(statements: list[ast.stmt]) -> bool:
            stack = list(statements)
            while stack:
                node = stack.pop()
                if isinstance(node, (ast.Return, ast.Break, ast.Continue)):
                    return True
                if not isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
                    stack.extend(ast.iter_child_nodes(node))
            return False

        def block(statements: list[ast.stmt]) -> None:
            for statement in statements:
                visit(statement)
                if self.stops(statement):
                    return

        def visit(node: ast.AST) -> None:
            found.append(node)
            if isinstance(node, ast.Lambda) or (node is not root and isinstance(node, (*FUNCTIONS, ast.ClassDef))):
                return
            if isinstance(node, (ast.With, ast.AsyncWith)):
                for item in node.items:
                    visit(item.context_expr)
                if not any(self.expects_failure(item.context_expr) for item in node.items):
                    block(node.body)
                return
            if isinstance(node, ast.Try) or type(node).__name__ == "TryStar":
                swallowed = any(self.catches([h.type]) and self.ends(h.body) != "raise" for h in node.handlers)
                if not swallowed and not swallowing(node.finalbody):
                    block(node.body)
                for handler in node.handlers:
                    block(handler.body)
                block(node.orelse)
                block(node.finalbody)
                return
            if isinstance(node, (ast.If, ast.While, ast.IfExp)):
                value = _folded(node.test)
                if value is not UNKNOWN:
                    taken = node.body if value else node.orelse
                    block(taken) if isinstance(taken, list) else visit(taken)
                    return
            if isinstance(node, ast.Call) and self.expects_failure(node):
                visit(node.func)
                return
            for _, value in ast.iter_fields(node):
                if isinstance(value, list) and value and all(isinstance(v, ast.stmt) for v in value):
                    block(value)
                elif isinstance(value, list):
                    for item in value:
                        if isinstance(item, ast.AST):
                            visit(item)
                elif isinstance(value, ast.AST):
                    visit(value)

        block(getattr(root, "body", [root]))
        return found

    def runs(self, found: list[ast.AST], name: str, generator: bool) -> bool:
        """Return whether live code runs the function ``name``: calls it or hands it to a call; a generator
        only when the call is iterated (``for``, ``yield from``, ``list(...)`` and the like)."""
        for node in found:
            if not isinstance(node, ast.Call) or generator or self.expects_failure(node):
                continue  # ``pytest.raises(AssertionError, f, x)`` runs ``f`` expecting it to fail
            if isinstance(node.func, ast.Name) and node.func.id == name:
                return True
            if any(isinstance(a, ast.Name) and a.id == name for a in [*node.args, *(k.value for k in node.keywords)]):
                return True
        if not generator:
            return False
        made = {id(n) for n in found if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name}
        for node in found:
            if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)) and id(node.iter) in made:
                return True
            if isinstance(node, (ast.YieldFrom, ast.Await)) and id(node.value) in made:
                return True
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in CONSUMERS
                    and any(id(a) in made for a in node.args)):
                return True
        return False

    def differences(self, node: ast.AST, named: set[str]) -> bool:
        """Return whether a node is a ``route_differences(...)`` result: the call, or a name bound once to it."""
        return ((isinstance(node, ast.Call) and _is(node.func, self.aliases, DIFFERENCES))
                or (isinstance(node, ast.Name) and node.id in named))

    def no_difference(self, test: ast.AST, named: set[str]) -> bool:
        """Return whether an ``assert``'s test is true exactly when the differences are empty.

        ``not D``, ``D == []`` (either side), ``len(D) == 0`` (either side); ``D`` the call or a name bound
        once to it. ``assert D`` requires a difference; ``D is not None`` or ``... or True`` asserts nothing.
        """
        def counted(node: ast.AST) -> bool:
            return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"
                    and len(node.args) == 1 and not node.keywords and self.differences(node.args[0], named))

        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            return self.differences(test.operand, named)
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
            for one, other in ((test.left, test.comparators[0]), (test.comparators[0], test.left)):
                if self.differences(one, named) and isinstance(other, ast.List) and not other.elts:
                    return True
                if counted(one) and isinstance(other, ast.Constant) and type(other.value) is int and other.value == 0:
                    return True
        return False

    def unittest_no_difference(self, call: ast.Call, named: set[str]) -> bool:
        """Return whether a call is ``self.assertFalse(D)`` or ``self.assertEqual(D, [])`` (either order)."""
        if not isinstance(call.func, ast.Attribute) or call.keywords:
            return False
        if call.func.attr in EMPTY_CHECKS and len(call.args) >= 1:
            return self.differences(call.args[0], named)
        if call.func.attr in EQUAL_CHECKS and len(call.args) >= 2:
            first, second = call.args[:2]
            return any(self.differences(one, named) and isinstance(other, ast.List) and not other.elts
                       for one, other in ((first, second), (second, first)))
        return False

    def compares_in(self, function: ast.AST, nodes: list[ast.AST]) -> bool:
        """Return whether a function's live nodes assert that the routes agree."""
        stores: dict[str, int] = {}
        for node in ast.walk(function):
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                stores[node.id] = stores.get(node.id, 0) + 1
        named = set()
        for inner in ast.walk(function):
            if isinstance(inner, ast.Assign) and len(inner.targets) == 1:
                target, value = inner.targets[0], inner.value
            elif isinstance(inner, ast.AnnAssign) and inner.value is not None:
                target, value = inner.target, inner.value
            else:
                continue
            if isinstance(target, ast.Name) and stores.get(target.id) == 1 and self.differences(value, set()):
                named.add(target.id)
        asserted = {id(n) for inner in nodes if isinstance(inner, ast.Assert) for n in ast.walk(inner.test)}
        for inner in nodes:
            if isinstance(inner, ast.Call) and _is(inner.func, self.aliases, COMPARE) and id(inner) not in asserted:
                return True
            if isinstance(inner, ast.Assert) and self.no_difference(inner.test, named):
                return True
            if isinstance(inner, ast.Call) and self.unittest_no_difference(inner, named):
                return True
        return False


def compares(nodes: Sequence[ast.AST], aliases: Mapping[str, str]) -> bool:
    """Return whether a route test asserts that the routes agree, through the shared helpers.

    ``assert_routes_identical(...)`` asserts itself; ``route_differences(...)`` counts only when asserted
    empty (``assert not D``, ``assert D == []``, ``assert len(D) == 0``, ``self.assertFalse(D)``,
    ``self.assertEqual(D, [])``; ``D`` the call or a name bound once to it). Only the code :meth:`_Reader.live`
    reads counts: from the test and its fixtures of the file, then each helper or nested function that
    code runs (calls, or hands to a call; a generator only when iterated) (Spec issue 109). A static
    check: it does not prove the routes had the same input; README lists what it cannot see.
    """
    reader = _Reader(nodes, aliases)
    roots = [f for name, f in reader.functions.items() if name.startswith("test")] or list(reader.functions.values())
    todo = list(roots)
    for root in roots:
        todo += [reader.functions[a.arg] for a in root.args.args if a.arg in reader.functions]  # fixtures
    seen: set[int] = set()
    while todo:
        function = todo.pop()
        if id(function) in seen:
            continue
        seen.add(id(function))
        found = reader.live(function)
        followed: set[int] = set()
        grew = True
        while grew:  # a nested function runs with the function when its live code runs it
            grew = False
            nested = {n.name: n for n in found if isinstance(n, FUNCTIONS) and n is not function and id(n) not in followed}
            for name, inner in nested.items():
                if reader.runs(found, name, _is_generator(inner)):
                    followed.add(id(inner))
                    found += reader.live(inner)
                    grew = True
        if reader.compares_in(function, found):
            return True
        for name, helper in reader.functions.items():
            if id(helper) not in seen and reader.runs(found, name, _is_generator(helper)):
                todo.append(helper)
        for node in found:  # ``ROUTES = {"cli": _cli}``: the helpers a table the live code reads lists
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in reader.tables:
                todo += [reader.functions[n.id] for n in ast.walk(reader.tables[node.id])
                         if isinstance(n, ast.Name) and n.id in reader.functions]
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
