"""The pictures of colour images: little tissue beside a typical image, and a mask's edge."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_mask_shots import mask_shots
from morphobricks_preprocessing.report_page_shots import plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run.mask_step import prepare_mask_step
from report_page_fixtures import row_of

SIDE, LOST = 512, "ctrl/rep1/f.tif"


def core(columns, seed):
    """A stained area over the last ``columns`` columns, on white glass, and its mask."""
    random = np.random.default_rng(seed)
    image, inside = np.full((SIDE, SIDE, 3), 245, np.int64), np.zeros((SIDE, SIDE), np.uint8)
    inside[:, SIDE - columns :] = 1
    image[inside > 0] = (180, 90, 150)
    image += random.integers(-8, 8, image.shape)
    return image.clip(0, 255).astype(np.uint8), inside


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("tissue")
    for seed, name in enumerate("abcdef"):
        path = f"ctrl/rep1/{name}.tif"
        image, inside = core(40 if path == LOST else 200 + seed, seed)
        for kind, pixels in (("exp", image), ("masks/Tissue", inside)):
            (folder / kind / path).parent.mkdir(parents=True, exist_ok=True)
            colour = {"photometric": "rgb"} if kind == "exp" else {}
            tifffile.imwrite(folder / kind / path, pixels, **colour)
    result = run_described(
        folder / "exp",
        prefill_mapping("YXS"),
        image_type="rgb",
        output_folder=folder / "out",
        masks_folder=folder / "masks",
    )
    assert result.written, result.issues
    inputs = recorded_page_inputs(folder / "out", folder / "exp", ((), (None, "")))
    declared = tuple((name, source, "binary") for name, source, _ in inputs.masks.declared)
    inputs = replace(inputs, masks=replace(inputs.masks, declared=declared))  # one region each
    masks = prepare_mask_step(folder / "exp", folder / "out").masks
    return folder, inputs, masks


def test_the_image_with_little_tissue_is_shown_beside_a_typical_one(run):
    folder, inputs, masks = run
    shots = plan(inputs)
    assert [s.key for s in shots[:2]] == ["tissue-0", "tissue-typical"]
    assert shots[0].path == LOST != shots[1].path
    shown = pictures.read_pictures(inputs, shots, folder / "exp", masks)
    assert all(shown[s.key].png for s in shots[:2])
    page = replace(inputs, pictures=shown)
    (card,) = [a for a in actions(page) if "less tissue" in a.title]
    shown = row_of(page, "tissue").part.figure
    assert shown.count("<img") == 2 and "typical" in shown


def test_the_close_up_of_a_region_is_at_its_edge(run):
    folder, inputs, masks = run
    (close,) = [m.shot for m in mask_shots(inputs, set()) if m.shot.key.endswith("-close")]
    shown = pictures.read_pictures(inputs, [close], folder / "exp", masks)[close.key]
    assert shown.png is not None, shown.reason
    assert "at an edge of the mask" in shown.plane
