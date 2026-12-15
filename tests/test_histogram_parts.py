"""The mask step's page reads the histogram table in parts (roadmap A3).

What these tests hold: the parts are the whole table's rows, checked by the same rules, and give
its content digest (:mod:`.histogram_parts`); pooling one histogram at a time gives
normalization's ``PooledHistogram`` bit for bit (:mod:`.histogram_pools`); the page written from
the parts is the page written from the whole table, byte for byte; the mask step never reads
the whole table; and its peak memory no longer grows with the number of images.
"""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest
from morphobricks_normalization import parquet_io
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.parquet_io import content_sha256, read_plane_histograms
from morphobricks_normalization.pooling import PooledHistogram
from morphobricks_normalization.ranges import HistogramSettings

from many_images_tree import build
from morphobricks_preprocessing import histogram_parts, histogram_pools, report_page_source
from morphobricks_preprocessing.histogram_parts import (
    PartsUnusable,
    content_sha256_in_parts,
    part_rows,
    record_parts,
)
from morphobricks_preprocessing.histogram_pools import PoolBuilder, PoolOrderError
from morphobricks_preprocessing.report_page import render_page
from morphobricks_preprocessing.report_page_model import RECOMPUTED
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_vignettes import vignettes
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step

TABLE = "plane_histograms.parquet"


def _no_vignettes(inputs, findings):
    return vignettes((), inputs.experiment_root, None, False)


@pytest.fixture(scope="module")
def many(tmp_path_factory):
    """A run of 16 two-channel 16-bit images in 8 repeats, without its mask step."""
    return build(tmp_path_factory.mktemp("many"), 16, 2)


def _rows(record):
    return (
        record.plane_id,
        record.channels,
        [(h.counts.tolist(), h.underflow, h.overflow, h.pixel_min) for h in record.histograms],
    )


def test_the_parts_are_the_whole_tables_rows_and_digest(many):
    path = many / TABLE
    budget = 3 * 2 * 65536 * 16  # three rows a part
    assert part_rows(2, 65536, budget) == 3 and part_rows(2, 65536, 1) == 1
    parts = [records for _, records in record_parts(path, budget)]
    assert [len(p) for p in parts[:-1]] == [3] * (len(parts) - 1) and len(parts) > 4
    whole = read_plane_histograms(path)
    assert [_rows(r) for p in parts for r in p] == [_rows(r) for r in whole]
    for rows in (1, 3, 1000):
        assert content_sha256_in_parts(path, rows) == content_sha256(path)


