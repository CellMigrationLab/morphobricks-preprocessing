"""The complete examples of the advanced pages run as written, on synthetic data.

Each example is found by its stable marker (``<!-- example: NAME -->``, ``tests/doc_examples.py``),
not by its position, and runs in a fresh folder holding the inputs its page draws (and, where
the page says so, the registered dataset of the quick start). Where a page gives the command
line too, both routes run on copies of the same images and every file they write is compared.

The H&E example needs scikit-image (the ``he-mask`` extra) and the Cellpose example Cellpose
(never installed by the tests): each has its own test, so a missing optional dependency skips
only that example.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from doc_examples import (
    ADVANCED,
    assert_same,
    commands,
    copy,
    examples,
    experiment,
    run_cli,
    run_command,
    run_python,
    written,
)
from he_tissue_tree import IDENTITY_PATCH, identities, synthetic_he
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)
from test_python_api import _ome

PYTHON = ADVANCED / "python.md"
DESCRIBE = ADVANCED / "describe-your-experiment.md"
SETTINGS = ADVANCED / "settings.md"
OUT = "my_experiment_MorphoBricks_Preprocessing"

# Every marked example of each page, and so every test below: a new example is added here.
DOCUMENTED = {
    PYTHON: {
        "quick-start",
        "changing-description",
        "reusing",
        "masks",
        "he-tissue-masks",
        "cellpose",
    },  # fmt: skip
    DESCRIBE: {"explicit-ids", "explicit-ids-cli", "explicit-pairing", "strict-layouts"},
    SETTINGS: {"settings-workflow", "settings-workflow-cli"},
}


def _registered(folder: Path, monkeypatch) -> None:
    """A fresh folder with the quick start's experiment, registered and run by the quick start."""
    experiment(folder)
    monkeypatch.chdir(folder)
    namespace = run_python(PYTHON, "quick-start")
    assert namespace["result"].written


def _masks(root: Path, experiment_root: Path) -> None:
    for image in sorted(experiment_root.rglob("*.tif")):
        data = np.zeros((16, 16), np.int32)
        data[2:6, 2:6], data[8:12, 8:14] = 1, 2
        path = root / "cells" / image.relative_to(experiment_root)
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, data, photometric="minisblack")


def test_every_marked_example_is_tested_and_every_python_block_is_marked():
    for page, names in DOCUMENTED.items():
        assert set(examples(page)) == names, page.name
        text = page.read_text(encoding="utf-8")
        assert text.count("```python") == sum(not n.endswith("-cli") for n in names), page.name


def test_the_quick_start_runs(tmp_path, monkeypatch):
    _registered(tmp_path, monkeypatch)
    assert mp.RunInputs.open(tmp_path / OUT).output_folder == tmp_path / OUT


def test_changing_a_published_description(tmp_path, monkeypatch):
    _registered(tmp_path, monkeypatch)
    for condition in ("ctrl", "treated"):  # "a new repeat_2 folder was added in each condition"
        for j in (1, 2):
            _ome(tmp_path / "my_experiment" / condition / "repeat_2" / f"image_0{j}.tif", seed=j)
    run_python(PYTHON, "changing-description")
    published = mp.scan_dataset("my_experiment").description
    assert set(published.repeats) == {"repeat_1", "repeat_2"}


def test_reusing_a_registered_dataset_reads_nothing_again(tmp_path, monkeypatch):
    _registered(tmp_path, monkeypatch)
    again = run_python(PYTHON, "reusing")["again"]
    assert again.written and again.read == () and len(again.unchanged) == 4


def test_masks_from_python(tmp_path, monkeypatch):
    _registered(tmp_path, monkeypatch)
    _masks(tmp_path / "my_masks", tmp_path / "my_experiment")
    run_python(PYTHON, "masks")
    assert (tmp_path / OUT / mp.MASK_REPORT_FILENAME).is_file()


def test_he_tissue_masks_from_python(tmp_path, monkeypatch):
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    monkeypatch.chdir(tmp_path)
    for core in ("core_a", "core_b"):
        path = tmp_path / "he" / core / "a.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, synthetic_he()[0], photometric="rgb")
    statements = mp.FastStatements(  # the page's prerequisite: a described and run H&E dataset
        channels=("R", "G", "B"),
        image_type="rgb",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-12-04",
    )
    assert mp.register_dataset(mp.scan_dataset("he"), statements).published
    assert mp.preprocess_dataset(mp.plan_preprocessing("he"), image_type="rgb").written
    run_python(PYTHON, "he-tissue-masks")
    assert (tmp_path / "he_masks" / "HETissue").is_dir()


