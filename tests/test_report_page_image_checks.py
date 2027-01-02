"""A cut-off at 0 and copies of an image on the report page (made-up images only)."""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.records import PlaneRecord

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping, report_page_image_checks
from morphobricks_preprocessing.image_checks_model import Flag
from morphobricks_preprocessing.image_groups import QUESTIONS, _to_check
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_image_checks import density, image_cards, zero_card
from morphobricks_preprocessing.report_page_model import About, Action
from morphobricks_preprocessing.report_page_sections import in_order, is_note
from morphobricks_preprocessing.report_page_shots import twice_shots
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.zero_cut import ZeroCuts, zeros
from report_page_fixtures import render_page, row_of, section_of
from test_image_checks import with_masks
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
    stains = np.array([800, 300])[:, None, None]  # two stains that can be told apart
    return 100 + stains * np.clip(field, 0, 1) * grain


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


def group(condition="ctrl", images=6, seed=0):
    """One repeat of ordinary images, with a different number of cells in each."""
    return {
        f"{condition}/r1/{i}.tif": recorded(sample(10 * i + seed, 20 + i), i + seed)
        for i in range(images)
    }


@pytest.fixture(scope="module")
def faulty(tmp_path_factory):
    images = {**group("ctrl"), **group("drug", seed=5)}
    images["drug/r1/4.tif"] = recorded(sample(45, 24) - 100, 9)  # no offset: the background is at 0
    images["drug/r1/copy.tif"] = "ctrl/r1/1.tif"
    return page_of(tmp_path_factory.mktemp("faulty"), images)


def copied(inputs):
    """The findings on images that are there twice."""
    return [a for a in image_cards(inputs) if a.about.code.endswith("_twice")]


def test_the_run_and_the_mask_step_name_each_planted_fault_and_nothing_else(faulty):
    inputs, html = faulty
    (twice,), (zero,) = copied(inputs), zero_card(inputs)
    assert not is_note(twice) and not is_note(zero)
    assert twice.title == "1 pair of images is the same file"
    assert in_order(actions(inputs))[0] == twice
    assert "ctrl/r1/1.tif = drug/r1/copy.tif" in twice.body
    assert {(z.path, z.filled) for z in inputs.groups.zeros} == {("drug/r1/4.tif", False)}
    assert "tissue core" in zero.steps[0] and "provisional" in zero.body
    for card in (twice, zero):  # the run's own page, and the one written again
        assert card.title in html and card.title in render_page(inputs, ())
        assert card.title in [a.title for a in actions(inputs)]


def test_ordinary_images_stay_silent_and_the_page_says_what_was_looked_at(tmp_path):
    inputs, html = page_of(tmp_path, {**group("ctrl"), **group("drug", seed=5)})
    assert copied(inputs) == zero_card(inputs) == []
    assert "(12 of 12 images)" in section_of(inputs, "twice")
    assert row_of(inputs, "twice").mark == "ok"


def test_the_ratio_of_an_image_is_named_with_its_own_channel():
    path, other = ("a.tif",), ("b.tif",)
    texture = Flag(path, "ACTIN", distance=9.0, questions=("texture",))
    bright = Flag(path, "DNA", distance=4.0, questions=("brightness",))
    far = [Flag(other, "ER", distance=5.0, questions=(q,)) for q in list(QUESTIONS)[:3]]
    first, second = _to_check([texture, bright, *far], {"a.tif": (3.0, bright)})
    assert (first.images, first.channel) == (other, "ER")  # most questions first
    assert second.channel == "DNA" and set(second.questions) == {"brightness", "texture"}


