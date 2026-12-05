"""MorphoBricks-Spec ADR 0014 S7 gates of preprocessing, beside the shared ``code_rules.py``.

The shared ``tools/code_rules.py`` is identical in every brick, so the ADR 0014 gates live
here until the bricks share them: G4 statistical primitives only in the math homes of the
register (``tools/math_register.toml``, G3), G5 duplicates (normalised AST bodies and a text
clone scan over the code and the notebooks), G6 constants assigned once, G7 fast variants tied
to their canonical function by a test, G8 layer direction and wrappers on the public API only,
G9 thin CLI commands and notebook cells. Known exceptions are in
``tools/adr0014_baseline.json`` (G2): each with its file, function and reason; it may only
shrink, and ``--check-against REF`` refuses an entry that is new or larger than ``REF``'s.

    python tools/adr0014_gates.py                      # the gates (also run by tools/check.py)
    python tools/adr0014_gates.py --check-against origin/main
    python tools/adr0014_gates.py --write-baseline --reason "..."   # explicit regeneration
"""

from __future__ import annotations

import ast
import io
import json
import subprocess
import sys
import tokenize
import tomllib
from collections import defaultdict
from collections.abc import Iterable, Iterator
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "morphobricks_preprocessing"
REGISTER = ROOT / "tools" / "math_register.toml"
BASELINE = ROOT / "tools" / "adr0014_baseline.json"
RANK = {"pure": 0, "io": 0, "orchestration": 1, "ui": 2}
"""Core (``pure``, ``io``) < orchestration < wrappers (``ui``): imports go down only (G8)."""
STAT_CALLS = ("false_discovery_control", "ttest_ind", "ttest_rel", "ttest_1samp")
MIN_STATEMENTS, SIMILARITY, CLONE_TOKENS = 6, 0.85, 50
MAX_COMMAND_STATEMENTS, MAX_CELL_LINES = 25, 15
LOOPS = (ast.For, ast.While, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
GEOMETRY = frozenset(
    {"min", "max", "step", "value", "width", "height", "figsize", "dpi", "fontsize",
     "linewidth", "alpha", "size", "maxsize", "layout"}
)  # fmt: skip
"""Keywords of plot and widget geometry, which ADR 0014 G6 does not scan."""
TEST_DATA = "testing"
"""Modules that write synthetic test data: their random draws are not statistics (G4)."""


def _layers() -> dict[str, str]:
    """Return the declared layer of each module (``pyproject.toml``)."""
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return data["tool"]["morphobricks"]["code-rules"]["layers"]


def _modules() -> Iterator[tuple[str, Path, ast.Module]]:
    """Yield each module of the package: its short name, path and syntax tree."""
    base = ROOT / "src" / PACKAGE
    for path in sorted(base.rglob("*.py")):
        parts = list(path.relative_to(base).with_suffix("").parts)
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        yield name, path, ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _finding(gate: str, file: str, function: str, what: str, size: int = 0) -> dict:
    """Return one finding: its baseline key and its fields."""
    key = f"{gate} {file}:{function}: {what}"
    return {"key": key, "file": file, "function": function, "size": size}


def _functions(tree: ast.AST) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Yield every function and method of a tree."""
    yield from (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef))


def _dotted(node: ast.AST) -> str:
    """Return the dotted name of a call target (``np.median``), or ``""``."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        inner = _dotted(node.value)
        return f"{inner}.{node.attr}" if inner else node.attr
    return ""


def _primitive(call: ast.Call, extra: Iterable[str]) -> str | None:
    """Return the ADR 0014 G4 primitive this call is, or None."""
    name = _dotted(call.func)
    last = name.rsplit(".", 1)[-1]
    keywords = {k.arg for k in call.keywords}
    if ".stats." in f".{name}" or last in STAT_CALLS or name in extra:
        return name
    if last in ("var", "std") and "ddof" in keywords:
        return f"{name}(ddof=...)"
    arg = call.args[0] if call.args else None
    if last == "median" and isinstance(arg, ast.Call) and _dotted(arg.func).endswith("abs"):
        return "median of absolute deviations"
    if last == "log" and isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Div):
        return "log of a ratio"
    receiver = _dotted(call.func.value) if isinstance(call.func, ast.Attribute) else ""
    if "rng" in receiver.lower() and last in ("permutation", "choice", "integers"):
        return f"random draw {last}"
    return None


