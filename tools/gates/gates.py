#!/usr/bin/env python3
"""Run the MorphoBricks-Spec ADR 0014 gates (S7, G1-G15) on a brick.

Shared by every brick (ADR 0014 S9): vendored byte for byte into each brick's ``tools/gates/`` by
the Spec's ``tools/vendor_gates.py``. Never edit a brick's copy; fix the Spec and re-pin.

Usage, from the brick's root::

    python tools/gates/gates.py                             # every gate against the baseline
    python tools/gates/gates.py --check-against origin/main # also G2: no baseline entry new or grown
    python tools/gates/gates.py --test-report report.xml    # also G1: the gate tests ran and passed
    python tools/gates/gates.py --lower-baseline            # lower entries to the code; never add one
    python tools/gates/gates.py --write-baseline --reason "owner decision of ..."  # regeneration

What the brick keeps (everything else is this shared tool):

- ``tools/gates_register.toml``: the register (G3) and the gates' configuration; see
  ``tools/gates/README.md`` for its format;
- ``tools/gates_baseline.json``: the known exceptions, each with its file, function, size and a
  one-line reason (G2), shrink only;
- ``[tool.morphobricks.code-rules.layers]`` in ``pyproject.toml``: each module's layer (G8);
- the route-equivalence tests the register names (S6, G10).

G1: every gate runs; a gate that cannot run (a missing file, an unreadable register, a source that
does not parse, a threshold weaker than the ADR's, an unknown base branch) fails, it never skips.
Exit codes: 0 no problem, 1 a problem, 2 usage error.

Standard library only, Python 3.11 or newer.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import re
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ElementTree
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # ``python -I`` does not add the script's folder

import notebooks  # noqa: E402
import cross_brick  # noqa: E402
import entry_gates  # noqa: E402
import scan  # noqa: E402
from scan import Finding, Limits, Unit  # noqa: E402

DEFAULT_REGISTER = "tools/gates_register.toml"
DEFAULT_BASELINE = "tools/gates_baseline.json"
BASELINE_SCHEMA = 1
S2_CASES = ("random", "constant", "missing", "tied")
"""G7: the inputs ADR 0014 S2 names (random data and the constant, missing and tied edge cases), as
``fast_variants.check_fast_variant`` names its cases."""
SHARED_CHECK = "fast_variants.check_fast_variant"
"""G7: the one check a fast-variant test is recognised by (ADR 0014 S9, helper 2)."""
OWNER_DECISION = re.compile(r"^Owner-decision:\s*(\S.*)$", re.MULTILINE)
"""G2: the commit trailer that records the owner's decision to raise a baseline or loosen the register."""
DECISION_SUBJECT = re.compile(r"`([^`]+)`")
"""G2: what an ``Owner-decision:`` trailer admits: each subject it quotes in backticks (L36). A trailer
that quotes none (the free text of earlier trailers) is printed but admits nothing."""
CELL_MAGICS_IN_PYTHON = frozenset({"time", "timeit", "capture", "prun"})
"""Cell magics whose body is Python (read by the gates); any other ``%%`` cell (bash, writefile) is not."""


class GateError(Exception):
    """A gate cannot run (G1: it fails, it never skips)."""


@dataclass
class Brick:
    """A brick as the gates see it: its root, register, configuration and parsed sources."""

    root: Path
    register_name: str
    register: dict
    package: str
    baseline: Path
    other_baselines: list[str]
    limits: Limits
    units: list[Unit] = field(default_factory=list)
    cells: list[Unit] = field(default_factory=list)
    tests: list[Unit] = field(default_factory=list)
    others: list[Unit] = field(default_factory=list)
    """The brick's other Python files (test helpers, tools), which G15 alone reads."""
    problems: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def relative(self, path: Path) -> str:
        """Return ``path`` relative to the brick's root, in POSIX form."""
        return path.relative_to(self.root).as_posix()


# --- reading the brick -------------------------------------------------------------------


def load(root: Path, register_path: str = DEFAULT_REGISTER) -> Brick:
    """Read the brick's register and sources; raise :class:`GateError` when that is impossible."""
    path = root / register_path
    if not path.is_file():
        raise GateError(f"G1: no register at {register_path}; the gates cannot run, so they fail")
    try:
        register = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise GateError(f"G1: {register_path} is not valid TOML: {error}") from error
    config = register.get("brick", {})
    if "package" not in config:
        raise GateError(f"G1: {register_path} has no [brick] package")
    limits = Limits(**register.get("limits", {}))
    weaker = limits.weaker_than_adr()
    if weaker:
        raise GateError("G1: a brick may tighten a gate, never loosen it: " + "; ".join(weaker))
    brick = Brick(root, register_path, register, config["package"], root / config.get("baseline", DEFAULT_BASELINE),
                  list(config.get("other_baselines", [])), limits)
    source = root / config.get("source", "src") / brick.package
    if not source.is_dir():
        raise GateError(f"G1: the package folder {brick.relative(source)} does not exist")
    excluded = list(config.get("exclude", []))  # fixtures the gates must not read (tests/data/bad_syntax.py)

    def kept(file: Path) -> bool:
        return not any(fnmatch.fnmatchcase(brick.relative(file), pattern) for pattern in excluded)

    for file in sorted(filter(kept, source.rglob("*.py"))):
        parts = file.relative_to(source.parent).with_suffix("").parts
        is_package = parts[-1] == "__init__"
        module = ".".join(parts[:-1] if is_package else parts)
        _parse(brick, brick.units, brick.relative(file), file.read_text(encoding="utf-8"), module, is_package)
    for name in notebooks.brick_notebooks(root, register):  # [brick] notebooks, else every notebook git tracks
        _read_notebook(brick, root / name)
    for pattern in config.get("tests", ["tests/**/test_*.py"]):
        for test in sorted(filter(kept, root.glob(pattern))):
            _parse(brick, brick.tests, brick.relative(test), test.read_text(encoding="utf-8"))
    read = {unit.name for unit in [*brick.units, *brick.tests]}
    for name in cross_brick.other_sources(root, read, excluded):
        _parse(brick, brick.others, name, (root / name).read_text(encoding="utf-8"))
    return brick


def _parse(brick: Brick, into: list[Unit], name: str, text: str, module: str | None = None,
           is_package: bool = False) -> None:
    """Parse one source into ``into``; a source that does not parse is a problem (G1)."""
    try:
        into.append(Unit(name, text, module, is_package))
    except SyntaxError as error:
        brick.problems.append(f"G1: {name} does not parse ({error.msg}, line {error.lineno}); the gates cannot read it")


def _magic_as_pass(line: str) -> str:
    """Return a line magic or shell line (``%pip``, ``!git``) as ``pass`` at its indentation, else the line.

    A ``pass`` keeps a block whose only statement is a magic (``if colab:`` then ``!git clone``)
    Python, and keeps every line number.
    """
    body = line.lstrip()
    return line[: len(line) - len(body)] + "pass" if body.startswith(("%", "!")) else line


