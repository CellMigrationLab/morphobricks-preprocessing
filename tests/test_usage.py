"""``docs/usage.md`` works as written: its first analysis runs on a fixture (Spec ADR 0016 S2).

The block under ``<!-- usage: first-analysis -->`` is a copy of the Python guide's quick start
(``docs/advanced/python.md``, block 1, which ``tests/test_python_docs.py`` runs too). This test
keeps the two byte-identical, so the copy cannot drift, and runs the copy on the experiment the
guide draws: two conditions, one biological repeat, two images each.
"""

from __future__ import annotations

import re
from pathlib import Path

import morphobricks_preprocessing as mp
from test_python_api import _ome

DOCS = Path(__file__).resolve().parents[1] / "docs"
MARKER = "<!-- usage: first-analysis -->"


def first_analysis() -> str:
    """Return the code of the marked block of ``docs/usage.md``."""
    text = (DOCS / "usage.md").read_text(encoding="utf-8")
    found = re.search(re.escape(MARKER) + r"\n```python\n(.*?)```", text, re.S)
    assert found, f"no python block directly under {MARKER}"
    return found.group(1)


def test_the_first_analysis_is_the_python_guide_s_tested_quick_start():
    guide = (DOCS / "advanced" / "python.md").read_text(encoding="utf-8")
    assert first_analysis() == re.findall(r"```python\n(.*?)```", guide, re.S)[0]


def test_the_first_analysis_runs_on_the_experiment_the_guide_draws(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            _ome(tmp_path / "my_experiment" / condition / "repeat_1" / f"image_0{j}.tif", seed=j)
    namespace: dict = {}
    exec(compile(first_analysis(), "docs/usage.md first analysis", "exec"), namespace)
    result = namespace["result"]
    output = tmp_path / "my_experiment_MorphoBricks_Preprocessing"
    assert Path(result.output_folder) == output
    assert result.written is True
    assert len(result.read) == 4
    assert (output / "morphobricks.toml").is_file()
    assert (output / "plane_histograms.parquet").is_file()
    assert mp.RunInputs.open(output).output_folder == output
