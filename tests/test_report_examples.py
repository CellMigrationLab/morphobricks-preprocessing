"""The example texts of the text bank say what the report pages say today."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from report_examples import EXAMPLES, FOLDER, other_texts, page, text  # noqa: E402
from text_outside_bank import sentences  # noqa: E402


def _words(said: str) -> list[str]:
    """Return the lines with every number as 0: a changed value is not a changed text."""
    return [re.sub(r"[-−]?\d[\d.,]*", "0", line) for line in said.splitlines()]


PACKAGE = FOLDER.parents[1]
ELSEWHERE = re.compile("notebook|cli|live_|testing|tiff_incomplete|masks/read")
"""Modules whose words are of the command line or the notebook, or say why a file cannot be read."""


def _written_in_python(shown: str) -> list[str]:
    """Return the words of a page that stand in a string of the package and not in the bank."""
    bank = " ".join(path.read_text(encoding="utf-8") for path in FOLDER.parent.glob("*.toml"))
    bank, shown = " ".join(bank.replace("\\\n", "").split()), " ".join(shown.split())
    found = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if ELSEWHERE.search(path.relative_to(PACKAGE).as_posix()):
            continue
        for line, said in sentences(path.read_text(encoding="utf-8"), 3):
            for part in map(str.strip, said.split("{}")):
                words = len(re.findall("[A-Za-z]{2,}", part)) >= 3 and " " in part
                if words and part in shown and part not in bank:
                    found.append(f"{path.name}:{line}: {part}")
    return found


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_example_is_the_text_of_the_page(name):
    written = (FOLDER / f"{name}.md").read_text(encoding="utf-8")
    shown = text(page(EXAMPLES[name]))
    assert _written_in_python(shown) == [], "write these words in report_text/"
    assert _words(shown) == _words(written), "run: python tools/report_examples.py"


def test_every_example_file_has_its_images():
    assert {path.stem for path in FOLDER.glob("*.md")} == {*EXAMPLES, "other_texts"}


def test_every_text_of_the_bank_can_be_read_in_an_example():
    shown = "".join((FOLDER / f"{name}.md").read_text(encoding="utf-8") for name in EXAMPLES)
    written = (FOLDER / "other_texts.md").read_text(encoding="utf-8")
    assert other_texts(shown) == written, "run: python tools/report_examples.py"
