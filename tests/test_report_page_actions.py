"""The report page's to-do list, plots and pictures (design html-report.md sections 3b and 7).

What these tests hold: warnings with one cause share one card; nothing recorded is dropped from
the list; no card calls a repeat unusual or states a cause; the strongest image comes first; the
plots are escaped and within their budgets. The pictures are in ``test_report_page_pictures.py``.
"""

from __future__ import annotations

import re
from dataclasses import replace

import numpy as np
import pytest

from morphobricks_preprocessing import report_page
from morphobricks_preprocessing import report_page_actions as page_actions
from morphobricks_preprocessing import report_page_findings as findings
from morphobricks_preprocessing import report_page_svg as svg
from morphobricks_preprocessing.channel_identity_model import (
    ChannelFinding,
    ChannelIdentityReport,
    Unit,
)
from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.image_checks import beside_text, image_checks
from morphobricks_preprocessing.intensity import IntensityCheckSettings, summaries_report
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_findings import (
    AT_LEAST,
    AT_MOST,
    StandOut,
    shared_shifts,
    standing_out,
)
from morphobricks_preprocessing.report_page_model import (
    PageInputs,
    Picture,
)
from morphobricks_preprocessing.report_page_pair import pair_shots
from morphobricks_preprocessing.report_page_repeats import HIGH
from morphobricks_preprocessing.report_page_sections import HOME, SECTIONS, in_order, is_note
from morphobricks_preprocessing.report_page_shots import check_flags, shift_shots
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import DIM_DAY, ODD, SPREAD, card, intensity, render_page, with_findings


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("actions")
    return make_clean_run(folder, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))


@pytest.fixture(scope="module")
def inputs(run):
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    return replace(found, description=None)  # repeats are then shown by their folder


def titles(inputs):
    return [a.title for a in actions(inputs)]


def test_one_dim_repeat_is_one_card_with_its_channel_identity_warnings(inputs):
    same = ChannelFinding(
        code="channel_unlike_others", unit=Unit("A", "day2", "single"), channel="DNA",
        distance=9.0, off=("level",), reference=(5.0, 6.0, 1.0),
    )  # fmt: skip
    other = replace(same, unit=Unit("A", "day1", "single"))
    report = ChannelIdentityReport(findings=(same, other))
    found = with_findings(inputs, intensity(DIM_DAY), report)
    shown = card(found, "day2 is dimmer than the other repeats in DNA, in every condition")
    assert "2.8 times dimmer than the middle of the other repeats" in shown.found
    assert ": day2 (300) against 850" in shown.found
    assert "each of the 2 conditions compared" in shown.found
    assert "2 warnings of the check of the channels are about this channel too." in shown.found
    assert HOME[shown.about.code].key == "alike"
    assert not any(t.startswith("A channel looks different") for t in titles(found))
    assert sum("DNA" in t for t in titles(found)) == 1


def test_no_card_names_a_cause_or_an_unusual_repeat(inputs):
    two = {c: {"day1": [(100, 900)], "day2": [(100, 300)]} for c in "AB"}
    shown = card(with_findings(inputs, intensity(two)), "Repeats differ in DNA, up to 3-fold")
    assert "day" not in shown.title + shown.found  # of two, neither is the one that stands apart
    text = " ".join((shown.title, *shown.steps)).lower()
    assert "unusual" not in text and "because" not in text and "failed" not in text


def test_a_condition_that_was_not_compared_is_not_claimed(inputs):
    values = {**DIM_DAY, "C": {"day1": [(100, 900)]}}
    found = with_findings(inputs, intensity(values))
    assert card(found, "day2").title.endswith("in DNA, in every condition compared")
    (shift,) = shared_shifts(found, found.findings.intensity)
    shots = shift_shots(found, found.findings.intensity, shift, 0)
    shown = replace(found, pictures={s.key: Picture(s, png=b"x") for _, s in shots})
    assert card(shown, "day2").title.endswith("in DNA, in every condition compared")
    four = {c: DIM_DAY["A"] for c in "ABCD"}
    shown = replace(with_findings(inputs, intensity(four)), pictures=shown.pictures)
    assert card(shown, "day2").title.endswith("in DNA, in every condition")


