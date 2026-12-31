"""List the sentences of a brick that are written in Python and not in its text bank.

    python tools/text_outside_bank.py              # how many in each module
    python tools/text_outside_bank.py html_report  # the sentences of the modules of that name
    python tools/text_outside_bank.py --tighten    # record fewer after moving some

The text bank is the folder of TOML files that holds the sentences of a brick's report. A string of
``min_words`` words or more in the package is listed here, except docstrings, the text of an error
or a warning, the help of a command and examples of code. The baseline holds how many each module
still has: that number may fall and never rise. The first ``--tighten`` writes it.

Owned by MorphoBricks-Spec and vendored into each brick as ``tools/text_outside_bank.py`` by the
Spec's ``tools/vendor_changelog.py --tool text_outside_bank``, pinned in
``tools/text_outside_bank.PIN``. Never edit a brick's copy: fix the Spec, then re-vendor. What
differs between bricks is configuration, in the brick's ``pyproject.toml``::

    [tool.morphobricks.text-bank]
    package = "src/<package>"             # required: the folder to read
    texts = "src/<package>/report_text"   # required: the text bank, named in the messages
    baseline = "tools/baselines/text_outside.json"   # optional, as are the next two
    min_words = 6
    skip = []                             # modules to leave out, such as "checks/*.py"

Exit codes: 0 success, 1 a module has more sentences than its baseline, or the configuration is
refused (the message says why), 2 usage error. Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import tomllib
from fnmatch import fnmatchcase
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
"""The repository root: the vendored file sits in ``<root>/tools/``."""
TABLE = "[tool.morphobricks.text-bank]"
NOT_REPORT = {"warn", "error", "add_argument", "add_parser", "ArgumentParser"}
"""Calls whose text is an error, a warning or the help of a command."""
_CODE = re.compile(r"<pre>|<script|\bimport \w|=>|[{;]\s*\n|^\s*#|\(\?[:<=!]", re.MULTILINE)
_WORD = re.compile(r"[A-Za-z]{2,}")


class Config(NamedTuple):
    """A brick's ``[tool.morphobricks.text-bank]`` table, defaults filled in."""

    package: str
    texts: str
    baseline: str = "tools/baselines/text_outside.json"
    min_words: int = 6
    skip: list[str] | tuple[()] = ()


def load_config(root: Path) -> Config:
    """Return the table of ``root/pyproject.toml``; raise ValueError when it cannot be used."""
    tool = tomllib.loads((root / "pyproject.toml").read_text("utf-8")).get("tool", {})
    table = tool.get("morphobricks", {}).get("text-bank")
    if table is None:
        raise ValueError(f"pyproject.toml has no {TABLE} table")
    if unknown := sorted(set(table) - set(Config._fields)):
        raise ValueError(f"{TABLE} has unknown keys: {', '.join(unknown)}")
    if missing := [key for key in ("package", "texts") if key not in table]:
        raise ValueError(f"{TABLE} needs the keys: {', '.join(missing)}")
    config = Config(**table)
    for key in ("package", "texts", "baseline"):
        if not isinstance(getattr(config, key), str):
            raise ValueError(f"{TABLE} {key} must be a string")
    for key in ("package", "texts"):
        if not (root / getattr(config, key)).is_dir():
            raise ValueError(f"{TABLE} {key}: {getattr(config, key)} is not a folder")
    if type(config.min_words) is not int or config.min_words < 1:
        raise ValueError(f"{TABLE} min_words must be a whole number, 1 or more")
    if not isinstance(config.skip, (list, tuple)) or not all(
        isinstance(s, str) for s in config.skip
    ):
        raise ValueError(f"{TABLE} skip must be a list of strings")
    return config


def _docstrings(tree: ast.AST) -> set[int]:
    """Return the strings that stand alone as a statement: docstrings."""
    return {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }


