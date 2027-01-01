"""The complete examples of the advanced pages run as written, on synthetic data.

Each example is found by its stable marker (``<!-- example: NAME -->``, ``tests/doc_examples.py``),
not by its position, and runs in a fresh folder holding the inputs its page draws (and, where
the page says so, the registered dataset of the quick start). Where a page gives the command
line too, both routes run on copies of the same images and every file they write is compared.

The masks examples run in ``tests/test_masks_docs.py`` and the calibration and conversion
examples in ``tests/test_calibration_docs.py``; ``DOCUMENTED`` below lists the examples of every
advanced page, so one test checks that each is marked and run.
"""

from __future__ import annotations

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import morphobricks_preprocessing as mp
from cellpose_stub import install
from doc_examples import (
    ADVANCED,
    assert_same,
    commands,
    copy,
    examples,
    experiment,
    layouts,
    registered,
    run_cli,
    run_command,
    run_python,
    written,
)
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.testing import make_clean_run
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)
from test_python_api import _ome
from zarr_tree import zarr_major

PYTHON = ADVANCED / "python.md"
DESCRIBE = ADVANCED / "describe-your-experiment.md"
SETTINGS = ADVANCED / "settings.md"
OUTPUTS = ADVANCED / "outputs-and-quality-control.md"
HISTOGRAMS = ADVANCED / "histogram-table.md"
OUT = "my_experiment_MorphoBricks_Preprocessing"

# Every marked example of every advanced page, and so every test that runs it: a new example is
# added here. The masks and calibration examples run in their own test modules.
DOCUMENTED = {
    PYTHON: {
        "quick-start", "changing-description", "reusing",
        "one-field", "one-field-cellpose", "field-session", "field-messages",
        "open-image", "prepare-folder", "image-bank", "image-bank-join",
    },
    DESCRIBE: {"explicit-ids", "explicit-ids-cli", "explicit-pairing", "strict-layouts"},
    SETTINGS: {"settings-workflow", "settings-workflow-cli"},
    OUTPUTS: {"review-output"},
    HISTOGRAMS: {"histogram-table"},
    ADVANCED / "masks.md": {
        "existing-masks", "existing-masks-cli", "convert-mask", "convert-mask-cli",
        "he-tissue-masks", "he-tissue-masks-cli", "cellpose",
    },
    ADVANCED / "calibration-and-conversion.md": {
        "calibration", "calibration-cli", "named-axis-copies", "named-axis-copies-cli",
        "keep-z-stacks", "keep-z-stacks-cli", "projection", "projection-cli",
        "ome-zarr-rgb", "ome-zarr-rgb-cli",
    },
}  # fmt: skip


@pytest.mark.parametrize("page", DOCUMENTED, ids=lambda page: page.name)
def test_every_marked_example_is_tested_and_every_python_block_is_marked(page):
    names = DOCUMENTED[page]
    assert set(examples(page)) == names, page.name
    text = page.read_text(encoding="utf-8")
    assert text.count("```python") == sum(not n.endswith("-cli") for n in names), page.name


def test_the_quick_start_runs(tmp_path, monkeypatch):
    registered(tmp_path, monkeypatch)
    assert mp.RunInputs.open(tmp_path / OUT).output_folder == tmp_path / OUT


def test_changing_a_published_description(tmp_path, monkeypatch):
    registered(tmp_path, monkeypatch)
    for condition in ("ctrl", "treated"):  # "a new repeat_02 folder was added in each condition"
        for j in (1, 2):
            _ome(tmp_path / "my_experiment" / condition / "repeat_02" / f"field_0{j}.tif", seed=j)
    run_python(PYTHON, "changing-description")
    published = mp.scan_dataset("my_experiment").description
    assert set(published.repeats) == {"repeat_01", "repeat_02"}


def test_one_new_image_is_registered_as_a_run_of_its_own(tmp_path, monkeypatch):
    registered(tmp_path, monkeypatch)
    _ome(tmp_path / "my_experiment" / "treated" / "repeat_01" / "field_03.tif", seed=3)
    found = run_python(PYTHON, "one-field")
    image = "treated/repeat_01/field_03.tif"
    assert [f.relative_path for f in found["inputs"].manifest.files] == [image]


def test_a_new_image_gives_its_messages(tmp_path, monkeypatch, capsys):
    registered(tmp_path, monkeypatch)
    _ome(tmp_path / "my_experiment" / "treated" / "repeat_01" / "field_03.tif", seed=3)
    found = run_python(PYTHON, "field-messages")
    assert "not_compared_yet" in capsys.readouterr().out
    assert found["field"].left_out == ()


@pytest.mark.parametrize("example", ["one-field-cellpose", "field-session"])
def test_one_new_image_is_segmented_as_the_others_were(tmp_path, monkeypatch, example):
    registered(tmp_path, monkeypatch)
    install(monkeypatch, tmp_path)  # a stand-in Cellpose
    channel = mp.RunInputs.open(tmp_path / OUT).fovs()[0].channel_ids[0]
    cells = wf.SegmentationChoice(
        mask_type="Cells", channels=(channel,), model="cpsam_v2", device="cpu"
    )
    assert wf.segment_dataset(OUT, cells, masks_folder="my_masks").complete
    wf.register_masks(OUT, {"Cells": "instances"}, masks_folder="my_masks")
    assert mp.preprocess_dataset(
        mp.plan_preprocessing("my_experiment", masks_folder="my_masks")
    ).written
    image = "treated/repeat_01/field_03.tif"
    _ome(tmp_path / "my_experiment" / image, seed=3)
    run_python(PYTHON, example)
    assert (tmp_path / "my_masks" / "Cells" / image).is_file()


