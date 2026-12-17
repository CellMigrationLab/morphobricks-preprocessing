"""The pyramid rule for OME-Zarr chunks that are not stored (#739; owner decision, 17 Dec 2026).

A level-0 chunk that is not stored while the next pyramid level stores data over its region was
likely lost: the image's warning counts only those. One whose region is not stored at the next
level either was likely left out as empty: a line of the report and of the run's summary. Only
file names are compared; sharded levels by whole shard files. An image with one level keeps the
warning for every chunk that is not stored.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from damaged_zarr import write_store
from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.chunk_counts import MissingChunks
from morphobricks_preprocessing.report import run_summary
from morphobricks_preprocessing.zarr_damage import chunk_key
from morphobricks_preprocessing.zarr_missing import CODE, chunk_warnings, image_chunks
from zarr_tree import write_ngff, zarr_major

zarr = pytest.importorskip("zarr")
FORMS = ["v2", "v3", "shard"] if zarr_major() >= 3 else ["v2"]
EMPTY = [(0, i, j) for i in (0, 1) for j in (0, 1)]
"""The level-0 chunks (32 x 32) of the region 64 x 64 at the top left, left out as empty."""


def _level(group, name, data, form):
    """Write one level, every chunk stored (zeros too), and return its array."""
    how = {"shape": data.shape, "dtype": data.dtype, "overwrite": True}
    if form == "shard":
        array = group.create_array(name, **how, chunks=(1, 16, 16), shards=(1, 32, 32))
    elif zarr_major() >= 3:
        array = group.create_array(name, **how, chunks=(1, 32, 32))
    else:
        array = group.create_dataset(name, **how, chunks=(1, 32, 32))
    if zarr_major() >= 3:
        array = array.with_config({"write_empty_chunks": True})
    array[...] = data
    return array


def _pyramid(path, form):
    """An image of 128 x 128 with a level 1 of 64 x 64, all stored; return both arrays."""
    version = "0.4" if form == "v2" else "0.5"
    level0 = np.random.default_rng(3).integers(1, 900, (1, 128, 128)).astype(np.uint16)
    write_ngff(path, level0, "cyx", version=version, chunks=(1, 32, 32))
    if form == "shard":
        write_store(path, level0, "cyx", "v3 shard", (1, 16, 16))
    group = zarr.open_group(str(path), mode="a")
    arrays = [
        _level(group, name, data, form)
        for name, data in (("0", level0), ("1", level0[:, ::2, ::2]))
    ]
    attrs = dict(group.attrs)
    meta = attrs["ome"] if version == "0.5" else attrs
    scale = {"type": "scale", "scale": [1.0, 2.0, 2.0]}
    meta["multiscales"][0]["datasets"].append({"path": "1", "coordinateTransformations": [scale]})
    group.attrs.update(attrs)
    return arrays


def _remove(path, array, level, places):
    for place in places:
        (path / level / chunk_key(array, place)).unlink()


def _lose(path, form):
    """Leave the top-left region out at both levels, and lose one chunk elsewhere at level 0."""
    zero, one = _pyramid(path, form)
    if form == "shard":  # whole shards: the region is one shard at each level
        _remove(path, zero, "0", [(0, 0, 0), (0, 0, 1), (0, 1, 0), (0, 1, 1)])
        _remove(path, one, "1", [(0, 0, 0)])
        _remove(path, zero, "0", [(0, 3, 3)])  # lost: 4 chunks of 16 x 16
        return 4 * 4, 4, 64
    _remove(path, zero, "0", EMPTY)
    _remove(path, one, "1", [(0, 0, 0)])
    _remove(path, zero, "0", [(0, 3, 3)])
    return 4, 1, 16


@pytest.mark.parametrize("form", FORMS)
def test_chunks_lost_and_left_out_are_told_apart_by_the_next_level(tmp_path, form):
    path = tmp_path / "p.ome.zarr"
    empty, lost, total = _lose(path, form)
    (found,) = image_chunks(tmp_path, {"p.ome.zarr": None})
    assert (found.count.missing, found.lost, found.count.total) == (empty + lost, lost, total)
    assert found.left_out == MissingChunks("p.ome.zarr", empty, total, 0)
    (issue,) = chunk_warnings([found])
    are = "is" if lost == 1 else "are"
    assert f"{lost} of {total} chunks {are} not stored" in issue.message
    assert "where the next pyramid level holds data, so" in issue.message
    assert "likely lost" in issue.message


@pytest.mark.parametrize("form", FORMS)
def test_chunks_left_out_with_the_next_level_give_no_warning(tmp_path, form):
    path = tmp_path / "p.ome.zarr"
    zero, one = _pyramid(path, form)
    if form == "shard":
        _remove(path, zero, "0", [(0, 0, 0)])
    else:
        _remove(path, zero, "0", EMPTY)
    _remove(path, one, "1", [(0, 0, 0)])
    (found,) = image_chunks(tmp_path, {"p.ome.zarr": None})
    assert found.lost == 0 and found.left_out.missing == 4
    assert chunk_warnings([found]) == []


def test_without_a_next_level_every_chunk_not_stored_is_warned_about(tmp_path):
    path = tmp_path / "p.ome.zarr"
    write_ngff(path, np.ones((1, 128, 128), np.uint16), "cyx", chunks=(1, 32, 32))
    array = zarr.open_array(str(path / "0"))
    _remove(path, array, "0", EMPTY)
    (found,) = image_chunks(tmp_path, {"p.ome.zarr": None})
    assert found.lost is None and found.left_out is None
    (issue,) = chunk_warnings([found])
    assert "4 of 16 chunks are not stored (25%)" in issue.message
    assert "Writers usually leave out empty regions" in issue.message


def test_a_run_warns_about_lost_chunks_and_reports_those_left_out(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    for name in "ab":
        _pyramid(root / "ctrl/rep1" / f"{name}.ome.zarr", "v2")
    _lose(root / "ctrl/rep1/a.ome.zarr", "v2")
    result = run_described(root, prefill_mapping("CYX"), output_folder=out)
    assert result.written
    (issue,) = [i for i in result.issues if i.code == CODE]
    assert issue.paths == ("ctrl/rep1/a.ome.zarr",) and "1 of 16 chunks" in issue.message
    line = (
        "ctrl/rep1/a.ome.zarr: 4 of 16 chunks are not stored, read as 0; the next pyramid level "
        "is empty there too, so they were likely left out as empty"
    )
    assert result.image_chunks_left_out == (MissingChunks("ctrl/rep1/a.ome.zarr", 4, 16, 0),)
    assert f"OME-Zarr image {line}" in run_summary(result).splitlines()
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert report["image_chunks_left_out"] == {
        "ctrl/rep1/a.ome.zarr": {"missing": 4, "chunks": 16, "fill_value": 0}
    }
    assert f"  {line}" in (out / "discovery_report.txt").read_text(encoding="utf-8")
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "OME-Zarr chunks not stored" in page and line in page
