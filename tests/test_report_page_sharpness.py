"""Images less sharp than the others on the report page (made-up images only)."""

from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.histogram import compute_plane_histogram
from scipy.ndimage import gaussian_filter

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.image_qc import PlaneQc
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.report_limits import LATER, ReportLimits
from morphobricks_preprocessing.report_page_image_checks import image_checks_html
from morphobricks_preprocessing.report_page_sharpness import compared, sharpness
from morphobricks_preprocessing.report_page_sharpness_card import sharpness_card, sharpness_text
from morphobricks_preprocessing.report_page_shots import sharpness_shots
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from report_page_fixtures import render_page
from tiff_tree import write_data

CYX = prefill_mapping("CYX")
BLURRED, WEAK, FEW, NOISY = "a/r1/2.tif", "a/r1/3.tif", "b/r1/4.tif", "b/r1/5.tif"


def scene(seed, count=40):
    """Return two channels of grainy round cells, before the camera, without a background."""
    rng = np.random.default_rng(seed)
    grid = np.arange(160)
    field = np.zeros((160, 160))
    for y, x in rng.uniform(5, 155, (count, 2)):
        field += np.exp(-((grid[:, None] - y) ** 2 + (grid - x) ** 2) / 60)
    grain = gaussian_filter(rng.normal(size=(2, 160, 160)), (0, 0.8, 0.8))
    return 2000 * np.clip(field, 0, 1) * (1 + grain)


def camera(signal, seed, noise=8.0):
    """Add the background and the noise of the camera, never blurred."""
    pixels = 300 + signal + np.random.default_rng(1000 + seed).normal(0, noise, signal.shape)
    return np.clip(np.rint(pixels), 0, 65535).astype(np.uint16)


def blur(signal, sigma):
    return gaussian_filter(signal, (0, sigma, sigma))


def recorded(tmp_path, images):
    root, out = tmp_path / "exp", tmp_path / "out"
    for path, pixels in images.items():
        write_data(root / path, pixels, "CYX")
    assert run_described(root, CYX, output_folder=out).written
    return recorded_page_inputs(out, root, ((), (None, ""))), out


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    """Two groups of 7 images: one blurred, one with a weak stain, one with few cells, one noisy.

    A third group has 4 images, one of them blurred: too few to compare.
    """
    images = {f"{c}/r1/{i}.tif": camera(scene(10 * i), i) for c in "ab" for i in range(7)}
    images = {path: pixels + (path[0] == "b") for path, pixels in images.items()}  # no copies
    images[BLURRED] = camera(blur(scene(20), 3), 2)
    images[WEAK] = camera(0.1 * scene(30), 3)
    images[FEW] = camera(scene(40, count=3), 4)
    images[NOISY] = camera(scene(50), 5, noise=60)
    images |= {f"b/r2/{i}.tif": camera(blur(scene(70 + i), 3 * (i == 0)), i) for i in range(4)}
    return recorded(tmp_path_factory.mktemp("sharp"), images)


def test_only_the_blurred_image_is_named_and_nothing_is_left_out(page):
    inputs, out = page
    (found,), judged = compared(inputs)
    assert found.path == BLURRED and judged == 14
    assert {channel for channel, _ in found.shares} == {"ch1", "ch2"}
    (card,) = sharpness_card(inputs)
    assert card.kind == "check" and card.title == "1 image looks less sharp than the others"
    assert "Few cells or a weak stain can give the same. Nothing was left out." in card.found
    assert card.steps[0].startswith("Look at the image")
    findings = json.loads((out / "report_findings.json").read_text("utf8"))["findings"]
    assert [f["images"] for f in findings if f["code"] == "image_less_sharp"] == [[BLURRED]]
    assert len(inputs.manifest.files) == 18  # every image is still in the run


def test_it_is_shown_beside_a_typical_image_of_its_group(page):
    inputs, out = page
    this, typical = sharpness_shots(inputs)
    assert this.path == BLURRED and this.group == typical.group
    assert typical.path.startswith("a/r1/") and typical.path != BLURRED
    html = (out / "report.html").read_text("utf8")
    assert "less sharp than the others" in html and html.count("a typical one") >= 1
    assert sharpness_card(inputs)[0].title in render_page(inputs, ())


def test_too_few_images_are_not_checked_and_never_called_good(page):
    inputs, _ = page
    text = sharpness_text(inputs)
    assert text.startswith("1 image to look at, of 14 images compared")
    assert "4 images not checked: this needs 5 images or more" in text
    few = replace(inputs.findings.intensity.settings, min_images=8)
    findings = replace(
        inputs.findings, intensity=replace(inputs.findings.intensity, settings=few)
    )  # fmt: skip
    none = replace(inputs, findings=findings)
    assert compared(none) == ([], 0) and sharpness_card(none) == []
    assert sharpness_text(none).startswith("18 images not checked: this needs 8 images or more")
    assert "none found" not in sharpness_text(none) and "Z-stack" not in sharpness_text(none)


def test_what_cannot_be_compared_is_said(page):
    inputs, _ = page
    colour = replace(inputs, manifest=replace(inputs.manifest, image_type=RGB))
    assert sharpness_card(colour) == [] and "not checked in colour" in image_checks_html(colour)
    without = replace(inputs, qc_rows=None)
    assert sharpness_card(without) == [] and sharpness_text(without).startswith("not checked")
    # Time points of one recording, by their names: a sample changes with time.
    names = {
        f.relative_path: f"a/r1/film_t{i:02d}.tif" for i, f in enumerate(inputs.manifest.files)
    }
    files = tuple(replace(f, relative_path=names[f.relative_path]) for f in inputs.manifest.files)
    film = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert compared(film) == ([], 0) and "Not compared: time points." in sharpness_text(film)


def test_the_limit_is_a_setting(page):
    inputs, _ = page
    assert compared(replace(inputs, limits=ReportLimits(sharpness_limit=0.05)))[0] == []
    everything = compared(replace(inputs, limits=ReportLimits(sharpness_limit=0.99)))[0]
    assert len(everything) > 1 and everything[0].path == BLURRED


def test_a_record_from_before_the_limit_keeps_the_users_other_limits():
    earlier = ReportLimits(image_fold_limit=3).to_dict()
    del earlier["sharpness_limit"]
    assert ReportLimits.from_dict(earlier) == ReportLimits(image_fold_limit=3)
    assert LATER == {"sharpness_limit"}


def measured(plane):
    qc = PlaneQc(plane.shape, plane.dtype)
    qc.add(0, 0, plane)
    return qc.finish(compute_plane_histogram(plane))


def test_noise_gain_and_offset_do_not_change_the_measure_and_blur_lowers_it():
    signal = scene(1)
    plain = sharpness(measured(camera(signal, 1)[0]))
    for changed in (0.2 * signal, 3 * signal, signal + 900):
        assert sharpness(measured(camera(changed, 1)[0])) == pytest.approx(plain, rel=0.05)
    assert sharpness(measured(camera(signal, 1, noise=80)[0])) == pytest.approx(plain, rel=0.05)
    lower = [sharpness(measured(camera(blur(signal, s), 1)[0])) for s in (0, 1, 2, 3, 6)]
    assert lower == sorted(lower, reverse=True) and lower[2] < plain / 2


def test_an_image_of_noise_or_of_one_value_is_not_judged():
    assert sharpness(measured(camera(np.zeros((2, 160, 160)), 1)[0])) is None
    assert sharpness(measured(np.full((64, 64), 7, np.uint16))) is None
    assert sharpness(measured(np.arange(64, dtype=np.uint16).reshape(8, 8))) is None