def _said_as_error(node: ast.AST) -> bool:
    """Return whether the text under ``node`` is an error, a warning or the help of a command."""
    if isinstance(node, ast.Raise):
        return True
    if not isinstance(node, ast.Call):
        return False
    name = ast.unparse(node.func).rsplit(".", 1)[-1]
    return name in NOT_REPORT or name.endswith(("Error", "Warning"))


def _text(node: ast.AST) -> str | None:
    """Return the text of a string, ``{}`` for each place of an f-string."""
    if isinstance(node, ast.JoinedStr):
        return "".join(p.value if isinstance(p, ast.Constant) else "{}" for p in node.values)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def is_prose(text: str, min_words: int) -> bool:
    """Return whether ``text`` has ``min_words`` words without its tags, and is not code."""
    return not _CODE.search(text) and len(_WORD.findall(re.sub("<[^>]*>", " ", text))) >= min_words


def sentences(source: str, min_words: int) -> list[tuple[int, str]]:
    """Return the line and the text of each sentence written in ``source``."""
    tree = ast.parse(source)
    skipped, found, todo = _docstrings(tree), [], [tree]
    while todo:
        node = todo.pop()
        if _said_as_error(node) or id(node) in skipped:
            continue
        text = _text(node)
        if text is None:
            todo.extend(ast.iter_child_nodes(node))
        elif is_prose(text, min_words):
            found.append((node.lineno, " ".join(text.split())))
    return sorted(found)


def outside(root: Path, config: Config) -> dict[str, list[tuple[int, str]]]:
    """Return the sentences outside the text bank, by module (its path in the package)."""
    package, held = root / config.package, {}
    for path in sorted(package.rglob("*.py")):
        module = path.relative_to(package).as_posix()
        if not any(fnmatchcase(module, pattern) for pattern in config.skip):
            held[module] = sentences(path.read_text("utf-8"), config.min_words)
    return {module: said for module, said in held.items() if said}


def risen(now: dict[str, int], allowed: dict[str, int], texts: str) -> list[str]:
    """Return one line for each module with more sentences than ``allowed``."""
    return [
        f"{module}: {n} sentences, {allowed.get(module, 0)} allowed: write new text in {texts}/"
        for module, n in now.items()
        if n > allowed.get(module, 0)
    ]


def check(root: Path) -> list[str]:
    """Return every module that differs from the baseline; a brick's pin test wants none."""
    config = load_config(root)
    path = root / config.baseline
    if not path.is_file():
        raise ValueError(f"no {config.baseline}: run python tools/text_outside_bank.py --tighten")
    allowed = json.loads(path.read_text("utf-8"))
    now = {module: len(said) for module, said in outside(root, config).items()}
    return risen(now, allowed, config.texts) + [
        f"{module}: {now.get(module, 0)} sentences, {most} recorded: "
        "run python tools/text_outside_bank.py --tighten"
        for module, most in allowed.items()
        if now.get(module, 0) < most
    ]


def run(root: Path, names: list[str], tighten: bool) -> int:
    """Print the counts, or the sentences of ``names``, or record fewer; return the exit code."""
    config = load_config(root)
    path = root / config.baseline
    said = outside(root, config)
    now = {module: len(held) for module, held in said.items()}
    allowed = json.loads(path.read_text("utf-8")) if path.is_file() else now
    if tighten:
        kept = {module: min(n, allowed[module]) for module, n in now.items() if module in allowed}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(kept, indent=1) + "\n", "utf-8", newline="\n")
    elif names:
        for module, held in said.items():
            if any(name in module for name in names):
                print(module, *(f"  {line}: {text}" for line, text in held), sep="\n")
    else:
        for module, n in now.items():
            print(f"{n:4} {module}")
        print(f"{sum(now.values())} sentences outside the text bank, in {len(now)} modules")
    more = risen(now, allowed, config.texts)
    for line in more:
        print(line)
    return int(bool(more))


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    """Run the command line; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("names", nargs="*", help="print the sentences of the modules so named")
    parser.add_argument("--tighten", action="store_true", help="record fewer in the baseline")
    args = parser.parse_args(argv)
    try:
        return run(root, args.names, args.tighten)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