def test_the_open_image_becomes_a_run_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    found = run_python(PYTHON, "open-image")
    assert found["prepared"].warnings == ()
    folder = tmp_path / "results" / "field 01_open_image"
    assert {path.name for path in folder.iterdir()} == {
        "experiment",
        "masks",
        "open_image.json",
        "preprocessing",
    }
    assert set(found["inputs"].mask_semantics()) == {"Cells", "Region"}


def test_a_folder_is_checked_then_prepared(tmp_path, monkeypatch, capsys):
    experiment(tmp_path)
    monkeypatch.chdir(tmp_path)
    found = run_python(PYTHON, "prepare-folder")
    assert [(row.condition, row.images) for row in found["found"].table] == [
        ("ctrl", 2),
        ("treated", 2),
    ]
    assert len(mp.RunInputs.open(tmp_path / "results" / OUT).fovs()) == 4


def test_reusing_a_registered_dataset_reads_nothing_again(tmp_path, monkeypatch):
    registered(tmp_path, monkeypatch)
    again = run_python(PYTHON, "reusing")["again"]
    assert again.written and again.read == () and len(again.unchanged) == 4


@pytest.mark.skipif(zarr_major() < 3, reason="the bank is OME-NGFF 0.5")
def test_the_image_bank_example_reads_an_object(tmp_path, monkeypatch):
    make_clean_run(tmp_path / "made", mask_types=("cells",))
    (tmp_path / "made" / "output").rename(tmp_path / OUT)
    monkeypatch.chdir(tmp_path)
    made = run_python(PYTHON, "image-bank")
    assert made["number"] in made["view"].outlines["cells"]
    assert made["corner"].pixels.shape[-2:] == (8, 8)
    # The first columns of a real table of measurements, in its order and types.
    rows = made["bank"].objects.to_pylist()
    texts = ("condition", "biological_repeat", "technical_repeat", "position_id", "repeat_group",
             "condition_id", "technical_repeat_id")  # fmt: skip
    types = [(name, pa.string()) for name in texts] + [("t", pa.int64()), ("z", pa.int64())]
    types += [("object_set", pa.string()), ("label_id", pa.int64()), ("cells__area", pa.float64())]
    types += [("cells__center_x", pa.float64()), ("cells__center_y", pa.float64())]
    same = {"repeat_group": "biological_repeat", "condition_id": "condition"}
    same |= {"technical_repeat_id": "technical_repeat", "object_set": "mask_type"}
    same |= {"cells__center_x": "center_x", "cells__center_y": "center_y"}
    measured = [
        {name: row.get(same.get(name, name), float(n)) for name, _ in types}
        for n, row in enumerate(rows)
    ]
    table = pa.Table.from_pylist(measured[::-1], schema=pa.schema(types))
    pq.write_table(table, "my_measurements.parquet")
    made = run_python(PYTHON, "image-bank-join")
    assert made["joined"].num_rows == len(rows)
    last = tuple(rows[-1][edge] for edge in ("y0", "y1", "x0", "x1"))
    assert made["view"].bounds == last and made["largest"]["label_id"] == rows[-1]["label_id"]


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
    layouts(tmp_path)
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
            (folder / "lab.toml").write_text(text, encoding="utf-8", newline="\n")  # as saved
            run_command(second)
        saved[route] = (folder / "lab.toml").read_bytes()
        manifest = mp.read_manifest(folder / OUT / "run_manifest.json")
        assert manifest.intensity_checks.outlier_limit == 4.0
        routes[route] = written(folder / OUT, root)
    assert saved["python"] == saved["cli"]
    assert_same(routes)


# --- Outputs and quality control ----------------------------------------------------------


def test_reviewing_an_output_folder_reads_its_checks_and_opens_it(tmp_path, monkeypatch):
    registered(tmp_path, monkeypatch)
    names = run_python(OUTPUTS, "review-output")
    result = mp.preprocess_dataset(mp.plan_preprocessing("my_experiment"))  # the run's own report
    assert names["report"].issues == result.intensity.issues
    assert len(names["rows"]) == len(names["histograms"]) == 4
    assert len(names["qc"]) == 8  # four planes, two channels
    assert names["manifest"].image_type == "fluorescence"
    assert names["inputs"].output_folder == tmp_path / OUT


# --- The histogram table in a later tool --------------------------------------------------


def test_the_histogram_table_example_writes_reads_and_normalises(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    found = run_python(HISTOGRAMS, "histogram-table")
    assert len(found["records"]) == 1 and found["records"][0].condition == "ctrl"
    assert found["normalized"].shape == found["plane"].shape
    assert 0 <= found["normalized"].min() and found["normalized"].max() <= 1