def test_a_difference_not_found_everywhere_is_its_own_card(inputs):
    values = {**DIM_DAY, "C": {"day1": [(100, 500)], "day2": [(100, 500)]}}
    found = with_findings(inputs, intensity(values))
    assert shared_shifts(found, found.findings.intensity) == []
    shown = card(found, "Repeats differ in DNA")
    assert "DNA, brightest pixels: 3-fold in A (day2 dimmer), B (day2 dimmer)" in shown.body


@pytest.mark.parametrize(
    ("days", "said"),
    [
        ((570, 610, 1200), "day3 is brighter than the other repeats in DNA, in every condition"),
        ((1200, 1100, 400), "day3 is dimmer than the other repeats in DNA, in every condition"),
        ((600, 1200), "Repeats differ in DNA, up to 2-fold (A, B)"),
    ],
)
def test_the_repeat_named_is_the_one_far_from_the_others(inputs, days, said):
    """Two alike and one twice as bright: the bright one, never the lowest."""
    values = {c: {f"day{i}": [(100, v)] for i, v in enumerate(days, 1)} for c in "AB"}
    found = with_findings(inputs, intensity(values))
    assert [t for t in titles(found) if "DNA" in t] == [said]


def test_conditions_that_disagree_name_no_repeat(inputs):
    a, b = {"day1": 500, "day2": 510, "day3": 1200}, {"day1": 1200, "day2": 510, "day3": 500}
    values = {c: {d: [(100, v)] for d, v in of.items()} for c, of in (("A", a), ("B", b))}
    found = with_findings(inputs, intensity(values))
    (title,) = [t for t in titles(found) if "DNA" in t]
    assert title.startswith("Repeats differ in DNA") and "day" not in title


def test_one_repeat_that_stands_apart_in_two_channels_is_one_finding(inputs):
    values = {c: {"d1": [(100, 570)], "d2": [(100, 610)], "d3": [(100, 1200)]} for c in "AB"}
    found = with_findings(inputs, intensity(values, ("DNA", "ER")))
    told = [a for a in actions(found) if a.about.code == "repeat_intensity_shift"]
    assert [a.title for a in told] == [
        "d3 is brighter than the other repeats in DNA, ER, in every condition"
    ]


def test_the_images_furthest_from_their_repeat_come_first_dim_or_bright(inputs):
    found = intensity(ODD)
    ranked = standing_out(found)
    assert [r.path[-6:] for r in ranked] == ["11.tif", "12.tif", "10.tif"]
    assert ranked[0].ratio == pytest.approx(9000 / np.median([*(v for _, v in SPREAD), 2000, 500]))
    assert ranked[1].ratio < 1 and ranked[1].statistic == "median"
    flagged = {p for i in found.warnings if i.code == "image_intensity_outlier" for p in i.items}
    assert {r.path for r in ranked} == flagged  # the check decides who is named, nothing else
    shown = card(with_findings(inputs, found), "3 images are unlike")
    assert shown.about.images == tuple(r.path for r in ranked)
    assert "so can a fault" in beside_text(image_checks(with_findings(inputs, found)).unlike)
    assert '<td class="long">DNA brightest pixels 18×; stands out in brightness</td>' in shown.body


@pytest.mark.parametrize(
    ("others", "value", "said"),
    [
        ([64000, 64500, 65000, 65535, 65535, 65535], 20000, "at most 0.31×"),
        ([20000, 20100, 20200, 20300, 20400], 65535, "at least 3.2×"),
        ([64000, 64100, 64200, 64300, 65535], 20000, " 0.31×; stands"),
    ],
)
def test_a_ratio_to_saturated_images_is_only_a_limit(inputs, others, value, said):
    found = intensity({"A": {"day1": [(100, v) for v in (*others, value)]}})
    (item,) = [i for i in standing_out(found) if i.value == value]
    n = len(standing_out(found))
    found_title = f"{n} image{' is' if n == 1 else 's are'} unlike"
    body = card(with_findings(inputs, found), found_title).body
    row = next(line for line in body.split("</tr>") if item.path in line)
    assert said in row and "At least, at most" in body  # in this image or another


