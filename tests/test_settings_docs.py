"""``docs/advanced/settings.md`` documents every setting ``defaults.toml`` declares.

Each declared setting has one row in its section's tables (``[common]`` under *Preprocessing
settings*, ``[cellpose]`` under *Cellpose settings*, ``[live]`` under *Limits for a running
acquisition*), and the row's default is the declared one:
written as in TOML (``"restart"``, ``[0.01, 99.99]``, ``true``), or ``unset`` for a setting with
no default. A setting added to ``defaults.toml`` without its row fails here.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import morphobricks_preprocessing

DEFAULTS = Path(morphobricks_preprocessing.__file__).with_name("defaults.toml")
PAGE = Path(__file__).resolve().parents[1] / "docs" / "advanced" / "settings.md"
SECTIONS = {
    "common": "## Preprocessing settings",
    "cellpose": "## Cellpose settings",
    "live": "## Limits for a running acquisition",
}
ROW = re.compile(r"^\| `([a-z0-9_]+)` \| ([^|]*) \|", re.M)


def documented(section: str) -> dict[str, str]:
    """The setting rows of one section of the page: name -> default cell."""
    text = PAGE.read_text(encoding="utf-8")
    start = text.index(SECTIONS[section])
    end = text.find("\n## ", start + 1)
    rows = ROW.findall(text[start : end if end != -1 else None])
    names = [name for name, _ in rows]
    assert len(names) == len(set(names)), f"a {section} setting has two rows"
    return {name: cell.strip() for name, cell in rows}


def toml_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(item) for item in value) + "]"
    return repr(value)


def test_every_declared_setting_has_one_row_with_its_default():
    declared = tomllib.loads(DEFAULTS.read_text(encoding="utf-8"))
    for section in SECTIONS:
        rows = documented(section)
        assert set(rows) == set(declared[section]), section
        for name, entry in declared[section].items():
            cell = rows[name]
            if "default" in entry:
                assert cell.startswith(f"`{toml_value(entry['default'])}`"), (name, cell)
            else:
                assert cell.startswith("unset"), (name, cell)
