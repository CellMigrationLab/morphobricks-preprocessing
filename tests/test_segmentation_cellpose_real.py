"""Real Cellpose on a time-lapse (opt-in): the public route, with the real weights.

Every other Cellpose test runs on a stand-in. This one runs the real Cellpose 4.2.1.1 on the CPU,
through ``workflow.segment_dataset``, on a small synthetic time-lapse (bright discs that move),
and checks what the stand-in cannot: one int32 label plane per time point (axes ``TYX``), each
plane equal to the same frame segmented alone as a 2-D image, and the second run skipping.

It runs only when ``MORPHOBRICKS_REAL_CELLPOSE=1`` is set, Cellpose 4.2.1.1 is installed and the
``cpsam_v2`` weights are already in Cellpose's model folder (nothing is downloaded: without the
file the test is skipped).
"""

from __future__ import annotations

import datetime
import importlib.util
import os
from pathlib import Path

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.segmentation_cellpose import Settings
from morphobricks_preprocessing.segmentation_record import read_record

MODEL, TIMES, SIZE = "cpsam_v2", 2, 128
ASKED = os.environ.get("MORPHOBRICKS_REAL_CELLPOSE") == "1"


def _weights() -> Path | None:
    """Return the weights file Cellpose would use, or None (not asked for, no Cellpose or no file).

    Without the opt-in nothing is imported: importing Cellpose loads PyTorch, on every collection.
    """
    if not ASKED or importlib.util.find_spec("cellpose") is None:
        return None
    from cellpose import models

    path = Path(models.MODEL_DIR) / MODEL
    return path if path.is_file() else None


pytestmark = [
    pytest.mark.skipif(not ASKED, reason="opt-in: set MORPHOBRICKS_REAL_CELLPOSE=1"),
    pytest.mark.skipif(_weights() is None, reason=f"Cellpose or its {MODEL} weights not on disk"),
]


def _frames() -> np.ndarray:
    """Return TIMES frames of two bright discs on noise; one disc moves with the time point."""
    rng = np.random.default_rng(7)
    yy, xx = np.mgrid[:SIZE, :SIZE]
    frames = []
    for t in range(TIMES):
        image = rng.normal(20, 2, (SIZE, SIZE))
        for cy, cx in ((40, 36 + 8 * t), (88, 90)):
            image[(yy - cy) ** 2 + (xx - cx) ** 2 < 22**2] += 180
        frames.append(np.clip(image, 0, 255).astype(np.uint8))
    return np.stack(frames)


def _run(root: Path, out: Path, images: dict[str, np.ndarray]) -> None:
    for name, data in images.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(
            path,
            data[:, None],
            ome=True,
            photometric="minisblack",
            metadata={"axes": "TCYX", "Channel": {"Name": ["DAPI"]}},
        )
    fast = mp.FastStatements(
        channels=("DNA",),
        image_type="channels",
        comparable=True,
        confirmed_on=datetime.date.today().isoformat(),
        accept_ids=True,
    )
    mp.register_dataset(mp.scan_dataset(root, out), fast)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written


def _choice() -> wf.SegmentationChoice:
    return wf.SegmentationChoice(
        mask_type="Nuclei", channels=("DNA",), model=MODEL, device="cpu", settings=Settings()
    )


def test_a_real_time_lapse_is_segmented_one_time_point_at_a_time(tmp_path):
    frames = _frames()
    lapse_root, lapse_out, lapse_masks = tmp_path / "lapse", tmp_path / "lapse_out", tmp_path / "m1"
    _run(lapse_root, lapse_out, {"c/r1/lapse.tif": frames})
    done = wf.segment_dataset(lapse_out, _choice(), masks_folder=lapse_masks)
    assert done.complete and done.counts["written"] == 1, done.batch.rows()

    with tifffile.TiffFile(lapse_masks / "Nuclei" / "c/r1/lapse.tif") as tif:
        series = tif.series[0]
        assert (series.axes, series.shape, series.dtype.name) == (
            "TYX",
            (TIMES, SIZE, SIZE),
            "int32",
        )
        assert len(tif.pages) == TIMES
        stack = series.asarray()
    assert len(np.unique(stack)) > 1, "Cellpose found no object in any time point"
    (batch,) = read_record(lapse_masks, "Nuclei").batches
    assert [i.status for i in batch.images] == ["written"]

    # Each time point equals that frame segmented alone, as a 2-D image of its own.
    single_root, single_out, single_masks = tmp_path / "one", tmp_path / "one_out", tmp_path / "m2"
    _run(single_root, single_out, {f"c/r1/f{t}.tif": frames[t : t + 1] for t in range(TIMES)})
    assert wf.segment_dataset(single_out, _choice(), masks_folder=single_masks).complete
    for t in range(TIMES):
        alone = tifffile.imread(single_masks / "Nuclei" / f"c/r1/f{t}.tif")
        assert np.array_equal(alone.reshape(SIZE, SIZE), stack[t]), f"time point {t}"

    again = wf.segment_dataset(lapse_out, _choice(), masks_folder=lapse_masks)
    assert again.counts["skipped"] == 1