def primitive_findings(register: dict) -> list[dict]:
    """G4: statistical primitives called outside the math homes of the register."""
    homes, extra = set(register["math"]), register["primitives"].get("extra", [])
    found = []
    for name, _path, tree in _modules():
        if name in homes or name.startswith(TEST_DATA):
            continue
        for function in _functions(tree):
            for call in (n for n in ast.walk(function) if isinstance(n, ast.Call)):
                primitive = _primitive(call, extra)
                if primitive:
                    found.append(_finding("G4", name, function.name, f"calls {primitive}"))
    return found


def _shape(function: ast.AST) -> list[str]:
    """Return a body as node kinds, identifiers and literals normalised away (G5)."""
    body = function.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]  # the docstring
    out = []
    for statement in body:
        for node in ast.walk(statement):
            op = getattr(node, "op", None)
            out.append(type(node).__name__ + (type(op).__name__ if op is not None else ""))
    return out


def _statements(function: ast.AST) -> int:
    """Return how many statements a function's body holds, nested ones included."""
    return sum(isinstance(n, ast.stmt) for s in function.body for n in ast.walk(s))


def duplicate_findings() -> list[dict]:
    """G5: bodies of 6 statements or more equal after normalisation, or 85 % similar."""
    shapes = []
    for name, _path, tree in _modules():
        for function in _functions(tree):
            if _statements(function) >= MIN_STATEMENTS:
                shapes.append((f"{name}:{function.name}", _shape(function)))
    shapes.sort(key=lambda item: len(item[1]))
    found = []
    for i, (a, first) in enumerate(shapes):
        for b, second in shapes[i + 1 :]:
            if len(first) < SIMILARITY * len(second):
                break  # sorted by length: none further can be similar enough
            match = SequenceMatcher(None, first, second, autojunk=False)
            if first == second or (
                match.quick_ratio() >= SIMILARITY and match.ratio() >= SIMILARITY
            ):
                file, function = a.split(":")
                found.append(_finding("G5", file, function, f"similar body to {b}"))
    return found


def _code_tokens(text: str) -> list[str]:
    """Return the tokens of Python source (comments, layout and shell lines dropped)."""
    lines = [line for line in text.splitlines() if not line.lstrip().startswith(("!", "%"))]
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT}
    try:
        tokens = tokenize.generate_tokens(io.StringIO("\n".join(lines) + "\n").readline)
        return [t.string for t in tokens if t.type not in skip and t.string]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return []


def _sources() -> Iterator[tuple[str, str]]:
    """Yield the package modules and each notebook code cell, by a short name."""
    for name, path, _tree in _modules():
        yield name, path.read_text(encoding="utf-8")
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        for index, cell in enumerate(cells):
            if cell["cell_type"] == "code":
                yield f"{path.stem}[{index}]", "".join(cell["source"])


def clone_findings() -> list[dict]:
    """G5: text clones of 50 tokens or more between files or notebook cells (as jscpd does)."""
    where = defaultdict(set)
    for name, text in _sources():
        tokens = _code_tokens(text)
        for start in range(0, max(len(tokens) - CLONE_TOKENS + 1, 0)):
            where[hash(tuple(tokens[start : start + CLONE_TOKENS]))].add(name)
    pairs = defaultdict(int)
    for names in where.values():
        ordered = sorted(names)
        for i, a in enumerate(ordered):
            for b in ordered[i + 1 :]:
                pairs[(a, b)] += 1
    return [
        _finding("G5", a, "(text)", f"clones {b}", size) for (a, b), size in sorted(pairs.items())
    ]