def test_cellpose_from_python(tmp_path, monkeypatch):
    if importlib.util.find_spec("cellpose") is None:
        pytest.skip("Cellpose is optional and never installed by the tests")
    monkeypatch.chdir(tmp_path)
    _layouts(tmp_path)
    run_python(DESCRIBE, "strict-layouts")
    done = run_python(PYTHON, "cellpose")["done"]
    assert done.counts


def _layouts(folder: Path) -> None:
    for condition in ("ctrl", "treated"):
        names = ("DAPI", "Actin") if condition == "ctrl" else ("Actin", "DAPI", "FN")
        for j in (1, 2):
            _ome(folder / "layouts" / condition / "repeat_1" / f"i{j}.tif", names, seed=j)


# --- Describe your experiment -------------------------------------------------------------


def test_explicit_ids_are_the_same_from_python_and_the_cli(tmp_path, monkeypatch):
    source = experiment(tmp_path / "source", "ids_experiment", ("control", "treated"))
    routes = {}
    for route in ("python", "cli"):
        folder = tmp_path / route
        root = copy(source, folder)
        monkeypatch.chdir(folder)
        if route == "python":
            run_python(DESCRIBE, "explicit-ids")
        else:
            run_cli(DESCRIBE, "explicit-ids-cli")
        output = folder / "ids_experiment_MorphoBricks_Preprocessing"
        description = mp.scan_dataset("ids_experiment").description
        assert set(description.conditions) == {"ctrl", "treated"}
        routes[route] = written(output, root, run=False)
    assert_same(routes)


def test_explicit_pairing_groups_the_paired_folders(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for condition, repeats in (("ctrl", ("day_1", "day_3")), ("treated", ("day_2", "day_3"))):
        for repeat in repeats:
            _ome(tmp_path / "paired_later" / condition / repeat / "field_01.tif")
    run_python(DESCRIBE, "explicit-pairing")
    output = tmp_path / "paired_later_MorphoBricks_Preprocessing"
    rows = (output / "experiment_design.csv").read_text().splitlines()[1:]
    groups = {tuple(row.split(",")[:3]) for row in rows}
    assert ("treated", "day_2", "day_1") in groups and ("ctrl", "day_1", "day_1") in groups
    plan = mp.plan_preprocessing("paired_later")
    assert plan.ready and mp.preprocess_dataset(plan).written


def test_different_channel_layouts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _layouts(tmp_path)
    result = run_python(DESCRIBE, "strict-layouts")["result"]
    assert result.written
    assert (tmp_path / "layouts_MorphoBricks_Preprocessing" / "plane_histograms.parquet").exists()


# --- Settings -----------------------------------------------------------------------------


def test_the_settings_workflow_is_the_same_from_python_and_the_cli(tmp_path, monkeypatch):
    source = experiment(tmp_path / "source")
    routes, saved = {}, {}
    for route in ("python", "cli"):
        folder = tmp_path / route
        root = copy(source, folder)
        monkeypatch.chdir(folder)
        assert run_python(PYTHON, "quick-start")["result"].written  # the registered dataset
        if route == "python":
            run_python(SETTINGS, "settings-workflow")
        else:
            first, second = commands(SETTINGS, "settings-workflow-cli")
            run_command(first)
            text = (folder / "lab.toml").read_text(encoding="utf-8")  # the edit the page asks for
            for old, new in (("workers = \"auto\"", "workers = 2"),
                             ("outlier_limit = 3.0", "outlier_limit = 4.0")):  # fmt: skip
                assert text.count(old) == 1, old
                text = text.replace(old, new)
            (folder / "lab.toml").write_text(text, encoding="utf-8")
            run_command(second)
        saved[route] = (folder / "lab.toml").read_bytes()
        manifest = mp.read_manifest(folder / OUT / "run_manifest.json")
        assert manifest.intensity_checks.outlier_limit == 4.0
        routes[route] = written(folder / OUT, root)
    assert saved["python"] == saved["cli"]
    assert_same(routes)
