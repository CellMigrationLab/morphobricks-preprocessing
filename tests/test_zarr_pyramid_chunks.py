"""The pyramid rule for OME-Zarr chunks that are not stored (#739; owner decision, 17 Dec 2026).

A level-0 chunk that is not stored while the next pyramid level stores data over its region may
be lost: the image's warning counts only those. The others were probably left out as empty: a
line of the report and of the run's summary. A level-1 file covering the whole array, or the
whole level-0 shard, is no sign of data. Only file names are compared (no chunk data is read);
sharded levels by whole shard files. An image with one level keeps the warning for every chunk
that is not stored.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from damaged_zarr import write_store
from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.chunk_counts import MissingChunks
from morphobricks_preprocessing.discovery_report import DiscoveryReport, with_left_out
from morphobricks_preprocessing.report import run_summary
from morphobricks_preprocessing.zarr_damage import chunk_key
from morphobricks_preprocessing.zarr_missing import (
    CODE,
    ChunkCount,
    ImageChunks,
    chunk_warnings,
    image_chunks,
    left_out,
)
from zarr_tree import write_ngff, zarr_major

zarr = pytest.importorskip("zarr")
FORMS = ["v2", "v3", "shard"] if zarr_major() >= 3 else ["v2"]
EMPTY = [(0, i, j) for i in (0, 1) for j in (0, 1)]
"""The level-0 chunks (32 x 32) of the region 64 x 64 at the top left, left out as empty."""


SHARDS = {"0": ((1, 16, 16), (1, 32, 32)), "1": ((1, 8, 8), (1, 8, 8))}
"""Sharded levels: a level-1 shard covers 16 x 16 of level 0, less than a level-0 shard."""


def _level(group, name, data, form, *, empty=True, chunks=(1, 32, 32), shards=None):
    """Write one level and return its array; ``empty`` stores all-zero chunks too."""
    how = {"shape": data.shape, "dtype": data.dtype, "overwrite": True}
    if form == "shard":
        chunks, shards = SHARDS[name] if shards is None else (chunks, shards)
        array = group.create_array(name, **how, chunks=chunks, shards=shards)
    elif zarr_major() >= 3:
        array = group.create_array(name, **how, chunks=chunks)
    else:
        array = group.create_dataset(name, **how, chunks=chunks, write_empty_chunks=empty)
    if zarr_major() >= 3:
        array = array.with_config({"write_empty_chunks": empty})
    array[...] = data
    return array


def _pyramid(path, form, level0=None, **how):
    """An image (128 x 128 unless given) with a level 1 of half its size; return both arrays."""
    version = "0.4" if form == "v2" else "0.5"
    if level0 is None:
        level0 = np.random.default_rng(3).integers(1, 900, (1, 128, 128)).astype(np.uint16)
    write_ngff(path, level0, "cyx", version=version, chunks=(1, 32, 32))
    if form == "shard":
        write_store(path, level0, "cyx", "v3 shard", (1, 16, 16))
    group = zarr.open_group(str(path), mode="a")
    arrays = [
        _level(group, name, data, form, **how)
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
    if form == "shard":  # whole shards: the region is 2 x 2 level-0 shards, 4 x 4 at level 1
        _remove(path, zero, "0", [(0, 0, 0), (0, 0, 1), (0, 1, 0), (0, 1, 1)])
        _remove(path, one, "1", [(0, i, j) for i in range(4) for j in range(4)])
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
    assert "where the next pyramid level stores data" in issue.message
    assert "Writers usually leave out empty regions, also next to data, but these may be" in (
        issue.message
    )
    assert "likely" not in issue.message


@pytest.mark.parametrize("form", FORMS)
def test_chunks_left_out_with_the_next_level_give_no_warning(tmp_path, form):
    path = tmp_path / "p.ome.zarr"
    zero, one = _pyramid(path, form)
    if form == "shard":
        _remove(path, zero, "0", [(0, 0, 0)])
        _remove(path, one, "1", [(0, i, j) for i in (0, 1) for j in (0, 1)])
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
        "gives no sign of data there, so they were probably left out as empty"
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


def _corner(size, empty):
    """A 1 x size x size image, zero in the top-left ``empty`` x ``empty`` corner."""
    data = np.random.default_rng(5).integers(1, 900, (1, size, size)).astype(np.uint16)
    data[:, :empty, :empty] = 0
    return data


@pytest.mark.parametrize("form", ["v2", "v3"] if zarr_major() >= 3 else ["v2"])
def test_empty_chunks_next_to_data_may_be_lost_as_written(tmp_path, form):
    """The probe: 500 x 500 by 64, an empty corner of 200 x 200, written leaving out empty chunks.

    Level 0 leaves out 3 x 3 chunks; level 1 (250 x 250 by 64) stores its chunk over 64 to 128,
    which covers level-0 chunks 2: 5 of the 9 are in the warning, as chunks that may be lost.
    """
    _pyramid(tmp_path / "p.ome.zarr", form, _corner(500, 200), empty=False, chunks=(1, 64, 64))
    (found,) = image_chunks(tmp_path, {"p.ome.zarr": None})
    assert (found.count.missing, found.lost, found.count.total) == (9, 5, 64)
    assert found.left_out == MissingChunks("p.ome.zarr", 4, 64, 0)
    (issue,) = chunk_warnings([found])
    assert "5 of 64 chunks are not stored" in issue.message and "may be lost" in issue.message


@pytest.mark.skipif(zarr_major() < 3, reason="sharding needs zarr 3")
@pytest.mark.parametrize(
    ("size", "empty", "chunks", "shards", "missing"),
    [
        (500, 384, (1, 64, 64), (1, 256, 256), 16),  # level 1 is one shard: the whole array
        (512, 200, (1, 64, 64), (1, 128, 128), 4),  # a level-1 shard covers the level-0 shard
    ],
)
def test_a_level_one_file_over_the_whole_shard_or_array_is_no_sign(
    tmp_path, size, empty, chunks, shards, missing
):
    how = {"empty": False, "chunks": chunks, "shards": shards}
    _pyramid(tmp_path / "p.ome.zarr", "shard", _corner(size, empty), **how)
    (found,) = image_chunks(tmp_path, {"p.ome.zarr": None})
    assert (found.count.missing, found.lost) == (missing, 0)
    assert found.left_out.missing == missing
    assert chunk_warnings([found]) == []


def test_levels_that_cannot_be_compared_keep_every_chunk_in_the_warning(tmp_path, caplog):
    """A level 1 with other axes is no evidence either way, and never drops the image's count."""
    path = tmp_path / "p.ome.zarr"
    zero, _ = _pyramid(path, "v2")
    group = zarr.open_group(str(path), mode="a")
    _level(group, "1", np.ones((64, 64), np.uint16), "v2", chunks=(32, 32))
    _remove(path, zero, "0", EMPTY)
    with caplog.at_level("WARNING"):
        (found,) = image_chunks(tmp_path, {"p.ome.zarr": None})
    assert (found.count.missing, found.lost, found.left_out) == (4, None, None)
    assert "Cannot compare p.ome.zarr with its next pyramid level" in caplog.text
    (issue,) = chunk_warnings([found])
    assert "4 of 16 chunks are not stored (25%)" in issue.message


@pytest.mark.parametrize("lost", [None, 4])
def test_no_line_of_zero_chunks_left_out(lost):
    """All chunks in the warning (or no pyramid): no report line, never "0 of N chunks"."""
    found = ImageChunks("p.ome.zarr", ChunkCount(4, 16, 0), lost)
    assert found.left_out is None and left_out([found]) == ()
    report = DiscoveryReport(data={"masks": {}})
    assert with_left_out(report, left_out([found])) is report


@pytest.mark.parametrize("form", ["v2", "v3"] if zarr_major() >= 3 else ["v2"])
def test_a_level_one_chunk_over_the_whole_array_is_no_sign(tmp_path, form):
    path = tmp_path / "p.ome.zarr"
    data = _corner(500, 200)
    _pyramid(path, form, data, empty=False, chunks=(1, 64, 64))
    group = zarr.open_group(str(path), mode="a")
    _level(group, "1", data[:, ::2, ::2], form, empty=False, chunks=(1, 250, 250))
    (found,) = image_chunks(tmp_path, {"p.ome.zarr": None})
    assert (found.count.missing, found.lost, found.left_out.missing) == (9, 0, 9)
    assert chunk_warnings([found]) == []