@pytest.mark.parametrize(
    ("ratio", "bound", "said"),
    [
        (1.9, "", False), (2.0, "", True), (0.5, "", True), (1.9, AT_LEAST, None),
        (3.2, AT_LEAST, True), (0.6, AT_MOST, None), (0.4, AT_MOST, True), (1.8, AT_MOST, None),
    ],
)  # fmt: skip
def test_a_saturated_value_leaves_open_whether_a_difference_is_twofold(ratio, bound, said):
    summary = intensity({"A": {"day1": [(100, 900)]}}).summaries[0]
    item = StandOut(summary, "DNA", HIGH, 10_000 * ratio, 10_000, ("DNA",), bound)
    assert item.large is said


def test_a_single_image_that_stands_out_has_no_list_of_one(inputs):
    found = intensity({"A": {"day1": [*SPREAD, (105, 9000)]}})
    body = card(with_findings(inputs, found), "1 image is unlike").body
    assert body.count("<tr>") == 2 and " 18×; stands" in body
    assert ">A/day1/10.tif<" in body  # the path --exclude needs


def test_a_typical_image_is_never_one_that_is_named(inputs):
    found = intensity(ODD)
    named = {r.path for r in standing_out(found)}
    page = with_findings(inputs, found)
    flags = [flag for flag, _ in check_flags(page, image_checks(page).unlike)]
    assert [flag.images[0] for flag in flags] == [r.path for r in standing_out(found)]
    assert named.isdisjoint(flag.typical for flag in flags)
    this, typical, *others = pair_shots(inputs, "unlike", flags)
    assert (this.path, typical.path) == (flags[0].images[0], flags[0].typical)
    assert {(s.group, s.channels) for s in (this, typical, *others)} == {("unlike-DNA-0", ("DNA",))}
    assert [s.path for s in others] == [flag.images[0] for flag in flags[1:]]


def test_an_image_without_a_positive_value_is_shown_first_without_a_ratio(inputs):
    found = intensity({"A": {"day1": [*SPREAD, (0, 0)]}})
    first = standing_out(found)[0]
    assert first.path.endswith("10.tif") and first.ratio is None
    body = card(with_findings(inputs, found), "1 image is unlike").body
    assert "no ratio" in body and "inf" not in body.lower().replace("information", "")


def test_every_recorded_warning_is_in_the_list(inputs):
    issues = [
        {
            "code": "some_new_code",
            "severity": "warning",
            "message": "<b>new</b>",
            "action": "Do X.",
        },
        {"code": "broken", "severity": "error", "message": "bad", "action": ""},
        {"code": "just_a_note", "severity": "info", "message": "fine", "action": ""},
    ]
    found = in_order(actions(replace(inputs, run_report={"issues": issues})))
    assert found[0].error and found[0].title == "Broken"  # an error comes first
    assert not is_note(found[0])
    new = next(a for a in found if a.title == "Some new code")
    assert new.steps == ("Do X.",) and "&lt;b&gt;new&lt;/b&gt;" in new.body
    assert not any("note" in a.title for a in found)


def test_a_warning_is_listed_with_its_paths_and_never_hidden_by_another_card(run, inputs):
    described = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    files = tuple(
        replace(f, channel_ids=f.channel_ids[: 1 if f.labels[0] == "ctrl" else 2])
        for f in inputs.manifest.files
    )
    issue = {"code": "partial_channel_coverage", "severity": "warning", "message": "Some units."}
    issues = [
        {**issue, "paths": ["ctrl/rep1"], "action": "Do A."},
        {**issue, "paths": ["drug/rep1"], "action": "Do B."},
        {**issue, "code": "channel_missing_from_repeats", "paths": [], "action": ""},
    ]
    found = replace(
        described, manifest=replace(inputs.manifest, files=files), run_report={"issues": issues}
    )
    assert "Channel missing from repeats" in titles(replace(found, description=None))
    second = inputs.manifest.files[0].channel_ids[1]
    assert f"{second} is not in every repeat" in titles(found)
    shown = card(found, "Partial channel coverage")
    assert shown.found.startswith("2 warnings of this kind")
    assert "Some units. (ctrl/rep1) Do A." in shown.body
    assert "Some units. (drug/rep1) Do B." in shown.body


