"""List the sentences of the report page that are written in Python and not in the text bank.

    python tools/text_outside_bank.py

The words of the page live in ``src/morphobricks_preprocessing/report_text/`` (AGENTS.md
section 7). A string of :data:`MIN_WORDS` words or more in a module of the page is listed here,
except docstrings, the text of an error or of a log message, and code. There should be none:
``tests/test_report_text.py`` fails on the first.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "morphobricks_preprocessing"
MODULES = ("report_kit.py", "illumination_text.py", "report_page*.py")
MIN_WORDS = 4
_CODE = re.compile(r"<script|[{;]\s*\n|\(\?[:<=!]|\w\|\w|^\.\w+ \.")
_TAG = re.compile(r"^[^<>]*>|<[^>]*>?|[\w-]+=\"[^\"]*\"?")
_WORD = re.compile(r"[A-Za-z]{2,}")


def _skipped(node: ast.AST) -> bool:
    """Return whether the words in ``node`` are not the page's: docstrings, errors, the log."""
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
        return True
    called = ast.unparse(node.func) if isinstance(node, ast.Call) else ""
    return isinstance(node, ast.Raise) or called.startswith("logger.")


def _text(node: ast.AST) -> str | None:
    """Return the text of a string, ``{}`` for each place of an f-string."""
    if isinstance(node, ast.JoinedStr):
        return "".join(p.value if isinstance(p, ast.Constant) else "{}" for p in node.values)
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def sentences(source: str) -> list[tuple[int, str]]:
    """Return the line and the text of each sentence written in ``source``."""
    found, todo = [], [ast.parse(source)]
    while todo:
        node = todo.pop()
        if _skipped(node):
            continue
        todo.extend(ast.iter_child_nodes(node))
        text = _text(node) or ""
        said = _TAG.sub(" ", text)
        if len(said.split()) >= MIN_WORDS <= len(_WORD.findall(said)) and not _CODE.search(text):
            found.append((node.lineno, " ".join(text.split())))
    return sorted(found)


def outside() -> list[str]:
    """Return ``module:line: text`` for each sentence of the page outside the text bank."""
    paths = sorted(path for pattern in MODULES for path in PACKAGE.glob(pattern))
    return [
        f"{path.name}:{line}: {text}"
        for path in paths
        for line, text in sentences(path.read_text(encoding="utf-8"))
    ]


if __name__ == "__main__":
    print("\n".join(outside()) or "Every sentence of the report page is in the text bank.")
