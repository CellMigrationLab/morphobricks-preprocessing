"""The report page's to-do list, plots and pictures (design html-report.md sections 3b and 7).

What these tests hold: warnings with one cause share one card; nothing recorded is dropped from
the list; no card calls a repeat unusual or states a cause; the strongest image comes first; the
plots are escaped and within their budgets; and no picture is shown of an image or a mask that
is not the one the run recorded.
"""

from __future__ import annotations

import os
import re
from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.summaries import ImageSummary

from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing import report_page_svg as svg
from morphobricks_preprocessing.channel_identity_model import (
    ChannelFinding,
    ChannelIdentityReport,
    Unit,
)
from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.intensity import IntensityCheckSettings, summaries_report
from morphobricks_preprocessing.report_page import render_page
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_findings import shared_shifts, standing_out
from morphobricks_preprocessing.report_page_model import Picture, Shot
from morphobricks_preprocessing.report_page_sections import Section
from morphobricks_preprocessing.report_page_shots import FIELDS, PAIRS, pair_shots, plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run.mask_step import prepare_mask_step
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("actions")
    return make_clean_run(folder, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))


@pytest.fixture(scope="module")
def inputs(run):
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    return replace(found, description=None)  # repeats are then shown by their folder


def intensity(values, channels=("DNA",), **settings):
    """Checks of ``{condition: {repeat: [(median, high), ...]}}``, the same in every channel."""
    n = len(channels)
    summaries = [
        ImageSummary(
            f"{condition}/{repeat}/{i:02d}.tif", condition, repeat, "single", "uint16",
            (1.0, 99.8), channels, (float(median),) * n, (1.0,) * n, (float(high),) * n,
            (0.0,) * n, (True,) * n,
        )
        for condition, repeats in values.items()
        for repeat, images in repeats.items()
        for i, (median, high) in enumerate(images)
    ]  # fmt: skip
    return summaries_report(summaries, IntensityCheckSettings(**settings))


def with_findings(inputs, found, identity=None):
    return replace(inputs, findings=replace(inputs.findings, intensity=found, identity=identity))


DIM_DAY = {c: {"day1": [(100, 900)], "day2": [(100, 300)], "day3": [(100, 800)]} for c in "AB"}
SPREAD = [(100 + i, 500 + 3 * i) for i in range(10)]
ODD = {"A": {"day1": [*SPREAD, (100, 2000), (100, 9000), (20, 500)]}}


def titles(inputs, sections=()):
    return [a.title for a in actions(inputs, sections)]


def card(inputs, start):
    (found,) = [a for a in actions(inputs, ()) if a.title.startswith(start)]
    return found


def test_one_dim_repeat_is_one_card_with_its_channel_identity_warnings(inputs):
    same = ChannelFinding(
        code="channel_unlike_others", unit=Unit("A", "day2", "single"), channel="DNA",
        distance=9.0, off=("level",), reference=(5.0, 6.0, 1.0),
    )  # fmt: skip
    other = replace(same, unit=Unit("A", "day1", "single"))
    report = ChannelIdentityReport(findings=(same, other))
    found = with_findings(inputs, intensity(DIM_DAY), report)
    shown = card(found, "DNA: day2 is the dimmest repeat in every condition")
    assert "each of the 2 conditions compared" in shown.found
    assert "2.67 to" not in shown.found and "3-fold brighter" in shown.found
    assert "1 warning of the channel-identity check concerns the same" in shown.found
    assert shown.sections == ("repeats", "identity")
    left = card(found, "A channel does not look like itself: DNA")  # day1's is not explained
    assert left.found.startswith("In 1 imaging unit,")
    assert sum(t.startswith("DNA:") for t in titles(found)) == 1


def test_no_card_names_a_cause_or_an_unusual_repeat(inputs):
    two = {c: {"day1": [(100, 900)], "day2": [(100, 300)]} for c in "AB"}
    shown = card(with_findings(inputs, intensity(two)), "DNA:")
    assert "With two repeats, nothing says which of them is the unusual one." in shown.found
    assert shown.steps[1].startswith("If that differed")
    assert shown.steps[2].startswith("If it did not differ")
    text = " ".join((shown.title, *shown.steps)).lower()
    assert "unusual" not in text and "because" not in text and "failed" not in text


def test_a_condition_that_was_not_compared_is_not_claimed(inputs):
    values = {**DIM_DAY, "C": {"day1": [(100, 900)]}}
    (title,) = [t for t in titles(with_findings(inputs, intensity(values))) if "DNA:" in t]
    assert title.endswith("in every condition compared")


def test_a_difference_in_some_conditions_is_its_own_card(inputs):
    values = {**DIM_DAY, "C": {"day1": [(100, 500)], "day2": [(100, 500)]}}
    found = with_findings(inputs, intensity(values))
    assert shared_shifts(found, found.findings.intensity) == []
    shown = card(found, "Repeats differ in some conditions: DNA")
    assert "DNA, 99.8th percentile: 3-fold in A, B" in shown.body


