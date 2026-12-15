"""A mask whose pairing is ambiguous only between excluded images is ignored (owner decision D58).

``a_b_cells.tif`` beside images ``a`` and ``a_b`` could belong to either; when both are excluded
from the analysis it is listed with the masks of excluded images (``mask_of_excluded_image``)
and no longer stops ``check``, ``run`` or the mask step. One analysed candidate, or any other
mask problem, still stops them.
"""

import json

import numpy as np
import pytest

from described_tree import main_described as cli
from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping, preflight, read_manifest
from tiff_tree import write_data

IMAGES = ["ctrl/rep1/a.tif", "ctrl/rep1/a_b.tif", "ctrl/rep1/c.tif"]
AMBIGUOUS = "ctrl/rep1/a_b_cells.tif"
BOTH = ["ctrl/rep1/a.tif", "ctrl/rep1/a_b.tif"]


def labels(shape=(16, 20)):
    mask = np.zeros(shape, dtype=np.uint16)
    mask[2:8, 3:9] = 1
    return mask


@pytest.fixture
def tree(tmp_path):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    for seed, rel in enumerate(IMAGES):
        write_data(root / rel, np.full((2, 16, 20), seed, dtype=np.uint8), "CYX")
    write_data(masks / AMBIGUOUS, labels())
    write_data(masks / "ctrl/rep1/c_cells.tif", labels())
    return root, masks


def codes(issues):
    return [issue.code for issue in issues]


def test_ambiguous_only_between_excluded_images_is_listed_not_refused(tree):
    root, masks = tree
    found = preflight(root, masks_folder=masks, exclude=BOTH).masks
    assert found.ok and codes(found.issues) == ["mask_of_excluded_image"]
    assert found.issues[0].paths == (AMBIGUOUS,)
    assert found.ambiguous_excluded == (AMBIGUOUS,)
    assert [f.image for f in found.files] == ["ctrl/rep1/c.tif"]


@pytest.mark.parametrize("excluded", BOTH)
def test_one_analysed_candidate_still_refuses(tree, excluded):
    root, masks = tree
    found = preflight(root, masks_folder=masks, exclude=[excluded]).masks
    assert not found.ok and "ambiguous_mask" in codes(found.issues)
    assert found.ambiguous_excluded == ()


def test_nothing_excluded_still_refuses(tree):
    root, masks = tree
    assert "ambiguous_mask" in codes(preflight(root, masks_folder=masks).masks.issues)


def test_another_mask_problem_still_stops_beside_it(tree):
    root, masks = tree
    write_data(masks / "ctrl/rep1/c_cells.tif", np.zeros((3, 3), dtype=np.uint8))
    found = preflight(root, masks_folder=masks, exclude=BOTH).masks
    assert not found.ok and "mask_size_mismatch" in codes(found.issues)
    assert "mask_of_excluded_image" in codes(found.issues)


def test_check_lists_the_ignored_file_as_information(tree, capsys):
    root, masks = tree
    args = ["check", str(root), "--masks", str(masks)]
    assert cli([*args, "--exclude", BOTH[0]]) == 1  # a_b is analysed: refused as before
    capsys.readouterr()
    assert cli([*args, "--exclude", BOTH[0], "--exclude", BOTH[1]]) == 0
    out = capsys.readouterr().out
    assert AMBIGUOUS in out and "excluded images" in out


def test_run_ignores_it_and_records_only_the_masks_it_used(tree, tmp_path):
    root, masks = tree
    out = tmp_path / "out"
    result = run_described(
        root, prefill_mapping("CYX"), output_folder=out, masks_folder=masks, exclude=BOTH
    )
    assert result.written, result.issues
    recorded = read_manifest(out / "run_manifest.json").masks
    assert [f["path"] for f in recorded["files"]] == ["ctrl/rep1/c_cells.tif"]
    assert AMBIGUOUS not in json.dumps(recorded)
    refused = run_described(
        root,
        prefill_mapping("CYX"),
        output_folder=tmp_path / "out2",
        masks_folder=masks,
        exclude=BOTH[:1],
    )
    assert not refused.written and "ambiguous_mask" in codes(refused.issues)


def test_the_mask_step_runs_with_it_present(tree, tmp_path, capsys):
    root, masks = tree
    args = ["masks", str(root), "--masks", str(masks), "--output", str(tmp_path / "out")]
    assert cli([*args, "--exclude", BOTH[0]]) == 1
    capsys.readouterr()
    assert cli([*args, "--exclude", BOTH[0], "--exclude", BOTH[1]]) == 0
