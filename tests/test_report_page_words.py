"""What the page may say: nothing reassuring about what no check looked at (made-up values only)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.records import PlaneRecord

from morphobricks_preprocessing.camera_limit import CameraLimit, CameraLimits, Highest
from morphobricks_preprocessing.description_rules import SINGLE
from morphobricks_preprocessing.he_tissue_share import GLASS_FROM, RULE
from morphobricks_preprocessing.illumination import CORNER_LIMIT, picture_corners
from morphobricks_preprocessing.illumination_text import EVERY, dark_corners
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.manifest_volume import VOLUME
from morphobricks_preprocessing.mask_follow import Follows, ImageFollow, Separation
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_film_checks import dark_points, odd_card
from morphobricks_preprocessing.report_page_films import CONDITIONS, films_overview, shown_films
from morphobricks_preprocessing.report_page_front import not_looked_at, quality_gap
from morphobricks_preprocessing.report_page_mask_shots import mask_channel
from morphobricks_preprocessing.report_page_model import scrub
from morphobricks_preprocessing.report_page_outlines import alone_shots
from morphobricks_preprocessing.report_page_saturation import (
    glass_line,
    saturation_html,
    saturation_line,
)
from morphobricks_preprocessing.report_page_shots import film_shots, plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_unread import importance
from morphobricks_preprocessing.signal_checks import FIELD, SIGNAL_CHECKS_VERSION
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, render_page, with_findings
from test_illumination import FLAT, SIDE, group, only
from test_report_page_film_checks import EVEN, dimmed, movies
from test_report_page_outlines import EACH, experiment, pairs
from test_report_page_outlines import inputs as masked_run

masked = masked_run


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("words"), axes="TYX", shape=(3, 48, 64))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def with_files(page, **changes):
    files = tuple(replace(f, **changes) for f in page.manifest.files)
    return replace(page, manifest=replace(page.manifest, files=files))


def projected(page):
    images = [{"path": f.relative_path, "z_range": [0, 9]} for f in page.manifest.files]
    return replace(page, manifest=replace(page.manifest, projection={"images": images}))


# What was not looked at ----------------------------------------------------------------------


def test_a_page_of_kept_stacks_never_says_that_nothing_is_wrong(inputs):
    kept = with_files(inputs, image_kind=VOLUME)
    kept = replace(kept, findings=replace(kept.findings, intensity=None))
    gap = quality_gap(kept)
    for unread in ("brightness", "saturation", "uneven light", "dark or empty slices"):
        assert unread in gap and unread in not_looked_at(kept)
    assert "time points were not checked" in gap
    assert "Make a maximum projection, run preprocessing on it and read that page first" in gap
    page = render_page(kept, ())
    assert "This page cannot say that nothing is wrong" in page
    assert "nothing was found that has to be solved" not in page


def test_a_zarr_stack_is_projected_in_another_program(inputs):
    kept = with_files(inputs, image_kind=VOLUME, relative_path="a/x.ome.zarr")
    assert "(OME-Zarr: in another program, such as Fiji)" in quality_gap(kept)
    assert "another program" not in quality_gap(with_files(inputs, image_kind=VOLUME))


def test_some_stacks_among_planes_are_said_to_be_unchecked(inputs):
    first, *others = inputs.manifest.files
    files = (replace(first, image_kind=VOLUME), *others)
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert "were not checked in 1 Z-stack" in quality_gap(page)
    assert "in the Z-stacks" in not_looked_at(page)


def test_films_projections_and_colour_images_say_what_they_leave_out(inputs):
    few = "differences between images where a repeat has fewer than 5 images"
    assert not_looked_at(inputs) == f"{few}; blurred or shifted time points"
    assert "slices lost in the stacks" in not_looked_at(projected(inputs))
    colour = replace(inputs, manifest=replace(inputs.manifest, image_type=RGB))
    assert "uneven light and signal cut off at 0" in not_looked_at(colour)
    nothing = replace(inputs, findings=replace(inputs.findings, intensity=None))
    assert "brightness and saturation" in not_looked_at(nothing)


# A dark time point ---------------------------------------------------------------------------


def test_a_dark_time_point_never_clears_the_others(inputs):
    page = movies(inputs, dimmed(EVEN, 4, 0.5))
    (plain,), (hidden,) = odd_card(page), odd_card(projected(page))
    for card in (plain, hidden):
        assert "can be used" not in " ".join(card.steps)
    assert "go through the slices of the original stacks" in " ".join(hidden.steps)
    assert "original stacks" not in " ".join(plain.steps)


def test_a_film_with_a_dark_time_point_is_shown_at_it_with_its_neighbours(inputs):
    page = movies(inputs, *([EVEN] * 8), dimmed(EVEN, 4, 0.5))
    channel = page.manifest.files[0].channel_ids[0]
    assert dark_points(page) == {"a/rep1/film8.tif": (4, "DNA")}
    first = [s for s in film_shots(page) if s.group == "film-0"]
    assert [(s.path, s.t) for s in first] == [("a/rep1/film8.tif", t) for t in (3, 4, 5)]
    assert {s.channels for s in first} == {("DNA",)} and channel
    others = [s.t for s in film_shots(page) if s.group == "film-1"]
    assert others == [0, 5, 9] or others == [0, 4, 9]  # first, middle and last, as before
    intro = films_overview(page, dark_points(page)).how
    assert "Films with a dark time point come first" in intro
    assert "dark time point come first" not in films_overview(page).how


def test_every_film_with_a_dark_time_point_has_room_up_to_the_limit(inputs):
    page = movies(inputs, *([dimmed(EVEN, 4, 0.5)] * (CONDITIONS + 3)))
    shown = shown_films(page.manifest.files, (), dark_points(page))
    assert len(shown) == CONDITIONS and all(film.dark for film in shown)


@pytest.mark.parametrize(
    ("places", "said"),
    [
        ((4, 4, 4), "All are time point 5, in every film of biological repeat rep1."),
        ((4, 4, 6), "2 of the 3 are time point 5"),
        ((3, 4, 6), ""),
        ((4,), ""),
    ],
)
def test_faults_at_one_moment_point_to_the_microscope(inputs, places, said):
    (card,) = odd_card(movies(inputs, *(dimmed(EVEN, p, 0.5) for p in places)))
    assert ("points to something done to all of them" in card.found) == bool(
        said
    ) and said in card.found


# Uneven light --------------------------------------------------------------------------------


def _tilt(rows, columns):
    """Light that falls to half towards one side."""
    y, x = np.mgrid[0:SIDE, 0:SIDE] / (SIDE - 1)
    return 1 - 0.5 * np.clip(rows * (y - 0.5) + columns * (x - 0.5), 0, None) * 2


@pytest.mark.parametrize(
    ("light", "said"),
    [
        (_tilt(1, 0), "The bottom of the image is"),
        (_tilt(0, -1), "The left of the image is"),
        (_tilt(1, 0) * _tilt(0, 1) * _tilt(-1, 0) * _tilt(0, -1), "The corners are"),
    ],
)
def test_the_side_that_is_darker_is_named(light, said):
    entry = only(group(light))
    assert entry["uneven"] and dark_corners(entry) == said
    corners = picture_corners(entry)  # read back from the picture, to its grey steps
    assert min(corners.values()) == pytest.approx(entry["darkest_corner"], abs=0.02)


def test_without_a_picture_no_side_is_named():
    assert picture_corners(only(group(FLAT))) == {}
    assert dark_corners({"darkest_corner": CORNER_LIMIT / 2}) == "At least one corner is"


# Nothing described ---------------------------------------------------------------------------


def test_a_repeat_or_condition_nobody_described_is_not_called_single(inputs):
    page = with_files(inputs, labels=(SINGLE, SINGLE, SINGLE))
    assert (page.condition(SINGLE), page.repeat(SINGLE, SINGLE)) == ("all images", "not described")
    assert page.condition("drug") == "drug"
    shown = render_page(page, ())
    at = shown.find(f">{SINGLE}<")
    assert at < 0, shown[at - 300 : at + 60]
    assert "repeat single" not in shown
    text = "the other 6 images of condition 'single', biological repeat 'single'."
    assert scrub(text, ()) == "the other 6 images of this run."
    assert scrub("of condition 'x', biological repeat 'single' (a)", ()) == "of condition 'x' (a)"
    assert EVERY == "all images (repeats not described)"


# Saturation and glass ------------------------------------------------------------------------


def _record(values, t=0, path="a/x.tif"):
    histogram = compute_plane_histogram(np.asarray(values).reshape(1, -1))
    return PlaneRecord(path, "a", "r", "single", histogram, t=t, position_id="x", channels=("DNA",))


def test_the_highest_value_is_counted_over_the_planes_of_its_image():
    def highest(*records):
        limits = CameraLimits()
        for record in records:
            limits.add(record)
        return limits.highest()

    low, high = np.uint16([1, 5, 5]), np.uint16([1, 9, 9])
    assert highest(_record(low), _record(high, 1), _record(high, 2)) == (
        Highest("DNA", 9, "a/x.tif", 4),
    )
    assert highest(_record(high), _record(low, 1)) == (Highest("DNA", 9, "a/x.tif", 2),)
    assert highest(_record(high), _record(high, path="a/w.tif"))[0].path == "a/w.tif"
    assert highest(_record(np.float32([0.5, 1.5]))) == (Highest("DNA", 1.5, "a/x.tif", None),)


def test_the_top_line_says_that_a_camera_limit_was_reached(inputs):
    page = with_findings(inputs, intensity({"A": {"day1": [(100, 900)]}}))
    highest = (Highest("DNA", 4095, "A/day1/00.tif", 40),)
    page = replace(page, groups=replace(page.groups, highest=highest))
    assert saturation_line(page) == (
        "No saturated pixels found. Highest value: DNA 4,095 of the 65,535 the files can hold."
    )
    assert "<td>DNA</td>" in saturation_html(page) and ">4,095</td>" in saturation_html(page)
    limits = (CameraLimit("A/day1/00.tif", "DNA", 4095, 40),)
    line = saturation_line(replace(page, groups=replace(page.groups, limits=limits)))
    assert line.startswith("Pixels pile up at 4,095") and "No saturated" not in line


def test_the_level_of_the_glass_is_told_where_it_is_recorded(inputs):
    paths = [f.relative_path for f in inputs.manifest.files]
    page = with_files(inputs, channel_ids=("R", "G", "B"))
    page = replace(page, manifest=replace(page.manifest, image_type=RGB))
    assert glass_line(page) == ""
    images = [
        {"image": p, "tissue_fraction": 0.5, "glass_found": i > 0,
         "glass": dict.fromkeys("RGB", 200.0 + i), "median": dict.fromkeys("RGB", 90.0)}
        for i, p in enumerate(paths)
    ]  # fmt: skip
    tissue = {"rule": RULE, "glass_from": GLASS_FROM, "images": images}
    report = {FIELD: {"version": SIGNAL_CHECKS_VERSION, "tissue": tissue}}
    line = glass_line(replace(page, run_report=report))
    assert "R 20" in line and "not known in 1 image" in line and "stretched for display" in line
    assert glass_line(replace(inputs, run_report=report)) == ""


# Masks ---------------------------------------------------------------------------------------


def test_the_worst_image_of_outlines_without_a_partner_is_shown_with_both_masks(masked):
    page = experiment(masked, {"ctrl": 1.1, "drug": 1.1})
    page = pairs(page, {"ctrl": [0] * EACH, "drug": [1, 5, 2, 0, 3, 1]})
    (shot,) = alone_shots(page)
    assert shot.path == "drug/day1/01.tif" and [m.mask_id for m in shot.masks] == [
        "Cells",
        "Nuclei",
    ]
    assert shot in plan(page)
    assert alone_shots(pairs(page, {"ctrl": [0] * EACH, "drug": [0] * EACH})) == []


def test_cells_that_follow_nothing_are_not_drawn_on_the_stain_of_the_nuclei(masked):
    entry = replace(masked.manifest.files[0], channel_ids=("actin", "dna"))

    def follows(cells):
        def seen(mask, actin, dna):
            channels = {"actin": Separation(actin, 2, 1), "dna": Separation(dna, 2, 1)}
            return ImageFollow(mask, entry.relative_path, channels, 0.9)

        return Follows((seen("Cells", *cells), seen("Nuclei", 0.1, 0.95)), 1, 1)

    for cells, shown in (((0.1, 0.2), "actin"), ((0.1, 0.9), "dna"), ((0.9, 0.2), "actin")):
        page = replace(masked, follows=follows(cells), description=None)
        assert mask_channel(page, "Cells", entry)[0] == (shown,)
        assert mask_channel(page, "Nuclei", entry)[0] == ("dna",)


def test_a_stray_file_beside_the_masks_is_to_know_and_an_image_to_check(inputs):
    code = "mask_outside_type_folder"
    assert importance(code, ["notes.json"])[0] == "know"
    assert importance(code, ["notes.json", "cells.TIF"])[0] == "check"
    issue = {"code": code, "severity": "warning", "message": "M.", "action": "A."}
    page = replace(inputs, run_report={"issues": [{**issue, "paths": ["notes.json"]}]})
    (found,) = [a for a in actions(page, ()) if a.title.startswith("Extra files")]
    assert found.kind == "know" and found.found == ""
