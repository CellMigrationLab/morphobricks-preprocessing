"""The slices of Z-stacks and the films of a run, from the images to the page and its findings."""

from __future__ import annotations

import json
import re

import numpy as np
import pytest

from morphobricks_preprocessing.report_page_slices import runs_text
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.testing import make_clean_run
from test_report_page_volumes import A, B, page_of, section, text
from test_slices_and_time import cells

DEPTH = np.array([0.05, 0.3, 0.8, 1, 0.9, 0.5, 0.2, 0.05])


def stack(light=DEPTH, seed=1, times=None, step=0):
    """A sample that lies whole in the stack, brightest in the middle, that slides by ``step``."""
    image, films = cells(256, seed).astype(float) - 100, []
    for t in range(times or 1):
        moved = np.roll(image, t * step, 1)
        noise = np.random.default_rng(seed * 100 + t).normal(0, 5, (len(light), 256, 256))
        films.append(moved * np.reshape(light, (-1, 1, 1)) + noise + 100)
    data = np.stack(films).clip(1, 65535).astype(np.uint16)
    return data if times else data[0]


def codes(out):
    found = json.loads((out / "report_findings.json").read_text(encoding="utf-8"))
    return {f["code"]: f for part in ("findings", "others") for f in found[part]}


NEW = {
    *("dark_slice", "stack_cut_at_end", "signal_changes_with_depth", "slice_cut_off"),
    *("film_moves", "time_point_twice"),
}


def test_whole_stacks_have_no_finding_and_each_fault_is_named_in_its_own(tmp_path):
    out, page = page_of(tmp_path / "good", {A: stack(), B: stack(seed=2)})
    assert not NEW & set(codes(out))
    told = section(page, "stacks")
    assert "a slice suddenly dark" in told and "much signal in the first or last slice" in told
    assert "through the slices" in told
    dark, cut, limits = DEPTH.copy(), stack(np.ones(8)), stack(seed=2)
    dark[3] = 0.05
    limits[2, :100] = 65535
    fading = stack(np.linspace(1, 0.2, 8), seed=3)
    images = {A: stack(dark), B: cut, "drug/rep1/c.ome.tif": limits, "drug/rep1/d.ome.tif": fading}
    out, page = page_of(tmp_path / "bad", images)
    found = codes(out)
    assert found["dark_slice"]["images"] == [A]
    assert found["stack_cut_at_end"]["images"] == [B, "drug/rep1/d.ome.tif"]
    assert found["slice_cut_off"]["images"] == ["drug/rep1/c.ome.tif"]
    assert found["signal_changes_with_depth"]["images"] == ["drug/rep1/d.ome.tif"]
    assert "1 slice is suddenly dark, in 1 of 4 Z-stacks" in section(page, "stacks")


def test_a_film_of_stacks_names_its_dark_slices_its_drift_and_its_copies(tmp_path):
    film, still = stack(times=6, step=8), stack(seed=2, times=6)
    film[3, 2:4] = 100
    still[5] = still[1]
    images = {A: film, B: still}
    masks = {path: np.ones_like(data) for path, data in images.items()}
    out, page = page_of(tmp_path, images, "TZYX", masks=masks)
    for _ in range(2):  # the page made again by the mask step says the same
        found = codes(out)
        assert found["dark_slice"]["images"] == found["film_moves"]["images"] == [A]
        assert found["time_point_twice"]["images"] == [B]
        told = text(page)
        assert "2 slices are suddenly dark, all at time point 4, in 1 of 2 Z-stacks" in told
        assert "the sum of its slices is used" not in section(page, "twice")  # films: only as files
        assert re.search(rf"{A} \S+ 4 3, 4 ", told)
        assert f"{B} 6 2" in told  # time point 6 is a copy of 2
        assert "time point 4, slice 3|" in page  # the map of the slices over time
        assert describe_masks(prepare_mask_step(tmp_path / "exp", out)).report
        page = (out / "report.html").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def films(tmp_path_factory):
    return make_clean_run(tmp_path_factory.mktemp("films"), axes="TYX", shape=(10, 160, 160))


def test_a_film_of_planes_keeps_what_was_found_when_it_is_not_read_again(films, tmp_path):
    from morphobricks_preprocessing.dataset_run import plan_preprocessing, preprocess_dataset
    from morphobricks_preprocessing.slices_and_time import series_of_report

    def record():
        report = json.loads((films.output / "discovery_report.json").read_text(encoding="utf-8"))
        return series_of_report(report)

    first = record()
    assert len(first.moved) == 4 and first.repeated == {} and first.slices == ()
    result = preprocess_dataset(plan_preprocessing(films.experiment, films.output))
    assert result.written and result.read == ()
    assert record() == first


def test_places_are_said_as_runs():
    assert runs_text([4, 0, 1, 2, 7, 6]) == "1 to 3, 5, 7, 8"


def test_films_that_move_show_the_movement_and_brightness_only_when_it_changes(tmp_path):
    film, still = (stack(np.ones(1), seed, 8, step)[:, 0] for seed, step in ((1, 8), (2, 0)))
    out, page = page_of(tmp_path / "moves", {A: film, B: still}, "TYX")
    told = section(page, "films")
    assert codes(out)["film_moves"]["images"] == [A]
    assert "distance from the first time point" in told[: told.index("Details")]
    assert "Does the brightness stay the same?" in told[told.index("Details") :]
    assert "The largest change" not in told
    fading = (still * np.linspace(1, 0.7, 8).reshape(-1, 1, 1)).astype(np.uint16)
    _, page = page_of(tmp_path / "fades", {A: fading, B: still}, "TYX")
    assert "The largest change" in section(page, "films")


def test_two_slices_have_no_cut_end_and_the_page_says_what_is_not_found(tmp_path):
    out, page = page_of(tmp_path, {A: stack([1, 0.8]), B: stack([1, 0.7], seed=2)})
    assert not NEW & set(codes(out))
    assert "Not found: a slice that is dark at two time points in a row" in section(page, "stacks")
    told = section(page, "bright")
    assert "counted in each slice of the Z-stacks" in told and "no histograms" not in told


def test_a_slice_without_a_number_leaves_a_gap_in_the_figures(tmp_path):
    film, still = (stack(seed=s, times=5).astype(np.float32) for s in (1, 2))
    film[2, 0], film[3, 3] = np.nan, 100
    still[:, 0] = np.nan
    out, page = page_of(tmp_path, {A: film, B: still}, "TZYX")
    assert codes(out)["dark_slice"]["images"] == [A]
    assert "counted in each slice" not in section(page, "bright")  # decimal numbers
    assert "time point 3, slice 2|" in page and "time point 3, slice 1|" not in page
    assert not re.search(r'points="[^"]*nan', page)