def test_a_damaged_table_is_left_to_the_whole_read(many, tmp_path):
    damaged = tmp_path / TABLE
    data = bytearray((many / TABLE).read_bytes())
    data[len(data) // 2 : len(data) // 2 + 64] = bytes(64)
    damaged.write_bytes(bytes(data))
    with pytest.raises(PartsUnusable):
        for _ in record_parts(damaged):
            pass
    text = tmp_path / "text.parquet"
    text.write_text("schema_version\n5\n", encoding="utf-8")
    with pytest.raises(PartsUnusable):
        next(record_parts(text))


def _histograms(seed: int) -> list:
    rng = np.random.default_rng(seed)
    robust = HistogramSettings("robust", robust_quantiles=(5.0, 95.0))
    found = []
    for index in range(40):
        if index % 3 == 0:
            plane = rng.integers(0, 3000 + 50 * index, (16, 16), dtype=np.uint16)
            found.append(compute_plane_histogram(plane))
        elif index % 7 == 0:
            found.append(compute_plane_histogram(np.full((4, 4), np.nan, np.float32)))
        else:
            plane = rng.normal(index - 20, 5, (24, 24)).astype(np.float32)
            found.append(compute_plane_histogram(plane, 64, settings=robust))
    return found


@pytest.mark.parametrize("flush", [1, 50, 2**20])
@pytest.mark.parametrize("kind", ["integer", "float", "mixed"])
def test_pooling_one_at_a_time_is_pooledhistogram_bit_for_bit(monkeypatch, flush, kind):
    monkeypatch.setattr(histogram_pools, "FLUSH_ENTRIES", flush)
    hists = _histograms(7)
    if kind != "mixed":
        hists = [h for h in hists if (h.dtype.kind == "u") == (kind == "integer")]
    tails = sum(not t.is_empty for h in hists for t in (h.underflow, h.overflow))
    assert (tails > 0) == (kind != "integer"), tails  # M7: the float planes do have tails
    builder = PoolBuilder()
    for hist in hists:
        builder.add(hist)
    built, whole = builder.pooled(), PooledHistogram(hists)
    assert type(built) is PooledHistogram
    assert vars(built).keys() == vars(whole).keys()
    for name, value in vars(whole).items():
        if isinstance(value, np.ndarray):
            assert value.dtype == vars(built)[name].dtype, name
            assert value.tobytes() == vars(built)[name].tobytes(), name
        else:
            assert value == vars(built)[name], name
    assert built.summary() == whole.summary()
    assert built.linear_percentile(37.5) == whole.linear_percentile(37.5)


def test_a_negative_zero_is_left_to_the_whole_pool():
    hist = compute_plane_histogram(np.array([[-0.0, 1.0], [2.0, 3.0]], np.float32), 4)
    builder = PoolBuilder()
    if bool((np.signbit(hist.representatives) & (hist.representatives == 0)).any()):
        with pytest.raises(PoolOrderError):
            builder.add(hist)
    merged = histogram_pools._Merged()
    with pytest.raises(PoolOrderError):
        merged.add(np.array([-0.0, 1.0]), np.array([1, 1], np.int64))


def _pages(output, monkeypatch):
    inputs = recorded_page_inputs(output, None, ((), (None, "")), _no_vignettes)
    names = ["report.html"]
    with monkeypatch.context() as patched:
        patched.setattr(report_page_source, "_in_parts", report_page_source._whole)
        whole = recorded_page_inputs(output, None, ((), (None, "")), _no_vignettes)
    return inputs, render_page(inputs, names), render_page(whole, names)


def test_the_page_from_parts_is_the_page_from_the_whole_table(many, monkeypatch):
    monkeypatch.setattr(histogram_parts, "PART_BYTES", 3 * 2 * 65536 * 16)
    inputs, parts, whole = _pages(many, monkeypatch)
    assert inputs.findings.source == RECOMPUTED
    assert inputs.groups.summaries and inputs.groups.curves
    assert parts == whole


def test_a_refusal_while_reading_in_parts_reads_the_table_whole(many, monkeypatch):
    calls = []
    real = report_page_source._whole

    def whole(*args):
        calls.append(args)
        return real(*args)

    monkeypatch.setattr(report_page_source, "_whole", whole)
    monkeypatch.setattr(histogram_pools.RepeatPools, "add", _refuse)
    inputs = recorded_page_inputs(many, None, ((), (None, "")), _no_vignettes)
    assert calls and inputs.findings.source == RECOMPUTED


def _refuse(self, record):
    raise ValueError("refused")


def test_the_mask_step_never_reads_the_whole_table(tmp_path, monkeypatch):
    output = build(tmp_path, 8, 1)

    def refused(*args, **kwargs):
        raise AssertionError("the whole table was read")

    monkeypatch.setattr(parquet_io, "_read_arrow", refused)
    result = describe_masks(prepare_mask_step(None, output))
    assert result.path is not None and not result.issues
    page = (output / "report.html").read_text(encoding="utf-8")
    assert "written by the mask step" in page
    assert "could not be verified" not in page and "could not be built" not in page


def _peak(output) -> int:
    tracemalloc.start()
    try:
        recorded_page_inputs(output, None, ((), (None, "")), _no_vignettes)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_the_page_peak_memory_does_not_grow_with_the_images(tmp_path, monkeypatch):
    # Each 16-bit channel histogram is about 1 MiB once read (counts and representatives): a
    # whole read of 48 images holds about 48 MiB, of 8 images 8 MiB. In parts of 2 MiB, the
    # peak is the part, one image and the pools per repeat, whatever the number of images.
    monkeypatch.setattr(histogram_parts, "PART_BYTES", 2 * 2**20)
    small, large = build(tmp_path / "small", 8, 1), build(tmp_path / "large", 48, 1)
    _peak(small)  # imports and caches first
    few, many = _peak(small), _peak(large)
    assert many < few + 8 * 2**20, (few, many)
