"""The two plane memory figures, named apart (owner's mosaic run of 4 December 2026).

For one plane of the formin mosaic (OME-Zarr, 30720 x 36864, 3 channels, uint16, chunks
1 x 1024 x 1024) the run warned that its planes "would need up to 38.0 GiB" while
``xyc_plane_memory`` (the bound ``RunInputs.read_plane`` enforces) gave about 14.8 GiB (14.8 and
8.6 GiB since 24 December 2026). Both
are right, and different: the run's figure is one channel read *and measured* (most of it
the histogram's working arrays), the other the pixels of all three channels with no
histogram. The texts now say which is which. The store is written lazily (metadata only).
"""

from __future__ import annotations

import numpy as np
import pytest
from morphobricks_normalization.histogram import estimate_histogram_memory

from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.image_qc import qc_memory
from morphobricks_preprocessing.plane_channels import (
    OPEN_BYTES,
    ZARR_COPIES,
    read_xyc_plane,
    xyc_plane_memory,
)
from morphobricks_preprocessing.planes import (
    PlaneMemoryError,
    check_planes,
    format_bytes,
    plane_layout,
)

pytest.importorskip("zarr")
from zarr_tree import Unwritten, write_ngff  # noqa: E402

Y, X, C = 30720, 36864, 3
CHUNK = 1024
REL = "ctrl/rep1/formin_mosaic.zarr"
MAPPING = AxisMapping("CYX", ("C", "Y", "X"))
PLANE = Y * X * 2  # one channel, uint16
BATCH = 32 * 2**20  # the chunks decoded at once, of the 1,080 one plane touches


@pytest.fixture
def mosaic(tmp_path):
    root = tmp_path / "exp"
    write_ngff(root / REL, Unwritten((C, Y, X), "uint16"), axes="cyx", chunks=(1, CHUNK, CHUNK))
    store_bytes = sum(f.stat().st_size for f in (root / REL).rglob("*") if f.is_file())
    assert store_bytes < 64 * 1024  # metadata only: no chunk is written
    return root


def test_the_run_figure_is_one_channel_read_and_measured(mosaic):
    layout = plane_layout(mosaic / REL, MAPPING)
    histogram = 12 * Y * X + estimate_histogram_memory(0, np.dtype("uint16"))
    finished = C * 5 * 8 * 65536
    assert layout.memory_estimate == (BATCH + PLANE + histogram + qc_memory(Y, X, False) + finished)
    assert histogram > 0.8 * layout.memory_estimate  # mostly the histogram's arrays
    assert format_bytes(layout.memory_estimate) == "14.8 GiB"


def test_the_read_plane_figure_is_every_channel_without_a_histogram(mosaic):
    memory = xyc_plane_memory(mosaic / REL, MAPPING)
    assert memory == (C + 1) * PLANE + (ZARR_COPIES + 2) * BATCH + OPEN_BYTES
    assert format_bytes(memory) == "8.6 GiB"
    assert format_bytes(xyc_plane_memory(mosaic / REL, MAPPING, 1)) == "4.4 GiB"


def test_the_run_warning_names_its_figure_as_one_channel_measured(mosaic):
    issues = check_planes(mosaic, {REL: MAPPING})
    (issue,) = issues
    assert issue.code == "planes_read_in_blocks" and issue.paths == (REL,)
    assert "14.8 GiB" in issue.message and "one channel" in issue.message
    assert "one channel and its histogram" in issue.message
    assert "all channels without a histogram needs another amount" in issue.message
    assert "would need up to 14.8 GiB" in issue.message
    assert "raise the memory limit to 14.8 GiB" in issue.action


def test_the_read_plane_refusal_names_its_figure_as_pixels_only(mosaic):
    with pytest.raises(PlaneMemoryError) as caught:
        read_xyc_plane(mosaic / REL, MAPPING)
    text = str(caught.value)
    assert "all 3 channels" in text and "8.6 GiB" in text
    assert "the pixels only: no histogram is computed" in text