def constant_findings(register: dict) -> list[dict]:
    """G6: a registered constant assigned again, or its value used without importing it."""
    constants = register["constants"]
    found = []
    for name, _path, tree in _modules():
        imported = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                    for a in n.names}  # fmt: skip
        for node in ast.walk(tree):
            targets = node.targets if isinstance(node, ast.Assign) else []
            for target in targets:
                entry = constants.get(getattr(target, "id", ""))
                if entry and entry["home"] != name:
                    found.append(_finding("G6", name, "(module)", f"assigns {target.id}"))
        found += _literal_uses(name, tree, constants, imported)
    return found


def _literal_uses(name: str, tree: ast.AST, constants: dict, imported: set[str]) -> list[dict]:
    """Return the defaults, comparisons and keywords that write a registered value (G6)."""
    found = []
    for function in _functions(tree):
        literals = [*function.args.defaults, *function.args.kw_defaults]
        for node in ast.walk(function):
            if isinstance(node, ast.Compare):
                literals += node.comparators
            elif isinstance(node, ast.Call):
                literals += [k.value for k in node.keywords if k.arg not in GEOMETRY]
        for literal in literals:  # keywords of plot and widget geometry are not scanned
            value = getattr(literal, "value", None)
            if not isinstance(literal, ast.Constant) or type(value) not in (int, float):
                continue
            for constant, entry in constants.items():
                if not entry.get("scan_value", True):
                    continue
                if value == entry["value"] and entry["home"] != name and constant not in imported:
                    found.append(_finding("G6", name, function.name, f"writes {constant}'s value"))
    return found