def _read_notebook(brick: Brick, path: Path) -> None:
    """Add every code cell, named ``<notebook>#<title>`` (else ``code cell <n>``).

    IPython line magics and shell lines are read as ``pass`` (:func:`_magic_as_pass`); a cell magic whose body is not Python
    (``%%bash``, ``%%writefile``) is not read. Two cells with one title get one key each (the
    second ``<title> (2)``) and a G9 finding: the title is the cell's name in the baseline.
    """
    name = brick.relative(path)
    try:
        cells = [cell for cell in json.loads(path.read_text(encoding="utf-8"))["cells"] if cell["cell_type"] == "code"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        brick.problems.append(f"G1: {name} is not a readable notebook ({error})")
        return
    seen: dict[str, int] = {}
    for index, cell in enumerate(cells):
        source = "".join(cell["source"]) if isinstance(cell["source"], list) else cell["source"]
        title = notebooks._cell_title(source) or f"code cell {index}"
        seen[title] = seen.get(title, 0) + 1
        if seen[title] > 1:
            brick.findings.append(Finding("G9", name, f"#{title}", "title not unique", 1,
                                          f"{name}: two cells are titled {title!r}; a title names one cell"))
            title = f"{title} ({seen[title]})"
        first = source.lstrip().split("\n", 1)[0]
        if first.startswith("%%") and first[2:].split(" ")[0].strip() not in CELL_MAGICS_IN_PYTHON:
            source = ""
        code = "\n".join(_magic_as_pass(line) for line in source.splitlines())
        _parse(brick, brick.cells, f"{name}#{title}", code + "\n")


def layers(brick: Brick) -> dict[str, str]:
    """Return each module's layer: ``pyproject.toml``'s, with the register's wrappers and the root as API."""
    pyproject = brick.root / "pyproject.toml"
    if not pyproject.is_file():
        raise GateError("G1: no pyproject.toml; G8 cannot read the layers")
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    declared = dict(data.get("tool", {}).get("morphobricks", {}).get("code-rules", {}).get("layers", {}))
    if not declared:
        raise GateError("G1: pyproject.toml declares no [tool.morphobricks.code-rules.layers]; G8 cannot run")
    declared = {(name if name == brick.package or name.startswith(brick.package + ".")
                 else f"{brick.package}.{name}"): layer
                for name, layer in declared.items()}
    wrappers = brick.register.get("wrappers", {})
    wrapper_layers = set(wrappers.get("layers", []))
    for module, layer in list(declared.items()):
        if layer in wrapper_layers:
            declared[module] = "wrapper"
    for module in wrappers.get("modules", []):
        declared[module] = "wrapper"
    declared[brick.package] = "api"
    return declared


# --- G3: the register --------------------------------------------------------------------


def _defined(units: Sequence[Unit], module: str, name: str, callable_only: bool = False) -> ast.AST | None:
    """Return the top-level definition or assignment of ``name`` in ``module``, else None.

    With ``callable_only`` (a math entry), an assignment counts only when it can be a function (a
    name, an attribute or a call: ``cohens_d = _d``), never a literal or a display (audit F07).
    """
    for unit in units:
        if unit.module != module:
            continue
        for node in unit.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
                return node
            targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and any(
                    isinstance(t, ast.Name) and t.id == name for t in targets):
                if callable_only and not isinstance(node.value, (ast.Name, ast.Attribute, ast.Call)):
                    continue
                return node
    return None


def register_problems(brick: Brick) -> list[str]:
    """G3: return the register's entries their home module does not define (or not with the value).

    An entry whose home is outside the package (``scipy``, ``torch``, another brick) is a reference
    the brick calls or tests against, and is not checked here. These problems are never baselined.
    """
    problems = []
    modules = {unit.module for unit in brick.units}
    for entry in brick.register.get("math", []):
        for item in [entry, *entry.get("fast_variants", [])]:
            if item["home"].split(".")[0] != brick.package:
                continue
            if _defined(brick.units, item["home"], item["name"], callable_only=True) is None:
                problems.append(f"G3 register: {item['home']} defines no {item['name']}")
    for constant in brick.register.get("constants", []):
        node = _defined(brick.units, constant["home"], constant["name"])
        value = getattr(node, "value", None)
        assigned, registered = scan.literal_number(value), scan.registered_number(constant["value"])
        if node is None or not scan.same_number(assigned, registered):
            other_type = assigned is not None and assigned == registered  # 2 and 2.0: G6 compares the type too
            problems.append(f"G3 register: {constant['home']} does not assign {constant['name']} = {constant['value']}"
                            + (f" (it assigns {assigned!r}: an int and a float are different values)" if other_type
                               else ""))
        if constant.get("scan_value", True) is False and not str(constant.get("why", "")).strip():
            problems.append(f"G3 register: {constant['name']} turns its literal scan off without a 'why'")
    for module in brick.register.get("primitives", {}).get("homes", {}):
        if module not in modules:
            problems.append(f"G3 register: the primitives' home {module} is not a module of the package")
    for module in brick.register.get("wrappers", {}).get("modules", []):
        if module not in modules:
            problems.append(f"G3 register: the wrapper {module} is not a module of the package")
    return problems


# --- G7: fast variants -------------------------------------------------------------------


def _test_functions(tests: Sequence[Unit]) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """Return every test function, keyed ``<file>::<name>`` (methods of test classes as ``<Class>::<name>``)."""
    found = {}
    for unit in tests:
        for node in unit.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                found[f"{unit.name}::{node.name}"] = node
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                for inner in node.body:
                    if isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef)) and inner.name.startswith("test"):
                        found[f"{unit.name}::{node.name}::{inner.name}"] = inner
    return found


SET_UPS = frozenset({"setUp", "asyncSetUp", "setUpClass", "setup_method", "setup_class"})


def _class_context(unit: Unit, key: str) -> list[ast.AST]:
    """G14: for a test method, its class's attribute assignments (as a class without methods) and its set-up
    methods, where a context such as ``self.cm = pytest.raises(...)`` is bound (Spec issue 112)."""
    parts = key.split("::")
    if len(parts) != 3:
        return []
    for node in unit.tree.body:
        if isinstance(node, ast.ClassDef) and node.name == parts[1]:
            body = [s for s in node.body if isinstance(s, (ast.Assign, ast.AnnAssign))]
            shell = ast.ClassDef(name=node.name, bases=[], keywords=[], body=body or [ast.Pass()],
                                 decorator_list=[])
            return [shell, *(s for s in node.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))
                             and s.name in SET_UPS)]
    return []


def _test_units(tests: Sequence[Unit]) -> dict[str, Unit]:
    """Return each test file by its name."""
    return {unit.name: unit for unit in tests}


def _argument(call: ast.Call, position: int, keyword: str) -> ast.AST | None:
    """Return a call's argument by position, else by keyword, else None."""
    if len(call.args) > position:
        return call.args[position]
    return next((k.value for k in call.keywords if k.arg == keyword), None)


def _cases_of(call: ast.Call) -> set[str]:
    """Return the S2 cases a shared check runs: all without ``cases=``, the literal ones listed, else none."""
    given = next((k.value for k in call.keywords if k.arg == "cases"), None)
    if given is None:
        return set(S2_CASES)
    if isinstance(given, (ast.List, ast.Tuple, ast.Set)) and all(
            isinstance(e, ast.Constant) and isinstance(e.value, str) for e in given.elts):
        return {e.value for e in given.elts} & set(S2_CASES)
    return set()  # cases computed at run time: none can be read, so none is counted


