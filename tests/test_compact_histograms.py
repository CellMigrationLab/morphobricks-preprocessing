"""A run holds each plane's histogram as its occupied bins (#77).

What these tests hold: a compact histogram gives every value of the histogram it was made from,
bit for bit, and keeps none of the arrays it makes; a run, a resumed run and an unchanged rerun
publish the same bytes as with whole histograms; and an earlier table that cannot be read in
parts is still reused.
"""

from __future__ import annotations

from functools import cached_property

import numpy as np
import pytest
from morphobricks_normalization.histogram import PlaneHistogram, compute_plane_histogram
from morphobricks_normalization.ranges import HistogramSettings

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.histogram_parts import PartsUnusable
from morphobricks_preprocessing.histogram_pools import compact
from morphobricks_preprocessing.run import resume, reuse, rows, staging
from morphobricks_preprocessing.run.modes import RunMode
from run_files import outputs
from tiff_tree import write_data
from worker_bytes import fixed_clock, fresh_run

__all__ = ["fixed_clock"]  # the autouse fixture, imported to apply to this module

CYX = prefill_mapping("CYX")

MEMBERS = vars(PlaneHistogram).items()
CACHED = [name for name, value in MEMBERS if isinstance(value, cached_property)]
VALUES = [name for name, value in MEMBERS if isinstance(value, property)]


def _planes():
    rng = np.random.default_rng(3)
    robust = HistogramSettings("robust", robust_quantiles=(5.0, 95.0))
    yield compute_plane_histogram(rng.integers(0, 3000, (16, 16), dtype=np.uint16))
    yield compute_plane_histogram(rng.integers(0, 255, (16, 16), dtype=np.uint8))
    yield compute_plane_histogram(np.zeros((4, 4), np.uint16))
    yield compute_plane_histogram(rng.normal(0, 5, (24, 24)).astype(np.float32), 64)
    yield compute_plane_histogram(
        rng.normal(0, 5, (24, 24)).astype(np.float32), 64, settings=robust
    )  # with tails
    yield compute_plane_histogram(np.full((4, 4), np.nan, np.float32))


def _value(histogram, name):
    """The value, or the type of the error it gives (an image without a finite pixel)."""
    try:
        return getattr(histogram, name)
    except TypeError as exc:
        return type(exc)


def _same(found, wanted, name):
    if isinstance(wanted, np.ndarray):
        assert found.dtype == wanted.dtype and found.shape == wanted.shape, name
        assert found.tobytes() == wanted.tobytes(), name
    elif isinstance(wanted, tuple):
        assert len(found) == len(wanted), name
        for one, other in zip(found, wanted, strict=True):
            _same(one, other, name)
    else:
        assert repr(found) == repr(wanted), name  # repr: NaN equals itself


@pytest.mark.parametrize("whole", list(_planes()))
def test_a_compact_histogram_gives_every_value_and_keeps_no_array(whole):
    kept = compact(whole)
    assert isinstance(kept, PlaneHistogram)
    assert CACHED and VALUES  # what normalization computes from the counts
    for name in (*PlaneHistogram.__dataclass_fields__, *CACHED, *VALUES):
        _same(_value(kept, name), _value(whole, name), name)
    held = sum(array.nbytes for array in kept.__dict__["occupied"])
    assert held == 12 * np.count_nonzero(whole.counts)
    assert not {"counts", *CACHED} & set(vars(kept))


@pytest.fixture
def experiment(tmp_path):
    """Eight three-channel 16-bit images in four biological repeats."""
    rng = np.random.default_rng(1)
    for condition in ("ctrl", "drug"):
        for repeat in ("r1", "r2"):
            for name in ("a", "b"):
                pixels = rng.integers(0, 4000, (3, 16, 16), dtype=np.uint16)
                write_data(tmp_path / "exp" / condition / repeat / f"{name}.tif", pixels, "CYX")
    return tmp_path / "exp"


def _rerun(experiment, output):
    """Run the output folder again, unchanged; return the bytes of its published files."""
    result = run_described(experiment, CYX, output_folder=output)
    assert result.written and result.read == () and len(result.unchanged) == 8
    return outputs(output)


def test_a_run_and_a_rerun_publish_the_same_bytes_as_with_whole_histograms(
    tmp_path, experiment, monkeypatch
):
    out = tmp_path / "out"
    _, first = fresh_run(experiment, out, 1, CYX, keep=())
    again = _rerun(experiment, out)
    for module in (rows, reuse):
        monkeypatch.setattr(module, "compact", lambda histogram: histogram)
    _, whole = fresh_run(experiment, out, 1, CYX, keep=())
    assert first["plane_histograms.parquet"] and first == whole
    assert again == _rerun(experiment, out)


def _resumed(experiment, output, monkeypatch):
    """Stop a run at its sixth image, then resume it; return the bytes of its published files."""
    read, calls = resume._read_file, []

    def stopping(*args, **kwargs):
        calls.append(args[1])
        if len(calls) == 6:
            raise KeyboardInterrupt
        return read(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(resume, "_read_file", stopping)
        with pytest.raises(KeyboardInterrupt):
            fresh_run(experiment, output, 1, CYX, keep=())
    result = run_described(experiment, CYX, output_folder=output, mode=RunMode(workers=1))
    assert result.written and len(result.resumed) == 5 and len(result.read) == 3
    return outputs(output)


def test_a_resumed_run_holds_occupied_bins_and_publishes_the_same_bytes(
    tmp_path, experiment, monkeypatch
):
    """The staged rows were held whole, so a resumed run needed as much memory as before #846."""
    out, held, load = tmp_path / "out", [], resume.load_staged

    def loading(*args, **kwargs):
        found = load(*args, **kwargs)
        held.extend(found[0].values())
        return found

    monkeypatch.setattr(resume, "load_staged", loading)
    first = _resumed(experiment, out, monkeypatch)
    histograms = [h for file in held for row in file.records for h in row.histograms]
    assert len(histograms) == 5 * 3
    assert all("occupied" in vars(h) and "counts" not in vars(h) for h in histograms)
    monkeypatch.setattr(staging, "compact_row", lambda row: row)
    assert first["plane_histograms.parquet"] and _resumed(experiment, out, monkeypatch) == first


def test_a_table_that_cannot_be_read_in_parts_is_still_reused(tmp_path, experiment, monkeypatch):
    out = tmp_path / "out"
    fresh_run(experiment, out, 1, CYX, keep=())
    expected = _rerun(experiment, out)

    def unusable(table):
        raise PartsUnusable("another normalization version")

    monkeypatch.setattr(reuse, "record_parts", unusable)
    assert _rerun(experiment, out) == expected