def fast_variant_findings(register: dict) -> list[dict]:
    """G7: each fast variant needs a test that calls it and its canonical function."""
    tests = [p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests").glob("test_*.py"))]
    found = []
    for variant, canonical in register.get("fast_variants", {}).items():
        names = (variant.rsplit(".", 1)[-1], canonical.rsplit(".", 1)[-1])
        if not any(all(n in text for n in names) for text in tests):
            found.append(_finding("G7", variant, "(variant)", f"no test against {canonical}"))
    return found


def _imports(name: str, path: Path, tree: ast.Module) -> set[str]:
    """Return the package modules a module imports, relative imports resolved (short names)."""
    base = name.split(".") if path.name == "__init__.py" else name.split(".")[:-1]
    found = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        module = node.module or ""
        if node.level:
            start = base[: len(base) - node.level + 1]
        elif module == PACKAGE or module.startswith(f"{PACKAGE}."):
            start, module = [], module.removeprefix(PACKAGE).lstrip(".")
        else:
            continue
        target = ".".join([*start, *([module] if module else [])])
        found |= {target, *(f"{target}.{a.name}".lstrip(".") for a in node.names)}
    return {m for m in found if m and m != name}


def layer_findings(layers: dict[str, str]) -> list[dict]:
    """G8: imports up a layer, and wrappers importing a core or private module directly."""
    declared = {k.removeprefix(PACKAGE).lstrip("."): v for k, v in layers.items()}
    found = []
    for name, path, tree in _modules():
        layer = declared.get(name)
        for target in sorted(_imports(name, path, tree)):
            other = declared.get(target)
            if layer not in RANK or other not in RANK:
                continue
            if RANK[other] > RANK[layer]:
                found.append(_finding("G8", name, "(imports)", f"{layer} imports {other} {target}"))
            elif layer == "ui" and (RANK[other] == 0 or "._" in f".{target}"):
                found.append(_finding("G8", name, "(imports)", f"wrapper imports core {target}"))
    return found


def _thin_problems(node: ast.AST) -> list[str]:
    """Return what makes a CLI command or a notebook cell more than a thin wrapper (G9)."""
    kinds = set()
    for inner in ast.walk(node):
        if isinstance(inner, DEFINITIONS) and inner is not node:
            kinds.add("defines a function or class")
        elif isinstance(inner, LOOPS):
            kinds.add("loops")
    return sorted(kinds)


def thin_findings() -> list[dict]:
    """G9: CLI commands of 25 statements at most, notebook cells of 15 lines, no logic."""
    found = []
    for name, _path, tree in _modules():
        if not name.startswith("cli"):
            continue
        for function in _functions(tree):
            if function.name.endswith("_command"):
                size = _statements(function)
                if size > MAX_COMMAND_STATEMENTS:
                    found.append(_finding("G9", name, function.name, "statements", size))
                for problem in _thin_problems(function):
                    found.append(_finding("G9", name, function.name, problem))
    for cell, text in _sources():
        if "[" not in cell:
            continue
        lines = [line for line in text.splitlines() if line.strip()]
        if len(lines) > MAX_CELL_LINES:
            found.append(_finding("G9", cell, "(cell)", "lines", len(lines)))
        tree = ast.parse("\n".join(x for x in lines if not x.lstrip().startswith(("!", "%"))))
        found += [_finding("G9", cell, "(cell)", p) for p in _thin_problems(tree)]
    return found


def findings() -> list[dict]:
    """Return every finding of the gates G4 to G9 (G3 is the register they read)."""
    register = tomllib.loads(REGISTER.read_text(encoding="utf-8"))  # G1: a missing file fails
    merged: dict[str, dict] = {}
    for item in _all_findings(register):  # one entry per key; repeats counted in its size
        known = merged.setdefault(item["key"], {**item, "size": 0})
        known["size"] += item["size"] or 1
    return list(merged.values())


def _all_findings(register: dict) -> list[dict]:
    """Return the findings of every gate, repeats included."""
    return [
        *primitive_findings(register),
        *duplicate_findings(),
        *clone_findings(),
        *constant_findings(register),
        *fast_variant_findings(register),
        *layer_findings(_layers()),
        *thin_findings(),
    ]


def baseline_problems(found: list[dict], baseline: dict) -> list[str]:
    """G2: findings not in the baseline or larger than recorded, and entries that can go."""
    allowed, seen, problems = baseline.get("entries", {}), set(), []
    for item in found:
        seen.add(item["key"])
        entry = allowed.get(item["key"])
        if entry is None:
            problems.append(f"new finding: {item['key']}")
        elif item["size"] > entry.get("size", 0):
            problems.append(f"grown: {item['key']} ({entry.get('size', 0)} -> {item['size']})")
    problems += [
        f"baseline can shrink (write the baseline): {key}" for key in sorted(set(allowed) - seen)
    ]
    return problems


def against(reference: str, baseline: dict) -> list[str]:
    """G2: refuse a baseline entry that is new, or larger, than ``reference``'s baseline."""
    shown = subprocess.run(
        ["git", "show", f"{reference}:{BASELINE.relative_to(ROOT).as_posix()}"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )  # fmt: skip
    if shown.returncode != 0:
        return [f"note: {reference} has no baseline yet: this change introduces it (ADR 0014)"]
    before = json.loads(shown.stdout).get("entries", {})
    problems = []
    for key, entry in baseline.get("entries", {}).items():
        old = before.get(key)
        if old is None:
            problems.append(f"baseline entry added since {reference}: {key}")
        elif entry.get("size", 0) > old.get("size", 0):
            problems.append(f"baseline entry grown since {reference}: {key}")
    return problems


def write_baseline(found: list[dict], reason: str) -> None:
    """Write the baseline of the current findings, keeping each known entry's reason."""
    old = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    known = old.get("entries", {})
    entries = {}
    for item in found:
        reasoned = known.get(item["key"], {}).get("reason") or reason
        fields = {"file": item["file"], "function": item["function"], "reason": reasoned}
        entries[item["key"]] = {**fields, "size": item["size"]}
    text = json.dumps({"entries": dict(sorted(entries.items()))}, indent=1, ensure_ascii=False)
    BASELINE.write_text(text + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    """Run the gates; with ``--write-baseline --reason R`` write the baseline instead."""
    found = findings()
    if "--write-baseline" in argv:
        if "--reason" not in argv:
            print("--write-baseline needs --reason (the owner decision or the audit it records)")
            return 2
        write_baseline(found, argv[argv.index("--reason") + 1])
        print(f"Baseline written: {BASELINE} ({len(found)} entries)")
        return 0
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))  # G1: a missing file fails
    problems = baseline_problems(found, baseline)
    if "--check-against" in argv:
        problems += against(argv[argv.index("--check-against") + 1], baseline)
    for problem in problems:
        print(problem)
    return 1 if any(not p.startswith("note:") for p in problems) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
