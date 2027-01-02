"""What the report page asks to check in a film (made-up values only)."""

from __future__ import annotations

from dataclasses import replace
from functools import partial

import pytest

from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_card import answer_lines
from morphobricks_preprocessing.report_page_film_checks import (
    LEAST_ODD,
    NOT_SEEN,
    odd_card,
    odd_places,
    steady_card,
    steady_fold,
    usual_step,
)
from morphobricks_preprocessing.report_page_films import FILMS
from morphobricks_preprocessing.report_page_sections import is_note
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, row_of, with_findings

EVEN = [1000, 1020, 1030, 1050, 1060, 1080, 1090, 1110, 1120, 1140]
_odd_places, _steady_fold = (partial(f, limits=ReportLimits()) for f in (odd_places, steady_fold))


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("films"), axes="TYX", shape=(3, 48, 64))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def movies(inputs, *highs, dtype="uint16"):
    """One movie per list of brightest pixels, one value for each time point."""
    base, files, times = inputs.manifest.files[0], [], {}
    for n, values in enumerate(highs):
        path = f"a/rep1/film{n}.tif"
        files.append(
            replace(base, relative_path=path, labels=("a", "rep1", "single"), t_count=len(values))
        )
        found = intensity({"a": {"rep1": [(5, high) for high in values]}}).summaries
        times[path] = tuple(replace(s, source_relative_path=path, dtype=dtype) for s in found)
    page = replace(inputs, manifest=replace(inputs.manifest, files=tuple(files)))
    return replace(page, groups=replace(inputs.groups, times=times))


def dimmed(values, place, share):
    """``values`` with one of them at ``share`` of its darker neighbour."""
    values = list(values)
    values[place] = share * min(values[place - 1], values[place + 1])
    return values


@pytest.mark.parametrize("place", range(1, len(EVEN) - 1))
def test_a_time_point_is_odd_below_85_percent_of_both_neighbours(place):
    assert _odd_places(EVEN) == []
    for share, named in ((0.0, True), (0.5, True), (0.84, True), (0.86, False)):
        assert _odd_places(dimmed(EVEN, place, share)) == ([place] if named else [])


def test_a_drop_no_larger_than_the_film_usually_makes_is_not_odd():
    restless = [1000, 700, 1100, 800, 1200, 750, 1000, 700, 1100, 800]
    assert _odd_places(restless) == [] and usual_step(restless) > 0.2
    assert _odd_places([v if i != 4 else 100 for i, v in enumerate(EVEN)]) == [4]


def test_what_the_card_says_is_not_covered_is_not_covered():
    two = dimmed(dimmed(EVEN, 4, 0.5), 5, 0.9)  # two dark ones in a row
    assert _odd_places(two) == []
    assert _odd_places([100, *EVEN[1:]]) == _odd_places([*EVEN[:-1], 100]) == []
    # The usual step of a short film is that of the fault: from 9 time points it no longer is.
    for count in range(3, 12):
        flat = [1000.0] * count
        every = all(_odd_places(dimmed(flat, p, 0.5)) == [p] for p in range(1, count - 1))
        assert every == (count >= LEAST_ODD)


def test_the_card_names_the_film_the_channel_and_the_time_point(inputs):
    page = movies(inputs, EVEN, dimmed(EVEN, 4, 0.5))
    (found,) = odd_card(page)
    assert not is_note(found) and "1 time point darker than the one before and after" in found.title
    assert "film1.tif" in found.body and "film0.tif" not in found.body
    assert ">5</td>" in found.body and ">50 %</td>" in found.body  # counted from 1
    assert NOT_SEEN in found.body and "provisional" in found.body
    assert found.about.pairs == ((found.about.images[0], 4),)  # from 0, as the outlines' card
    assert found.title in [a.title for a in actions(page)]
    assert found.title in [a.title for _, a in row_of(page, "films").warned]
    assert not odd_card(movies(inputs, EVEN))