def test_the_images_furthest_from_their_repeat_come_first_dim_or_bright(inputs):
    found = intensity(ODD)
    ranked = standing_out(found)
    assert [r.path[-6:] for r in ranked] == ["11.tif", "12.tif", "10.tif"]
    assert ranked[0].ratio == pytest.approx(9000 / np.median([*(v for _, v in SPREAD), 2000, 500]))
    assert ranked[1].ratio < 1 and ranked[1].statistic == "median"
    flagged = {p for i in found.warnings if i.code == "image_intensity_outlier" for p in i.items}
    assert {r.path for r in ranked} == flagged  # the check decides who is named, nothing else
    shown = card(with_findings(inputs, found), "Look at 3 images that stand out")
    assert "3 of 13 images are far from the others of the same repeat" in shown.found


def test_a_typical_image_is_never_one_that_is_named(inputs):
    found = intensity(ODD)
    ranked = standing_out(found)
    named = {r.path for r in ranked}
    for index, item in enumerate(ranked):
        this, typical = pair_shots(found, item, named, index)
        assert this.path == item.path and typical.path not in named
        assert this.group == typical.group and this.channels == typical.channels


def test_an_image_without_a_positive_value_is_shown_first_without_a_ratio(inputs):
    found = intensity({"A": {"day1": [*SPREAD, (0, 0)]}})
    first = standing_out(found)[0]
    assert first.path.endswith("10.tif") and first.ratio is None
    body = card(with_findings(inputs, found), "Look at 1 image that stands out").body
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
    found = actions(replace(inputs, run_report={"issues": issues}), ())
    assert found[0].kind == "problem" and found[0].title == "Broken"  # a problem comes first
    new = next(a for a in found if a.title == "Some new code")
    assert new.steps == ("Do X.",) and "&lt;b&gt;new&lt;/b&gt;" in new.body
    assert not any("note" in a.title for a in found)


def test_a_section_with_a_finding_no_card_answers_for_gets_one(inputs):
    section = Section("other", "Another check", ("check",), "2 things found", "", "")
    found = actions(inputs, [section])
    assert any(a.title == "Another check: something to check" for a in found)
    quiet = Section("other", "Another check", ("partial",), "not all", "", "")
    assert not any("Another check" in a.title for a in actions(inputs, [quiet]))


def test_the_page_lists_each_action_with_its_card_and_folds_the_sections(inputs):
    page = render_page(with_findings(inputs, intensity(DIM_DAY)), ())
    wanted = re.findall(r'class="todo-row" href="#(action-\d+)"', page)
    cards = re.findall(r'<section class="card action" id="(action-\d+)"', page)
    assert wanted == cards == ["action-1"]
    assert "Before you analyse: 1 thing to look at" in page
    assert page.index('id="todo"') < page.index('id="checked"') < page.index('id="action-1"')
    assert page.index(f'id="{cards[-1]}"') < page.index('id="details"') < page.index('id="data"')
    for key in ("data", "identity", "repeats", "images", "qc", "masks", "conditions"):
        assert f'<details class="card fold" id="{key}">' in page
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
    assert drawn.count("3.0×") == 2 and "not compared: fewer than 2 repeats" in drawn
    near = {"A": {"day1": [(1000, 5000)], "day2": [(1496, 5000)]}}
    drawn = svg.fold_map(inputs, intensity(near))
    assert "1.496×" in drawn and ">1.5×" not in drawn  # never written as the limit


def shots_of(run, inputs):
    """Return the planned shots and the masks with their fingerprints bound."""
    return plan(inputs), prepare_mask_step(run.experiment, run.output).masks


def test_each_condition_is_shown_with_its_mask_outlines(run, inputs):
    shots, masks = shots_of(run, inputs)
    fields = [s for s in shots if s.masks]
    assert len(fields) == len({f.labels[0] for f in inputs.manifest.files})
    shown = pictures.read_pictures(inputs, shots, run.experiment, masks)
    for shot in fields:
        found = shown[shot.key]
        assert found.png is not None, found.reason
        plain = pictures.read_pictures(inputs, [replace(shot, masks=())], run.experiment, masks)[
            shot.key
        ]
        assert found.png != plain.png
    page = render_page(replace(inputs, pictures=shown), ())
    assert "See whether the masks follow the image" in page and "Yellow lines: Cells" in page