def test_a_missing_pixel_size_and_a_saturated_image_have_their_cards(inputs):
    files = tuple(replace(f, pixel_sizes=()) for f in inputs.manifest.files)
    found = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert any(t == "Give the pixel size: 4 of 4 images have none" for t in titles(found))
    flat = intensity({"A": {"day1": [(1, 1), (5, 500)]}})  # 1 is also the lowest percentile
    full = [replace(s, saturated_fraction=(0.4,)) for s in flat.summaries]
    report = summaries_report(full, IntensityCheckSettings())
    shown = " ".join(a.found for a in actions(with_findings(inputs, report)))
    assert "true brightness is lost" in shown
    (named,) = [t for t in titles(with_findings(inputs, report)) if t.startswith("Saturated")]
    assert named.startswith("Saturated signal in 2 images (") and "pixels)" in named
    assert "no_intensity_spread" not in shown  # a code is no word of a card


def test_a_possible_swap_is_never_explained_by_a_dim_repeat(inputs):
    swap = ChannelFinding(
        code="possible_channel_swap", unit=Unit("A", "day2", "single"), channel="DNA",
        distance=9.0, off=("level",), reference=(5.0, 6.0, 1.0), nearest="ER",
        nearest_distance=0.5,
    )  # fmt: skip
    report = ChannelIdentityReport(findings=(swap,))
    found = with_findings(inputs, intensity(DIM_DAY), report)
    assert "check of the channels" not in card(found, "day2").found
    assert card(found, "Channels may be exchanged: DNA")


def test_repeats_are_counted_and_matched_by_their_declared_name(inputs, monkeypatch):
    values = {"A": {"a1": [(100, 900)], "a2": [(100, 300)], "a3": [(100, 800)]},
              "B": {"b1": [(100, 900)], "b2": [(100, 300)], "b3": [(100, 800)]}}  # fmt: skip
    names = {f"{c}{i}": f"Day{i}" for c in "ab" for i in (1, 2, 3)}
    monkeypatch.setattr(PageInputs, "repeat", lambda self, condition, folder: names[folder])
    same = ChannelFinding(
        code="channel_unlike_others", unit=Unit("B", "b2", "single"), channel="DNA",
        distance=9.0, off=("level",), reference=(5.0, 6.0, 1.0),
    )  # fmt: skip
    report = ChannelIdentityReport(findings=(same,))
    shown = card(with_findings(inputs, intensity(values), report), "Day2 is dimmer")
    assert "1 warning of the check of the channels" in shown.found
    marks = re.findall(r'<circle class="(\w+)"[^>]*data-tip="[^"|]*\|\w, (\w+)\|', shown.body)
    assert sorted(set(marks)) == [("calm", "Day1"), ("calm", "Day3"), ("hot", "Day2")]


def test_only_a_measurement_the_check_named_is_shown(inputs):
    sparse = [(0, 500 + 3 * i) for i in range(10)]
    found = intensity({"A": {"day1": [*sparse, (0, 9000), (0, 1500)]}})
    first, second = standing_out(found)
    assert (first.path[-6:], first.statistic, round(first.ratio)) == ("10.tif", "p_high", 17)
    assert (second.path[-6:], second.statistic) == ("11.tif", "p_high")
    shown = card(with_findings(inputs, found), "2 images are unlike")
    assert "no ratio" not in shown.body and " 17×; stands" in shown.body


def test_the_start_of_the_outlier_warning_says_its_measurement():
    """Ties the page to normalization's wording, which alone tells the measurement."""
    high = intensity({"A": {"day1": [*SPREAD, (105, 9000)]}})
    both = intensity({"A": {"day1": [*SPREAD, (5000, 9000)]}})
    path = "A/day1/10.tif"
    assert findings._named_in(high) == {path: {"DNA": {"p_high"}}}
    assert findings._named_in(both) == {path: {"DNA": {"median", "p_high"}}}


def test_more_repeats_than_shown_are_said_and_the_one_apart_is_always_there(inputs):
    repeats = {f"day{i}": [(100, 900 - i)] for i in range(1, 6)} | {"day6": [(100, 300)]}
    values = {"A": repeats, "B": repeats}
    found = with_findings(inputs, intensity(values))
    (shift,) = shared_shifts(found, found.findings.intensity)
    shots = shift_shots(found, found.findings.intensity, shift, 0)
    assert [r for r, _ in shots] == ["day1", "day2", "day3", "day6"]
    shown = {s.key: Picture(s, png=b"x") for _, s in shots}
    assert "in 4 of its 6 repeats" in card(replace(found, pictures=shown), "day6").body


