"""What two readers found misleading on the report page (24 December 2026).

What these tests hold: the steps on uneven light and on a shadow are those of its cause; a fold
says what it leaves in; Z-stacks say that their brightness was not compared; outlines say on how
many images they were judged; time points are no repeats; the one line of the first card holds the
problems of the cards below it; and what cannot differ between conditions is not listed as if it
could.
"""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from morphobricks_preprocessing import report_page_svg as svg
from morphobricks_preprocessing.description_rules import SINGLE
from morphobricks_preprocessing.illumination_text import what_to_do
from morphobricks_preprocessing.manifest_volume import VOLUME
from morphobricks_preprocessing.report_findings import findings_of
from morphobricks_preprocessing.report_kit import esc
from morphobricks_preprocessing.report_page import _checked_card, _overviews, _sections
from morphobricks_preprocessing.report_page_actions import actions, todo_card
from morphobricks_preprocessing.report_page_design import (
    NOT_DESCRIBED,
    PAIR,
    TIME_POINTS,
    comparison_text,
    short_comparison,
    shown_repeats,
)
from morphobricks_preprocessing.report_page_findings import flagged_measures, shared_shifts
from morphobricks_preprocessing.report_page_front import quality_gap
from morphobricks_preprocessing.report_page_imaging import in_text, setting_facts, unmeasured
from morphobricks_preprocessing.report_page_masks import astray_card
from morphobricks_preprocessing.report_page_model import Action
from morphobricks_preprocessing.report_page_outlines import (
    _usable,
    missing_table,
    not_compared,
    outlined,
    row_marks,
)
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_pooled import conditions_overview
from morphobricks_preprocessing.report_page_repeats import OFFSET, measures_note
from morphobricks_preprocessing.report_page_sections import data_section
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_summary import experiment_card
from morphobricks_preprocessing.report_page_volume_pictures import timeless
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import DIM_DAY, SPREAD, card, intensity, with_findings
from test_report_page_design import _design
from test_report_page_outlines import experiment


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(
        tmp_path_factory.mktemp("readers"),
        axes="CYX",
        shape=(2, 64, 64),
        mask_types=("Cells", "Nuclei"),
    )
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def with_files(inputs, **change):
    files = tuple(replace(f, **change) for f in inputs.manifest.files)
    return replace(inputs, manifest=replace(inputs.manifest, files=files))


def found_line(page, cards=None):
    """The line of the first card that says what was found."""
    markup = experiment_card(page, actions(page, ()) if cards is None else cards)
    return markup.split("What was found:</strong>")[1].split("</p>")[0]


# Uneven light -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("uneven", "shadow"), [(True, False), (False, True), (True, True)], ids=["dark", "dirt", "both"]
)
def test_cleaning_is_for_a_shadow_and_the_alignment_for_dark_corners(uneven, shadow):
    data = {"groups": [{"status": "assessed", "uneven": uneven, "shadow": shadow}]}
    steps = " ".join(what_to_do("", data))
    assert ("clean the light path" in steps) is shadow
    assert ("field stop" in steps) is uneven
    assert "flat-field correction" in steps and "positions" not in steps
    assert (
        "If it is the light, correct it before you measure" in steps
    )  # never without that condition
    assert "If it is the sample, do not correct it." in steps


# Folds --------------------------------------------------------------------------------------


def test_a_fold_says_that_the_offset_makes_it_smaller_where_it_stands(inputs):
    found = with_findings(inputs, intensity(DIM_DAY))
    assert OFFSET in card(found, "DNA:").found and "3-fold" in card(found, "DNA:").found
    assert esc(OFFSET) in svg.fold_map(inputs, found.findings.intensity)
    other = intensity({"A": DIM_DAY["A"], "B": {"day1": [(100, 900)], "day2": [(100, 900)]}})
    assert OFFSET in card(with_findings(inputs, other), "Repeats differ").found
    assert OFFSET in measures_note(other)
    tissue = replace(other, tissue=True)  # bright glass: a camera offset is not the matter
    assert OFFSET not in measures_note(tissue)
    assert esc(OFFSET) not in svg.fold_map(inputs, tissue)


def test_the_legend_names_the_line_of_the_mean_only_where_one_is_drawn(inputs):
    def strip(images):
        days = {"day1": images, "day2": [(3 * a, 3 * b) for a, b in images]}
        found = intensity({"A": days, "B": days})
        page = with_findings(inputs, found)
        (shift, *_) = shared_shifts(page, found)
        return svg.repeat_strip(page, found, shift)

    two, three = strip([(100, 900)] * 2), strip([(100, 900)] * 3)
    assert 'class="mean"' not in two and "Lines: the mean" not in two
    assert 'class="mean"' in three and "Lines: the mean" in three


# Kept Z-stacks ------------------------------------------------------------------------------


