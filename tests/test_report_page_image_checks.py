"""Focus, a cut-off at 0 and copies of an image on the report page (made-up images only)."""

from __future__ import annotations

import shutil
from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.records import PlaneRecord
from scipy import ndimage

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.report_page import render_page
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_image_checks import (
    blurred,
    copies,
    focus_card,
    image_check_cards,
    image_checks_html,
    twice_card,
    zero_card,
)
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.zero_cut import ZeroCuts, zeros
from tiff_tree import write_data

CYX = prefill_mapping("CYX")


def sample(seed, count=12):
    """Return two channels of round, grainy cells over an even background, before the camera."""
    rng = np.random.default_rng(seed)
    grid = np.arange(128)
    grain = 1 + 0.3 * rng.normal(size=(2, 128, 128))
    field = np.zeros((128, 128))
    for y, x in rng.uniform(5, 123, (count, 2)):
        field += np.exp(-((grid[:, None] - y) ** 2 + (grid - x) ** 2) / 60)
    return 100 + 800 * np.clip(field, 0, 1) * grain


def recorded(signal, seed=0):
    return np.random.default_rng(seed).poisson(np.clip(signal, 0, None)).astype(np.uint16)


def page_of(tmp_path, images):
    """Run preprocessing on ``images`` (a path gives the file to copy); return the page's inputs."""
    root, out = tmp_path / "exp", tmp_path / "out"
    for path, pixels in images.items():
        if isinstance(pixels, str):
            shutil.copyfile(root / pixels, root / path)
        else:
            write_data(root / path, pixels, "CYX")
    assert run_described(root, CYX, output_folder=out).written
    return recorded_page_inputs(out, root, ((), (None, ""))), (out / "report.html").read_text(
        "utf8"
    )


def group(condition="ctrl", images=6):
    """One repeat of ordinary images, with a different number of cells in each."""
    return {
        f"{condition}/r1/{i}.tif": recorded(sample(10 * i, 6 + 3 * i), i) for i in range(images)
    }


@pytest.fixture(scope="module")
def faulty(tmp_path_factory):
    images = {**group("ctrl"), **{p: v + 1 for p, v in group("drug").items()}}
    images["ctrl/r1/2.tif"] = recorded(ndimage.gaussian_filter(sample(20), (0, 2, 2)))
    images["ctrl/r1/3.tif"][1] = recorded(ndimage.gaussian_filter(sample(30)[1], 2))  # one channel
    images["drug/r1/4.tif"] = recorded(sample(40) - 100, 4)  # no offset: the background is at 0
    images["drug/r1/copy.tif"] = "ctrl/r1/1.tif"
    return page_of(tmp_path_factory.mktemp("faulty"), images)


def test_the_run_and_the_mask_step_name_each_planted_fault_and_nothing_else(faulty):
    inputs, html = faulty
    twice, focus, zero = image_check_cards(inputs)
    assert {a.kind for a in (twice, focus, zero)} == {"check"}
    assert [b.path for b in blurred(inputs)[0]] == ["ctrl/r1/2.tif"]
    assert "ctrl/r1/2.tif" in focus.body and "ctrl/r1/3.tif" not in focus.body
    assert copies(inputs) == [["ctrl/r1/1.tif", "drug/r1/copy.tif"]]
    assert "ctrl/r1/1.tif = drug/r1/copy.tif" in twice.body
    assert {(z.path, z.filled) for z in inputs.groups.zeros} == {("drug/r1/4.tif", False)}
    assert "masked, stitched" in zero.steps[0]
    assert all("provisional" in a.body for a in (focus, zero))
    for card in (twice, focus, zero):  # the run's own page, and the one written again
        assert card.title in html and card.title in render_page(inputs, ())
        assert card.title in [a.title for a in actions(inputs, ())]


def test_ordinary_images_stay_silent_and_the_page_says_what_was_looked_at(tmp_path):
    inputs, html = page_of(
        tmp_path, {**group("ctrl"), **{p: v + 1 for p, v in group("drug").items()}}
    )
    assert image_check_cards(inputs) == []
    assert "no image stands out, of 12 compared" in html
    assert "none found, of 12 files" in html


def test_one_channel_few_images_films_and_colour_are_not_judged(faulty):
    inputs = faulty[0]
    manifest = inputs.manifest
    one = tuple(r for r in inputs.qc_rows if r.key[1] == inputs.qc_rows[0].key[1])
    films = tuple(replace(f, plane_count=2) for f in manifest.files)
    few = tuple(f for f in manifest.files if f.relative_path < "ctrl/r1/4")
    for page, said in (
        (replace(inputs, qc_rows=one), "With one channel"),
        (replace(inputs, qc_rows=None), "not judged"),
        (replace(inputs, manifest=replace(manifest, files=films)), "leaves out films"),
        (replace(inputs, manifest=replace(manifest, files=few)), "not judged"),
        (replace(inputs, manifest=replace(manifest, image_type=RGB)), "colour images"),
    ):
        assert focus_card(page) == [] and blurred(page) == ([], 0)
        assert said in image_checks_html(page)
    assert zero_card(replace(inputs, manifest=replace(manifest, image_type=RGB))) == []


def test_without_fingerprints_the_page_says_copies_were_not_looked_for(faulty):
    inputs = faulty[0]
    files = tuple(replace(f, content_sha256=None) for f in inputs.manifest.files)
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert twice_card(page) == [] and "did not record the fingerprints" in image_checks_html(page)


def record(pixels, t=0):
    histogram = compute_plane_histogram(pixels)
    return PlaneRecord(
        "a.tif", "a", "r", "single", histogram, t=t, position_id="x", channels=("A",)
    )


def test_zeros_filled_in_around_an_image_are_told_from_a_cut_off_signal():
    noise = np.random.default_rng(1).poisson(100, (64, 64)).astype(np.uint16)
    framed, cut = noise.copy(), noise.astype(int) - 100
    framed[:10] = 0
    cut = np.clip(cut, 0, None).astype(np.uint16)
    few = noise.copy()
    few[0, :5] = 0  # a few dead pixels
    found = {}
    for name, pixels in (("framed", framed), ("cut", cut), ("few", few), ("noise", noise)):
        cuts = ZeroCuts()
        cuts.add(record(pixels))
        found[name] = [(round(z.share, 2), z.filled) for z in cuts.found()]
    assert found["framed"] == [(0.16, True)] and found["few"] == found["noise"] == []
    assert found["cut"][0][0] > 0.4 and not found["cut"][0][1]


def test_a_film_counts_its_pixels_together_and_an_empty_frame_is_filled_in():
    noise = np.random.default_rng(1).poisson(100, (64, 64)).astype(np.uint16)
    cuts = ZeroCuts()
    for t, pixels in enumerate((noise, np.zeros_like(noise), noise, noise)):
        cuts.add(record(pixels, t))
    assert [(z.share, z.filled) for z in cuts.found()] == [(0.25, True)]


def test_decimal_and_negative_numbers_are_not_judged():
    pixels = np.random.default_rng(1).normal(0, 5, (64, 64))
    assert zeros(compute_plane_histogram(np.clip(pixels, 0, None).astype(np.float32))) == (0, False)
    assert zeros(compute_plane_histogram(pixels.astype(np.int16))) == (0, False)
