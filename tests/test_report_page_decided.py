"""The value that decides in each check of single images: its plot, its limit, its map."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from morphobricks_preprocessing.image_groups import most_unusual, unlike_judged
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.image_unlike import MEASURES, Unlike
from morphobricks_preprocessing.report_kit_script import PLOTLY_SCRIPT as SCRIPT
from morphobricks_preprocessing.report_page_decided import Decided, decided_plot
from morphobricks_preprocessing.report_page_images import bright_part, twice_part, unlike_part
from morphobricks_preprocessing.report_page_number_map import Square, number_map
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_saturation import deciding_shares, range_table
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_unlike import SHARED, say, unlike_map
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("decided")
    run = make_clean_run(folder, axes="CYX", shape=(2, 64, 64))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def figures():
    return Figures([], 10_000, [])


def paths(inputs):
    return [f.relative_path for f in inputs.manifest.files]


def unlike(inputs, values):
    """The run with these values of the images, in their order; the spreads are all 2."""
    found = {
        p: Unlike(v, "C0", v is not None and v > 2.5, (2.0,) * 10)
        for p, v in zip(paths(inputs), values, strict=False)
    }
    intensity = replace(inputs.findings.intensity, unlike=found)
    return replace(inputs, findings=replace(inputs.findings, intensity=intensity))


def test_every_image_is_one_dot_and_the_limit_a_line(inputs):
    first, second, *rest = paths(inputs)
    values = {first: Decided(40.0, "C0", True), second: Decided(95.0, "C1")}
    drawn = figures()
    said = decided_plot(inputs, drawn, "focus", values, 60)
    (spec,) = drawn.specs
    assert sorted(spec["points"]["y"]) == [40.0, 95.0]
    assert spec["limit"] == {"y": 60, "text": "limit: 60 %"}
    assert [label for label in spec["points"]["label"] if label] == ["C0"]
    assert ("had no dot" in said or "no dot" in said) == bool(rest)


def test_without_a_value_there_is_no_plot(inputs):
    drawn = figures()
    assert decided_plot(inputs, drawn, "focus", {}, 60) == "" and not drawn.specs


def test_the_most_unusual_image_is_known_also_when_none_is_named(inputs):
    calm = unlike(inputs, [1.0, 2.5, 0.5])
    assert most_unusual(calm) == []
    (flag,) = most_unusual(calm, least=1)
    assert flag.images == (paths(inputs)[1],) and flag.score == 2.5
    assert list(unlike_judged(calm)) == [paths(inputs)[i] for i in (1, 0, 2)]


def test_the_map_has_the_named_images_apart_from_the_next(inputs):
    found = unlike(inputs, [1.0, 7.5, 0.5])
    shown = unlike_map(found, unlike_judged(found))
    above, under = shown.index("Above the limit, named"), shown.index("Next most unusual")
    assert above < shown.index("C0: 7.5") < under < shown.index("C0: 1.0")
    assert shown.count(">+2.0<") == 30
    assert unlike_map(found, {}) == ""


def test_the_section_draws_its_plot_with_nothing_found(inputs):
    drawn = figures()
    part = unlike_part(unlike(inputs, [1.0, 2.5]), drawn)
    assert [s["id"] for s in drawn.specs] == ["decided-unlike"] and "decided-unlike" in part.figure


def test_an_image_without_a_saturated_pixel_has_the_value_0(inputs):
    (signal, values, limit), (whole, *_) = deciding_shares(inputs)
    assert (signal, whole, limit) == ("signal", "whole", pytest.approx(5))
    assert values.keys() == set(paths(inputs)) and not any(v.named for v in values.values())


def test_the_section_says_what_is_compared_and_how_many_are_named(inputs):
    compared = unlike_part(unlike(inputs, [3.5, 0.9, 2.8]), figures()).answer[:3]
    assert "other images of its condition and biological repeat" in compared[0]
    assert "above 2.5 times" in compared[1] and "2 of the 3 images" in compared[1]
    assert "in C0 (3.5 times" in compared[2]
    assert not any(unlike_part(unlike(inputs, []), figures()).answer)


def test_every_measure_has_one_name():
    assert set(MEASURES) == {*SHARED, *say("measures")}
    assert not {*SHARED} & {*say("measures")}


def test_colour_images_say_why_they_have_no_plot_of_saturated_pixels(inputs):
    slides = replace(inputs, manifest=replace(inputs.manifest, image_type=RGB))
    assert "No plot for colour images" in bright_part(slides, figures()).figure
    assert "No plot for colour images" not in bright_part(inputs, figures()).figure


def test_the_range_each_channel_uses_is_shown(inputs):
    table = range_table(inputs)
    assert "65,535" in table and all(c in table for c in inputs.manifest.files[0].channel_ids)


def test_a_number_map_says_what_it_has_no_value_of():
    drawn = number_map(["a", "b"], ["one"], {(0, 0): Square("42 %", "q5", "tip", True)}, "map")
    assert "42 %" in drawn and "–" in drawn and "named" in drawn


@pytest.mark.parametrize("name", ["DNA", "AGP", "EMBRYO_WM", "2021_07_26"])
def test_a_map_has_room_for_the_names_of_its_rows(name):
    drawn = number_map([name], ["one"], {}, "map")
    end = next(float(x) for x, a in re.findall(r'<text x="([\d.]+)"[^>]*text-anchor="(\w+)"', drawn)
               if a == "end")  # fmt: skip
    assert end >= 9.5 * sum(c.isupper() for c in name) + 7.5 * sum(c.isdigit() for c in name)


def test_the_saved_values_name_their_columns(inputs):
    made, one = figures(), paths(inputs)[0]
    decided_plot(inputs, made, "focus", {one: Decided(1.0, "C0")}, 2.0)
    decided_plot(inputs, made, "focus", {one: Decided(1.0, said="few")}, 2.0)
    assert [spec.get("noted") for spec in made.specs] == [None, "note"]
    assert "spec.noted || 'channel'" in SCRIPT and "'warnings'" not in SCRIPT


def closest(inputs):
    first, second, *_ = paths(inputs)
    spots = {"matched": 5, "shared": 24, "share": 0.5, "turn": 0.0, "shift": 9.0, "alike": [],
             "differ": [], "onto": [0.0, 1.0, 2.0], "needed": 12}  # fmt: skip
    pair = {"images": [first, second], "found": "same_field_twice", "score": 0.21, "channel": "C0",
            "how": "", "spots": spots}  # fmt: skip
    recorded = {**inputs.run_report["images_twice"], "compared": 1431, "closest": pair, "pairs": []}
    return replace(inputs, run_report={**inputs.run_report, "images_twice": recorded})


def test_the_most_alike_pair_is_told_with_its_value_and_the_limit(inputs):
    part = twice_part(closest(inputs), figures())
    assert part.answer == ("1,431 pairs of images compared.",)
    assert "5 of 24 bright spots meet; named from 12" in part.details and not part.legend


def test_a_run_of_an_earlier_version_says_nothing_of_the_pairs(inputs):
    old = {k: v for k, v in inputs.run_report["images_twice"].items()
           if k not in ("compared", "closest")}  # fmt: skip
    report = {**inputs.run_report, "images_twice": old}
    part = twice_part(replace(inputs, run_report=report), figures())
    assert part.answer == () and not part.figure
