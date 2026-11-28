"""binary_to_instances on a mask whose Y and X are not the last two axes (#384).

A ``YTX`` mask was read plane by plane, stacked as (T, Y, X) and then *reshaped* to the stored
(Y, T, X) shape, which moves pixels instead of transposing them; the labelling then took the
last two axes, (T, X), as its planes. The source digest of the lineage line hashed those moved
pixels under the stated axes. Each stored order below must give, plane by plane in Y-X, the
same objects as an independent 8-connected labelling, written in the source's own axis order,
with lineage digests of the stored source pixels and of the written output.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
import tifffile
from scipy import ndimage

import conversion_tree
from conversion_tree import file, independent_digest, lines, run_with

T, H, W = 3, 8, 8


def _tyx() -> np.ndarray:
    """Different binary objects at each time point, one of them a vertical bar (Y matters)."""
    m = np.zeros((T, H, W), dtype=np.uint8)
    m[0, 1:7, 1] = 1  # a vertical bar: one object in Y-X, split into pieces in T-X
    m[0, 2:4, 4:7] = 1
    m[1, 5:7, 2:6] = 1
    m[2, 0:2, 0:2] = 1
    m[2, 6, 6] = 1
    return m


def _same_partition(got: np.ndarray, want: np.ndarray) -> bool:
    """Equal objects up to their ids: the same background and a one-to-one id mapping."""
    if not np.array_equal(got > 0, want > 0):
        return False
    pairs = set(zip(got[got > 0].tolist(), want[want > 0].tolist(), strict=True))
    return len(pairs) == len({a for a, _ in pairs}) == len({b for _, b in pairs})


@pytest.mark.parametrize("axes", ["TYX", "YTX", "YXT"])
def test_binary_to_instances_labels_yx_planes_in_any_stored_axis_order(tmp_path, monkeypatch, axes):
    canonical = _tyx()
    stored = np.ascontiguousarray(np.transpose(canonical, ["TYX".index(a) for a in axes]))
    plain = conversion_tree.write

    def write(path, pixels, written_axes):  # the tumor mask is stored in ``axes`` order
        if "tumor_region" in str(path):
            return plain(path, stored, axes)
        return plain(path, pixels, written_axes)

    monkeypatch.setattr(conversion_tree, "write", write)
    run, image, masks = run_with(tmp_path, tumor=canonical, t=T)

    result = run.binary_to_instances(image, "TumorRegion", output_mask_id="TumorObjects")

    relative = f"TumorObjects/{image}"
    with tifffile.TiffFile(masks / relative) as tif:
        written, written_axes = tif.asarray(), tif.series[0].axes
    assert written_axes == axes and written.shape == stored.shape
    back = np.transpose(written, [axes.index(a) for a in "TYX"])
    structure = np.ones((3, 3), dtype=bool)
    for t in range(T):
        want, _ = ndimage.label(canonical[t], structure=structure)
        assert _same_partition(back[t], want), (axes, t)
    line = json.loads(lines(masks, "TumorObjects"))
    assert line["source"] == file("TumorRegion", f"tumor_region/{image}", axes, stored)
    assert line["source"]["content_sha256"] == independent_digest(stored, axes)
    assert line["output"]["content_sha256"] == independent_digest(written, axes)
    assert result.outputs[0].path == relative