def test_ratios_are_written_without_powers_of_ten():
    assert [svg.times(r, 2) for r in (325.4, 17.3, 2.5, 1.004, 0.23, None)] == [
        "325×", "17×", "2.5×", "1.00×", "0.23×", "no ratio: a value is 0 or below",
    ]  # fmt: skip
    assert [svg.times(r, 2) for r in (1.99, 2.0, 0.503, 0.5)] == ["1.99×", "2×", "0.503×", "0.5×"]
    assert [svg.times(r, 3) for r in (2.96, 3.0, 1.99)] == ["2.96×", "3×", "2×"]  # its own limit
    assert [svg.times(r, 1.5) for r in (1.4999, 1.5, 1 / 1.5)] == ["1.4999×", "1.5×", "0.6667×"]
    assert svg.times(2.9996, 3) == "2.9996×" and svg.times(1.99996, 2) == "1.99996×"
    assert svg.times(1.03, 2) == "1.03×" and svg.times(float("inf"), 2) == "∞×"


def test_an_empty_channel_among_others_outranks_any_ratio(inputs):
    """0 among images above 0 comes first; 0 among zeros is no difference."""
    found = intensity({"A": {"day1": [(100 + i, 500 + 3 * i) for i in range(10)] + [(0, 900)]}})
    (one,) = standing_out(found)
    assert (one.statistic, one.ratio, one.change) == ("median", None, float("inf"))
    assert replace(one, reference=0.0).change == 0.0


def test_a_path_is_said_only_when_the_message_names_it_whole():
    issue = {"message": "Look at ctrl/rep10.", "paths": ("ctrl/rep1", "ctrl/rep10"), "action": ""}
    assert page_actions._said(issue, False) == "Look at ctrl/rep10. (ctrl/rep1)"


def test_the_image_map_is_blue_for_dimmer_and_red_for_brighter(inputs):
    values = {"A": {"day1": [(100, 1000), (100, 100), (100, 9000)]}}
    drawn = svg.image_map(inputs, intensity(values), {"DNA": "p_high"}, None)
    marks = re.findall(r'<rect class="(d\d)"[^>]*data-tip="(\d+)\.tif', drawn)
    assert marks == [("d3", "00"), ("d0", "01"), ("d6", "02")]


def test_the_map_frames_an_image_named_by_no_channel_in_every_channel(inputs):
    values = {"A": {"day1": [(100, 1000), (100, 1001), (100, 9000)]}}
    path = "A/day1/02.tif"
    drawn = svg.image_map(inputs, intensity(values, ("DNA", "RNA")), {}, None, {path})
    assert drawn.count("flagged: 1 image<") == 2 and "flagged in" not in drawn
    marks = re.findall(r'<rect class="d3 named"[^>]*data-tip="(\d+)\.tif', drawn)
    assert marks == ["02", "02"]  # once in each channel's map


def test_the_map_frames_an_image_only_in_the_channel_it_is_flagged_in(inputs):
    found = intensity({"A": {"day1": [*SPREAD, (105, 9000)]}}, ("DNA", "RNA"))
    found = replace(found, issues=tuple(i for i in found.issues if i.channel == "DNA"))
    drawn = svg.image_map(inputs, found, {}, None, {"A/day1/10.tif"})
    assert "flagged in DNA: 1 image<" in drawn
    assert "flagged in RNA: 0 images of the 1 flagged<" in drawn
    assert len(re.findall(r'<rect class="d\d named"', drawn)) == 1


def test_values_of_a_few_grey_levels_have_no_colour_on_the_map(inputs):
    values = {"A": {"day1": [(1, 1000), (1, 1000), (4, 1000)]}}
    drawn = svg.image_map(inputs, intensity(values), {"DNA": "median"}, None, {"A/day1/02.tif"})
    assert not re.findall(r'<rect class="d\d', drawn)
    assert drawn.count('<rect class="blank') == 3 and '<rect class="blank named"' in drawn
    assert "No colour for 3 images: under 10 grey levels" in drawn


