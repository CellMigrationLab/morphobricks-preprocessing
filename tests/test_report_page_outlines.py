"""What the report page says of outlines that may be missing or wrong (design section 3b).

What these tests hold: many cells without an outline are said where the stain covers much more
than the outlines, in some conditions only; outlines without a partner have a card from the
display limit on; time points without an outline are listed; and an image of which one mask
matches nothing has all its masks in doubt, in the pictures and in the table.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.manifest_volume import VOLUME
from morphobricks_preprocessing.mask_follow import Follows, ImageFollow, Separation
from morphobricks_preprocessing.mask_scan import MaskReport, MaskTypeSummary, PairRelation
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_card import answer_lines
from morphobricks_preprocessing.report_page_mask_shots import (
    DOUBTED,
    IN_DOUBT,
    NONE_FOLLOWED,
    edge_window,
    in_doubt,
    mask_shots,
)
from morphobricks_preprocessing.report_page_masks import astray_card, masks_part
from morphobricks_preprocessing.report_page_model import Picture
from morphobricks_preprocessing.report_page_objects import objects_card
from morphobricks_preprocessing.report_page_outlines import (
    Missing,
    alone_card,
    empty_times_card,
    missing_outlines,
    missing_text,
    missing_title,
    spans,
    uncovered_line,
)
from morphobricks_preprocessing.report_page_sections import is_note
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.whole_objects import (
    ImageObjects,
    ImagePartners,
    PlaneObjects,
    image_partners,
)
from report_page_fixtures import intensity, render_page, row_of, with_findings

EACH = 6
OUTLINES = ">outlines</th>"
COMPARE = (
    "You can compare Cells, Nuclei with each other (exploratory). An image with few of them "
    "then adds little to the result. To say that a difference is reproducible, compare at least 3 "
    "biological repeats."
)


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(
        tmp_path_factory.mktemp("outlines"),
        axes="CYX",
        shape=(2, 64, 64),
        mask_types=("Cells", "Nuclei"),
    )
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def experiment(inputs, bright, *, value=0.9, each=EACH, objects=20, clear=0.8):
    """Conditions of ``each`` images; the stain covers ``bright`` times the outlined area."""
    base, state = inputs.manifest.files[0], inputs.masks.files[0]
    channel = base.channel_ids[0]
    row = next(r for r in inputs.qc_rows if r.identity[-1] == channel)
    paths = {c: [f"{c}/day1/{i:02d}.tif" for i in range(each)] for c in bright}
    files, rows, follows = [], [], []
    for c, ratio in bright.items():
        for path in paths[c]:
            own = {"labels": (c, "day1", "single"), "content_sha256": path}  # no copies of base
            files.append(replace(base, relative_path=path, **own))
            identity = tuple(path if v == row.relative_path else v for v in row.identity)
            qc = replace(row.qc, foreground_fraction=0.1 * ratio, otsu_separation=clear)
            rows.append(replace(row, identity=identity, qc=qc))
            seen = {channel: Separation(value, 900.0, 100.0)}
            follows += [ImageFollow(m, path, seen, 0.1) for m in ("Cells", "Nuclei")]
    every = [p for found in paths.values() for p in found]
    declared = tuple((m, m, "instances") for m in ("Cells", "Nuclei"))
    found = [ImageObjects(p, m, (PlaneObjects(objects, 0),)) for p in every for m, *_ in declared]
    values = {c: {"day1": [(100 + i, 900 + i) for i in range(each)]} for c in bright}
    masks = replace(
        inputs.masks,
        declared=declared,
        files=tuple(replace(state, mask_id=m, path=f"{m}/{p}", image=p)
                    for p in every for m, *_ in declared),
        relationships=MaskReport(images=len(every), objects=tuple(found)),
    )  # fmt: skip
    return replace(
        with_findings(inputs, intensity(values, base.channel_ids)),
        manifest=replace(inputs.manifest, files=tuple(files)),
        qc_rows=tuple(rows),
        follows=Follows(tuple(follows), len(every), len(every)),
        masks=masks,
    )


def test_the_answer_stays_short_with_sixty_conditions(inputs):
    few = experiment(inputs, {f"BRD-K{i:08d}-001-02-5": 1.1 for i in range(60)}, each=2)
    row = row_of(few, "objects")
    said = " ".join(answer_lines(row))
    assert "and 57 more" in said or "every condition" in said
    assert len(said) < 560, said
    assert (
        "An image can be used when" not in said and "An image can be used when" in row.part.details
    )


def table_of(page):
    """What the section on the outlines says of itself: its answer, figure and details."""
    part = row_of(page, "objects").part
    return " ".join(part.answer) + part.figure + part.legend + part.details


# Many cells may have no outline -------------------------------------------------------------------


def test_cells_that_may_have_no_outline_are_said_first_and_in_the_table(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5, "other": 1.3})
    (card,) = objects_card(page)
    assert not is_note(card)
    assert card.title == "Many Cells and Nuclei may have no outline in drug"
    assert "too low in drug" in card.found and "come from the segmentation" in card.found
    assert "<td>drug</td>" in card.body and "2.5 (6 images)" in card.body
    assert row_of(page, "objects").warned[0][1].title == card.title
    first = table_of(page)
    row = next(r for r in first.split("<tr>") if r.startswith("<td>drug</td>"))
    assert "may have no outline" in row
    assert "may have no outline" not in next(
        r for r in first.split("<tr>") if r.startswith("<td>ctrl</td>")
    )


def test_each_condition_says_no_warning_or_not_checked_with_the_limit(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5, "faint": 2.5, "near": 1.4})
    rows = tuple(
        replace(r, qc=replace(r.qc, otsu_separation=0.5)) if "faint" in r.relative_path else r
        for r in page.qc_rows
    )
    page = replace(page, qc_rows=rows)
    first, (card,) = table_of(page), objects_card(page)

    def last(markup, condition):
        row = next(r for r in markup.split("<tr>") if r.startswith(f"<td>{condition}</td>"))
        return row.split("</tr>")[0].rsplit("<td", 1)[-1].split(">", 1)[-1].split("<")[0]

    assert last(first, "ctrl") == last(first, "near") == "no warning"
    assert last(first, "faint") == (
        "missing outlines not checked: Cells (0 of 6 images can be used), Nuclei (0 of 6 images "
        "can be used)"
    )
    assert "<td>-</td>" not in first and "The limit is 1.7" in first
    results = [last(card.body, c) for c in ("ctrl", "drug", "faint", "near")]
    assert results == ["no warning", "please check", "not checked", "no warning"]
    assert (
        "at least 1.5 times that of the lowest condition" in card.body
        and "films, Z-stacks" in card.body
    )
    follows = tuple(
        replace(f, covered=0.01) if f.mask_id == "Nuclei" else f for f in page.follows.found
    )  # as nucleoli on a nuclear stain: they cover it nowhere, so nothing says what is usual
    small = replace(page, follows=replace(page.follows, found=follows))
    (card,) = objects_card(small)
    assert "Nuclei, on" not in card.body and "in no condition: Nuclei." in card.body
    assert last(table_of(small), "ctrl") == "no warning"
    assert "cannot be checked in any condition for Nuclei." in table_of(small)
    assert any("higher than the others'" in step for step in card.steps)
    (border,) = [step for step in card.steps if "image border" in step]
    assert "every cell has its outline" not in border  # cells left out there have none


def test_no_warning_on_outlines_is_not_read_as_no_warning_at_all(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5, "hazy": 1.1})
    found = page.findings.intensity
    dark = {"ctrl": 100.0, "drug": 100.0, "hazy": 400.0}
    levels = [replace(s, p_low=(dark[s.condition],) * len(s.channels)) for s in found.summaries]
    page = with_findings(page, replace(found, summaries=tuple(levels)))
    assert any("background" in a.title and "in hazy" in a.found for a in actions(page))
    first = table_of(page)
    assert OUTLINES in first and ">please check</th>" not in first
    row = next(r for r in first.split("<tr>") if r.startswith("<td>hazy</td>"))
    assert ">no warning</td>" in row
    assert "about the outlines only" in first and "such as its background" in first


@pytest.mark.parametrize(
    "changed",
    [
        {"bright": {"ctrl": 1.1, "drug": 1.4}},  # under the limit
        {"bright": {"ctrl": 2.0, "drug": 4.0}},  # nowhere do the outlines cover the stain
        {"bright": {"ctrl": 1.1, "drug": 2.5}, "each": 4},  # too few images to compare
        {"bright": {"ctrl": 1.1, "drug": 2.5}, "value": 0.5},  # does not follow the stain
        {"bright": {"ctrl": 1.1, "drug": 2.5}, "value": -0.9},  # dimmer inside
    ],
)
def test_nothing_is_said_of_missing_outlines_without_the_evidence(inputs, changed):
    page = experiment(inputs, **changed)
    assert missing_outlines(page, ["Cells", "Nuclei"]) == []
    assert objects_card(page) == [] and OUTLINES not in table_of(page)


def test_the_users_limits_decide_what_is_clear_and_what_is_not_outlined(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 1.7}, clear=0.6)
    assert missing_outlines(page, ["Cells"]) == []
    clear = replace(page, limits=ReportLimits(clear_stain_limit=0.5))
    assert [m.conditions for m in missing_outlines(clear, ["Cells"])] == [("drug",)]
    assert "at least 1.5 times the outlined area, and this ratio" in render_page(clear, ())
    assert "does not stand out clearly from the background" in " ".join(
        render_page(clear, ()).split()
    )
    higher = replace(page, limits=replace(clear.limits, outlined_area_fold_limit=1.8))
    assert missing_outlines(higher, ["Cells"]) == []
    lower = replace(page, limits=replace(clear.limits, outlined_area_fold_limit=1.4))
    assert "this ratio is at least 1.4 times that of" in render_page(lower, ())


@pytest.mark.parametrize("clear", [0.45, 0.62, None])
def test_a_faint_image_whose_threshold_splits_the_noise_is_not_compared(inputs, clear):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 45})
    assert missing_outlines(page, ["Cells"])
    rows = tuple(
        replace(r, qc=replace(r.qc, otsu_separation=clear)) if "drug" in r.relative_path else r
        for r in page.qc_rows
    )
    page = replace(page, qc_rows=rows)
    assert missing_outlines(page, ["Cells"]) == []
    said = "Cells, Nuclei in drug (0 of 6 images)"
    assert said in render_page(page, ())


def test_a_movie_a_stack_and_a_colour_image_are_not_compared(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5})
    assert missing_outlines(page, ["Cells"])
    for change in ({"t_count": 3, "plane_count": 3}, {"image_kind": VOLUME}):
        files = tuple(replace(f, **change) for f in page.manifest.files)
        other = replace(page, manifest=replace(page.manifest, files=files))
        assert missing_outlines(other, ["Cells"]) == []
    colour = replace(page, manifest=replace(page.manifest, image_type=RGB))
    assert missing_outlines(colour, ["Cells"]) == []


def test_the_images_with_few_outlines_stay_on_the_card(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5})
    report = page.masks.relationships
    few = tuple(
        replace(o, planes=(PlaneObjects(3, 0),)) if o.image == "drug/day1/00.tif" else o
        for o in report.objects
    )
    page = replace(page, masks=replace(page.masks, relationships=replace(report, objects=few)))
    (card,) = objects_card(page)
    assert not is_note(card) and "drug/day1/00.tif" in card.body
    assert card.steps[-1] == COMPARE
    calm = replace(page, qc_rows=())
    (card,) = objects_card(calm)
    assert is_note(card) and card.steps[-1] == COMPARE


LARGER = "the bright area is much larger (at least 1.5 times) than the outlines of "


def test_outlines_smaller_than_the_stain_in_every_condition_are_one_plain_line(inputs):
    page = experiment(inputs, {"ctrl": 1.6, "drug": 4.0})
    first = table_of(page)
    assert first.count(f"In every condition, {LARGER}") == 1
    assert "This can be normal" in first and "missed everywhere: a few images show which." in first
    assert objects_card(page) == [] and OUTLINES not in first  # a fact, no warning
    calm = experiment(inputs, {"ctrl": 1.4, "drug": 1.4})
    assert [a.title for a in actions(page)] == [a.title for a in actions(calm)]
    only = experiment(inputs, {"ctrl": 2.0})
    assert uncovered_line(only, ["Cells"]).startswith(f"In this run, {LARGER}Cells. ")


@pytest.mark.parametrize(
    "changed",
    [
        {"bright": {"ctrl": 1.4, "drug": 4.0}},  # covered in one condition: the card says it
        {"bright": {"ctrl": 1.1, "drug": 1.4}},  # under the limit
        {"bright": {"ctrl": 2.0, "drug": 4.0}, "each": 4},  # too few images to compare
        {"bright": {"ctrl": 2.0, "drug": 4.0}, "value": 0.5},  # does not follow the stain
        {"bright": {"ctrl": 2.0, "drug": 4.0}, "clear": 0.5},  # no clear stain
    ],
)
def test_no_line_on_smaller_outlines_without_the_evidence(inputs, changed):
    page = experiment(inputs, **changed)
    assert uncovered_line(page, ["Cells", "Nuclei"]) == "" and LARGER not in table_of(page)


def test_the_line_on_smaller_outlines_says_when_a_condition_could_not_be_checked(inputs):
    page = experiment(inputs, {"ctrl": 2.0, "faint": 4.0})
    rows = tuple(
        replace(r, qc=replace(r.qc, otsu_separation=0.5)) if "faint" in r.relative_path else r
        for r in page.qc_rows
    )
    line = uncovered_line(replace(page, qc_rows=rows), ["Cells"])
    assert line.startswith(f"In every condition that could be checked, {LARGER}Cells. ")


# One wrong mask puts all masks of the image in doubt ---------------------------------------------


def test_all_masks_of_an_image_are_in_doubt_when_one_matches_nothing(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 1.1})
    weak = {"Nuclei": 0.05, "Cells": 0.4}  # matches nothing; does not clearly follow
    bad = "ctrl/day1/00.tif"  # the first example without a doubt
    follows = tuple(
        replace(f, channels={c: replace(s, value=weak[f.mask_id]) for c, s in f.channels.items()})
        if f.path == bad
        else f
        for f in page.follows.found
    )
    assert mask_shots(page, set())[0].shot.path == bad
    page = replace(page, follows=replace(page.follows, found=follows))
    shots = mask_shots(page, set())
    assert [(m.mask_id, m.why) for m in shots if m.shot.path == bad] == [
        ("Nuclei", NONE_FOLLOWED),
        ("Cells", DOUBTED),
    ]
    assert shots[0].why in IN_DOUBT and shots[1].why in IN_DOUBT
    page = replace(page, pictures={m.shot.key: Picture(m.shot, png=b"x") for m in shots})
    (card,) = astray_card(page)
    assert "Look also at Cells there: they do not clearly match their channel either." in card.found
    assert "look: another mask of this image does not match it" in masks_part(page).figure
    part = masks_part(page)
    assert (part.figure + part.details).count("<img") == len(shots)
    first = table_of(page)
    row = next(r for r in first.split("<tr>") if r.startswith("<td>ctrl</td>"))
    assert "the outlines of Cells, Nuclei may be wrong in 1 image" in row


def test_a_mask_that_follows_its_channel_is_not_in_doubt(inputs):
    page = experiment(inputs, {"wild type": 1.1, "knock-out": 1.1})
    follows = tuple(
        replace(f, channels={c: replace(s, value=0.05) for c, s in f.channels.items()})
        if f.mask_id == "Cells" and f.path.startswith("knock-out")
        else f
        for f in page.follows.found
    )
    page = replace(page, follows=replace(page.follows, found=follows))
    assert {mask for mask, _ in in_doubt(page)} == {"Cells"}
    shots = mask_shots(page, set())
    shown = {(m.condition, m.why) for m in shots if m.mask_id == "Nuclei"}
    assert ("knock-out", DOUBTED) not in shown and any(c == "knock-out" for c, _ in shown)
    assert "Look also at" not in astray_card(page)[0].found
    assert "the outlines of Cells may be wrong in 6 images" in table_of(page)


def test_each_mask_is_named_with_its_own_conditions(inputs):
    cells = Missing("cells", "AGP", {}, ("b",))
    nuclei = Missing("nuclei", "DNA", {}, ("a", "b"))
    assert missing_title(inputs, [cells, nuclei]) == (
        "Many cells may have no outline in b, and many nuclei in a, b"
    )


# Outlines without a partner ----------------------------------------------------------------------


def pairs(page, alone, *, one=100, several=0, relation="inside"):
    """The inputs with, by condition, ``alone`` of 10 cells of each image without a nucleus."""
    evidence = {
        "parents": 10 * len(page.manifest.files),
        "parents_with_0_children": 0,
        "parents_with_1_child": one,
        "parents_with_2_children": several,
        "parents_with_3_or_more_children": 0,
    }
    partners = tuple(
        ImagePartners(f.relative_path, "Nuclei", "Cells", 10, alone[f.labels[0]][i % EACH])
        for i, f in enumerate(page.manifest.files)
    )
    relation = PairRelation("Nuclei", "Cells", relation, True, evidence)
    types = {n: MaskTypeSummary(n, "instances", EACH, EACH, 1.0) for n in ("Nuclei", "Cells")}
    report = page.masks.relationships
    report = replace(report, types=types, pairs=(relation,), partners=partners)
    return replace(page, masks=replace(page.masks, relationships=report))


@pytest.mark.parametrize(("cells", "said"), [((), True), (("drug",), False), (("other",), True)])
def test_the_partner_of_missed_objects_may_be_missing_too(inputs, cells, said):
    page = pairs(
        experiment(inputs, {"ctrl": 1.1, "drug": 2.5}), {"ctrl": [0] * EACH, "drug": [0] * EACH}
    )
    found = [Missing("Nuclei", "DNA", {}, ("drug",))]
    found += [Missing("Cells", "AGP", {}, cells)] if cells else []
    sentence = "Where Nuclei have no outline, Cells may have none either, also without a warning"
    assert (sentence in missing_text(page, found)) is said


def test_masks_that_do_not_belong_together_are_not_said_to_be_missing_too(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5})
    page = pairs(page, {"ctrl": [0] * EACH, "drug": [0] * EACH}, relation="partial overlap")
    found = [Missing("Nuclei", "DNA", {}, ("drug",))]
    assert "may have none either" not in missing_text(page, found)


def test_many_cells_without_a_nucleus_have_a_card_with_the_worst_images(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 1.1})
    page = pairs(page, {"ctrl": [0] * EACH, "drug": [1, 5, 2, 0, 3, 1]})
    (card,) = alone_card(page)
    assert not is_note(card)
    assert card.title == "12 of 120 Cells have no Nuclei inside (10 %)"
    assert "drug 20 %" in card.found and "ctrl 0 %" in card.found
    linked = {("Nuclei", "drug"), ("drug/day1/01.tif", "Cells"), ("drug/day1/01.tif", "Nuclei")}
    assert linked < set(card.about.pairs) and ("Nuclei", "ctrl") not in card.about.pairs
    rows = [r for r in card.body.split("<tr>") if r.startswith("<td>drug/")]
    assert rows[0].startswith("<td>drug/day1/01.tif</td>") and len(rows) == 5
    assert "outside the slice or outside the image" in card.steps[-1]
    assert card.title in [a.title for a in actions(page)]


def test_few_outlines_without_a_partner_or_a_partner_that_is_not_expected_have_none(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 1.1})
    assert page.limits.unmatched_outlines_limit == 0.2
    few = pairs(page, {"ctrl": [0] * EACH, "drug": [1, 5, 2, 0, 2, 1]})
    assert alone_card(few) == []
    (card,) = alone_card(replace(few, limits=ReportLimits(unmatched_outlines_limit=0.15)))
    assert card.about.conditions == ("drug",)
    assert "Shown from 15 % of the outlines of a condition" in card.body
    many = {"ctrl": [5] * EACH, "drug": [5] * EACH}
    assert alone_card(pairs(page, many))
    assert alone_card(pairs(page, many, one=10, several=50)) == []  # as nucleoli in nuclei
    assert alone_card(pairs(page, many, relation="none")) == []


def test_the_outlines_without_a_partner_are_added_over_the_planes():
    planes = [{("Nuclei", "Cells"): {"parents": n, "parents_with_0_children": a}}
              for n, a in ((10, 2), (8, 1))]  # fmt: skip
    assert image_partners("a.tif", planes) == [ImagePartners("a.tif", "Nuclei", "Cells", 18, 3)]
    assert image_partners("a.tif", []) == []


# Time points -------------------------------------------------------------------------------------


def test_time_points_without_an_outline_are_listed(inputs):
    page = experiment(inputs, {"ctrl": 1.1}, each=2)
    files = tuple(replace(f, t_count=6, plane_count=6) for f in page.manifest.files)
    path = files[0].relative_path

    def movie(*numbers):
        planes = tuple(PlaneObjects(n, 0) for n in numbers)
        report = MaskReport(images=2, objects=(ImageObjects(path, "Cells", planes),))
        masks = replace(page.masks, relationships=report)
        return replace(page, manifest=replace(page.manifest, files=files), masks=masks)

    (card,) = empty_times_card(movie(3, 0, 0, 0, 4, 0))
    assert not is_note(card)
    assert card.title == "No outline at some time points: Cells in 4 of 6 time points"
    assert f"Cells, {path}: time points 2 to 4, 6" in card.body
    assert card.title in [a.title for a in actions(movie(3, 0, 0, 0, 4, 0))]
    assert card.about.pairs == ((path, 1), (path, 2), (path, 3), (path, 5))  # from 0
    assert empty_times_card(movie(3, 1, 1, 1, 4, 2)) == []
    assert empty_times_card(movie(0, 0, 0, 0, 0, 0)) == []  # has a card of its own
    assert spans([1, 2, 5]) == "1 to 2, 5"


def test_an_edge_of_the_region_is_shown_never_the_empty_middle():
    inside = np.zeros((40, 60), bool)
    inside[:, 50:] = True  # tissue at the right, nothing in the middle
    row, column, edge = edge_window(inside, (20, 10))
    assert edge and 0 < inside[row : row + 20, column : column + 10].mean() < 1
    assert inside[row : row + 20, column : column + 10].mean() == 0.5
    assert row == 10  # of equal ones, the nearest to the middle
    assert edge_window(np.ones((40, 60), bool), (20, 10)) == (10, 25, False)
    assert edge_window(np.zeros((40, 60), bool), (20, 10)) is None


def test_the_card_says_which_condition_was_not_compared(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5, "faint": 2.5})
    rows = tuple(
        replace(r, qc=replace(r.qc, otsu_separation=0.5)) if "faint" in r.relative_path else r
        for r in page.qc_rows
    )
    (card,) = objects_card(replace(page, qc_rows=rows))
    row = next(r for r in card.body.split("<tr>") if r.startswith("<td>faint</td>"))
    assert row.split("</tr>")[0].count("not compared") == 2
