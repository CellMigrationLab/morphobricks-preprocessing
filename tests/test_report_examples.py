"""The example texts of the text bank say what the report pages say today."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

import pytest

from morphobricks_preprocessing import report_page
from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.report_findings import FINDINGS_FILENAME
from morphobricks_preprocessing.report_page_card import answer_lines
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_sections import drawn, words

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from report_examples import EXAMPLES, FOLDER, other_texts, page, text  # noqa: E402
from report_page_rules import check_page  # noqa: E402
from text_outside_bank import sentences  # noqa: E402

COVERAGE = FOLDER.parent / "coverage.toml"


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


def _claims_what_ran(rows) -> None:
    """No section names a check that was not made, and none is ticked for less than all."""
    for row in rows:
        cover, checks = row.coverage, words(row.section).get("checks", {})
        if cover is None or row.warned or not row.shown:
            continue
        said = " ".join(line for line in answer_lines(row) if line not in row.part.answer)
        if not (cover.done or cover.partly):
            assert row.mark == "none" and "not found: " not in said, said
        claimed = said.partition("not found: ")[2].partition(". ")[0]
        for part, check in checks.items():
            assert cover.parts is None or part in cover.parts or check not in claimed, said
        assert row.mark != "ok" or not cover.unmade and cover.done == cover.total, said


def _counts_the_repeats(shown: str, files) -> None:
    """The legend of a channel's map has no more repeats than hold the channel."""
    for channel, n in re.findall(
        r"Biological repeats compared with each other, (\S+)\. .*? n = (?:\d+ to )?(\d+) bio", shown
    ):
        held = {f.labels[:2] for f in files if channel in f.channel_ids}
        assert int(n) <= max(Counter(condition for condition, _ in held).values()), channel


def _captions_agree(shown: str, files) -> None:
    """The file a caption names lies in the condition and the repeat that it says."""
    held = {(f.relative_path.rsplit("/", 1)[-1], *f.labels[:2]) for f in files}
    title = "(?:A typical one of the same repeat|One of another repeat, to compare)"
    said = title + r" (\S+) · ([^,·]+), (\S+) ·"
    for name, condition, repeat in re.findall(said, shown, re.M):
        assert (name.rsplit("/", 1)[-1], condition, repeat) in held


def _lists_every_finding(shown: str, rows, recorded) -> None:
    """The page and ``report_findings.json`` hold the same findings."""
    listed = [(a.about.code, a.title) for r in rows for _, a in (*r.warned, *r.noted)]
    told = [(f["code"], f["title"]) for part in ("findings", "others") for f in recorded[part]]
    assert sorted(told) == sorted(listed)
    table = shown.partition("what was found | section |")[2]
    titles = re.findall(r"^\d+ \| (.+?)(?: \(note\))? \| ", table.partition("\n## ")[0], re.M)
    assert sorted(titles) == sorted(" ".join(title.split()) for _, title in listed)


def _can_be_read_without_the_page(recorded) -> None:
    """Other programs show these sentences: each ends once, and none names a part of the page."""
    told = [f["title"] for part in ("findings", "others") for f in recorded[part]]
    for said in (*told, *recorded["not_checked"]):
        assert not re.search(r"\.\.|\.[;:]", said), said
        assert not re.search(r"\b(Details|this page|the page|sections?|figure)\b", said), said


def test_no_reason_for_a_check_not_made_names_a_part_of_the_page():
    """They are exported too, also those that no example has (``not_checked``)."""
    reasons = str([texts("image_findings")("reasons"), tomllib.loads(COVERAGE.read_text("utf-8"))])
    assert not re.search(r"\b(Details|this page|the page|sections?|figure)\b", reasons)


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_example_is_the_text_of_the_page(name, tmp_path, monkeypatch):
    seen = []
    whole = report_page._html

    def html(inputs, drawing, shown):
        seen.append((inputs, drawing[0]))
        return whole(inputs, drawing, shown)

    monkeypatch.setattr(report_page, "_html", html)
    written = (FOLDER / f"{name}.md").read_text(encoding="utf-8")
    markup = page(EXAMPLES[name], tmp_path)
    check_page(markup)
    shown = text(markup)
    inputs, rows = seen[-1]
    files = inputs.manifest.files
    _claims_what_ran(drawn(rows, inputs, Figures([], 0, [])))
    _counts_the_repeats(shown, files)
    _captions_agree(shown, files)
    recorded = json.loads((tmp_path / "output" / FINDINGS_FILENAME).read_text(encoding="utf-8"))
    _lists_every_finding(shown, rows, recorded)
    _can_be_read_without_the_page(recorded)
    assert _written_in_python(shown) == [], "write these words in report_text/"
    assert _words(shown) == _words(written), "run: python tools/report_examples.py"


def test_every_example_file_has_its_images():
    assert {path.stem for path in FOLDER.glob("*.md")} == {*EXAMPLES, "other_texts"}


def test_every_text_of_the_bank_can_be_read_in_an_example():
    shown = "".join((FOLDER / f"{name}.md").read_text(encoding="utf-8") for name in EXAMPLES)
    written = (FOLDER / "other_texts.md").read_text(encoding="utf-8")
    assert other_texts(shown) == written, "run: python tools/report_examples.py"
