"""``docs/output-tables.md`` names every column a run writes, each with a meaning and a unit."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest
from morphobricks_normalization import image_summaries, read_plane_histograms

from doc_examples import registered
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import output_tables  # noqa: E402


def documented(heading: str) -> list[str]:
    """The columns of the section under ``heading``; each has a meaning and a unit."""
    section = output_tables.page().split(f"\n## {heading}\n")[1].split("\n## ")[0]
    rows = [line.split("|") for line in section.splitlines() if line.startswith("| `")]
    assert all(row[2].strip() and row[3].strip() for row in rows)
    return [row[1].strip().strip("`") for row in rows]


def test_the_page_is_up_to_date():
    written = output_tables.PAGE.read_text(encoding="utf-8")
    assert written == output_tables.page(), "run: python tools/output_tables.py"


def test_the_page_names_every_table_of_a_run_and_its_columns(tmp_path, monkeypatch):
    registered(tmp_path, monkeypatch)
    (output,) = tmp_path.glob("*_MorphoBricks_Preprocessing")
    tables = {p.name for p in output.iterdir() if p.suffix in {".csv", ".parquet"}}
    assert tables == {"plane_histograms.parquet", "image_qc.csv", "experiment_design.csv"}
    for name in ("image_qc.csv", "experiment_design.csv"):
        with open(output / name, newline="", encoding="utf-8") as handle:
            assert documented(f"`{name}`") == next(csv.reader(handle)), name
    (summary, *_) = image_summaries(read_plane_histograms(output / "plane_histograms.parquet"))
    wanted = documented("One row per image")
    shared = [name for name in wanted if "<ID>" not in name]
    channels = [
        name.replace("<ID>", i) for i in summary.channels for name in wanted if "<ID>" in name
    ]
    assert set(summary.to_row()) == {*shared, *channels}


def test_a_column_without_a_meaning_is_refused(monkeypatch):
    monkeypatch.setitem(output_tables.QC, "entropy", ("", "bits"))
    with pytest.raises(ValueError, match="entropy"):
        output_tables.page()
