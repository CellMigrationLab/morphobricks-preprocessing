"""The read check's memory plan, measured with :mod:`tracemalloc` (#787 review, plan A3).

The plan counts reading and the pictures (rendering included) before any pixel is read. These
tests run the check at a limit just above the plan and measure the peak: a plan term that
under-counts makes the peak pass the limit. The reading terms of the plane readers (#742) are
not taken as proof for this route: the check route is measured too.
"""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest

from morphobricks_preprocessing import volume_check as vc
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.volume_pictures import VolumeMask
from tiff_tree import write_data

MAPPING = AxisMapping("ZCYX", "ZCYX")


@pytest.fixture(scope="module")
def volume(tmp_path_factory):
    """A zlib-tiled ZCYX volume of 4 x 2 x 768 x 768 uint16."""
    data = np.random.default_rng(0).integers(0, 4000, (4, 2, 768, 768), dtype=np.uint16)
    path = tmp_path_factory.mktemp("memory") / "v.tif"
    return write_data(path, data, axes="ZCYX", compression="zlib", tile=(256, 256))


def _mask():
    plane = np.zeros((768, 768), np.uint16)
    plane[100:300, 200:400] = 1
    return VolumeMask("Nuclei", lambda z: plane.copy(), plane.nbytes)


def _peak(run):
    """Return the result and the traced peak of ``run``, after one untraced run (warm caches)."""
    run()
    tracemalloc.start()
    try:
        result = run()
        return result, tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


@pytest.mark.parametrize("masks", [0, 1, 3], ids=["no-mask", "one-mask", "three-masks"])
def test_the_pictures_fit_in_the_plan_at_a_limit_just_above_it(volume, masks):
    shown = [_mask() for _ in range(masks)]
    plan = vc.plan_memory(vc.plane_layout(volume, MAPPING, measure=False), shown)
    limit = plan.reading + plan.pictures  # the least limit the pictures are made at
    assert vc.plan_memory(
        vc.plane_layout(volume, MAPPING, memory_limit=limit, measure=False), shown
    ).pictures_fit
    result, peak = _peak(lambda: vc.check_volume(volume, MAPPING, memory_limit=limit, masks=shown))
    assert result.pictures_left_out is None and len(result.pictures) == 4
    assert peak <= limit, f"peak {peak} over the limit {limit}"


def test_the_whole_plane_check_route_stays_within_its_reading_estimate(volume):
    layout = vc.plane_layout(volume, MAPPING, measure=False)
    assert not layout.in_blocks
    result, peak = _peak(lambda: vc.check_volume(volume, MAPPING, pictures=False))
    assert result.planes_read == 8
    # Measured: 0.98 to 1.12 times the estimate (tile decoding varies); the plane readers'
    # terms (#742) under-count by up to 12 % here, noted for them, guarded at 1.25.
    assert peak <= 1.25 * layout.memory_estimate, (peak, layout.memory_estimate)


def test_the_block_check_route_overshoot_is_bounded(volume):
    limit = 2**20
    result, peak = _peak(
        lambda: vc.check_volume(volume, MAPPING, memory_limit=limit, pictures=False)
    )
    assert result.planes_read == 8
    assert peak <= 2 * limit, (peak, limit)  # measured 1.43 times; see the strict xfail below


@pytest.mark.xfail(
    strict=True,
    reason="Reading in blocks peaks at about twice the block estimate of the plane readers "
    "(#787 review: 1.5 MB at a 1 MiB limit); the plane readers' terms (#742), not this check.",
)
def test_the_block_check_route_stays_within_its_limit(volume):
    limit = 2**20
    layout = vc.plane_layout(volume, MAPPING, memory_limit=limit, measure=False)
    assert layout.in_blocks and layout.fits
    result, peak = _peak(
        lambda: vc.check_volume(volume, MAPPING, memory_limit=limit, pictures=False)
    )
    assert result.planes_read == 8
    assert peak <= limit, (peak, limit)
