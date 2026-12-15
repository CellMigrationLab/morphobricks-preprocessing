"""Reading the histogram table in parts: refusals, row orders, pools and fallbacks (roadmap A3).

What these tests hold, beyond ``test_histogram_parts.py``: a table the whole read refuses is
refused in parts too, with the same reason, when its problem spans parts (a repeated plane, a
second bin count); the digest and channel refusals come in ``read_records``' order and name its
row; rows not grouped by image go to the whole read and unsorted rows give the same figures;
partial channels give the same note; the pools of many repeats of wide histograms take their
distinct values, not their planes; and a changed normalization internal, another normalization
version or a module that cannot be imported sends the page to the whole read, logged.
"""

from __future__ import annotations

import dataclasses
import logging
import sys
import tracemalloc
from importlib.metadata import version
from types import SimpleNamespace

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from morphobricks_normalization import table_rows
from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.parquet_io import (
    content_sha256,
    read_plane_histograms,
    write_plane_histograms,
)
from morphobricks_normalization.table_format import PlaneHistogramsError

from many_images_tree import build
from morphobricks_preprocessing import histogram_parts, histogram_pools, report_page_source
from morphobricks_preprocessing.histogram_parts import PartsUnusable, record_parts
from morphobricks_preprocessing.histogram_pools import RepeatPools
from morphobricks_preprocessing.intensity import check_intensities
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.report_page import render_page
from morphobricks_preprocessing.report_page_groups import PARTIAL, pooled_groups, repeat_groups
from morphobricks_preprocessing.report_page_model import RECOMPUTED
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_table import scan_table
from morphobricks_preprocessing.report_page_vignettes import vignettes
from morphobricks_preprocessing.run_inputs_checks import read_records
from morphobricks_preprocessing.run_inputs_error import RunInputsError
from morphobricks_preprocessing.testing import make_clean_run

TABLE = "plane_histograms.parquet"
SETTINGS = IntensityCheckSettings()


def _no_vignettes(inputs, findings):
    return vignettes((), inputs.experiment_root, None, False)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """A run of 16 two-channel 16-bit images in 8 repeats, without its mask step."""
    return build(tmp_path_factory.mktemp("parts"), 16, 2)


def _rewritten(table: pa.Table, path) -> object:
    pq.write_table(table, path)
    return path


def _refusal(path, budget=1) -> str:
    with pytest.raises(PartsUnusable) as raised:
        for _ in record_parts(path, budget):
            pass
    return str(raised.value)


def test_a_plane_repeated_in_a_later_part_is_refused(run, tmp_path):
    # M1: the state of the rows before a part (here one row a part) is kept across parts.
    table = pq.read_table(run / TABLE)
    path = _rewritten(pa.concat_tables([table, table.slice(0, 1)]), tmp_path / TABLE)
    with pytest.raises(PlaneHistogramsError) as whole:
        read_plane_histograms(path)
    found = _refusal(path)
    assert "is already in row 1" in found and str(whole.value) in found


def test_a_second_bin_count_in_a_later_part_is_refused(run, tmp_path):
    table = pq.read_table(run / TABLE)
    bins = table.column("bin_count").to_pylist()
    bins[3] = 4096
    index = table.schema.get_field_index("bin_count")
    changed = table.set_column(index, "bin_count", pa.array(bins, pa.int64()))
    path = _rewritten(changed, tmp_path / TABLE)
    with pytest.raises(PlaneHistogramsError) as whole:
        read_plane_histograms(path)
    found = _refusal(path)
    assert "its bin_count is 4096, but row 1 has 65536" in found and str(whole.value) in found


def _other_channels(manifest, paths):
    files = tuple(
        dataclasses.replace(e, channel_ids=("ch9",)) if e.relative_path in paths else e
        for e in manifest.files
    )
    return dataclasses.replace(manifest, files=files)


