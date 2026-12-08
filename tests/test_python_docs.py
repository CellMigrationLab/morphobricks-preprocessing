"""The Python guide (``docs/advanced/python.md``) runs as written, on synthetic data.

Each ``python`` block is executed in order in one folder holding the datasets it names, so the
documented examples cannot drift from the code. The Cellpose block runs only where Cellpose is
installed (it is not a dependency); the H&E block needs scikit-image (the ``he-mask`` extra).
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from he_tissue_tree import IDENTITY_PATCH, identities, synthetic_he
from test_python_api import _ome

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "advanced" / "python.md"


def blocks() -> list[str]:
    return re.findall(r"```python\n(.*?)```", GUIDE.read_text(encoding="utf-8"), re.S)


def _masks(root: Path, experiment: Path) -> None:
    for image in sorted(experiment.rglob("*.tif")):
        data = np.zeros((16, 16), np.int32)
        data[2:6, 2:6], data[8:12, 8:14] = 1, 2
        path = root / "cells" / image.relative_to(experiment)
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, data, photometric="minisblack")


def _datasets(folder: Path) -> None:
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            _ome(folder / "my_experiment" / condition / "repeat_1" / f"image_0{j}.tif", seed=j)
            names = ("DAPI", "Actin") if condition == "ctrl" else ("Actin", "DAPI", "FN")
            _ome(folder / "layouts" / condition / "repeat_1" / f"i{j}.tif", names, seed=j)
    for core in ("core_a", "core_b"):
        path = folder / "he" / core / "a.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, synthetic_he()[0], photometric="rgb")


def _before(index: int, folder: Path) -> None:
    """Change the folders as the guide's text says before a block."""
    if index == 2:  # "a new repeat_2 folder was added in each condition"
        for condition in ("ctrl", "treated"):
            for j in (1, 2):
                path = folder / "my_experiment" / condition / "repeat_2" / f"image_0{j}.tif"
                _ome(path, seed=20 + j)
    if index == 3:
        _masks(folder / "my_masks", folder / "my_experiment")
    if index == 4:  # a described and preprocessed H&E run
        statements = mp.FastStatements(
            channels=("R", "G", "B"),
            image_type="rgb",
            accept_ids=True,
            comparable=True,
            confirmed_on="2026-12-04",
        )
        assert mp.register_dataset(mp.scan_dataset("he"), statements).published
        assert mp.preprocess_dataset(mp.plan_preprocessing("he"), image_type="rgb").written


def test_the_guide_has_the_documented_blocks():
    assert len(blocks()) == 6


def test_every_block_of_the_guide_runs(tmp_path, monkeypatch):
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    monkeypatch.chdir(tmp_path)
    _datasets(tmp_path)
    for index, code in enumerate(blocks()):
        if "segment_dataset" in code and importlib.util.find_spec("cellpose") is None:
            continue  # Cellpose is optional, never installed by the tests
        _before(index, tmp_path)
        exec(compile(code, f"{GUIDE.name} block {index + 1}", "exec"), {})
    published = mp.scan_dataset("my_experiment").description
    assert set(published.repeats) == {"repeat_1", "repeat_2"}  # the reopening example published
    assert (tmp_path / "layouts_MorphoBricks_Preprocessing" / "plane_histograms.parquet").exists()
    report = tmp_path / "my_experiment_MorphoBricks_Preprocessing" / mp.MASK_REPORT_FILENAME
    assert report.is_file()
    assert (tmp_path / "he_masks" / "HETissue").is_dir()
