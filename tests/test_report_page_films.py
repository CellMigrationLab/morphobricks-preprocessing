"""The report page's card on films: three time points and the brightness over time (section 3c).

What these tests hold: a film is an image with several time points or a recording saved as one
file per time point; its first, middle and last time points are the ones read; its graph gives
the numbers of the histogram table, the same from the run and from the mask step; and nothing is
judged.
"""

from __future__ import annotations

import re
from dataclasses import replace

import numpy as np
import pytest
import tifffile
from morphobricks_normalization.summaries import image_summaries

from morphobricks_preprocessing.manifest_volume import VOLUME
from morphobricks_preprocessing.report_page import render_page
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_films import (
    CONDITIONS,
    FILMS,
    film_paths,
    films,
    films_overview,
    shown_films,
)
from morphobricks_preprocessing.report_page_groups import repeat_groups, with_times
from morphobricks_preprocessing.report_page_model import Picture
from morphobricks_preprocessing.report_page_pictures import read_pictures
from morphobricks_preprocessing.report_page_shots import film_shots, plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_svg import time_graph
from morphobricks_preprocessing.run_inputs import RunInputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, with_findings

TIMES = 5


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return make_clean_run(tmp_path_factory.mktemp("films"), axes="TYX", shape=(TIMES, 48, 64))


@pytest.fixture(scope="module")
def inputs(run):
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def with_files(inputs, *files):
    """The inputs with one file per ``(path, time points)``."""
    base = inputs.manifest.files[0]
    made = tuple(
        replace(base, relative_path=p, labels=(p.split("/")[0], "rep1", "single"), t_count=t)
        for p, t in files
    )
    return replace(inputs, manifest=replace(inputs.manifest, files=made))


def test_the_first_middle_and_last_time_points_are_read(run, inputs):
    shots = [s for s in film_shots(inputs) if s.group == "film-0"]
    assert [s.t for s in shots] == [0, 2, 4]
    assert {s.path for s in shots} == {inputs.manifest.files[0].relative_path}
    found = read_pictures(inputs, shots, run.experiment, None)
    assert [found[s.key].plane for s in shots] == [f"time point {t}" for t in (1, 3, 5)]
    assert len({(p.low, p.high) for p in found.values()}) == 1  # one grey range for a film
    pixels = tifffile.imread(run.experiment / shots[0].path)
    alone = {s.t: read_pictures(inputs, [s], run.experiment, None)[s.key] for s in shots}
    for t, picture in alone.items():  # the pixels of that time point, and of no other
        assert pixels[t].min() <= picture.low < picture.high <= pixels[t].max()


def test_the_graph_has_the_numbers_of_the_table_from_the_run_and_from_the_mask_step(run, inputs):
    records = RunInputs._read(run.output, run.experiment, None)._records
    paths = film_paths(inputs.manifest.files)
    whole = with_times(repeat_groups(records), records, paths)
    assert dict(inputs.groups.times) == dict(whole.times) and set(whole.times) == paths
    path = sorted(paths)[0]
    planes = [r for r in records if r.source_relative_path == path]
    for t, summary in enumerate(whole.times[path]):
        (alone,) = image_summaries([r for r in planes if r.t == t])
        assert summary == alone
        assert summary.median[0] == pytest.approx(
            np.median(tifffile.imread(run.experiment / path)[t]), abs=1
        )
    card = films_overview(inputs)[-1]
    by_run = (run.output / "report.html").read_text(encoding="utf-8")
    graphs = re.findall(r"<svg.*?</svg>", card, flags=re.S)
    assert graphs and all(graph in by_run for graph in graphs)


def test_the_card_judges_nothing_and_says_what_to_look_for(inputs):
    before = [a.title for a in actions(replace(inputs, groups=type(inputs.groups)()), ())]
    assert [a.title for a in actions(inputs, ())] == before
    key, title, intro, body = films_overview(inputs)
    assert (key, title) == ("films", "Films: first, middle and last time point")
    assert "dark, blurred, shifted or empty" in intro and "nothing was checked over time" in intro
    assert f"time point {TIMES}" in body
    page = render_page(inputs, ())
    assert 'id="films"' in page and 'href="#films"' in page


def test_a_recording_saved_as_one_file_per_time_point_is_a_film_in_order_of_time(inputs):
    names = [f"a/day1/E1_t{t}.tif" for t in (1, 2, 10, 51)]
    page = with_files(inputs, *((p, 1) for p in names))
    (film,) = films(page.manifest.files)
    assert [path for path, _ in film.points] == names and film.labels == (1, 2, 10, 51)
    assert [s.path for s in film_shots(page)] == [names[0], names[1], names[3]]
    values = {"a": {"day1": [(100, 900), (110, 800), (120, 700), (130, 600)]}}
    found = intensity(values)
    summaries = [
        replace(s, source_relative_path=p) for s, p in zip(found.summaries, names, strict=True)
    ]
    page = with_findings(page, replace(found, summaries=tuple(summaries)))
    body = films_overview(page)[-1]
    assert body.count("<circle") == 8
    assert "time point 51" in body and "brightest pixels: 600" in body


def planned(page):
    """The page with every picture of its films planned, none of them drawn."""
    return replace(page, pictures={s.key: Picture(s, reason="r") for s in film_shots(page)})


def test_one_film_of_each_condition_comes_first_and_the_others_are_counted(inputs):
    many = [(f"c{c:02}/rep1/{i}.tif", 3) for c in range(3) for i in range(4)]
    page = with_files(inputs, *many)
    shown = shown_films(page.manifest.files)
    assert [film.condition for film in shown[:3]] == ["c00", "c01", "c02"]
    assert len(shown) == FILMS
    page = planned(page)
    assert "6 of 12 films are shown." in films_overview(page)[2]
    wide = with_files(inputs, *((f"c{c:02}/rep1/a.tif", 3) for c in range(15)))
    assert len(shown_films(wide.manifest.files)) == CONDITIONS
    intro = films_overview(planned(wide))[2]
    assert "12 of 15 films are shown. None of: c12, c13, c14." in intro


def test_planes_and_kept_stacks_have_no_film(inputs):
    planes = with_files(inputs, ("a/rep1/x.tif", 1), ("a/rep1/y.tif", 1))
    assert film_shots(planes) == [] and films_overview(planes) is None
    assert not [s for s in plan(planes) if s.key.startswith("film")]
    files = tuple(replace(f, image_kind=VOLUME) for f in inputs.manifest.files)
    assert films(files) == []


def test_a_time_point_without_a_value_is_a_gap_and_the_scale_starts_at_zero():
    graph = time_graph("DNA", [1, 2, 3, 4], [5.0, None, 5.0, 5.0], [9.0, 9.0, 9.0, 9.0])
    assert graph.count("<circle") == 7
    assert graph.count("<polyline") == 2  # the point before the gap is a point only
    assert ">0</text>" in graph
    assert time_graph("DNA", [1, 2], [None, None], [None, None]) == ""
    assert "<circle" not in time_graph("DNA", list(range(300)), [1.0] * 300, [2.0] * 300)