def _scan_refusal(table, manifest) -> str:
    with pytest.raises(RunInputsError) as whole:
        read_records(table, manifest)
    with pytest.raises(RunInputsError) as parts:
        scan_table(table, manifest, SETTINGS, budget=1)
    assert str(parts.value) == str(whole.value)
    return str(parts.value)


def test_the_first_row_with_other_channels_is_named(run):
    # M4: the first row in the table's order, as read_records names it.
    table, manifest = run / TABLE, read_manifest(run / "run_manifest.json")
    rows = read_plane_histograms(table)
    later = {rows[5].source_relative_path, rows[9].source_relative_path}
    found = _scan_refusal(table, _other_channels(manifest, later))
    assert f"row {rows[5].plane_id} has the channels" in found


def test_another_digest_is_refused_before_other_channels(run):
    # M3: the content digest first, then the channels, as read_records.
    table, manifest = run / TABLE, read_manifest(run / "run_manifest.json")
    rows = read_plane_histograms(table)
    both = dataclasses.replace(
        _other_channels(manifest, {rows[2].source_relative_path}),
        histogram_table_content_sha256="0" * 64,
    )
    assert "another content digest" in _scan_refusal(table, both)


def _reordered(output, records, tmp_path):
    """Write ``records`` as a table and return it with a manifest recording its digest."""
    path = tmp_path / TABLE
    ids = sorted({c for r in records for c in r.channels})
    write_plane_histograms(records, path, channel_ids=ids)
    manifest = read_manifest(output / "run_manifest.json")
    return path, dataclasses.replace(manifest, histogram_table_content_sha256=content_sha256(path))


def test_planes_of_an_image_apart_go_to_the_whole_read(tmp_path):
    # M5: the planes of one image not together (interleaved with another image's).
    clean = make_clean_run(tmp_path / "t", axes="TCYX", shape=(3, 2, 16, 16))
    rows = read_plane_histograms(clean.output / TABLE)
    a, b = rows[0].source_relative_path, rows[-1].source_relative_path
    first, last = (
        [r for r in rows if r.source_relative_path == a],
        [r for r in rows if r.source_relative_path == b],
    )
    mixed = [r for pair in zip(first, last, strict=True) for r in pair]
    path, manifest = _reordered(clean.output, mixed, tmp_path)
    scan_table(path, manifest, None)  # without findings, nothing needs the images together
    with pytest.raises(PartsUnusable, match="are not together"):
        scan_table(path, manifest, SETTINGS)


def test_unsorted_rows_give_the_whole_reads_figures(run, tmp_path):
    # M6: images in another order (each image's planes together): the same summaries and pools.
    rows = read_plane_histograms(run / TABLE)[::-1]
    path, manifest = _reordered(run, rows, tmp_path)
    scan = scan_table(path, manifest, SETTINGS, budget=3 * 2 * 65536 * 16)
    assert scan.intensity == check_intensities(rows, SETTINGS)
    assert pooled_groups(scan.pools) == repeat_groups(rows)


def test_partial_channels_give_the_whole_reads_note(run):
    # M9: a repeat with a channel in only some of its planes.
    rows = read_plane_histograms(run / TABLE)
    key = rows[0].group_key("biological_repeat")
    cut = dataclasses.replace(rows[0], histograms=rows[0].histograms[:1], channels=("ch1",))
    rows = [cut, *rows[1:]]
    assert sum(r.group_key("biological_repeat") == key for r in rows) > 1
    pools = RepeatPools()
    for record in rows:
        pools.add(record)
    assert pools.partial()
    found = pooled_groups(pools)
    assert found == repeat_groups(rows)
    assert found.note == PARTIAL and not found.summaries


class _Row:
    """A row of one wide 16-bit channel, as RepeatPools reads it."""

    channels = ("ch1",)

    def __init__(self, repeat: int, hist: object) -> None:
        self.repeat, self.hist = repeat, hist

    def group_key(self, level: str) -> tuple[str, str]:
        return ("ctrl", f"rep{self.repeat:02d}")

    def channel_histogram(self, channel: str) -> object:
        return self.hist