def shared_checks(test: ast.AST, aliases: Mapping[str, str], entry: Mapping, variant: Mapping) -> set[str]:
    """G7: return the S2 cases a test runs through the shared check on this canonical function and fast variant.

    A call counts only when it is ``fast_variants.check_fast_variant`` (read through the test's
    imports: a local function of that name is not it, audit F20) and its ``canonical`` and ``fast``
    arguments name the registered functions (audit F18, F20). Naming the functions or the cases,
    without the shared check, is not a test of them (audit F19).
    """
    found: set[str] = set()
    for node in ast.walk(test):
        if not isinstance(node, ast.Call):
            continue
        called = scan.dotted(node.func, aliases)
        if called != SHARED_CHECK and not called.endswith("." + SHARED_CHECK):  # tools.gates.fast_variants...
            continue
        canonical, fast = _argument(node, 0, "canonical"), _argument(node, 1, "fast")
        names = [scan.dotted(arg, aliases).rsplit(".", 1)[-1] if arg is not None else "" for arg in (canonical, fast)]
        if names == [entry["name"], variant["name"]]:
            found |= _cases_of(node)
    return found


def variant_tests(brick: Brick) -> list[tuple[dict, dict, dict[str, set[str]]]]:
    """Return ``(canonical entry, fast variant, {test key: cases it runs})`` for the tests that run the shared check (G7)."""
    functions, units = _test_functions(brick.tests), _test_units(brick.tests)
    result = []
    for entry in brick.register.get("math", []):
        for variant in entry.get("fast_variants", []):
            tests = {}
            for key, node in functions.items():
                cases = shared_checks(node, scan.import_aliases(units[key.split("::")[0]]), entry, variant)
                if cases:
                    tests[key] = cases
            result.append((entry, variant, tests))
    return result


def fast_variant_findings(brick: Brick) -> list[Finding]:
    """G7: return each fast variant whose S2 cases no test runs through the shared check on both functions.

    The cases may be split between tests (``cases=[...]`` in each); the finding's size is the
    number of S2 cases (random, constant, missing, tied) no test runs.
    """
    findings = []
    for entry, variant, tests in variant_tests(brick):
        missing = [case for case in S2_CASES if not any(case in cases for cases in tests.values())]
        if missing:
            what = f"{variant['home']}.{variant['name']} ~ {entry['home']}.{entry['name']}"
            findings.append(Finding("G7", brick.register_name, "<fast variants>", what, len(missing),
                                    f"{what}: no shared check_fast_variant on {missing}"))
    return findings


# --- G10: routes -------------------------------------------------------------------------


