"""The example texts of the text bank say what the report pages say today."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from report_examples import EXAMPLES, FOLDER, page, text  # noqa: E402


def _words(said: str) -> list[str]:
    """Return the lines with every number as 0: a changed value is not a changed text."""
    return [re.sub(r"[-−]?\d[\d.,]*", "0", line) for line in said.splitlines()]


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_example_is_the_text_of_the_page(name):
    written = (FOLDER / f"{name}.md").read_text(encoding="utf-8")
    assert _words(text(page(EXAMPLES[name]))) == _words(written), (
        "run: python tools/report_examples.py"
    )


def test_every_example_file_has_its_images():
    assert {path.stem for path in FOLDER.glob("*.md")} == set(EXAMPLES)
