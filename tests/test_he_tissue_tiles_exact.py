"""The tiled route writes the whole-plane route's mask, byte for byte (Spec ADR 0005 TC1, TC5, TC10).

"Equal" is the amendment's: ``numpy.array_equal`` on the output pixels, equal
``output.content_sha256`` and the two lineage lines equal as parsed JSON in every key
(``fractions`` included); here the files and the lines are also equal byte for byte. The planes
are larger than ``T + 2 * 1003`` px in each direction, so the background's halo is clipped by
tiles and not only by the plane, and the per-pixel windows are not aligned with the tiles.
"""

from __future__ import annotations

import hashlib
import io
import json

import numpy as np
import pytest
import tifffile

pytest.importorskip("skimage")

from he_tissue_tiles_tree import both_routes, he_like  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry  # noqa: E402

SHAPE = (2600, 2700)


@pytest.fixture(scope="module")
def plane():
    return he_like(SHAPE, seed=1)


def assert_equal_routes(found, rgb):
    whole_file, whole_line, whole = found["whole_plane"]
    tiled_file, tiled_line, tiled = found["tiled"]
    whole_pixels = tifffile.imread(io.BytesIO(whole_file))
    tiled_pixels = tifffile.imread(io.BytesIO(tiled_file))
    assert np.array_equal(whole_pixels, tiled_pixels)
    assert json.loads(whole_line) == json.loads(tiled_line)  # every key, fractions included
    assert whole_line == tiled_line and whole_file == tiled_file
    assert whole.execution["route"] == "whole_plane" and tiled.execution["route"] == "tiled"
    # TC5: the source digest is BM12's, computed independently here; the file re-reads as written.
    record = json.loads(tiled_line)
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    header = json.dumps(
        {"axes": "CYX", "dtype": "|u1", "shape": list(pixels.shape)},
        sort_keys=True,
        separators=(",", ":"),
    )
    expected = hashlib.sha256(header.encode() + b"\n" + pixels.tobytes()).hexdigest()
    assert record["source"]["content_sha256"] == expected
    kept = tiled_pixels.astype(bool)
    assert record["fractions"]["kept"] == float(np.mean(kept))
    return record


@pytest.mark.parametrize("rule", ["he_tissue_v1", "he_tissue_v2"])
@pytest.mark.parametrize(("tile", "sub_window", "workers"), [(512, 1024, 2), (97, 100, 4)])
def test_tc1_the_tiled_route_equals_the_whole_plane_route(
    tmp_path, plane, rule, tile, sub_window, workers
):
    geometry = TileGeometry(tile, sub_window)
    found = both_routes(tmp_path, plane, rule, geometry, workers=workers)
    record = assert_equal_routes(found, plane)
    execution = found["tiled"][2].execution
    assert execution["halos"] == {"nuclei": 16, "red_cells": 15, "background": 1003}
    assert (execution["tile"], execution["sub_window"]) == (tile, sub_window)
    assert 0.2 < record["fractions"]["kept"] < 0.95  # every component is present
    assert record["fractions"]["background"] > 0.05 and record["fractions"]["nuclei"] > 0


def test_tc1_grey_glass_v2_equals_the_whole_plane_route(tmp_path):
    rgb = he_like(SHAPE, seed=2, grey=True)
    found = both_routes(tmp_path, rgb, "he_tissue_v2", TileGeometry(512, 300), workers=2)
    record = assert_equal_routes(found, rgb)
    assert record["fractions"]["kept"] > 0.2  # the grey glass is the white


def test_tc10_any_number_of_workers_writes_the_same_mask(tmp_path, plane):
    lines, files = set(), set()
    for workers in (1, 2, 4):
        found = both_routes(
            tmp_path / str(workers), plane, "he_tissue_v2", TileGeometry(512, 1024), workers=workers
        )
        assert found["tiled"][2].execution["workers"] == workers
        lines |= {found["tiled"][1], found["whole_plane"][1]}
        files |= {found["tiled"][0], found["whole_plane"][0]}
    assert len(lines) == 1 and len(files) == 1
