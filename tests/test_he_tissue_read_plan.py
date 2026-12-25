"""The H&E route is chosen on what the plane's read needs too (#679).

On a plane of a few thousand pixels the reader's fixed buffers (about 2 MiB) are larger than the
mask's arrays, so the whole-plane route used to be chosen and its read then refused. The
joint histogram, always counted now (6.3 MB), covers them on such a plane; it is left out of the
plan here, so that the read is the larger need.
"""

import numpy as np
import pytest

pytest.importorskip("skimage")

from he_tissue_tiles_tree import IMAGE, pink  # noqa: E402
from he_tissue_tree import rgb_run  # noqa: E402
from morphobricks_preprocessing import RunInputs, plane_channels  # noqa: E402
from morphobricks_preprocessing import he_tissue_run_facts as facts  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_tiled import (  # noqa: E402
    B_WHOLE,
    TiledMemoryRefused,
    WholePlaneMemoryRefused,
)
from morphobricks_preprocessing.run_inputs_window import _mapping  # noqa: E402

READ_PLANE = RunInputs.read_plane
BUDGET = 1 << 20  # over the mask's arrays (0.8 MB), under what the read needs


def _run(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    entry = run.manifest.file(IMAGE)
    mapping = _mapping(entry)
    path = run.experiment_root / IMAGE
    needed = plane_channels.xyc_plane_memory(path, mapping)
    arrays = 80 * 90 * B_WHOLE
    monkeypatch.setattr(facts, "whole_plane_estimate", lambda *args, **kwargs: arrays)
    assert arrays < BUDGET < needed

    def refuse(*args, **kwargs):
        raise AssertionError("the plane was read whole")

    monkeypatch.setattr(RunInputs, "read_plane", refuse)
    return run, needed


def test_auto_does_not_choose_a_route_whose_read_is_refused(tmp_path, monkeypatch):
    run, needed = _run(tmp_path, monkeypatch)
    options = {"output_mask_id": "HET", "inspection": "none"}
    with pytest.raises(TiledMemoryRefused):  # the tiled plan's own refusal: it was chosen
        he_tissue_mask(run, IMAGE, **options, memory_limit=BUDGET, geometry=TileGeometry(64, 50))
    with pytest.raises(WholePlaneMemoryRefused):
        he_tissue_mask(run, IMAGE, **options, memory_limit=BUDGET, route="whole_plane")
    with pytest.raises(WholePlaneMemoryRefused):
        run.preview_he_tissue_mask(IMAGE, memory_limit=needed - 1)
    assert not (run.masks_root / "HET").exists()


def test_the_exact_plan_is_enough_for_the_read(tmp_path, monkeypatch):
    run, needed = _run(tmp_path, monkeypatch)
    monkeypatch.setattr(RunInputs, "read_plane", READ_PLANE)
    options = {"output_mask_id": "HET", "inspection": "none"}
    made = he_tissue_mask(run, IMAGE, **options, memory_limit=needed, route="whole_plane")
    assert made.published and made.execution["memory_estimate"] == needed
    assert np.asarray(run.read_plane(IMAGE, memory_limit=needed)).shape == (3, 80, 90)