def test_few_or_many_cells_are_named_only_where_every_channel_agrees(monkeypatch):
    asked = Flag(("a",), "DNA", questions=("brightness", "amount", "texture"))
    usual = {"b": 0.4, "c": 0.4, "d": 0.4}

    def reason(dna, actin, flag=asked):
        areas = {("g", "DNA"): {"a": dna, **usual}, ("g", "ACTIN"): {"a": actin, **usual}}
        monkeypatch.setattr(report_page_image_checks, "measured", lambda *_: areas)
        page.kept.clear()
        return density(page, flag)

    counts = SimpleNamespace(objects={"a": 40, "b": 42, "c": 44})
    files = tuple(SimpleNamespace(relative_path=p, labels=("g", "r", "single")) for p in "abc")
    page = SimpleNamespace(manifest=SimpleNamespace(files=files), kept={})
    monkeypatch.setattr(report_page_image_checks, "object_counts", lambda _: ([], []))

    assert reason(0.1, 0.2) == "few" and reason(0.6, 0.8) == "crowded"
    assert reason(0.1, 0.8) == reason(0.4, 0.1) == "none"  # the channels do not agree
    assert reason(0.1, 0.1, replace(asked, questions=("brightness", "amount"))) == "none"
    monkeypatch.setattr(report_page_image_checks, "object_counts", lambda _: ([counts], []))
    assert reason(0.1, 0.2) == "none"  # as many outlines as in the others: not few cells
    counts.objects["a"] = 5
    assert reason(0.1, 0.2) == "few"


def test_an_unlike_image_comes_after_the_faults():
    def one(code):
        return Action(code, "", (), About(code))

    codes = ["image_unlike_others", "uneven_light", "outline_number_unlike_others"]
    assert [a.title for a in in_order([one(c) for c in codes])][-1] == codes[0]


def test_only_images_that_a_check_names_have_a_red_circle(faulty):
    paths = sorted(f.relative_path for f in faulty[0].manifest.files)
    counts = {p: (50 + i, 8 + i % 3) for i, p in enumerate(paths)} | {paths[1]: (12, 2)}
    part = row_of(with_masks(faulty[0], counts), "objects").part
    assert f"{Path(paths[1]).name}, cells: 12 outlines" in " ".join(part.answer)
    assert "Red circles" in part.figure


def test_colour_images_are_not_asked_about_zeros(faulty):
    inputs = faulty[0]
    colour = replace(inputs, manifest=replace(inputs.manifest, image_type=RGB))
    assert zero_card(inputs) and zero_card(colour) == []
    assert "not looked for in colour images" in section_of(colour, "bright")


def with_copies(inputs, *groups):
    """``inputs`` with the same fingerprint for the files of each group, and no other copy."""
    same = {path: str(n) for n, paths in enumerate(groups) for path in paths}
    files = tuple(
        replace(f, content_sha256=same.get(f.relative_path, f.relative_path))
        for f in inputs.manifest.files
    )
    return replace(inputs, manifest=replace(inputs.manifest, files=files))


def test_copies_in_several_conditions_then_repeats_are_shown_first(faulty):
    base = faulty[0]
    files = tuple(
        replace(f, labels=("drug", "r2", *f.labels[2:])) if f.relative_path[-5] in "45" else f
        for f in base.manifest.files
        if f.relative_path.startswith("drug")
    )
    rest = tuple(f for f in base.manifest.files if f.relative_path.startswith("ctrl"))
    inputs = replace(base, manifest=replace(base.manifest, files=rest + files))
    alike = ["ctrl/r1/0.tif", "ctrl/r1/1.tif"]
    repeats = ["drug/r1/0.tif", "drug/r1/5.tif"]
    conditions = ["ctrl/r1/5.tif", "drug/r1/1.tif"]
    page = with_copies(inputs, alike, repeats, conditions)
    assert [list(flag.images) for flag, *_ in twice_shots(page)] == [conditions, repeats, alike]
    (card,) = [a for a in image_cards(page) if a.about.code == "same_image_twice"]
    assert card.title == "3 pairs of images are the same file"
    assert {path for path, _ in card.about.pairs} == {*conditions, *repeats}  # not in one repeat
    assert " = ".join(conditions) in card.body and "the same file" in card.body
    none = image_cards(with_copies(inputs))
    assert "same_image_twice" not in {a.about.code for a in none}


def test_without_fingerprints_the_page_says_copies_were_not_looked_for(faulty):
    inputs = faulty[0]
    files = tuple(replace(f, content_sha256=None) for f in inputs.manifest.files)
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert "same_image_twice" not in {a.about.code for a in image_cards(page)}
    assert "did not record what the file holds" in section_of(page, "twice")
    assert 'class="chip na"' in section_of(page, "twice")  # the pixels were compared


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
