"""The complete examples of ``docs/advanced/masks.md`` run as written, on synthetic data.

Each runs in a fresh folder holding the inputs the page draws: the registered dataset of the
first analysis and its masks folder, or the registered H&E dataset, or the ``layouts`` dataset
for Cellpose. Where the page gives the command line too, both routes run on copies of the same
files and every file they write in the output folder is compared (Spec ADR 0014 G10). The H&E
examples need scikit-image (the ``he-mask`` extra) and the Cellpose example Cellpose (never
installed by the tests): each has its own test, so a missing optional dependency skips only it.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from doc_examples import (
    ADVANCED,
    assert_same,
    experiment,
    layouts,
    run_cli,
    run_python,
    written,
)
from he_tissue_tree import IDENTITY_PATCH, identities, synthetic_he
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)

PAGE = ADVANCED / "masks.md"
DESCRIBE = ADVANCED / "describe-your-experiment.md"
PYTHON = ADVANCED / "python.md"
OUT = "my_experiment_MorphoBricks_Preprocessing"


def _masks(folder: Path) -> None:
    """``my_masks`` as the page draws it: Cells (instances) and Tissue (binary) per image."""
    for image in sorted((folder / "my_experiment").rglob("*.tif")):
        relative = image.relative_to(folder / "my_experiment")
        cells = np.zeros((16, 16), np.uint8)
        cells[2:6, 2:6], cells[8:12, 8:14] = 1, 2
        for kind, data in (("Cells", cells), ("Tissue", (cells > 0).astype(np.uint8))):
            path = folder / "my_masks" / kind / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            tifffile.imwrite(path, data, photometric="minisblack")


def _source(folder: Path) -> Path:
    """The first analysis's images and the masks folder, once, to copy for each route."""
    experiment(folder)
    _masks(folder)
    return folder


def _route(source: Path, folder: Path, monkeypatch) -> Path:
    """A copy of the inputs, made current; each route registers its own dataset from it."""
    shutil.copytree(source, folder)
    monkeypatch.chdir(folder)
    return folder


def test_existing_masks_and_their_conversion_from_python_and_the_cli(tmp_path, monkeypatch):
    source = _source(tmp_path / "source")
    routes, converted = {}, {}
    for route in ("python", "cli"):
        folder = _route(source, tmp_path / route, monkeypatch)
        assert run_python(PYTHON, "quick-start")["result"].written  # the registered dataset
        if route == "python":
            run_python(PAGE, "existing-masks")
            run_python(PAGE, "convert-mask")
        else:
            run_cli(PAGE, "existing-masks-cli")
            run_cli(PAGE, "convert-mask-cli")
        inputs = mp.RunInputs.open(folder / OUT)
        assert {"Cells", "Tissue", "TissueRegions"} <= set(inputs.manifest.masks["types"])
        assert (folder / OUT / mp.MASK_REPORT_FILENAME).is_file()
        # Review B6: the page compared below (G10) is the one the mask step wrote, with its
        # relationships bound to the recorded masks.
        page = (folder / OUT / "report.html").read_text(encoding="utf-8")
        assert "written by the mask step" in page
        assert "Written to mask_relationships.json, SHA-256" in page
        converted[route] = sorted(
            (path.relative_to(folder).as_posix(), path.read_bytes())
            for path in (folder / "my_masks" / "TissueRegions").rglob("*.tif")
        )
        roots = (folder / "my_experiment", folder / "my_masks")
        routes[route] = written(folder / OUT, *roots, generated=True)
    assert converted["python"] and converted["python"] == converted["cli"]
    assert_same(routes)


def _he_images(folder: Path) -> Path:
    for core in ("core_a", "core_b"):
        path = folder / "he" / core / "a.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, synthetic_he()[0], photometric="rgb")
    return folder


def _he_registered() -> None:
    """The page's starting point: the registered and preprocessed RGB dataset ``he``."""
    statements = mp.FastStatements(
        channels=("R", "G", "B"),
        image_type="rgb",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-12-04",
    )
    assert mp.register_dataset(mp.scan_dataset("he"), statements).published
    assert mp.preprocess_dataset(mp.plan_preprocessing("he"), image_type="rgb").written


def test_he_tissue_masks_from_python_and_the_cli(tmp_path, monkeypatch):
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    source = _he_images(tmp_path / "source")
    routes, masks = {}, {}
    for route in ("python", "cli"):
        folder = _route(source, tmp_path / route, monkeypatch)
        _he_registered()
        if route == "python":
            run_python(PAGE, "he-tissue-masks")
        else:
            run_cli(PAGE, "he-tissue-masks-cli")
        out = folder / "he_MorphoBricks_Preprocessing"
        assert "HETissue" in mp.RunInputs.open(out).manifest.masks["types"]
        masks[route] = sorted(
            (path.relative_to(folder).as_posix(), path.read_bytes())
            for path in (folder / "he_masks" / "HETissue").rglob("*.tif")
        )
        routes[route] = written(out, folder / "he", folder / "he_masks", generated=True)
    assert masks["python"] and masks["python"] == masks["cli"]
    assert_same(routes)


def test_cellpose_from_python(tmp_path, monkeypatch):
    if importlib.util.find_spec("cellpose") is None:
        pytest.skip("Cellpose is optional and never installed by the tests")
    monkeypatch.chdir(tmp_path)
    layouts(tmp_path)
    run_python(DESCRIBE, "strict-layouts")  # the page's starting point
    found = run_python(PAGE, "cellpose")
    assert found["done"].complete and found["result"].written and found["checked"].ok
    masks = sorted(p.relative_to(tmp_path / "my_masks").as_posix()
                   for p in (tmp_path / "my_masks").rglob("*.tif"))  # fmt: skip
    expected = [f"Cells/{c}/repeat_01/field_0{j}.tif" for c in ("ctrl", "treated") for j in (1, 2)]
    assert masks == expected
    inputs = mp.RunInputs.open(tmp_path / "layouts_MorphoBricks_Preprocessing")
    assert inputs.mask_types() == ("Cells",)
