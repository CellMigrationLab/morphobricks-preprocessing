"""Headless Cellpose segmentation of a run (workflow F), on the stand-in Cellpose.

``workflow.segment_dataset`` composes the notebook's own steps; these tests check what it
records, that nothing is substituted (model, device), and its refusals. Real inference runs
only in an environment with Cellpose and its weights (``test_segmentation_cellpose_real.py``).
"""

from __future__ import annotations

import pytest

from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.segmentation_cellpose import Settings, load_model
from morphobricks_preprocessing.segmentation_record import SegmentationError, read_record
from test_notebook_cellpose_cwd import setup

__all__ = ["setup"]  # the fixture: a two-channel run (DNA, TUB) and the stand-in Cellpose


def choice(**changes):
    values = dict(
        mask_type="Cells",
        channels=("TUB", "DNA"),
        model="cpsam_v2",
        device="cpu",
        settings=Settings(),
        output="cells",
        channel_roles=("cell", "nuclear"),
    )
    return wf.SegmentationChoice(**{**values, **changes})


def test_every_image_is_segmented_written_and_recorded(setup):
    masks = setup.a / "masks"
    done = wf.segment_dataset(setup.run.out, choice(), masks_folder=masks)
    count = len(setup.run.inputs.fovs())
    assert done.complete and done.counts["written"] == count
    record = read_record(masks, "Cells")
    (batch,) = record.batches
    assert [i.status for i in batch.images] == ["written"] * count
    again = wf.segment_dataset(setup.run.out, choice(), masks_folder=masks)
    assert again.counts["skipped"] == count  # never replaced unless overwrite


def test_a_loaded_model_that_is_not_the_choice_is_refused(setup):
    loaded = load_model("cpsam_v2", "cpu")
    with pytest.raises(SegmentationError, match="not the model chosen"):
        wf.segment_dataset(
            setup.run.out,
            choice(device="cuda"),
            masks_folder=setup.a / "masks",
            loaded=loaded,
        )
    assert not (setup.a / "masks").exists()


def test_without_a_masks_folder_nothing_is_written(setup):
    with pytest.raises(SegmentationError, match="masks folder"):
        wf.segment_dataset(setup.run.out, choice())
    assert setup.stub.calls == []


def test_an_unknown_image_is_refused_before_any_model_runs(setup):
    with pytest.raises(SegmentationError, match="Not images of this run"):
        wf.segment_dataset(
            setup.run.out,
            choice(),
            masks_folder=setup.a / "masks",
            images=["nope.tif"],
        )
    assert setup.stub.calls == []


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"channels": "DNA"}, TypeError),  # never ('D', 'N', 'A')
        ({"channel_roles": "cell"}, TypeError),
        ({"overwrite": "False"}, TypeError),  # never replaces masks
    ],
)
def test_a_choice_of_the_wrong_kind_is_refused(changes, error):
    with pytest.raises(error):
        choice(**changes)