def test_a_film_the_page_does_not_show_is_judged_too(inputs):
    page = movies(inputs, *([EVEN] * FILMS), dimmed(EVEN, 4, 0.0))
    (found,) = odd_card(page)
    assert f"film{FILMS}.tif" in found.body


def test_a_few_grey_levels_are_not_judged(inputs):
    assert _odd_places([9, 9, 9, 9, 4, 9, 9, 9, 9]) == [4]
    assert not odd_card(movies(inputs, [9, 9, 9, 9, 4, 9, 9, 9, 9]))
    assert odd_card(movies(inputs, [9, 9, 9, 9, 4, 9, 9, 9, 9], dtype="float32"))


def test_a_recording_saved_as_one_file_per_time_point_is_judged(inputs):
    names = [f"a/day1/E1_t{t:02}.tif" for t in range(1, len(EVEN) + 1)]
    found = intensity({"a": {"day1": [(5, high) for high in dimmed(EVEN, 4, 0.5)]}})
    summaries = tuple(
        replace(s, source_relative_path=p) for s, p in zip(found.summaries, names, strict=True)
    )
    base = inputs.manifest.files[0]
    files = tuple(
        replace(base, relative_path=p, labels=("a", "day1", "single"), t_count=1) for p in names
    )
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert odd_card(with_findings(page, replace(found, summaries=summaries)))


def power(base, count=10):
    """``count`` values, each ``base`` times the one before."""
    return [1000 * base**i for i in range(count)]


def test_a_change_is_steady_from_two_fold_and_the_same_way():
    assert _steady_fold(power(1.1)) is None  # 1.95-fold between the middles of its ends
    assert _steady_fold(power(1.11)) == pytest.approx(1.11**7)
    assert _steady_fold(power(1 / 1.11)) == pytest.approx(1.11**-7)
    assert _steady_fold([100, 100, 100, 900, 50, 800, 60, 700, 300, 300, 300]) is None
    assert _steady_fold(power(3, 5)) is None and _steady_fold(power(3, 6)) is not None
    assert _steady_fold([0, 0, 0, 1, 2, 3]) is None and _steady_fold([5] * 10) is None


def test_the_card_names_the_films_that_change_and_not_the_cause(inputs):
    page = movies(inputs, power(1.2), power(1 / 1.2), EVEN)
    (found,) = steady_card(page)
    assert not is_note(found)
    assert found.title.startswith("2 of 3 films get steadily brighter or dimmer, 2-fold or more")
    assert "film0.tif" in found.body and "film1.tif" in found.body and "film2" not in found.body
    assert ">3.6×</td>" in found.body and "provisional" in found.body
    for cause in ("dye still entering", "bleaching", "biology", "cannot say which"):
        assert cause in found.found
    assert found.title in [a.title for a in actions(page)]
    assert found.title in [a.title for _, a in row_of(page, "films").warned]
    assert not steady_card(movies(inputs, EVEN))
    assert not odd_card(page)  # a steady change holds no odd time point


def test_a_change_up_to_the_highest_value_is_a_lowest_estimate(inputs):
    (found,) = steady_card(movies(inputs, [*power(1.5, 9), 65535, 65535, 65535]))
    assert ">at least " in found.body
    assert not steady_card(movies(inputs, [1, 1, 1, 2, 3, 4, 5, 6]))  # a few grey levels


def test_a_change_that_is_not_steady_is_a_note_without_a_tick(inputs):
    page = movies(inputs, [1000, 1000, 1700, 2300, 2300, 1700, 1000, 1000, 1000])
    row = row_of(page, "films")
    assert not row.warned and row.mark != "ok"
    assert [a.about.code for _, a in row.noted] == ["film_brightness_varies"]
    assert "not one steady change" in " ".join(answer_lines(row)) and "named from" not in " ".join(
        answer_lines(row)
    )
