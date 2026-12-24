"""Gate G15 (ADR 0018, accepted by the owner on 22 December 2026): no private name of another brick.

Shared by every brick (ADR 0014 S9) and vendored with the other gates; ``gates.all_findings`` adds its findings,
which a brick baselines like any other (G2).

A use is an import, an attribute chain on an imported name, ``getattr(x, "name")`` or ``import_module("pkg.mod")``
with a constant, and an entry point the brick declares for another brick. It is refused when a part of its path
starts with one underscore: the other brick may rename that name at any time, and the next re-pin breaks. The
remedy is a public name in the brick that owns it.

The name alone says it is private, so no other brick's checkout is needed. The Spec's ``tools/public_imports.py``
(GR1), which has the checkouts, reads uses with the same functions. Not seen: a name assigned from another
(``y = x``), members of a call's result or an instance (``K()._x``), a name imported in one notebook cell and used
in another, a path inside a string (``monkeypatch.setattr("pkg._x", ...)``), and any name built at run time.

Standard library only, Python 3.11 or newer.
"""

from __future__ import annotations

import ast
import fnmatch
import subprocess
import tomllib
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

import scan
from scan import Finding, Unit

BRICK_PACKAGES = frozenset({
    "cellpatcher", "fiberfeatures", "morphobricks_normalization", "morphobricks_preprocessing", "morphocoverage",
    "morphoembed", "morphofeature", "morphoobjects", "morphorelate"})
"""The import package of every brick: a private name of one of them is refused in the others."""
NOT_READ = ("tools/gates/*",)
"""The vendored copy of the gates: never the brick's own code."""


# --- the uses, shared with the Spec's tools/public_imports.py ------------------------------


def is_private(part: str) -> bool:
    """``_x`` and ``__x`` are private; a dunder (``__x__``) is not."""
    return part.startswith("_") and not (part.startswith("__") and part.endswith("__") and len(part) > 4)


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    parent: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent[child] = node
    return parent


def _attribute(node: ast.AST) -> tuple[ast.AST, str] | None:
    """The object and name of ``x.name`` or ``getattr(x, "name")``; None for anything else."""
    if isinstance(node, ast.Attribute):
        return node.value, node.attr
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
            and len(node.args) > 1 and isinstance(node.args[1], ast.Constant)
            and isinstance(node.args[1].value, str)):
        return node.args[0], node.args[1].value
    return None


def _chain(node: ast.AST) -> tuple[str, list[str]] | None:
    attrs: list[str] = []
    cur = node
    while (step := _attribute(cur)) is not None:
        cur, attr = step
        attrs.append(attr)
    if isinstance(cur, ast.Name):
        return cur.id, attrs[::-1]
    return None


def _is_parameter(name: str, node: ast.AST, parent: dict[ast.AST, ast.AST]) -> bool:
    """``name`` at ``node`` is a parameter of an enclosing function, not the imported name."""
    child, scope = node, parent.get(node)
    while scope is not None:
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            body = scope.body if isinstance(scope.body, list) else [scope.body]
            a = scope.args
            names = {arg.arg for arg in (*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg)
                     if arg is not None}
            if name in names and child in body:  # a default or a decorator is outside the scope
                return True
        child, scope = scope, parent.get(scope)
    return False