def test_an_infinite_ratio_and_a_value_of_0_are_drawn(inputs):
    values = {"A": {"x": [(100, 1e-200)], "y": [(100, 1e200)]}, "B": {"x": [(0, 0)], "y": [(9, 9)]}}
    drawn = svg.fold_map(inputs, intensity(values))
    assert 'class="q5"' in drawn and "the value of a repeat is 0 or below" in drawn


def test_a_page_over_its_size_keeps_the_list_without_dead_links(inputs, monkeypatch):
    found = with_findings(inputs, intensity(DIM_DAY))
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", 2 * 1024**2)
    figures = render_page(replace(found, pictures={}), ())
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", 1.2 * 1024**2)
    small = render_page(found, ())
    assert "Figures left out" in small and 'id="figure-data"' not in small
    assert 'id="figure-data"' in figures
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", 1000)
    tiny = render_page(found, ())
    assert "day2 is dimmer than the other repeats in DNA, in every condition" in tiny
    ids = set(re.findall(r'id="([^"]+)"', tiny))
    assert set(re.findall(r'href="#([^"]+)"', tiny)) <= ids


def test_every_link_of_the_page_has_its_place(run):
    page = (run.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert set(re.findall(r'href="#([^"]+)"', page)) <= set(re.findall(r'id="([^"]+)"', page))


def test_the_page_lists_each_finding_with_its_place_and_has_its_sections_in_order(inputs):
    page = render_page(with_findings(inputs, intensity(DIM_DAY)), ())
    first = page[page.index('id="first"') : page.index('id="read"')]
    wanted = re.findall(r'<li><a href="#(finding-\d+)"', first)
    assert wanted == ["finding-1", "finding-2"]  # the channels' names, the dim repeat
    assert "2 things to check, the most serious first." in first
    assert all(page.count(f'id="{place}"') == 1 for place in wanted)
    shown = re.findall(r'<section class="card" id="(\w+)"', page)
    assert shown == [s.key for s in SECTIONS if s.key in shown] and len(shown) >= 11
    assert re.findall(r'<a href="#(\w+)"><span class="icon">', page) == shown  # the side menu
    assert render_page(with_findings(inputs, intensity(DIM_DAY)), ()) == page


def test_names_are_escaped_in_the_cards_plots_and_hover_texts(inputs):
    bad = 'x"><script>alert(1)</script>|'
    values = {bad + c: {bad + d: r for d, r in DIM_DAY[c].items()} for c in "AB"}
    page = render_page(with_findings(inputs, intensity(values)), ())
    assert "<script>alert(1)" not in page
    tips = re.findall(r'data-tip="([^"]*)"', page)
    assert tips and all("<" not in t and ">" not in t for t in tips)


def test_the_strip_and_the_maps_stay_within_their_budgets(inputs, monkeypatch):
    found = intensity(DIM_DAY)
    (shift,) = shared_shifts(inputs, found)
    assert svg.repeat_strip(inputs, found, shift).count("<circle") == 6
    assert svg.image_map(inputs, found, {}, None).count("data-tip") == 6
    monkeypatch.setattr(svg, "MAX_STRIP", 4)
    few = svg.repeat_strip(inputs, found, shift)
    assert few.count("<circle") <= 4 and f"{few.count('<circle')} of 6 images drawn." in few
    monkeypatch.setattr(svg, "MAX_SQUARES", 5)
    assert "Not drawn" in svg.image_map(inputs, found, {}, None)


def test_the_ratio_map_writes_its_numbers_and_what_was_not_compared(inputs):
    values = {**DIM_DAY, "C": {"day1": [(100, 900)]}}
    drawn = svg.fold_map(inputs, intensity(values))
    assert drawn.count(">3×<") == 2 and "not compared: fewer than 2 repeats" in drawn
    near = {"A": {"day1": [(1000, 5000)], "day2": [(1496, 5000)]}}
    drawn = svg.fold_map(inputs, intensity(near))
    assert "1.496×" in drawn and ">1.5×" not in drawn  # never written as the limit
    drawn = svg.fold_map(inputs, intensity({"A": {"day1": [(100, 1000)], "day2": [(100, 1646)]}}))
    assert ">1.65×<" in drawn  # as on the card, never "1.6"
