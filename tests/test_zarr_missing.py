"""OME-Zarr chunks with no file are counted, never refused nor read in silence (#739).

zarr reads a chunk with no file as the fill value. A writer may leave out a chunk of fill only,
and a bad copy loses chunks: the files do not tell which. Owner decision (16 December 2026): an
image with missing chunks gets a warning and the run goes on; a mask gets a line in the report
and the run's summary. A damaged file (#740) is still refused when it is read.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from damaged_zarr import STORES, damage, labelled_experiment, pieces, write_store
from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.masks.model import MissingChunks
from morphobricks_preprocessing.report import run_summary
from morphobricks_preprocessing.zarr_input import open_ngff
from morphobricks_preprocessing.zarr_missing import CODE, ChunkCount, count_missing
from zarr_tree import zarr_major

pytest.importorskip("zarr")
if zarr_major() < 3:
    STORES = [s for s in STORES if s.startswith("v2")]

DATA = np.random.default_rng(1).integers(1, 900, (2, 64, 64)).astype(np.uint16)
CHUNKS = (1, 32, 32)
LABEL = "ctrl/rep1/a.ome.zarr/labels/cells"


def _count(path):
    return count_missing(open_ngff(path).array)


@pytest.mark.parametrize("store", STORES)
def test_a_chunk_or_shard_with_no_file_is_counted(tmp_path, store):
    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", store, CHUNKS)
    assert _count(path) == ChunkCount(0, 8, 0)
    pieces(path)[0].unlink()
    lost = 4 if store.endswith("shard") else 1  # a shard holds 2 x 2 chunks
    assert _count(path) == ChunkCount(lost, 8, 0)


@pytest.mark.parametrize("store", STORES)
def test_files_that_are_not_chunk_keys_are_not_counted(tmp_path, store):
    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", store, CHUNKS)
    first = pieces(path)[0]
    first.unlink()
    for name in ("notes.txt", f"{first.name}.bak", "01", "9"):
        (first.parent / name).write_bytes(b"x")
    assert _count(path).missing == (4 if store.endswith("shard") else 1)


@pytest.mark.skipif(zarr_major() < 3, reason="shards need zarr 3")
def test_only_shard_files_count_not_chunks_a_shard_leaves_out(tmp_path):
    import zarr

    data = np.arange(1, 100 * 130 + 1, dtype=np.uint16).reshape(100, 130)
    data[48:64, 64:80] = 0  # one chunk of fill only, which zarr 3 leaves out of its shard
    array = zarr.create_array(
        tmp_path / "s.zarr", shape=data.shape, chunks=(16, 16), shards=(32, 32),
        dtype=data.dtype, fill_value=0,
    )  # fmt: skip
    array[...] = data
    assert count_missing(array) == ChunkCount(0, 7 * 9, 0)  # the writer's choice
    (tmp_path / "s.zarr/c/3/4").unlink()  # the corner shard: one chunk inside the array
    assert count_missing(array) == ChunkCount(1, 7 * 9, 0)
    (tmp_path / "s.zarr/c/1/1").unlink()  # a whole shard: 4 chunks
    assert count_missing(array) == ChunkCount(5, 7 * 9, 0)


def test_a_loop_of_links_is_listed_once(tmp_path):
    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", "v2 none", CHUNKS)
    pieces(path)[0].unlink()
    (path / "0" / "loop").symlink_to(path / "0", target_is_directory=True)
    assert _count(path).missing == 1


def test_an_array_without_a_fill_value_says_its_values_are_undefined():
    from morphobricks_preprocessing.zarr_missing import ImageChunks, _image_warning

    said = _image_warning(ImageChunks("a.zarr", ChunkCount(1, 4, None))).message
    assert "1 of 4 parts is not stored (25%); they read as undefined values" in said
    assert "None" not in said
    assert "undefined values" in MissingChunks("m", 1, 4, None).text()


@pytest.mark.skipif(zarr_major() < 3, reason="shards need zarr 3")
def test_a_damaged_shard_is_not_counted_and_still_refused_when_read(tmp_path):
    from morphobricks_preprocessing import AxisMapping
    from morphobricks_preprocessing.planes import read_plane

    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", "v3 shard", CHUNKS)
    damage(pieces(path)[0], "emptied")
    assert _count(path).missing == 0
    with pytest.raises(Exception, match="damaged or incomplete"):
        read_plane(path, AxisMapping("CYX", "CYX"), c=0)


def _run(root, out):
    result = run_described(root, prefill_mapping("CYX"), output_folder=out)
    assert result.written
    return result


def _zero(root, chunks, label=False):
    """Set ``chunks`` (0 and 1 of the channel-0 row) to 0 in image a, or in its label image."""
    import zarr

    where = root / "ctrl/rep1/a.ome.zarr" / ("labels/cells/0" if label else "0")
    array = zarr.open_array(str(where), mode="a")
    if zarr_major() >= 3:  # files of zeros, as zarr 2 writes them
        array = array.with_config({"write_empty_chunks": True})
    for j in chunks:
        if label:
            array[0:64, 64 * j : 64 * (j + 1)] = 0
        else:
            array[0, 0:64, 64 * j : 64 * (j + 1)] = 0
    return where


def _keys(where, chunks, label=False):
    prefix = "" if label else "0."
    return [where / f"{prefix}0.{j}" for j in chunks]


def test_an_image_with_missing_chunks_warns_and_is_read_as_the_fill_value(tmp_path):
    root, out = labelled_experiment(tmp_path)
    where = _zero(root, (0, 1))  # zarr 2 stores (OME-NGFF 0.4): the chunks are files
    kept = _run(root, out / "kept")
    table = pd.read_parquet(out / "kept/plane_histograms.parquet")
    assert CODE not in {i.code for i in kept.issues}
    for key in _keys(where, (0, 1)):
        key.unlink()
    result = _run(root, out / "lost")
    (issue,) = [i for i in result.issues if i.code == CODE]
    assert not issue.is_error and issue.paths == ("ctrl/rep1/a.ome.zarr",)
    assert "a.ome.zarr: 2 of 32 parts are not stored (6.25%); they read as 0" in issue.message
    assert "Usually these are empty regions" in issue.message
    assert tuple(i for i in result.issues if i.code != CODE) == kept.issues
    pd.testing.assert_frame_equal(pd.read_parquet(out / "lost/plane_histograms.parquet"), table)
    report = json.loads((out / "lost/discovery_report.json").read_text(encoding="utf-8"))
    assert [i["code"] for i in report["issues"]].count(CODE) == 1


def test_check_warns_about_an_image_with_missing_chunks(tmp_path, capsys):
    root, out = labelled_experiment(tmp_path)
    _run(root, out)
    pieces(root / "ctrl/rep1/b.ome.zarr")[5].unlink()
    capsys.readouterr()
    assert main(["check", str(root), "--output", str(out)]) == 0  # a warning, not an error
    said = " ".join(capsys.readouterr().out.split())
    assert "The OME-Zarr image ctrl/rep1/b.ome.zarr: 1 of 32 parts is not stored" in said


def test_a_mask_with_missing_chunks_gets_a_report_line_not_a_warning(tmp_path):
    root, out = labelled_experiment(tmp_path)
    kept = _run(root, out / "kept")
    for key in _keys(root / f"{LABEL}/0", (0, 1), label=True):
        key.unlink()
    result = _run(root, out / "lost")
    assert result.issues == kept.issues
    assert result.mask_missing_chunks == (MissingChunks(LABEL, 2, 16, 0),)
    line = f"{LABEL}: 2 of 16 chunks are not stored, read as 0"
    assert any(s.startswith(f"OME-Zarr mask {line}") for s in run_summary(result).splitlines())
    report = json.loads((out / "lost/discovery_report.json").read_text(encoding="utf-8"))
    assert report["masks"]["missing_chunks"] == {
        LABEL: {"missing": 2, "chunks": 16, "fill_value": 0}
    }
    assert f"  {line}" in (out / "lost/discovery_report.txt").read_text(encoding="utf-8")
    assert "leave out empty regions" in run_summary(result)
    page = (out / "lost/report.html").read_text(encoding="utf-8")
    assert "Parts of OME-Zarr images that are not stored" in page and line in page


def test_complete_stores_add_nothing(tmp_path):
    root, out = labelled_experiment(tmp_path)
    result = _run(root, out)
    assert not result.mask_missing_chunks
    assert CODE not in {i.code for i in result.issues}
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert "missing_chunks" not in report["masks"]
    assert "Parts of OME-Zarr images that are not stored" not in (out / "report.html").read_text(
        encoding="utf-8"
    )
    assert "OME-Zarr mask" not in run_summary(result)