def test_kept_stacks_say_that_their_brightness_was_not_compared(inputs):
    kept = with_files(inputs, image_kind=VOLUME)
    kept = replace(kept, findings=replace(kept.findings, intensity=None))
    said = " ".join(setting_facts(kept))
    assert "Brightness and background were not compared" in said
    assert "Make a maximum projection" in quality_gap(kept)
    assert "brightness not compared between the conditions" in found_line(kept)
    issue = {"code": "x", "severity": "warning", "message": "M.", "paths": [], "action": "A."}
    kept = replace(kept, run_report={"issues": [issue]})
    assert "nothing else was found" not in data_section(kept).headline
    assert unmeasured(inputs) == ""
    one = tuple(replace(f, labels=("a", *f.labels[1:])) for f in kept.manifest.files)
    assert unmeasured(replace(kept, manifest=replace(kept.manifest, files=one))) == ""


@pytest.mark.parametrize(
    ("stacks", "said"),
    [
        (1, "1 of 5 images is a Z-stack and was left out when brightness and background were"),
        (2, "2 of 5 images are Z-stacks and were left out when brightness and background were"),
    ],
)
def test_stacks_beside_plane_images_are_said_to_be_left_out(inputs, stacks, said):
    first = inputs.manifest.files[0]
    kinds = [VOLUME] * stacks + [first.image_kind] * (5 - stacks)
    files = tuple(
        replace(first, relative_path=f"{c}/r/{i}.tif", labels=(c, "r", "s"), image_kind=kind)
        for i, (c, kind) in enumerate(zip("abaab", kinds, strict=True))
    )
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert unmeasured(page).startswith(said) and "not compared between" not in unmeasured(page)
    line = found_line(page, [])
    assert "brightness of the Z-stacks not compared" in line
    assert "brightness not compared between" not in line


def test_a_stack_with_one_time_point_is_not_called_the_first():
    label = "Slice 3 of 5, first time point, channel DNA: the middle slice."
    assert timeless(label) == "Slice 3 of 5, channel DNA: the middle slice."
    projected = "Maximum over Z of 5 slices at the first time point, channel DNA."
    assert timeless(projected) == "Maximum over Z of 5 slices, channel DNA."


# Outlines judged on few images ----------------------------------------------------------------


def faint(page, unclear):
    """``page`` where the stain is not clear in the first images of some conditions."""
    rows = []
    for r in page.qc_rows:
        condition, _, name = r.relative_path.split("/")
        few = int(name[:2]) < unclear.get(condition, 0)
        rows.append(replace(r, qc=replace(r.qc, otsu_separation=0.5)) if few else r)
    return replace(page, qc_rows=tuple(rows))


def test_no_warning_says_on_how_many_images_it_rests(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5, "dmso": 1.1, "full": 1.1}, each=20)
    page = faint(page, {"ctrl": 15, "dmso": 18})
    marks = row_marks(page, ["Cells"])
    assert marks["ctrl"] == "no warning, but Cells judged in 5 of 20 images"
    assert marks["dmso"] == "missing outlines not checked: Cells (2 of 20 images can be used)"
    assert marks["full"] == "no warning"
    table = missing_table(page, outlined(page, ["Cells"]))
    assert "1.1 (5 of 20 images)" in table and "not compared (2 of 20 images)" in table
    assert "Cells in dmso (2 of 20 images)" in not_compared(page, ["Cells"])
    (found,) = outlined(page, ["Cells"])
    other = replace(found, mask="Nuclei", images={"dmso": 20})
    assert _usable([found, other], "dmso") == "Cells: 2 of 20 images, Nuclei: 20 images"


def test_the_two_cards_on_missed_cells_ask_for_the_same(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 1.1})
    first, *others = page.follows.found
    seen = {c: replace(s, value=0.0, outside=s.inside) for c, s in first.channels.items()}
    page = replace(
        page, follows=replace(page.follows, found=(replace(first, channels=seen), *others))
    )
    (found,) = astray_card(page, [])
    assert not any("count no cells" in step for step in found.steps)
    assert any("correct the segmentation before you count" in step for step in found.steps)


# Time points and repeats ----------------------------------------------------------------------


def test_time_points_are_said_to_be_no_repeats_wherever_images_are_compared(inputs):
    assert TIME_POINTS not in comparison_text(inputs)
    assert TIME_POINTS in comparison_text(with_files(inputs, t_count=5))
    assert TIME_POINTS in comparison_text(replace(with_files(inputs, t_count=5), description=None))
    files = tuple(
        replace(f, relative_path=f"{f.labels[0]}/r/E{i}_t{t}.tif")
        for i, f in enumerate(inputs.manifest.files)
        for t in (1, 2, 3)
    )
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert TIME_POINTS in comparison_text(page)


def test_one_image_nobody_described_has_no_number_of_repeats(inputs):
    page = _design(inputs, {"r": {"A": SINGLE, "B": SINGLE}})  # one image in each
    assert set(shown_repeats(page).values()) == {NOT_DESCRIBED}
    assert "biological repeats not described" in data_section(page).headline


