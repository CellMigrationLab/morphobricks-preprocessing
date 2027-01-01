"""The words of the report page: ``report_text/`` (``AGENTS.md``, "The text bank")."""

import ast
import re
import tomllib
from importlib.resources import files
from pathlib import Path
from string import Formatter

import numpy as np
import pytest

import morphobricks_preprocessing
from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.image_qc import METRICS
from morphobricks_preprocessing.report_kit import LONG_TABLE, legend_html, table_html
from morphobricks_preprocessing.report_page_sections import SECTIONS
from morphobricks_preprocessing.validation import told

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
    named = {
        name for name in tables if re.search(rf'"{name}"(, ("|_[A-Z])|\),$|\] =)', source, re.M)
    }
    return [name for name in tables if name in METRICS or name in named]


def _modules() -> list[tuple[Path, str]]:
    paths = [Path(str(path)) for path in Path(str(PACKAGE)).rglob("*.py")]
    return [(path, path.read_text(encoding="utf-8")) for path in sorted(paths)]


def _asked() -> dict[str, list[tuple[str, set[str], str]]]:
    """Return, by part, the key and the values of every text the package asks for."""
    found = {part: [] for part in BANK}
    for path, source in _modules():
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
METRIC_TABLES = {*METRICS, "no_entry", "films", "stacks", "moves"}
"""The tables of qc.toml and of the lines of svg.toml: each is given what some of them need."""


def _strings(found) -> list[str]:
    if isinstance(found, str):
        return [found]
    items = found.values() if isinstance(found, dict) else found
    return [text for item in items for text in _strings(item)]


def _bank(part: str) -> dict:
    """Return the texts a part finds: its own, and those every part shares."""
    return BANK["common"] | BANK[part]


def _places(part: str, found) -> set[str]:
    """Return the values that a text needs, with those of the texts it takes in."""
    names = {
        name.split(".")[0]
        for text in _strings(found)
        for _, name, *_ in Formatter().parse(text)
        if name
    }
    own = {name for name in names if name.isupper()}
    return (names - own).union(*(_places(part, _bank(part)[name.lower()]) for name in own))


@pytest.mark.parametrize("part", sorted(BANK))
def test_every_place_of_a_text_is_given(part):
    for key, values, where in ASKED[part]:
        found = _bank(part)
        for name in key.split("."):
            assert name in found, f"{where}: no text {key!r} for {part}"
            found = found[name]
        assert {*_places(part, found)} <= values, f"{where}: the values of {key!r}"
        assert key in METRIC_TABLES or values == _places(part, found), f"{where}: {key!r}"


def test_every_text_is_used_and_shared_ones_have_one_home():
    used = {part: {key.split(".")[0] for key, *_ in ASKED[part]} for part in BANK}
    used["warnings"] |= {*WARNINGS}
    used["sections"] |= {s.key for s in SECTIONS} | {"groups"}
    for part, texts_of in BANK.items():
        taken = re.findall(r"\{([A-Z0-9_]+)\}", " ".join(_strings(texts_of)))
        used[part].update(name.lower() for name in taken)
    everywhere = set().union(*used.values())
    for part, texts_of in BANK.items():
        shown = everywhere if part == "common" else used[part]
        assert sorted(set(texts_of) - shown) == [], f"texts of {part}.toml that nothing shows"
        assert part in ("common", "sections") or not set(texts_of) & set(BANK["common"]), part


WARNINGS = {code: text for code, text in BANK["warnings"].items() if isinstance(text, dict)}
"""The warnings' words, by code, or by the name of other words that ``told`` is given."""


def _warned() -> list[tuple[set[str], set[str] | None, str]]:
    """Return, for each call of ``told``, the words it can ask for, its values, and where it is."""
    found = []
    for path, source in _modules():
        tree = ast.parse(source)
        named = {
            target.id: node.value.value
            for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or getattr(node.func, "id", "") != "told":
                continue
            given = {k.arg: k.value for k in node.keywords}
            code, other = node.args[0], given.pop("text", None)
            key = code.value if isinstance(code, ast.Constant) else named.get(ast.unparse(code))
            keys = {n.value for n in ast.walk(other or code) if isinstance(n, ast.Constant)}
            keys = {k for k in (key, *keys) if k in WARNINGS}
            found.append(
                (keys, None if None in given else set(given), f"{path.name}:{node.lineno}")
            )
    return found


def test_every_place_of_a_warning_is_given():
    for keys, values, where in _warned():
        for key in keys if values is not None else ():
            assert values == _places("warnings", WARNINGS[key]), f"{where}: {key!r}"
        if values and not keys:  # a code known at run time: some warning takes these values
            assert values in [_places("warnings", w) for w in WARNINGS.values()], where


def test_every_warning_of_the_bank_is_given_and_says_what_to_do():
    said = "".join(source for _, source in _modules())
    for code, text in WARNINGS.items():
        assert {*text} == {"message", "action"}, code
        assert f'"{code}"' in said or code in said or code.endswith(("_with_data", "_stores")), code


def test_a_warning_can_have_a_place_of_any_name():
    said = told("W_REPEAT_MISSING_CONDITIONS", key="R1", value="drug")
    assert said.message == "Biological repeat R1 has no folder of drug."


def test_a_text_agrees_with_its_number():
    say = texts("page")
    one = say("pictures_left_out", count=1, n=9, were="was")
    assert one.startswith("1 picture of 9 was left out")
    assert say("pictures_left_out", count=1200, n=9, were="were").startswith("1,200 pictures")
    assert say("pictures_left_out", count=np.int64(1), n=9, were="was") == one


def test_a_long_table_is_folded_with_its_rows_and_columns_named():
    rows = [(str(n), "a<b") for n in range(LONG_TABLE + 1)]
    folded = table_html(("image", "why"), rows)
    assert "<details><summary>Show the table: 21 rows, with image, why</summary>" in folded
    assert folded.count("<tr>") == len(rows) + 1
    assert "<details>" not in table_html(("image", "why"), rows[1:])


def test_a_legend_starts_with_its_title_in_bold():
    shown = legend_html("Read <up>.", "**DNA <1>.** Each point", "all is well.")
    assert "<summary>Legend<span>: DNA &lt;1&gt;</span></summary>" in shown
    assert "<strong>DNA &lt;1&gt;.</strong> Each point" in shown
    assert shown.index("Read &lt;up&gt;.") < shown.index("all is well.") < shown.index("Each point")
    assert "<strong>" not in legend_html("Each point is one image.")
    assert legend_html("") == ""


def test_the_same_words_have_one_home():
    homes = {}
    for part, texts_of in BANK.items():
        for said in {" ".join(t.split()).strip(" .") for t in _strings(texts_of)}:
            if len(re.findall(r"[a-z]{2,}", re.sub(r"\{.*?\}", "", said))) >= 4:
                homes.setdefault(said, []).append(part)
    assert {said: parts for said, parts in homes.items() if parts[1:]} == {}


def test_a_number_that_is_not_whole_takes_the_plural():
    # The middle number of images of the groups can be 2.5: the run stopped on it.
    said = str(told("unbalanced_images", [], median=2.5, described="ctrl has 1"))
    assert "2.5 images" in said