def test_the_run_writes_the_pictures_into_its_page(run):
    page = (run.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert page.count('<img src="data:image/png;base64,') >= 2
    assert "Not shown" not in page


def test_a_region_is_tinted_outside_and_objects_are_outlined():
    plane = np.full((8, 8), 100, np.uint16)
    plane[0, 0], plane[7, 7] = 0, 200
    labels = np.zeros((8, 8), np.uint16)
    labels[2:6, 2:6] = 1
    region = Shot("k", "a", ("c",), masks=(("Tissue", "m", True),))
    objects = replace(region, masks=(("Cells", "m", False),))
    seen = {}
    for shot in (region, objects):
        calls = []
        real, pictures.png_bytes = pictures.png_bytes, lambda p, keep=calls: keep.append(p) or b""
        try:
            pictures._drawn(shot, [plane], [labels], (0.0, 200.0))
        finally:
            pictures.png_bytes = real
        seen[shot.masks[0][0]] = calls[0]
    grey = seen["Tissue"][2:6, 2:6]
    assert (grey[..., 0] == grey[..., 2]).all()  # inside: untouched grey
    assert (seen["Tissue"][0:2, :, 2] > seen["Tissue"][0:2, :, 0]).all()  # outside: blue
    assert tuple(seen["Cells"][2, 2]) == pictures.OUTLINES[0]


@pytest.mark.parametrize("which", ["image", "mask"])
def test_a_changed_image_or_mask_is_not_shown(run, inputs, which):
    shots, masks = shots_of(run, inputs)
    shot = next(s for s in shots if s.masks)
    path = run.experiment / shot.path if which == "image" else run.masks / shot.masks[0][1]
    before = path.stat()
    try:
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
        shown = pictures.read_pictures(inputs, [shot], run.experiment, masks)[shot.key]
    finally:
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert shown.png is None and "changed since" in shown.reason
    page = render_page(replace(inputs, pictures={shot.key: shown}), ())
    assert f"Not shown: {shown.reason}." in page


def test_a_content_change_during_the_read_gives_no_picture(run, inputs, monkeypatch):
    shots, masks = shots_of(run, inputs)
    shot = shots[0]
    recorded = next(f for f in inputs.manifest.files if f.relative_path == shot.path)
    digests = iter([recorded.content_sha256, "0" * 64])
    monkeypatch.setattr(pictures, "current_content", lambda path, memo=None: next(digests))
    shown = pictures.read_pictures(inputs, [shot], run.experiment, masks, verify=True)[shot.key]
    assert shown.png is None and shown.reason == "its content changed while it was read"


def test_an_unreadable_image_is_said_without_its_absolute_path(run, inputs, monkeypatch):
    shots, masks = shots_of(run, inputs)

    def fail(path, *args, **kwargs):
        raise OSError(f"cannot read {path}")

    monkeypatch.setattr(pictures, "plane_layout", fail)
    roots = (str(run.experiment),)
    shown = pictures.read_pictures(inputs, shots[:1], run.experiment, masks, roots)[shots[0].key]
    assert shown.png is None and shown.reason.startswith("not readable: cannot read")
    assert str(run.experiment) not in shown.reason


def test_pictures_stay_within_their_limits_and_use_the_recorded_memory_limit(
    run, inputs, monkeypatch
):
    shots, masks = shots_of(run, inputs)
    many = [replace(s, key=f"{s.key}-{i}") for i in range(60) for s in shots]
    seen = []
    real = pictures.read_window

    def spy(*args, **kwargs):
        seen.append(kwargs["memory_limit"])
        return real(*args, **kwargs)

    monkeypatch.setattr(pictures, "read_window", spy)
    shown = pictures.read_pictures(inputs, many, run.experiment, masks)
    made = [p for p in shown.values() if p.png is not None]
    assert sum(len(p.shot.channels) + len(p.shot.masks) for p in made) <= pictures.MAX_READS
    assert sum(len(p.png) for p in made) <= pictures.MAX_TOTAL_PNG
    assert all(p.reason == pictures.LEFT_OUT for p in shown.values() if p.png is None)
    assert list(shown) == [s.key for s in many]
    assert seen and set(seen) == {inputs.manifest.settings.memory_limit}


def test_the_plan_is_bounded(inputs):
    values = {f"c{i:02d}": {"day1": [*SPREAD, (100, 9000 + i)]} for i in range(30)}
    files = tuple(
        replace(inputs.manifest.files[0], relative_path=f"c{i:02d}/day1/00.tif",
                labels=(f"c{i:02d}", "day1", "single"))
        for i in range(30)
    )  # fmt: skip
    found = with_findings(inputs, intensity(values))
    found = replace(found, manifest=replace(inputs.manifest, files=files))
    shots = plan(found)
    assert sum(s.key.startswith("field") for s in shots) == FIELDS
    assert sum(s.key.startswith("image") for s in shots) == 2 * PAIRS
    assert len({s.key for s in shots}) == len(shots)
    page = render_page(replace(found, pictures={s.key: Picture(s, reason="r") for s in shots}), ())
    assert f"Look at {PAIRS} images first, of 30 that stand out" in page