def test_the_table_of_warnings_gives_the_same_advice_on_pairing_as_the_card(inputs):
    issue = {"code": "repeat_missing_conditions", "severity": "warning", "message": "M.",
             "paths": [], "action": "Pair the folders."}  # fmt: skip
    page = replace(inputs, run_report={"issues": [issue]})
    body = data_section(page).body
    assert PAIR.replace("'", "&#x27;") in body and "M. Pair the folders." not in body


# In short ----------------------------------------------------------------------------------


def test_the_first_card_holds_what_the_cards_say_and_points_to_them(inputs):
    page = with_findings(inputs, intensity(DIM_DAY))
    line = found_line(page)
    assert "day2 is the dimmest repeat in DNA" in line
    top = experiment_card(page, actions(page, ()))
    answer = (
        f"In short: {short_comparison(page)}; {len(actions(page, ()))} things to look at before"
    )
    assert answer in top and top.index("In short:") < top.index("<ul>") < top.index(
        "What was found"
    )
    said = Action("check", "Long title", "", (), short="30 % of the Cells have no Nuclei inside")
    line = found_line(inputs, [said])
    assert "30 % of the Cells have no Nuclei inside" in line
    assert "1 thing to look at before" in experiment_card(inputs, [said])
    assert "no check flagged anything" in experiment_card(inputs, [])


def test_the_first_card_names_a_size_only_when_it_is_a_setting(inputs):
    first = inputs.manifest.files[0]

    def line(**sides):
        files = tuple(
            replace(first, relative_path=f"{c}/r/{i}.tif", labels=(c, "r", "s"), shape=(2, n, n))
            for c, sizes in sides.items()
            for i, n in enumerate(sizes)
        )
        page = replace(inputs, manifest=replace(inputs.manifest, files=files))
        line = found_line(page, [])  # and the list of facts above it names the same settings
        assert ("Image size: " in " ".join(setting_facts(page))) is ("image size" in line)
        return line

    assert "image size differs between the conditions" in line(a=(64, 64), b=(32, 32))
    assert "image size" not in line(a=(64, 60), b=(32, 30))  # cores or crops, each its own
    assert "image size" not in line(a=(64,), b=(32,))  # one slide each
    assert in_text("Z step") == "Z step" and in_text("Image size") == "image size"


def test_what_was_not_checked_is_not_counted_among_the_things_to_look_at():
    card = todo_card([Action("check", "One", "", ())], gap="Quality not checked.")
    assert "Before you analyse: 1 thing to look at, and what was not checked</h2>" in card
    assert card.index("One") < card.index("Quality not checked.")


def test_what_is_alike_in_every_image_cannot_look_like_a_difference(inputs):
    def listed(page):
        cards = actions(page, ())
        card = _checked_card(page, [], cards, findings_of(page, cards))
        return card.split("Before you compare")[1]

    page = with_files(inputs, pixel_sizes=())
    assert any(a.title.startswith("Give the pixel size") for a in actions(page, ()))
    assert "Give the pixel size" not in listed(page)
    first, *others = page.manifest.files
    uneven = (replace(first, shape=(2, 32, 32)), *others)
    page = replace(page, manifest=replace(page.manifest, files=uneven))
    assert "Give the pixel size" in listed(page)  # some may show a larger area
    issue = {"code": "axes_not_named", "severity": "warning", "message": "M.", "paths": []}
    page = replace(inputs, run_report={"issues": [{**issue, "action": "A."}]})
    assert "The files do not name their axes" in [a.title for a in actions(page, ())]
    assert "Axes not named" not in listed(page)


# The map and the medians ------------------------------------------------------------------------


def test_the_map_shows_the_measure_that_raised_the_flag(inputs):
    found = intensity({"A": {"day1": [*SPREAD, (105, 9000)]}})
    assert flagged_measures(found, shared_shifts(inputs, found)) == {"DNA": "p_high"}
    page = with_findings(inputs, found)
    maps = {o.key: o.card for o in _overviews(page, _sections(page, (), Figures([], 0, [])), ())}
    assert "DNA: brightest pixels of each image" in maps["image-map"]
    saved = re.search(r'data-csv="([^"]*)"', maps["image-map"])[1].splitlines()
    assert saved[0].endswith("DNA brightest pixels,divided by the middle of its condition,framed")
    assert len(saved) == 1 + len(SPREAD) + 1 and saved[-1].endswith(",yes")
    assert saved[-1].split(",")[3] == "9000" and float(saved[-1].split(",")[4]) > 1
    calm = intensity({"A": {"day1": SPREAD}})
    assert flagged_measures(calm, []) == {}


def test_the_median_with_the_glass_and_the_one_without_are_named(inputs):
    assert "with the glass" not in conditions_overview(inputs, Figures([], 1000, []))
    found = replace(inputs.findings.intensity, tissue=True)
    page = replace(inputs, findings=replace(inputs.findings, intensity=found))
    markup = conditions_overview(page, Figures([], 1000, []))
    assert "lowest median, with the glass" in markup
    assert "The bare glass is included here" in markup
