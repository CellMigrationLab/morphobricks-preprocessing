"""The words of the report page: ``report_text/`` (``AGENTS.md``, "The text bank")."""

import ast
import re
import sys
import tomllib
from collections import Counter
from importlib.resources import files
from pathlib import Path
from string import Formatter

import pytest

import morphobricks_preprocessing
from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.image_qc import METRICS
from morphobricks_preprocessing.report_kit import LONG_TABLE, legend_html, table_html

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from text_outside_bank import outside, sentences  # noqa: E402

PACKAGE = files(morphobricks_preprocessing)
BANK = {
    path.name[: -len(".toml")]: tomllib.loads(path.read_text(encoding="utf-8"))
    for path in (PACKAGE / "report_text").iterdir()
    if path.name.endswith(".toml")
}


def _keys(key: ast.expr, part: str, source: str) -> list[str]:
    """Return the key; for one made at run time, every table that the module names."""
    if isinstance(key, ast.Constant):
        return [key.value]
    tables = [name for name, text in BANK[part].items() if isinstance(text, dict)]
    return [name for name in tables if name in METRICS or f'"{name}", "' in source]


def _asked() -> dict[str, list[tuple[str, set[str], str]]]:
    """Return, by part, the key and the values of every text the package asks for."""
    found = {part: [] for part in BANK}
    for path in PACKAGE.iterdir():
        source = path.read_text(encoding="utf-8") if path.name.endswith(".py") else ""
        part = re.search(r'^say = texts\("(\w+)"\)$', source, re.MULTILINE)
        if not part:
            continue
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "say":
                where = f"{path.name}:{node.lineno}"
                values = {k.arg for k in node.keywords}
                for key in _keys(node.args[0], part[1], source):
                    found[part[1]].append((key, values, where))
    return found


ASKED = _asked()


def _strings(found) -> list[str]:
    if isinstance(found, str):
        return [found]
    items = found.values() if isinstance(found, dict) else found
    return [text for item in items for text in _strings(item)]


def _places(part: str, found) -> set[str]:
    """Return the values that a text needs, with those of the texts it takes in."""
    names = {name for text in _strings(found) for _, name, *_ in Formatter().parse(text) if name}
    own = {name for name in names if name.isupper()}
    return (names - own).union(*(_places(part, BANK[part][name.lower()]) for name in own))


@pytest.mark.parametrize("part", sorted(BANK))
def test_every_text_is_used_and_every_place_is_given(part):
    used = Counter()
    for key, values, where in ASKED[part]:
        found = BANK[part]
        for name in key.split("."):
            assert name in found, f"{where}: no text {key!r} in {part}.toml"
            found = found[name]
        used[key.split(".")[0]] += 1
        assert values == _places(part, found), f"{where}: the values of {key!r}"
    taken = re.findall(r"\{([A-Z0-9_]+)\}", " ".join(_strings(BANK[part])))
    used.update(name.lower() for name in taken)
    assert sorted(set(BANK[part]) - set(used)) == [], f"texts of {part}.toml that nothing shows"


def test_a_text_agrees_with_its_number():
    say = texts("page")
    one = say("pictures_left_out", count=1, n=9, were="was")
    assert one.startswith("1 picture of 9 was left out")
    assert say("pictures_left_out", count=1200, n=9, were="were").startswith("1,200 pictures")


def test_no_sentence_of_the_page_is_written_in_python():
    assert outside() == [], "write it in src/morphobricks_preprocessing/report_text/"


def test_the_scan_finds_a_sentence_and_leaves_docstrings_errors_and_markup():
    source = '''
def f(n):
    """Return this docstring of many words."""
    if n:
        raise ValueError("an error with many words in it")
    return f"<p>This sentence has {n} words in it</p>", '<p class="one two three four">'
'''
    assert sentences(source) == [(6, "<p>This sentence has {} words in it</p>")]


def test_a_long_table_is_folded_with_its_rows_and_columns_named():
    rows = [(str(n), "a<b") for n in range(LONG_TABLE + 1)]
    folded = table_html(("image", "why"), rows)
    assert "<details><summary>Details: 21 rows (image, why)</summary>" in folded
    assert folded.count("<tr>") == len(rows) + 1
    assert "<details>" not in table_html(("image", "why"), rows[1:])


def test_a_legend_starts_with_its_title_in_bold():
    assert "<strong>DNA &lt;1&gt;.</strong> Each point" in legend_html("**DNA <1>.** Each point")
    assert "<strong>" not in legend_html("Each point is **one** image.")
