"""QC metrics of planes read in blocks are those of the whole plane (owner decision Q4, §19).

The pairs and Laplacian centres that cross a block edge are summed from the rows and columns
kept around the block, so the memory limit, which sets the blocks, changes no value: with the
real readers (TIFF strips, OME-Zarr 0.4 and 0.5, sharded), the same image at three limits gives
the same table.
"""

import csv

import numpy as np
import pytest

from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.image_qc import METRICS
from morphobricks_preprocessing.image_qc_record import IMAGE_QC_FILENAME
from morphobricks_preprocessing.image_qc_table import COLUMNS, read_image_qc
from morphobricks_preprocessing.manifest import RunSettings
from morphobricks_preprocessing.planes import iter_xyc_planes, plane_layout
from morphobricks_preprocessing.run.rows import _measure
from qc_tree import CTYX, IMAGES, make_experiment, run
from test_image_qc import cells
from tiff_tree import write_data
from zarr_tree import write_ngff, write_sharded_ngff


@pytest.fixture
def experiment(tmp_path):
    return make_experiment(tmp_path)


def rows_limit(path, mapping, rows):
    """Return the smallest memory limit at which the plane's blocks are ``rows`` rows high."""
    low, high = plane_layout(path, mapping, memory_limit=1).block_memory_estimate, 2**30
    while low < high:  # the blocks grow with the limit until the plane fits whole
        middle = (low + high) // 2
        layout = plane_layout(path, mapping, memory_limit=middle)
        if not layout.in_blocks or layout.block_shape[0] >= rows:
            high = middle
        else:
            low = middle + 1
    assert plane_layout(path, mapping, memory_limit=low).block_shape[0] == rows
    return low


def metric_columns(path):
    """Return the table without its ``read_in_blocks`` column."""
    drop = COLUMNS.index("read_in_blocks")
    with path.open(encoding="utf-8", newline="") as handle:
        return [row[:drop] + row[drop + 1 :] for row in csv.reader(handle)]


def test_three_memory_limits_give_the_same_qc_table(tmp_path, experiment):
    path = experiment / IMAGES[0]
    limits = [2**30, rows_limit(path, CTYX, 16), rows_limit(path, CTYX, 1)]
    heights = [
        {
            block.pixels.shape[0]
            for plane in iter_xyc_planes(path, CTYX, memory_limit=limit)
            if plane.channel(0).in_blocks
            for block in plane.channel(0).blocks()
        }
        for limit in limits[1:]
    ]
    assert heights == [{16, 8}, {1}]  # 40 rows: bands of 16, 16 and 8; then single rows
    outs = [tmp_path / f"out{i}" for i in range(3)]
    for limit, out in zip(limits, outs, strict=True):
        run(experiment, out, memory_limit=limit)
    tables = [out / IMAGE_QC_FILENAME for out in outs]
    assert tables[1].read_bytes() == tables[2].read_bytes()  # both read in blocks
    assert metric_columns(tables[0]) == metric_columns(tables[1])  # whole against blocks
    rows = read_image_qc(tables[1])
    assert all(row.read_in_blocks for row in rows)
    assert all(row.qc.correlation_16 is not None for row in rows)  # pairs across 16-row bands
    assert not any(row.read_in_blocks for row in read_image_qc(tables[0]))


def _qc(path, axes, limit):
    """Return the QC metrics of every channel plane of ``path`` and whether any was in blocks."""
    settings = RunSettings(bin_count=None, memory_limit=limit)
    found, blocks = [], False
    for plane in iter_xyc_planes(path, prefill_mapping(axes), memory_limit=limit):
        for c in range(plane.channel_count):
            channel = plane.channel(c)
            blocks |= channel.in_blocks
            found.append(_measure(channel, settings)[2])
    return found, blocks


def _field():
    return np.stack([cells(seed=s, side=300) for s in (1, 2)])


@pytest.mark.parametrize(
    "kind", ["tiff_strips", "tiff_tiles", "zarr_0.4", "zarr_0.5", "zarr_sharded"]
)
def test_the_readers_give_the_same_metrics_at_three_limits(tmp_path, kind):
    data = _field()
    path = tmp_path / ("a.tif" if kind.startswith("tiff") else "a.zarr")
    if kind == "tiff_strips":
        write_data(path, data, "CYX")
    elif kind == "tiff_tiles":
        write_data(path, data, "CYX", tile=(64, 64))
    elif kind == "zarr_sharded":
        write_sharded_ngff(path, data, "cyx", chunks=(1, 32, 32), shards=(1, 128, 128))
    else:
        write_ngff(path, data, "cyx", version=kind[-3:], chunks=(1, 40, 56))
    whole, in_blocks = _qc(path, "CYX", 2**30)
    assert not in_blocks
    layout = plane_layout(path, prefill_mapping("CYX"), memory_limit=1)
    small = layout.block_memory_estimate
    for limit in (small, (small + layout.memory_estimate) // 2):
        found, in_blocks = _qc(path, "CYX", limit)
        assert in_blocks and found == whole, (kind, limit)
    assert all(m is not None for qc in whole for m in (qc.tenengrad, qc.correlation_16))
    assert {name for qc in whole for name, _ in qc.reasons} <= set(METRICS)
