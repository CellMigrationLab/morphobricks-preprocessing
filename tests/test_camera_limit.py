"""Images cut off at the highest value of a camera with fewer bits than their files."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import tifffile
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.records import PlaneRecord

from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.axes import prefill_mapping
from morphobricks_preprocessing.camera_limit import CAMERA_LIMITS, CameraLimit, CameraLimits, pile
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_saturation import camera_card
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_summary import experiment_card
from morphobricks_preprocessing.run import run_experiment
from morphobricks_preprocessing.testing import make_clean_run

NOISE = np.random.default_rng(3).normal(600, 150, 64 * 64).clip(50, 1000)


def plane(*tops, dtype="uint16"):
    """A plane of dim noise with these values in place of its first pixels."""
    pixels = NOISE.copy()
    pixels[: len(tops)] = tops
    return pixels.astype(dtype).reshape(64, 64)


def record(pixels, t=0, path="a/r/x.tif"):
    histogram = compute_plane_histogram(pixels)
    return PlaneRecord(path, "a", "r", "single", histogram, t=t, position_id="x", channels=("DNA",))


@pytest.mark.parametrize("limit", [1023, 4095, 16383])
def test_a_pile_at_exactly_the_limit_is_found(limit):
    step = CAMERA_LIMITS[limit]
    assert pile(compute_plane_histogram(plane(*[limit] * 20))) == 20 and step == 1
    for tops in (
        [limit] * 4,  # too few pixels
        [limit] * 20 + [limit + 1],  # a higher value: the camera can give it
        [limit - 1] * 20,  # not the limit
        [limit] * 6 + [limit - k for k in range(1, 17)] * 2,  # a stain that ends there: no pile
    ):
        assert pile(compute_plane_histogram(plane(*tops))) == 0


@pytest.mark.parametrize(("limit", "step"), [(65472, 64), (65520, 16), (65532, 4)])
def test_the_limit_of_values_multiplied_to_fill_16_bits_is_found(limit, step):
    stretched = plane(*[limit] * 20) // step * step
    assert pile(compute_plane_histogram(stretched)) == 20
    assert pile(compute_plane_histogram(plane(*[limit] * 20))) == 0  # other values between


def test_decimal_numbers_and_empty_planes_are_not_judged():
    assert pile(compute_plane_histogram(plane(*[4095] * 20, dtype="float32"))) == 0
    assert pile(compute_plane_histogram(np.full((8, 8), np.nan, dtype="float32"))) == 0


def cut_off(records):
    limits = CameraLimits()
    for item in records:
        limits.add(item)
    return limits.found()


def test_an_image_with_a_higher_value_in_another_plane_is_not_cut_off():
    cut = [record(plane(*[4095] * 20), t) for t in (0, 1)]
    assert cut_off(cut) == (CameraLimit("a/r/x.tif", "DNA", 4095, 40),)
    assert cut_off([*cut, record(plane(9000), 2)]) == ()
    assert cut_off([record(plane(9000), 2), *cut]) == ()


def test_the_run_and_the_mask_step_find_the_same_and_the_page_says_it(tmp_path):
    run = make_clean_run(tmp_path, axes="YX", shape=(64, 64))
    path = sorted(run.experiment.rglob("*.tif"))[0]
    tifffile.imwrite(path, plane(*[4095] * 30), metadata={"axes": "YX"}, ome=False)
    run_experiment(run.experiment, prefill_mapping("YX"), output_folder=run.output)
    page = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    assert [(f.path, f.limit, f.pixels) for f in page.groups.limits] == [
        (path.relative_to(run.experiment).as_posix(), 4095, 30)
    ]
    (found,) = camera_card(page)
    assert found.kind == "check" and "cut off at 4,095 in 1 image" in found.title
    assert texts("common")("check_outlines") in " ".join(found.steps)
    assert "30 pixels at 4,095" in found.body and "provisional" in found.body
    assert found.title in (run.output / "report.html").read_text(encoding="utf-8")
    assert found.title in [a.title for a in actions(page, ())]
    assert found.short in experiment_card(page, [found])
    assert camera_card(replace(page, groups=replace(page.groups, limits=()))) == []