def test_pools_of_many_repeats_of_wide_histograms_take_their_values_not_their_planes():
    # 24 repeats of 6 planes, each about 41,000 occupied bins of 65,536: waiting pairs would hold
    # 24 x 6 x 41,000 x 16 bytes (about 90 MiB); merged, each repeat keeps about 60,000 values.
    rng = np.random.default_rng(3)
    rows = []
    for repeat in range(24):
        for _ in range(6):
            hist = compute_plane_histogram(rng.integers(0, 60000, (256, 256), dtype=np.uint16))
            assert hist.representatives.size and int((hist.counts > 0).sum()) > 35000
            rows.append(_Row(repeat, hist))
    pools = RepeatPools()
    tracemalloc.start()
    try:
        for row in rows:
            pools.add(row)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 40 * 2**20, peak
    assert pools.pooled(("ctrl", "rep00"), "ch1").n_planes == 6


def _page(output):
    return recorded_page_inputs(output, None, ((), (None, "")), _no_vignettes)


def _whole_page(output, monkeypatch):
    with monkeypatch.context() as patched:
        patched.setattr(report_page_source, "_in_parts", report_page_source._whole)
        return render_page(_page(output), ["report.html"])


def _falls_back(output, monkeypatch, caplog, reason: str) -> None:
    whole = _whole_page(output, monkeypatch)
    with caplog.at_level(logging.WARNING, logger=report_page_source.__name__):
        inputs = _page(output)
    assert inputs.findings.source == RECOMPUTED
    assert render_page(inputs, ["report.html"]) == whole
    assert any("not in parts" in r.message and reason in r.message for r in caplog.records)


def test_a_renamed_row_check_sends_the_page_to_the_whole_read(run, monkeypatch, caplog):
    # Only the parts' view of the module changes: the whole read keeps normalization's own.
    renamed = SimpleNamespace(
        check_table=table_rows.check_table,
        type_name=table_rows.type_name,
        _TableState=table_rows._TableState,
        _check_batch=table_rows._batch_records,
    )
    monkeypatch.setattr(histogram_parts, "table_rows", renamed)
    _falls_back(run, monkeypatch, caplog, "AttributeError")


def test_a_changed_merge_sends_the_page_to_the_whole_read(run, monkeypatch, caplog):
    class Changed:
        PooledHistogram = histogram_pools.pooling.PooledHistogram
        NoValidPixelsError = histogram_pools.pooling.NoValidPixelsError

        @staticmethod
        def _merge(values, counts, order):
            raise AssertionError("not called with three arguments")

    monkeypatch.setattr(histogram_pools, "pooling", Changed)
    _falls_back(run, monkeypatch, caplog, "TypeError")


def test_a_lazy_pooling_error_sends_the_page_to_the_whole_read(run, monkeypatch, caplog):
    def changed(self):
        raise TypeError("pooled() changed")

    monkeypatch.setattr(histogram_pools.PoolBuilder, "pooled", changed)
    _falls_back(run, monkeypatch, caplog, "pooled() changed")


def test_a_module_that_cannot_be_imported_sends_the_page_to_the_whole_read(
    run, monkeypatch, caplog
):
    monkeypatch.setitem(sys.modules, "morphobricks_preprocessing.report_page_table", None)
    _falls_back(run, monkeypatch, caplog, "ModuleNotFoundError")


def test_another_normalization_version_sends_the_page_to_the_whole_read(run, monkeypatch, caplog):
    monkeypatch.setattr(histogram_parts, "REVIEWED_NORMALIZATION", "0.0.0")
    _falls_back(run, monkeypatch, caplog, "is not the version this reader was reviewed against")


def test_the_reviewed_normalization_is_the_installed_one():
    # A pin bump fails here: review histogram_parts and histogram_pools against the new
    # normalization (a new whole-table rule, a changed internal), then move the constant.
    assert version("morphobricks-normalization") == histogram_parts.REVIEWED_NORMALIZATION