def _import_calls(tree: ast.AST) -> set[str]:
    """The names that call ``importlib.import_module`` in this file."""
    out = {"__import__", "import_module"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "importlib":
            out |= {a.asname for a in node.names if a.name == "import_module" and a.asname}
    own = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    return out - own


def uses_in_tree(tree: ast.AST, resolver, importer, file: str, line_of=str) -> list:
    """Every cross-brick use in one parsed file (or notebook cell), as ``resolver.use`` returns them.

    ``resolver`` answers two questions: ``home(dotted)``, the brick that owns a package (its ``is_module(dotted)``
    says whether a path is a module), and ``use(importer, file, line, dotted, kind, members)``, the record of one use
    or None. The gate answers by name alone (:class:`Names`); ``public_imports.py`` from the bricks' checkouts.
    """
    out: list = []
    modules: dict[str, str] = {}  # local name -> another brick's module
    objects: dict[str, str] = {}  # local name -> another brick's ``module.name``
    import_calls = _import_calls(tree)

    def add(use) -> None:
        if use is not None:
            out.append(use)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if resolver.home(alias.name) in (None, importer):
                    continue
                add(resolver.use(importer, file, line_of(node.lineno), alias.name, "import"))
                if alias.asname:
                    modules[alias.asname] = alias.name
                else:
                    top = alias.name.split(".")[0]
                    modules[top] = top
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            home = resolver.home(node.module)
            if home in (None, importer):
                continue
            for alias in node.names:
                add(resolver.use(importer, file, line_of(node.lineno), f"{node.module}.{alias.name}"
                                 if alias.name != "*" else node.module, "from",
                                 ("*",) if alias.name == "*" else ()))
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                dotted = f"{node.module}.{alias.name}"
                if home.is_module(dotted):
                    modules[local] = dotted
                else:
                    objects[local] = dotted
        elif isinstance(node, ast.Call):
            func = node.func
            called = (func.attr == "import_module" if isinstance(func, ast.Attribute) else
                      isinstance(func, ast.Name) and func.id in import_calls)
            if (called and node.args
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                add(resolver.use(importer, file, line_of(node.lineno), node.args[0].value,
                                 "import_module"))

    if modules or objects:
        parent = _parents(tree)
        for node in ast.walk(tree):
            outer = _attribute(parent[node]) if node in parent else None
            if _attribute(node) is None or (outer is not None and outer[0] is node):
                continue  # not a chain, or read as part of the longer one
            chain = _chain(node)
            if chain is None or _is_parameter(chain[0], node, parent):
                continue
            base, attrs = chain
            if base in modules:
                add(resolver.use(importer, file, line_of(node.lineno), modules[base], "attribute",
                                 tuple(attrs)))
            elif base in objects and any(map(is_private, attrs)):
                module, _, name = objects[base].rpartition(".")
                add(resolver.use(importer, file, line_of(node.lineno), module, "member",
                                 (name, *attrs)))
    return out


def entry_point_groups(text: str) -> dict[str, dict[str, str]]:
    """Group -> name -> target, as a ``pyproject.toml`` declares them (scripts are the group
    ``console_scripts``). What is malformed is left out."""
    try:
        project = tomllib.loads(text).get("project", {})
    except tomllib.TOMLDecodeError:
        return {}
    if not isinstance(project, dict):
        return {}
    more = project.get("entry-points")
    groups = {"console_scripts": project.get("scripts"), "gui_scripts": project.get("gui-scripts"),
              **(more if isinstance(more, dict) else {})}
    return {group: {name: target for name, target in found.items() if isinstance(target, str)}
            for group, found in groups.items() if isinstance(found, dict)}


# --- the gate ----------------------------------------------------------------------------


class Names:
    """What :func:`uses_in_tree` asks, answered from the names alone; ``use`` returns ``(line, private path)``."""

    def __init__(self, package: str) -> None:
        self.package = package

    def home(self, dotted: str) -> Names | None:
        """Return the owner of ``dotted`` when that is another brick, else None."""
        top = dotted.split(".", 1)[0]
        return self if top in BRICK_PACKAGES and top != self.package else None

    def is_module(self, dotted: str) -> bool:
        """No checkout says which paths are modules; every name is read as an object."""
        return False

    def use(self, importer: object, file: str, line: int, dotted: str, kind: str,
            members: tuple[str, ...] = ()) -> tuple[int, str] | None:
        """Return the path up to its first private part; None when every part is public or no other brick owns it."""
        if self.home(dotted) is None:
            return None
        parts = [*dotted.split("."), *members]
        first = next((n for n, part in enumerate(parts) if is_private(part)), None)
        return None if first is None else (line, ".".join(parts[: first + 1]))


def other_sources(root: Path, read: Iterable[str], excluded: Sequence[str]) -> list[str]:
    """Return the brick's other ``.py`` files (test helpers, tools): those git tracks, else every one on disk."""
    done = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "*.py"], capture_output=True, check=False)
    names = (done.stdout.decode("utf-8").split("\0") if done.returncode == 0
             else [path.relative_to(root).as_posix() for path in root.rglob("*.py")])
    known = set(read)
    return sorted(name for name in names if name and name not in known and (root / name).is_file()
                  and not any(fnmatch.fnmatchcase(name, pattern) for pattern in (*NOT_READ, *excluded)))


def private_use_findings(units: Iterable[Unit], package: str) -> list[Finding]:
    """G15: return each private name of another brick a function (or a notebook cell) uses, sized by its uses."""
    names, findings = Names(package), []
    for unit in units:
        spans = scan.function_spans(unit.tree)
        found = Counter((unit.name if "#" in unit.name else f"{unit.name}::{scan.where(spans, line)}", path)
                        for line, path in uses_in_tree(unit.tree, names, None, unit.name, int))
        findings += [scan._finding("G15", location, path, size,
                                   f"{location}: {path} is private to another brick; use or ask for a public name")
                     for (location, path), size in sorted(found.items())]
    return findings


def entry_point_findings(pyproject: str, package: str) -> list[Finding]:
    """G15: return each private name of this brick that it declares as an entry point of another brick."""
    names, findings = Names(package), []
    for group, entries in sorted(entry_point_groups(pyproject).items()):
        if names.home(group) is None:
            continue
        for name, target in sorted(entries.items()):
            path = target.split("[", 1)[0].strip().replace(":", ".")
            if any(map(is_private, path.split("."))):
                findings.append(Finding("G15", "pyproject.toml", f"{group}:{name}", path, 1,
                                        f"pyproject.toml: {group}:{name} hands another brick the private {path}"))
    return findings