def documented_routes(brick: Brick) -> set[str]:
    """Return the routes the brick ships: its console scripts, entry points and notebooks."""
    data = tomllib.loads((brick.root / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    routes = {f"script:{name}" for name in data.get("scripts", {})}
    for group, entries in data.get("entry-points", {}).items():
        routes |= {f"entry-point:{group}:{name}" for name in entries}
    return routes | {f"notebook:{cell.name.split('#')[0]}" for cell in brick.cells}


def _package_name(node: ast.AST, aliases: Mapping[str, str], package: str) -> str | None:
    """Return the name a callable expression stands for when it can be the brick's, else None.

    A bare name not imported from outside the package (``run``, not ``subprocess.run`` imported
    as ``run``), or an attribute of the package (``pkg.cli.main``); never an attribute of another
    object (``subprocess.run``).
    """
    if isinstance(node, ast.Name) and aliases.get(node.id, package).split(".")[0] == package:
        return node.id
    if isinstance(node, ast.Attribute) and scan.dotted(node.value, aliases).split(".")[0] == package:
        return node.attr
    return None


def _runnable(node: ast.AST, aliases: Mapping[str, str]) -> list[ast.AST]:
    """Return the nodes of a test or helper that can run: a function's code less what cannot run (a branch a
    literal condition excludes, a statement after a ``return``/``raise``/``pytest.skip``, the body of a loop
    over a literal empty collection, an operand ``False and`` skips; :meth:`entry_gates._Reader.live`
    without ``reported``). Lambdas and nested functions count, as before; so do the decorators
    (``@pytest.mark.parametrize("code", ["E_X"])``) and argument defaults. Any other node: all of it."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        signature = [n for part in [*node.decorator_list, node.args] for n in ast.walk(part)]
        return signature + entry_gates._Reader([node], aliases).live(node, reported=False)
    return list(ast.walk(node))


def _called_names(nodes: Iterable[ast.AST], aliases: Mapping[str, str], package: str) -> set[str]:
    """Return the callables a test calls, or hands to a call (``cli_refusal(main, argv)``), in these nodes.

    A name only referenced (``assert main and run``) is not called (audit F29).
    """
    names = set()
    for call in nodes:
        if isinstance(call, ast.Call):
            for part in [call.func, *call.args, *(k.value for k in call.keywords)]:
                name = _package_name(part, aliases, package)
                if name:
                    names.add(name)
    return names


def _module_tables(unit: Unit, names: set[str]) -> list[ast.AST]:
    """Return the module-level assignments a test reads: a parametrize table, a dispatch table of routes."""
    return [node for node in unit.tree.body
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and scan._bound_names(node) & names]


def _reach(test: ast.AST, unit: Unit, package: str) -> tuple[set[str], set[str], list[ast.AST], list[ast.AST]]:
    """Return ``(callables called, strings written, nodes run, code that can run)`` by a test and the helpers
    of its file it calls, at any depth.

    Helpers are the file's module-level functions; one calling another is followed (audit F30). Only code
    that can run counts (:func:`_runnable`): ``if False: main([...])`` runs nothing (ChatGPT cc B2).
    """
    aliases = scan.import_aliases(unit)
    helpers = {node.name: node for node in unit.tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
               and not node.name.startswith("test")}
    fixtures = {arg.arg for arg in test.args.args} if isinstance(test, (ast.FunctionDef, ast.AsyncFunctionDef)) else set()
    seen = fixtures & set(helpers)  # a fixture of the same file is part of the test
    todo, called, strings, nodes, runnable = [test, *(helpers[name] for name in seen)], set(), set(), [], []
    while todo:
        node = todo.pop()
        nodes.append(node)
        live = _runnable(node, aliases)
        runnable += live
        found = _called_names(live, aliases, package)
        called |= found
        names = {n.id for n in live if isinstance(n, ast.Name)}
        strings |= {n.value for n in live if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        for table in _module_tables(unit, names):  # ``ROUTES = {"cli": _cli}`` then ``route(root)``
            nodes.append(table)
            runnable += list(ast.walk(table))
            strings |= {n.value for n in ast.walk(table) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
            listed = {_package_name(n, aliases, package) for n in ast.walk(table) if isinstance(n, (ast.Name, ast.Attribute))}
            found |= listed - {None}
            called |= listed - {None}
        for name in found & set(helpers) - seen:
            seen.add(name)
            todo.append(helpers[name])
    return called, strings, nodes, runnable


def _names_code(strings: Iterable[str], code: str) -> bool:
    """Return whether a string names the refusal code as a whole word (``match="ENTRY_X: ..."`` too)."""
    pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(code)}(?![A-Za-z0-9_])")
    return any(pattern.search(text) for text in strings)


def _shipped_target(data: Mapping, ships: str) -> str | None:
    """Return the callable a ``script:`` or ``entry-point:`` route's ``pyproject.toml`` line names, else None.

    ``toy = "toy.cli:main"`` gives ``main``; ``"toy.flow:Provider.run"`` gives ``run``.
    """
    kind, _, rest = ships.partition(":")
    if kind == "script":
        target = data.get("scripts", {}).get(rest)
    elif kind == "entry-point":
        group, _, name = rest.rpartition(":")
        target = data.get("entry-points", {}).get(group, {}).get(name)
    else:
        return None
    attribute = str(target or "").partition(":")[2].split("[")[0].strip()
    return attribute.rsplit(".", 1)[-1] or None


def route_drivers(brick: Brick) -> dict[str, tuple[set[str], str | None, set[tuple[str, ...]]]]:
    """Return, for each route a row or a refusal names, ``(callables that run it, notebook file, commands)``.

    Only that route's own metadata (Spec issue 109): its ``[route_callables]`` entry, its row's
    ``callables``, the callable its ``pyproject.toml`` script or entry point names, for a notebook
    its file, and for a script the command lines that start it in a subprocess: ``("toy",)`` or
    ``("-m", "toy.cli")`` (the script's module, or a package with ``__main__``). Another route's
    callable never runs it: a Python-only test does not run the CLI.
    """
    modules = {unit.module for unit in brick.units}
    project = tomllib.loads((brick.root / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    callables = brick.register.get("route_callables", {})
    rows = {route["name"]: route for route in brick.register.get("routes", [])}
    names = set(callables) | set(rows) | {name for refusal in brick.register.get("refusals", [])
                                          for name in refusal.get("applies_to", [])}
    drivers = {}
    for name in names:
        row = rows.get(name, {})
        ships = str(row.get("ships", ""))
        found = set(row.get("callables", [])) | ({callables[name]} if name in callables else set())
        target = _shipped_target(project, ships)
        found |= {target} if target else set()
        commands: set[tuple[str, ...]] = set()
        if ships.startswith("script:"):
            script = ships.partition(":")[2]
            module = str(project.get("scripts", {}).get(script, "")).partition(":")[0].strip()
            mains = {m.rpartition(".")[0] for m in modules if m.endswith(".__main__")}
            commands = {(script,)} | {("-m", m) for m in {module} | {p for p in mains if module.startswith(p + ".")}
                                      if m}
        drivers[name] = (found, Path(ships.partition(":")[2]).name if ships.startswith("notebook:") else None,
                         commands)
    return drivers


SUBPROCESS = frozenset({"subprocess.run", "subprocess.call", "subprocess.check_call", "subprocess.check_output",
                        "subprocess.Popen"})
"""G10: the calls that start a command line; a script route is run when one starts the script."""


INTERPRETER_FLAGS = frozenset({"-I", "-E", "-s", "-S", "-u", "-B", "-b", "-bb", "-O", "-OO", "-q", "-P", "-d", "-v"})
"""G10: the Python interpreter options that may come before ``-m module`` (each takes no value)."""
INTERPRETER_VALUED = frozenset({"-W", "-X"})
"""G10: the interpreter options followed by a value (``-X dev``) that may come before ``-m module``."""


def _interpreter(node: ast.AST, aliases: Mapping[str, str]) -> bool:
    """Return whether an argv word starts Python: ``sys.executable``, or a literal ``python``/``python3[.N]``."""
    if scan.dotted(node, aliases) == "sys.executable":
        return True
    return (isinstance(node, ast.Constant) and isinstance(node.value, str)
            and re.fullmatch(r"python(?:3(?:\.\d+)?)?(?:\.exe)?", Path(node.value).name) is not None)


def command_lines(nodes: Iterable[ast.AST], aliases: Mapping[str, str]) -> set[tuple[str, ...]]:
    """Return what the ``subprocess`` calls among these nodes start: ``("toy",)`` for ``["toy", ...]`` and
    ``("-m", "pkg.cli")`` for ``[sys.executable, "-m", "pkg.cli", ...]``.

    Only a literal list or tuple given to the call (first argument or ``args=``); a string with
    ``shell=True``, or a list built elsewhere, is not read. A module runs only when the interpreter
    (``sys.executable`` or ``python``) is the first word and ``-m`` its first option that is not one of
    :data:`INTERPRETER_FLAGS`: in ``[sys.executable, "-c", "pass", "-m", "toy.cli"]`` or ``["echo", "-m",
    "toy.cli"]`` the module is only an argument (ChatGPT cc B2). The nodes are the flat list of code that
    runs (:func:`_reach`), so a call in dead code is not read.
    """
    found: set[tuple[str, ...]] = set()
    for call in nodes:
        if not (isinstance(call, ast.Call) and scan.dotted(call.func, aliases) in SUBPROCESS):
            continue
        argv = _argument(call, 0, "args")
        if not isinstance(argv, (ast.List, ast.Tuple)) or not argv.elts:
            continue
        words = [e.value if isinstance(e, ast.Constant) and isinstance(e.value, str) else None for e in argv.elts]
        if words[0]:
            found.add((words[0],))
        if not _interpreter(argv.elts[0], aliases):
            continue
        position = 1
        while position < len(words) and (words[position] in INTERPRETER_FLAGS or words[position] in INTERPRETER_VALUED):
            position += 2 if words[position] in INTERPRETER_VALUED else 1
        if position + 1 < len(words) and words[position] == "-m" and words[position + 1]:
            found.add(("-m", words[position + 1]))
    return found


def _runs(driver: tuple[set[str], str | None, set[tuple[str, ...]]], called: set[str], strings: set[str],
          commands: set[tuple[str, ...]] = frozenset()) -> bool:
    """Return whether a test that calls ``called``, writes ``strings`` and starts ``commands`` runs the route."""
    found, notebook, lines = driver
    return (bool(called & found) or bool(notebook and any(text.endswith(notebook) for text in strings))
            or bool(commands & lines))


def route_findings(brick: Brick) -> list[Finding]:
    """G10: return each shipped route without its row, each row without a test that runs it, each refusal untested.

    A route's test runs it when it (or a helper or fixture of its file) calls one of that route's own
    callables (:func:`route_drivers`: its ``[route_callables]`` entry, its row's ``callables``, the
    target of its script or entry point), starts its script in a ``subprocess`` (:func:`command_lines`)
    or, for a notebook, names the notebook's file (audit F27). A
    callable of another route does not count (Spec issue 109). A refusal is tested on a route when a
    test both runs the route so and names the registered code (audit F28).
    """
    functions, units = _test_functions(brick.tests), _test_units(brick.tests)
    rows = {route["name"]: route for route in brick.register.get("routes", [])}
    where = brick.register_name
    callables = brick.register.get("route_callables", {})
    drivers = route_drivers(brick)
    reached = {key: _reach(node, units[key.split("::")[0]], brick.package) for key, node in functions.items()}
    started = {key: command_lines(reached[key][3], scan.import_aliases(units[key.split("::")[0]])) for key in functions}
    findings = [Finding("G10", where, "<routes>", f"route {name} not registered", 1,
                        f"{name}: a shipped route the register omits (add its row and its test)")
                for name in sorted(documented_routes(brick) - {r.get("ships", r["name"]) for r in rows.values()})]
    for name, route in sorted(rows.items()):
        unknown = [test for test in route.get("tests", []) if test not in functions]
        if unknown:
            brick.problems.append(f"G10 register: route {name} names tests that do not exist: {unknown}")
        if not [test for test in route.get("tests", []) if test in functions
                and _runs(drivers[name], *reached[test][:2], started[test])]:
            findings.append(Finding("G10", where, "<routes>", f"route {name} untested", 1,
                                    f"{name}: no route-equivalence test that runs it"))
    for refusal in brick.register.get("refusals", []):
        routes: set[str] = set()
        for test in refusal.get("tests", []):
            if test not in functions:
                brick.problems.append(f"G10 register: refusal {refusal['code']} names a test that does not exist: {test}")
                continue
            called, strings, *_ = reached[test]
            if _names_code(strings, refusal["code"]):
                routes |= {route for route in refusal["applies_to"] if _runs(drivers[route], called, strings, started[test])}
        missing = sorted(set(refusal["applies_to"]) - routes)
        if missing:
            what = f"refusal {refusal['code']} {refusal.get('rule', '')}".rstrip()
            findings.append(Finding("G10", where, "<refusals>", what, len(missing),
                                    f"{what}: no test refuses it on {missing}"))
    defined = {node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else name
               for unit in brick.units for node in unit.tree.body
               for name in ([None] if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                            else scan._bound_names(node))}
    for route, name in sorted(callables.items()):
        if name not in defined:
            brick.problems.append(f"G10 register: the route callable {route} = {name!r} is defined nowhere in the package")
    return findings


def entry_findings(brick: Brick) -> list[Finding]:
    """Return the findings of G11-G14 (S10): entry defaults, shared keys, refusal codes, route comparison."""
    declarations = entry_gates.entry_declarations(brick.root, brick.units, brick.register.get("brick", {}).get("source", "src"))
    functions, units = _test_functions(brick.tests), _test_units(brick.tests)
    reached = {}
    for key, node in functions.items():
        unit = units[key.split("::")[0]]
        reached[key] = (_reach(node, unit, brick.package)[2], scan.import_aliases(unit), _class_context(unit, key))
    return merged([*entry_gates.default_findings(declarations), *entry_gates.shared_key_findings(declarations),
                   *entry_gates.refusal_code_findings(brick.units, brick.register, brick.register_name),
                   *entry_gates.comparison_findings(brick.register.get("routes", []), brick.register, brick.register_name,
                                                 reached)])


def gate_tests(brick: Brick) -> set[str]:
    """Return every test the gates rely on (routes, refusals, fast variants): G1 requires each to pass."""
    named = {test for route in brick.register.get("routes", []) for test in route.get("tests", [])}
    named |= {test for refusal in brick.register.get("refusals", []) for test in refusal.get("tests", [])}
    named |= {key for _, _, tests in variant_tests(brick) for key in tests}  # the shared checks G7 counts
    return named


def _passes_counted(suite: ElementTree.Element) -> int | None:
    """Return how many passes a ``<testsuite>``'s counts give (``tests`` less the others), None without counts."""
    try:
        return int(suite.get("tests", "")) - sum(int(suite.get(name, 0)) for name in ("failures", "errors", "skipped"))
    except ValueError:
        return None


def test_report_problems(brick: Brick, report: Path) -> list[str]:
    """G1: return each test the register names that did not run and pass in a JUnit XML report.

    ``pytest --junitxml=report.xml`` writes one; a failed, errored, skipped, xfailed or missing
    (deselected) test fails the gate. A test is a pass only if its suite ran it: a suite without a
    ``tests`` count, or that lists more tests without an outcome than its counts say passed
    (``pytest --setup-only`` or ``--setup-plan`` list every test and run none), passes none of them;
    so does a test case outside any suite (Spec issue 109).
    """
    if not report.is_file():
        return [f"G1: no test report at {report}; the gates cannot prove the route tests ran"]
    outcomes: dict[str, str] = {}
    for suite in ElementTree.parse(report).getroot().iter("testsuite"):
        cases = suite.findall("testcase")
        counted = _passes_counted(suite)
        listed = sum(not any(child.tag in {"skipped", "failure", "error"} for child in case) for case in cases)
        unrun = counted is None or listed > counted  # no counts: nothing shows the suite ran
        for case in cases:
            parts = case.get("classname", "").split(".")
            name = case.get("name", "").split("[")[0]
            for split in range(len(parts), 0, -1):  # ``tests.test_x.TestClass`` -> ``tests/test_x.py::TestClass``
                file = "/".join(parts[:split]) + ".py"
                if (brick.root / file).is_file():
                    key = "::".join([file, *parts[split:], name])
                    break
            else:
                continue
            status = "did not run" if unrun else "passed"
            for child in case:
                if child.tag in {"skipped", "failure", "error"}:
                    status = "xfailed" if child.get("type") == "pytest.xfail" else child.tag
            if outcomes.get(key, "passed") == "passed":
                outcomes[key] = status
    return [f"G1: the gate test {test} {outcomes.get(test, 'did not run')}"
            + (" (its suite has no counts, or counts fewer passes than the tests it lists)"
               if test in outcomes and outcomes[test] == "did not run" else "")
            for test in sorted(gate_tests(brick)) if outcomes.get(test) != "passed"]


# --- all gates ---------------------------------------------------------------------------


def _scripts(brick: Brick) -> list[str]:
    """Return ``module.function`` of every console script ``pyproject.toml`` ships from the package."""
    project = tomllib.loads((brick.root / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    targets = [*project.get("scripts", {}).values(), *project.get("gui-scripts", {}).values()]
    return [target.replace(":", ".") for target in targets
            if target.split(":")[0].split(".")[0] == brick.package and target.count(":") == 1]


def _commands(brick: Brick) -> list[tuple[Unit, str]]:
    """Return ``(module, function)`` of every CLI command: the register's patterns and the console scripts.

    A console script is scanned whether or not the register names it (audit F25).
    """
    patterns = brick.register.get("wrappers", {}).get("commands", [])
    shipped = _scripts(brick)
    found = []
    for unit in brick.units:
        for node in unit.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                    fnmatch.fnmatchcase(f"{unit.module}.{node.name}", pattern) for pattern in [*patterns, *shipped]):
                found.append((unit, node.name))
    for pattern in patterns:
        if not any(fnmatch.fnmatchcase(f"{unit.module}.{name}", pattern) for unit, name in found):
            brick.problems.append(f"G9 register: the command pattern {pattern!r} matches no function")
    return found


def all_findings(brick: Brick) -> tuple[list[Finding], list[str]]:
    """Return every gate's findings and the problems that are never baselined (G1, G3, register errors)."""
    register, limits = brick.register, brick.limits
    primitives, wrappers = register.get("primitives", {}), register.get("wrappers", {})
    layer_of = layers(brick)
    findings: list[Finding] = list(brick.findings)
    for unit in brick.units:
        findings += scan.primitive_calls(unit, primitives.get("extra", []), primitives.get("homes", {}))
        findings += scan.constant_uses(unit, register.get("constants", []))
        findings += scan.layer_imports(unit, layer_of, brick.package)
    findings += scan.body_clones(brick.units, limits)
    findings += scan.token_clones([*brick.units, *brick.cells], limits)
    allowed_imports = [brick.package, *wrappers.get("display_imports", [])]
    for cell in brick.cells:
        findings += scan.thin_cell(cell, allowed_imports, wrappers.get("display_calls", []), brick.package, limits,
                                   layer_of)
    commands = _commands(brick)
    for unit, command in commands:
        findings += scan.thin_command(unit, command, wrappers.get("forbidden_imports", []), limits,
                                      wrappers.get("display_calls", []))
    for unit in {id(unit): unit for unit, _ in commands}.values():
        findings += scan.forbidden_imports(unit, wrappers.get("forbidden_imports", []))
    findings += fast_variant_findings(brick) + route_findings(brick) + entry_findings(brick)
    findings += cross_brick.private_use_findings([*brick.units, *brick.cells, *brick.tests, *brick.others], brick.package)
    findings += cross_brick.entry_point_findings((brick.root / "pyproject.toml").read_text(encoding="utf-8"),
                                                 brick.package)
    notebook_problems = notebooks.plan(brick.root, register)[1]  # G9: every notebook run or excluded with a why
    return merged(findings), [*brick.problems, *register_problems(brick), *notebook_problems]


def merged(findings: Iterable[Finding]) -> list[Finding]:
    """Return one finding per key, the largest size kept (two scans may report one place)."""
    current: dict[str, Finding] = {}
    for finding in findings:
        known = current.get(finding.key)
        if known is None or finding.size > known.size:
            current[finding.key] = finding
    return sorted(current.values(), key=lambda finding: finding.key)


# --- G2: the baseline --------------------------------------------------------------------


def read_baseline(path: Path) -> dict[str, dict]:
    """Return a baseline's entries; a missing or malformed baseline fails (G1)."""
    if not path.is_file():
        raise GateError(f"G1: no baseline at {path.name}; an empty one is {{\"schema\": 1, \"entries\": {{}}}}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != BASELINE_SCHEMA or not isinstance(data.get("entries"), dict):
        raise GateError(f"G1: {path.name} is not a schema-{BASELINE_SCHEMA} gates baseline")
    return data["entries"]


def compare(findings: Iterable[Finding], baseline: Mapping[str, Mapping]) -> list[str]:
    """Return what breaks the baseline: new or grown findings, entries that can shrink, entries without a reason."""
    current = {finding.key: finding for finding in findings}
    problems = [f"G2 {key}: the baseline entry has no one-line reason" for key, entry in sorted(baseline.items())
                if not str(entry.get("reason", "")).strip()]
    for key, entry in sorted(baseline.items()):  # ADR 0014 G2: each entry names its file and function (audit F03)
        problems += [f"G2 {key}: the baseline entry names no {part}" for part in ("file", "function")
                     if not str(entry.get(part, "")).strip()]
        size = entry.get("size")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            problems.append(f"G2 {key}: the baseline entry's size {size!r} is not a whole number")
    for key, finding in current.items():
        allowed = int(baseline.get(key, {}).get("size", 0))
        if finding.size > allowed:
            problems.append(f"{finding.detail}" + (f" (baseline {allowed})" if allowed else " (new)"))
    for key, entry in sorted(baseline.items()):
        size = current[key].size if key in current else 0
        if isinstance(entry.get("size"), int) and size < entry["size"]:
            problems.append(f"G2 {key}: fixed or smaller ({size} < {entry['size']}); lower it with --lower-baseline")
    return problems


def _at(root: Path, ref: str, path: str) -> str | None:
    """Return ``path`` as it is at ``ref`` (None when absent there); fail when ``ref`` is unknown (G1)."""
    exists = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=root,
                            capture_output=True, text=True, check=False)
    if exists.returncode != 0:
        raise GateError(f"G2: the base {ref!r} is not available here (fetch it); the gate cannot run, so it fails")
    shown = subprocess.run(["git", "show", f"{ref}:./{path}"], cwd=root, capture_output=True, text=True,
                           check=False)  # ``./``: relative to the brick, also when it is a subfolder of the repository
    return shown.stdout if shown.returncode == 0 else None


def _sizes(text: str) -> dict[str, int]:
    """Return a baseline's sizes by key: this tool's entries, or any nested mapping.

    In another tool's baseline a number is a size; a string (a reason) or a list of strings counts
    each key or item as an entry of size 1, so that a new one is seen; another list counts its length.
    """
    data = json.loads(text)
    if isinstance(data, dict) and data.get("schema") == BASELINE_SCHEMA and "entries" in data:
        return {key: int(entry["size"]) for key, entry in data["entries"].items()}
    flat: dict[str, int] = {}

    def walk(value: object, prefix: str) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                walk(inner, f"{prefix} {key}".strip())
        elif isinstance(value, list) and value and all(isinstance(item, str) for item in value):
            flat.update({f"{prefix} {item}".strip(): 1 for item in value})
        elif isinstance(value, list):
            flat[prefix] = len(value)
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            flat[prefix] = int(value)
        else:
            flat[prefix] = 1

    walk(data, "")
    return flat


def _renamed(text: str) -> dict[str, str]:
    """Return ``{key: key it had before}`` from this tool's baseline entries moved by ``--rename``."""
    data = json.loads(text)
    entries = data.get("entries", {}) if isinstance(data, dict) and data.get("schema") == BASELINE_SCHEMA else {}
    return {key: entry["renamed_from"] for key, entry in entries.items() if entry.get("renamed_from")}


def owner_decisions(root: Path, ref: str) -> list[str]:
    """Return the ``Owner-decision:`` trailers of the commits in ``ref..HEAD`` (G2)."""
    done = subprocess.run(["git", "log", "--format=%B", f"{ref}..HEAD"], cwd=root, capture_output=True, text=True,
                          check=False)
    if done.returncode != 0:
        raise GateError(f"G2: cannot read the commits since {ref!r}: {done.stderr.strip()}")
    return OWNER_DECISION.findall(done.stdout)


def _subject(text: str) -> str:
    """Return a G2 subject with its runs of white space made single spaces (how subjects are compared)."""
    return " ".join(text.split())


def decision_subjects(decision: str) -> set[str]:
    """Return the subjects an ``Owner-decision:`` trailer's text admits: each span it quotes in backticks.

    ``Owner-decision: `[[constants]] literal scan turned off: HIGH` `G6 src/p/a.py::f literal HIGH`
    decision 26 of 7 December 2026`` admits those two and nothing else; free text admits nothing.
    """
    return {_subject(span) for span in DECISION_SUBJECT.findall(decision) if span.strip()}


def _limit_values(register: Mapping) -> dict[str, float]:
    """Return the register's limits, ADR 0014's defaults filled in."""
    adr = Limits()
    return {name: register.get("limits", {}).get(name, getattr(adr, name)) for name in adr.__dataclass_fields__}


def register_loosenings(old: Mapping, new: Mapping) -> list[str]:
    """G2: return how the register at HEAD lets more through than at the base, one line per item.

    A threshold raised, a primitive given a new home, a constant or a fast variant removed or its
    literal scan turned off, a wrapper rule removed, a display call or import added, a route or a
    refusal removed or narrowed, a notebook excluded or allowed a tag, a baseline dropped, a
    folder the gates read changed: each needs the owner's recorded decision, as a baseline raise does.
    """
    return [f"G2 register: {line}" for _, line in register_loosening_items(old, new)]


def register_loosening_items(old: Mapping, new: Mapping) -> list[tuple[str, str]]:
    """G2: return ``(subject, line)`` for each loosening :func:`register_loosenings` reports.

    The subject is what an ``Owner-decision:`` trailer quotes to admit that one item: the table, the
    change and the entry, without the values (``[limits] similarity``, ``[[constants]] removed: ALPHA``,
    ``[[constants]] literal scan turned off: HIGH``, ``[[constants]] value: ALPHA``,
    ``[primitives.homes] toy.flow: *``). The line is what is printed: the item with its values.
    """
    found: list[tuple[str, str]] = []

    def gained(what: str, before: Iterable, after: Iterable) -> None:
        for item in sorted(set(map(str, after)) - set(map(str, before))):
            found.append((f"{what}: {item}", f"{what}: {item}"))

    def changed(subject: str, line: str) -> None:
        found.append((subject, line))

    before_limits, after_limits = _limit_values(old), _limit_values(new)
    for name, value in after_limits.items():
        if isinstance(value, (int, float)) and value > before_limits[name]:
            changed(f"[limits] {name}", f"[limits] {name} {before_limits[name]} -> {value}")
    for module, names in new.get("primitives", {}).get("homes", {}).items():
        gained(f"[primitives.homes] {module}", old.get("primitives", {}).get("homes", {}).get(module, []), names)
    gained("[primitives] extra removed", new.get("primitives", {}).get("extra", []),
           old.get("primitives", {}).get("extra", []))
    old_constants = {c["name"]: c for c in old.get("constants", [])}
    new_constants = {c["name"]: c for c in new.get("constants", [])}
    gained("[[constants]] removed", new_constants, old_constants)
    for name, constant in sorted(new_constants.items()):  # audit F05; a value of another type is another value
        if name in old_constants and not scan.same_number(scan.registered_number(constant["value"]),
                                                          scan.registered_number(old_constants[name]["value"])):
            changed(f"[[constants]] value: {name}",
                    f"[[constants]] {name} value {old_constants[name]['value']} -> {constant['value']}")
    canonical = lambda register: [f"{e['home']}.{e['name']}" for e in register.get("math", [])]  # noqa: E731
    gained("[[math]] removed", canonical(new), canonical(old))
    gained("[[constants]] literal scan turned off", [n for n, c in old_constants.items() if not c.get("scan_value", True)],
           [n for n, c in new_constants.items() if not c.get("scan_value", True)])
    variants = lambda register: [f"{e['name']}~{v['name']}" for e in register.get("math", [])  # noqa: E731
                                 for v in e.get("fast_variants", [])]
    gained("[[math]] fast variant removed", variants(new), variants(old))
    old_wrappers, new_wrappers = old.get("wrappers", {}), new.get("wrappers", {})
    for key in ("modules", "layers", "commands", "forbidden_imports"):
        gained(f"[wrappers] {key} removed", new_wrappers.get(key, []), old_wrappers.get(key, []))
    for key in ("display_imports", "display_calls"):
        gained(f"[wrappers] {key}", old_wrappers.get(key, []), new_wrappers.get(key, []))
    gained("[[routes]] removed", [r["name"] for r in new.get("routes", [])], [r["name"] for r in old.get("routes", [])])
    old_callables, new_callables = old.get("route_callables", {}), new.get("route_callables", {})
    for route in sorted(old_callables):  # audit F06
        if new_callables.get(route) != old_callables[route]:
            changed(f"[route_callables] {route}",
                    f"[route_callables] {route}: {old_callables[route]!r} -> {new_callables.get(route)!r}")
    row_callables = lambda register: [f"{r['name']}: {c}" for r in register.get("routes", [])  # noqa: E731
                                      for c in r.get("callables", [])]
    gained("[[routes]] callables", row_callables(old), row_callables(new))
    gained("[[excluded_outputs]]", [e["pattern"] for e in old.get("excluded_outputs", [])],  # G14
           [e["pattern"] for e in new.get("excluded_outputs", [])])
    refusals = lambda register: [f"{r['code']} on {route}" for r in register.get("refusals", [])  # noqa: E731
                                 for route in r.get("applies_to", [])]
    gained("[[refusals]] removed", refusals(new), refusals(old))
    old_books, new_books = old.get("notebooks", {}), new.get("notebooks", {})
    gained("[[notebooks.excluded]]", [e["path"] for e in old_books.get("excluded", [])],
           [e["path"] for e in new_books.get("excluded", [])])
    tags = lambda books: [f"{r['path']}: {t}" for r in books.get("run", []) for t in r.get("allow_tags", [])]  # noqa: E731
    gained("[[notebooks.run]] allow_tags", tags(old_books), tags(new_books))
    if new_books.get("timeout", notebooks.DEFAULT_TIMEOUT) > old_books.get("timeout", notebooks.DEFAULT_TIMEOUT):
        changed("[notebooks] timeout", f"[notebooks] timeout {old_books.get('timeout')} -> {new_books.get('timeout')}")
    old_brick, new_brick = old.get("brick", {}), new.get("brick", {})
    gained("[brick] other_baselines removed", new_brick.get("other_baselines", []), old_brick.get("other_baselines", []))
    gained("[brick] exclude", old_brick.get("exclude", []), new_brick.get("exclude", []))
    for key in ("package", "source", "notebooks", "tests"):
        if old_brick.get(key) != new_brick.get(key):
            changed(f"[brick] {key}", f"[brick] {key} {old_brick.get(key)!r} -> {new_brick.get(key)!r}")
    return found


def grown_against(brick: Brick, ref: str) -> tuple[list[str], list[str]]:
    """G2: return ``(problems, notes)``: what lets more through than on ``ref``.

    Every baseline entry new or larger than on ``ref`` (a new entry of size 0 included), and every
    loosening of the register (:func:`register_loosenings`). The baselines are those the register
    named at ``ref``, compared with the ones it names now (a renamed baseline is still compared; a
    dropped one is a loosening).

    An ``Owner-decision:`` trailer in a commit of ``ref..HEAD`` admits only the items it names, each
    quoted in backticks (:func:`decision_subjects`): a baseline entry by its key, every entry of a
    baseline the change introduces (a first baseline only) by its path, a register item by its subject
    (:func:`register_loosening_items`). An admitted item is printed as a note with the decision, never
    silently; an item no trailer names stays a problem, and a trailer that names nothing raised here
    (the free text of earlier trailers included) is printed as a note and admits nothing.
    """
    problems: list[str] = []
    notes: list[str] = []
    raised: list[tuple[tuple[str, ...], str]] = []  # (the subjects that admit it, the line printed)
    old_text = _at(brick.root, ref, brick.register_name)
    old_register = tomllib.loads(old_text) if old_text is not None else None
    current = [brick.relative(brick.baseline), *brick.other_baselines]
    if old_register is None:
        notes.append(f"G2: {brick.register_name} does not exist at {ref}; this change introduces the gates")
        pairs = [(path, path) for path in current]
    else:
        old_config = old_register.get("brick", {})
        pairs = [(old_config.get("baseline", DEFAULT_BASELINE), current[0]),
                 *((path, path) for path in old_config.get("other_baselines", []) if path in brick.other_baselines),
                 *((path, path) for path in brick.other_baselines if path not in old_config.get("other_baselines", []))]
        raised += [((subject,), f"G2 register: {line}")
                   for subject, line in register_loosening_items(old_register, brick.register)]
    for old_path, path in pairs:
        if not (brick.root / path).is_file():
            problems.append(f"G1: the baseline {path} the register names does not exist")
            continue
        before = _at(brick.root, ref, old_path)
        if before is None:
            if old_register is not None and old_path in [current[0], *old_register.get("brick", {}).get(
                    "other_baselines", [])]:
                raised.append(((path,), f"G2 {path}: the register named it at {ref}, where it does not exist"))
            notes.append(f"G2: {old_path} does not exist at {ref}; this change introduces it")
            if old_register is not None:
                raised += [((key, path), f"G2 {path}: {key} is new ({size})")
                           for key, size in sorted(_sizes((brick.root / path).read_text(encoding="utf-8")).items())]
            continue
        text = (brick.root / path).read_text(encoding="utf-8")
        old, new, renamed = _sizes(before), _sizes(text), _renamed(text)
        claimed = {key for key in new if key in old}  # an entry kept under its key is its own
        for key, size in sorted(new.items()):
            known = key if key in old else renamed.get(key)
            if known is not None and key not in old:
                if known in claimed:  # one old entry is the history of one new entry only (audit F04)
                    known = None
                else:
                    claimed.add(known)
            if known not in old or size > old[known]:  # named by its key only: the path admits a first baseline
                raised.append(((key,),
                               f"G2 {path}: {key} is new or grew ({old.get(known, 0) if known else 0} -> {size})"))
    decisions = [(text, decision_subjects(text)) for text in owner_decisions(brick.root, ref)] if raised else []
    for subjects, line in raised:
        admitting = [text for text, names in decisions if names & {_subject(s) for s in subjects}]
        if admitting:
            notes.append(f"{line} (admitted by the owner's decision: {'; '.join(admitting)})")
        else:
            problems.append(f"{line}; this needs the owner's recorded decision: a commit since {ref} with the trailer "
                            f"'Owner-decision: `{subjects[0]}` <the decision>'")
    used = {_subject(s) for subjects, _ in raised for s in subjects}
    notes += [f"G2: the trailer 'Owner-decision: {text}' admits nothing: "
              + (f"it names nothing raised here ({', '.join(sorted(names - used))})" if names
                 else "it quotes no subject in backticks")
              for text, names in decisions if not names & used]
    return problems, notes


def _write(path: Path, entries: Mapping[str, Mapping]) -> None:
    """Write a baseline (sorted, one stable layout, so diffs show only what changed)."""
    text = json.dumps({"schema": BASELINE_SCHEMA, "entries": dict(sorted(entries.items()))}, indent=1,
                      ensure_ascii=False, sort_keys=True)
    path.write_text(text + "\n", encoding="utf-8")


def rename_baseline(brick: Brick, renames: Sequence[str]) -> int:
    """Move baseline entries to a new location (``OLD=NEW``, e.g. ``src/p/a.py::f=src/p/b.py::g``).

    Each entry whose ``file::function`` is ``OLD`` (or starts with ``OLD.``, a method) moves, keeping
    its size and reason and recording ``renamed_from``, so that ``--check-against`` compares it with
    its old entry instead of calling it new. Return how many moved.
    """
    baseline, moved = read_baseline(brick.baseline), 0
    for rename in renames:
        old, sep, new = rename.partition("=")
        if not sep or "::" not in old or "::" not in new:
            raise GateError(f"G2: --rename takes OLD=NEW, each file::function; got {rename!r}")
        for key, entry in list(baseline.items()):
            location = f"{entry['file']}::{entry['function']}"
            if location != old and not location.startswith(old + "."):
                continue
            file, _, function = (new + location[len(old):]).partition("::")
            moved_entry = {**entry, "file": file, "function": function,
                           "renamed_from": entry.get("renamed_from") or key}
            new_key = f"{entry['gate']} {file}::{function} {entry['what']}"
            del baseline[key]
            baseline[new_key] = moved_entry
            moved += 1
    _write(brick.baseline, baseline)
    return moved


def lower_baseline(brick: Brick, findings: Iterable[Finding]) -> int:
    """Lower each entry to the current size and drop the fixed ones; never add or raise one. Return the drop."""
    baseline = read_baseline(brick.baseline)
    current = {finding.key: finding.size for finding in findings}
    lowered = {key: {**entry, "size": min(int(entry["size"]), current[key])}
               for key, entry in baseline.items() if key in current}
    _write(brick.baseline, lowered)
    return sum(int(e["size"]) for e in baseline.values()) - sum(int(e["size"]) for e in lowered.values())


def write_baseline(brick: Brick, findings: Iterable[Finding], reason: str) -> int:
    """Regenerate the baseline from the findings, keeping each known entry's reason. Return its entries.

    This is the explicit regeneration of ADR 0014 G2: the first baseline of a brick (its audit), or a
    raise the owner decided. ``--check-against`` still refuses every new or grown entry, so the
    owner's decision must be quoted in the commit.
    """
    known = read_baseline(brick.baseline) if brick.baseline.is_file() else {}
    entries = {finding.key: {"gate": finding.gate, "file": finding.file, "function": finding.function,
                             "what": finding.what, "size": finding.size,
                             "reason": str(known.get(finding.key, {}).get("reason") or reason)}
               for finding in findings}
    _write(brick.baseline, entries)
    return len(entries)


# --- command line ------------------------------------------------------------------------


def run(argv: Sequence[str]) -> int:
    """Run the gates and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="the brick's root (default: two folders above this file)")
    parser.add_argument("--register", default=DEFAULT_REGISTER, help=f"default {DEFAULT_REGISTER}")
    parser.add_argument("--check-against", metavar="REF", help="G2: refuse baseline entries new or grown since REF")
    parser.add_argument("--test-report", type=Path, metavar="XML",
                        help="G1: a JUnit XML report in which every gate test must have passed")
    parser.add_argument("--lower-baseline", action="store_true", help="lower the baseline to the code; never add")
    parser.add_argument("--write-baseline", action="store_true", help="regenerate the baseline (needs --reason)")
    parser.add_argument("--reason", help="the reason recorded for new entries of --write-baseline")
    parser.add_argument("--list", action="store_true", help="print every finding, baselined or not")
    parser.add_argument("--rename", action="append", default=[], metavar="OLD=NEW",
                        help="move baseline entries from file::function OLD to NEW (code moved or renamed)")
    args = parser.parse_args(argv)
    if args.write_baseline and not (args.reason or "").strip():
        parser.error("--write-baseline needs --reason (the audit or the owner's decision it records)")
    try:
        brick = load(args.root.resolve(), args.register)
        if args.rename:
            print(f"Baseline entries moved: {rename_baseline(brick, args.rename)}")
        findings, problems = all_findings(brick)
        if args.list:
            for finding in findings:
                print(f"{finding.key} [{finding.size}]")
        if args.write_baseline or args.lower_baseline:
            if args.write_baseline:
                print(f"Baseline written: {brick.relative(brick.baseline)} "
                      f"({write_baseline(brick, findings, args.reason)} entries)")
            else:
                print(f"Baseline lowered by {lower_baseline(brick, findings)}: {brick.relative(brick.baseline)}")
            for line in problems:  # never baselined (G1, G3, register errors): still a failure (audit F01)
                print(line)
            return 1 if problems else 0
        problems += compare(findings, read_baseline(brick.baseline))
        notes: list[str] = []
        if args.check_against:
            grown, notes = grown_against(brick, args.check_against)
            problems += grown
        if args.test_report:
            problems += test_report_problems(brick, args.test_report)
    except GateError as error:
        print(error)
        print("ADR 0014 gates: FAILED (a gate could not run)")
        return 1
    for line in [*notes, *problems]:
        print(line)
    print(f"ADR 0014 gates: {len(findings)} findings, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
