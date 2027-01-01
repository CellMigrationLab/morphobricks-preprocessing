"""The folder layouts of ``docs/organise-your-data.md`` are read as the page says.

Each ``text`` tree under an ``<!-- organise: NAME -->`` marker is built with small OME-TIFF
images and scanned with ``scan_dataset``: the conditions, biological repeats (with their pairing)
and technical repeats it proposes must be the ones the page explains. The masks tree is
registered, preprocessed and validated, so its paths really pair every mask with its image.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import tifffile

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf
from test_python_api import _ome

PAGE = Path(__file__).resolve().parents[1] / "docs" / "organise-your-data.md"
NAMES = (
    "hierarchy",
    "simple",
    "paired",
    "unpaired",
    "technical",
    "tissue",
    "masks",
    "repeat_first",
)


def tree(name: str) -> str:
    """Return the ``text`` block directly under ``<!-- organise: name -->``."""
    text = PAGE.read_text(encoding="utf-8")
    found = re.search(rf"<!-- organise: {name} -->\n```text\n(.*?)```", text, re.S)
    assert found, f"no text tree under the organise marker {name}"
    return found.group(1)


def files(block: str) -> list[Path]:
    """The image paths a tree draws: four spaces per level, a trailing ``/`` for a folder."""
    stack: list[str] = []
    found = []
    for line in block.splitlines():
        if not line.strip():
            continue
        level = (len(line) - len(line.lstrip(" "))) // 4
        name = line.split()[0]
        del stack[level:]
        if name.endswith("/"):
            stack.append(name.rstrip("/"))
        else:
            found.append(Path(*stack, name))
    return found


def build(root: Path, block: str) -> list[Path]:
    paths = files(block)
    for seed, path in enumerate(paths):
        if path.parts[0] == "my_masks":
            data = np.zeros((16, 16), np.int32)
            data[2:6, 2:6], data[8:12, 8:14] = 1, 2
            if "Tissue" in path.parts:
                data = (data > 0).astype(np.uint8)
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            tifffile.imwrite(root / path, data, photometric="minisblack")
        else:
            _ome(root / path, seed=seed)
    return paths


def layout(root: Path, block: str, order: str | None = None):
    """Scan the experiment a tree draws; return (conditions, repeats by members, technical)."""
    experiment = build(root, block)[0].parts[0]
    scan = mp.scan_dataset(root / experiment, folder_order=order)
    assert scan.ok, [issue.code for issue in scan.issues]
    draft = scan.draft
    repeats = {
        key: sorted(member.condition for member in repeat.members)
        for key, repeat in draft.repeats.items()
    }
    return set(draft.conditions), repeats, set(draft.technical_repeats)


def test_the_page_has_every_documented_tree():
    for name in NAMES:
        assert files(tree(name)), name


def test_the_hierarchy_has_optional_technical_repeats(tmp_path):
    conditions, repeats, technical = layout(tmp_path, tree("hierarchy"))
    assert conditions == {"ctrl", "treated"}
    assert repeats == {"repeat_01": ["ctrl", "treated"], "repeat_02": ["ctrl", "treated"]}
    assert technical == {"well_01", "well_02", "single"}  # repeat_02 has no technical folder


def test_a_simple_collection_is_one_single_group(tmp_path):
    conditions, repeats, technical = layout(tmp_path, tree("simple"))
    assert conditions == {"single"}
    assert repeats == {"single": ["single"]}
    assert technical == {"single"}


def test_matching_repeat_names_are_paired(tmp_path):
    conditions, repeats, technical = layout(tmp_path, tree("paired"))
    assert conditions == {"ctrl", "treated"}
    assert repeats == {f"repeat_0{i}": ["ctrl", "treated"] for i in (1, 2, 3)}
    assert technical == {"single"}


def test_the_repeat_can_come_first(tmp_path):
    conditions, repeats, technical = layout(tmp_path, tree("repeat_first"), "repeat_first")
    assert conditions == {"ctrl", "treated"}
    assert repeats == {"repeat_01": ["ctrl", "treated"], "repeat_02": ["ctrl", "treated"]}
    assert technical == {"single"}


def test_different_repeat_names_are_not_paired(tmp_path):
    _, repeats, _ = layout(tmp_path, tree("unpaired"))
    assert len(repeats) == 4
    assert all(len(members) == 1 for members in repeats.values())


def test_wells_are_technical_repeats_of_one_biological_repeat(tmp_path):
    _, repeats, technical = layout(tmp_path, tree("technical"))
    assert repeats == {"repeat_01": ["ctrl", "treated"], "repeat_02": ["ctrl", "treated"]}
    assert technical == {"well_01", "well_02"}


def test_patients_are_paired_biological_repeats_and_sections_technical(tmp_path):
    conditions, repeats, technical = layout(tmp_path, tree("tissue"))
    assert conditions == {"tumour", "normal"}
    pair = ["normal", "tumour"]
    assert repeats == {"patient_01": pair, "patient_02": pair}
    assert technical == {"section_01", "section_02"}


def test_a_fourth_folder_level_is_refused(tmp_path):
    _ome(tmp_path / "deep" / "ctrl" / "repeat_01" / "well_01" / "extra" / "field_01.tif")
    assert "folder_too_deep" in [issue.code for issue in mp.scan_dataset(tmp_path / "deep").issues]


def test_images_beside_subfolders_are_refused(tmp_path):
    _ome(tmp_path / "mixed" / "ctrl" / "repeat_01" / "field_01.tif")
    _ome(tmp_path / "mixed" / "ctrl" / "repeat_01" / "well_01" / "field_01.tif")
    issues = [issue.code for issue in mp.scan_dataset(tmp_path / "mixed").issues]
    assert "tiff_outside_leaf" in issues


def test_the_masks_tree_pairs_every_mask_with_its_image(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    build(tmp_path, tree("masks"))
    statements = mp.FastStatements(
        channels=["DNA", "ACTIN"],
        image_type="channels",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-12-12",
    )
    assert mp.register_dataset(mp.scan_dataset("my_experiment"), statements).published
    out = "my_experiment_MorphoBricks_Preprocessing"
    kinds = {"Cells": "instances", "Nuclei": "instances", "Tissue": "binary"}
    wf.register_masks(out, kinds, masks_folder="my_masks")
    plan = mp.plan_preprocessing("my_experiment", masks_folder="my_masks")
    assert plan.ready, plan.problems
    assert mp.preprocess_dataset(plan).written
    checked = wf.validate_masks(output_folder=out)
    assert checked.ok, [issue.code for issue in checked.issues]
