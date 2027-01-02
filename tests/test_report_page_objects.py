"""The report page's count of whole objects per image (design html-report.md section 3b, D51).

What these tests hold: a card only where the typical image has 10 whole objects or more, else one
line with the usual number; the mask's own name; a count, not a judgement; a binary mask, labels
of a parent and depth slices are "not checked"; images without a mask are not counted as empty.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from morphobricks_preprocessing import run_experiment
from morphobricks_preprocessing.mask_scan import MaskReport
from morphobricks_preprocessing.report_page_mask_shots import mask_shots
from morphobricks_preprocessing.report_page_masks import mask_facts
from morphobricks_preprocessing.report_page_model import CHECKED, MaskFileState, Picture
from morphobricks_preprocessing.report_page_objects import how_counted, objects_card, objects_lines
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_sections import HOME, is_note
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.whole_objects import ImageObjects, PlaneObjects
from report_page_fixtures import row_of, section_of

SPECKS = (
    "Every one counts, however small: specks left by the segmentation count too, so an image "
    "that really has few can be missed."
)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return make_clean_run(tmp_path_factory.mktemp("objects"), mask_types=("Cells",))


@pytest.fixture(scope="module")
def inputs(run):
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def counted(inputs, masks, *, images=None, kinds=None, shapes=None):
    """Images with these whole counts per mask: a number, ``(whole, cut)``, None for no mask,
    a list of them for time points, or "depth"."""
    total = images or max(len(v) for v in masks.values())
    files = []
    for k in range(total):
        base = inputs.manifest.files[k % len(inputs.manifest.files)]
        y, x = shapes[k] if shapes else (64, 64)
        files.append(
            replace(base, relative_path=f"{base.labels[0]}/rep1/{k:03}.tif", shape=(2, y, x))
        )
    objects = []
    for name, counts in masks.items():
        for file, n in zip(files, counts, strict=False):
            if n is None:
                continue
            planes = None
            if n != "depth":
                each = [
                    (p if isinstance(p, tuple) else (p, 0))
                    for p in (n if isinstance(n, list) else [n])
                ]
                planes = tuple(PlaneObjects(whole + cut, cut) for whole, cut in each)
            objects.append(ImageObjects(file.relative_path, f"{name}_folder", planes))
    declared = tuple((m, f"{m}_folder", (kinds or {}).get(m, "instances")) for m in masks)
    report = MaskReport(images=total, objects=tuple(objects))
    states = tuple(
        MaskFileState(m, f"{m}/{f.relative_path}", f.relative_path, CHECKED)
        for m in masks
        for f in files
    )
    return replace(
        inputs,
        manifest=replace(inputs.manifest, files=tuple(files)),
        masks=replace(inputs.masks, declared=declared, files=states, relationships=report),
    )


def only(inputs):
    (found,) = objects_card(inputs)
    return found


def text(card):
    return " ".join((card.title, card.found, *card.steps, card.body))


def test_the_card_names_the_images_with_few_whole_objects(inputs):
    page = counted(inputs, {"worms": [(12, 3), (9, 5), 10, 30, 0]})
    card = only(page)
    assert is_note(card) and HOME[card.about.code].key == "objects"
    assert card.title == "Few whole outlines: worms in 2 of 5 images"
    assert card.found == (
        "Median number of whole outlines per image: worms: ctrl 9, drug 20. The images in the "
        "table have fewer than 10. With so few, one unusual outline can change an image's value, "
        "so that value is uncertain. These are outlines in the mask files: the segmentation may "
        "have missed some worms. worms: in 1 of these images, the border cuts so many "
        "outlines that fewer than 10 are whole (it cuts 10 % of them, median of the images). There "
        "the border is the likely cause, not missed worms. An image without any whole outline has "
        "no such value at all. All of them are in ctrl."
    )
    assert "larger or stitched images" in card.steps[0]  # where the border is the cause
    assert "are there worms without an outline?" in card.steps[1]
    assert card.steps[2].startswith("If worms were missed, correct the segmentation")
    assert "keep the image: it can be an effect of the condition" in card.steps[3]
    assert card.steps[4] == (
        "You can compare worms with each other (exploratory). An image with few of them then "
        "adds little to the result. To say that a difference is reproducible, compare at least 3 "
        "biological repeats."
    )
    rows = card.body.split("<tbody>")[1].split("</tbody>")[0].split("<tr>")[1:]
    assert len(rows) == 2
    assert "004.tif" in rows[0] and '<td class="num">0</td><td class="num">0</td>' in rows[0]
    assert "001.tif" in rows[1] and '<td class="num">9</td><td class="num">14</td>' in rows[1]
    assert "An outline that touches the image border is cut, not whole" in how_counted(page)
    assert "One in several pieces is one outline." in how_counted(page)
    assert SPECKS in how_counted(page)
    assert "time" not in text(card)
    for word in ("object", "quality", "statistic"):
        assert word not in text(card).lower()


@pytest.mark.parametrize(
    ("counts", "few"),
    [
        ([10, 10, 9], True),
        ([10, 10, 10], False),
        ([9, 9, 30], False),  # few is usual here
        ([9, 10], False),  # the middle value is 9.5
        ([1, 1, 1], False),
        ([0, 0], False),
        ([5], False),
    ],
)
def test_a_card_only_where_the_typical_image_has_ten_or_more(inputs, counts, few):
    assert bool(objects_card(counted(inputs, {"worms": counts}))) is few


def test_one_card_tells_every_mask_with_few_objects(inputs):
    masks = {"A": [12, 12, 3], "B": [40, 8, None], "C": [2, 2, 2], "D": [50, 4, 60]}
    card = only(counted(inputs, masks))
    assert card.title == (
        "Few whole outlines: A in 1 of 3 images, B in 1 of 2 images, D in 1 of 3 images"
    )
    assert card.found.startswith("Median number of whole outlines per image: A: ")
    assert "no mask" in card.body
    assert "C: whole" not in card.body


def test_every_mask_has_a_line_with_its_usual_number(inputs):
    masks = {
        "one": [1, 1, 1],
        "some": [(4, 4), (7, 1), (12, 0), None],
        "none": [0, 0, 0, 0],
        "half": [(10, 30), (13, 0)],
    }
    assert objects_lines(counted(inputs, masks)) == [
        "one: median number of whole outlines per image: 1 (if you expected more, check that each "
        "object has its own label). 1 image without a checked mask not counted",
        "some: median number of whole outlines per image: ctrl about 5, drug 12 (single images: "
        "4 to 12); the border cuts 12 % of them (median of the images). 1 image without a checked "
        "mask not counted",
        "none: median number of whole outlines per image: 0",
        "half: median number of whole outlines per image: about 11 (single images: 10 to 13); the "
        "border cuts 38 % of them (median of the images). 2 images without a checked mask "
        "not counted",
    ]


@pytest.mark.parametrize(
    ("cut", "said"), [(1, "less than 1 %"), (999, "more than 99 %"), (1000, "100 %")]
)
def test_a_share_is_0_or_100_percent_only_when_exact(inputs, cut, said):
    (line,) = objects_lines(counted(inputs, {"worms": [(1000 - cut, cut)]}))
    assert line.endswith(f"the border cuts {said} of them (median of the images)")


def test_masks_without_separate_objects_are_not_checked(inputs):
    kinds = {"tissue": "binary", "mito": "parent_labels"}
    masks = {"tissue": [20, 20, 1], "mito": [20, 20, 1], "deep": ["depth"] * 3}
    page = counted(inputs, masks, kinds=kinds)
    assert objects_card(page) == []
    assert objects_lines(page) == [
        "tissue: outlines not counted, a binary mask has no separate objects",
        "mito: outlines not counted, its labels say which object each part belongs to",
        "deep: outlines not counted, the masks have depth slices",
    ]
    assert how_counted(page) == ""
    body = section_of(page, "objects")
    assert "<li>deep: outlines not counted, the masks have depth slices</li>" in body
    assert "How outlines are counted" not in body


def test_a_binary_mask_with_depth_slices_is_said_to_be_binary(inputs):
    page = counted(inputs, {"tissue": ["depth"] * 3}, kinds={"tissue": "binary"})
    assert objects_lines(page) == [
        "tissue: outlines not counted, a binary mask has no separate objects"
    ]


def test_a_time_lapse_counts_each_time_point_and_uses_the_middle_one(inputs):
    page = counted(inputs, {"worms": [[20, 22, 1], [(3, 1), (4, 2), (40, 0)], [15, 15, 15]]})
    card = only(page)
    assert card.title == "Few whole outlines: worms in 1 of 3 images"
    assert '<td class="num">4</td><td class="num">6</td>' in card.body
    assert "each time point is counted; the median is used" in how_counted(page)
    assert "each time point is counted" in how_counted(page)


def test_a_smaller_image_is_said_only_when_height_or_width_differ(inputs):
    said = "The images differ in size, and a smaller image can hold fewer worms."
    counts = {"worms": [12, 12, 3]}
    same = counted(inputs, counts)
    assert said not in only(same).found
    channels = [replace(f, shape=(k + 1, 64, 64)) for k, f in enumerate(same.manifest.files)]
    other = replace(same, manifest=replace(same.manifest, files=tuple(channels)))
    assert said not in only(other).found  # another number of channels is not another size
    assert only(counted(inputs, counts, shapes=[(64, 64), (64, 64), (32, 64)])).found.endswith(said)


def test_masks_without_a_cut_outline_are_said_at_the_top(inputs):
    page = counted(inputs, {"a": [3, 4], "b": [5, 6], "cut": [(4, 4), 2], "none": [0, 0]})
    said = [line for line in mask_facts(page) if "removed before this run" in line]
    assert said == [
        "a, b: no outline touches the image border in any image with a checked mask. Objects at "
        "the border may have been removed before this run."
    ]


def test_an_outline_cut_at_one_time_point_is_never_said_to_be_none(inputs):
    page = counted(inputs, {"film": [[(10, 0), (8, 2), (10, 0)]]})
    facts = mask_facts(page)
    assert facts[0].startswith("film: the image border cuts 2 of 30 outlines")
    assert not any("no outline touches" in line for line in facts)
    (line,) = objects_lines(page)
    assert line.endswith("the image border cuts some outlines, but usually none in an image")


def test_masks_of_images_outside_the_run_are_not_counted(inputs):
    page = counted(inputs, {"worms": [12, 12, 12, 3]})
    fewer = replace(page, manifest=replace(page.manifest, files=page.manifest.files[:3]))
    assert objects_card(fewer) == []
    assert objects_lines(fewer) == ["worms: median number of whole outlines per image: 12"]


def test_many_images_are_folded_and_names_are_escaped(inputs):
    assert "<details>" not in only(counted(inputs, {"w": [3] * 10 + [20] * 11})).body
    card = only(counted(inputs, {"<w>": [3] * 11 + [20] * 12}))
    assert "<details><summary>All 11 images</summary>" in card.body
    assert "&lt;w&gt;: whole" in card.body and "<w>" not in card.body


def test_before_the_mask_step_the_page_says_not_counted_yet(inputs):
    page = counted(inputs, {"worms": [12, 12, 3]})
    for by_mask_step, said in (
        (False, "the outlines are not counted yet: run the mask step"),
        (True, "the mask step read masks that are not the ones the run recorded: run "
         "preprocessing again, then the mask step"),
    ):  # fmt: skip
        masks = replace(page.masks, relationships=None, written_by_mask_step=by_mask_step)
        before = replace(page, masks=masks)
        assert objects_card(before) == [] and objects_lines(before) == []
        assert row_of(before, "objects").mark == "none"
        assert f"Not assessed: this question ({said})." in section_of(before, "objects")


@pytest.mark.parametrize("mode", ["restart", "full"])
def test_a_repeated_run_says_the_objects_are_to_be_counted_again(tmp_path, mode):
    clean = make_clean_run(tmp_path, mask_types=("Cells",))
    page = clean.output / "report.html"
    assert "Cells: median number of whole outlines per image: 2" in page.read_text(encoding="utf-8")
    again = run_experiment(clean.experiment, output_folder=clean.output, mode=mode)
    assert again.ok
    text = page.read_text(encoding="utf-8")
    assert "the outlines are not counted yet: run the mask step" in text
    assert "median number of whole outlines per image" not in text


def test_a_mask_that_was_not_read_is_said(inputs):
    page = counted(inputs, {"worms": [12, 12, 3], "gone": [None] * 3})
    assert objects_lines(page)[1] == "gone: outlines not counted, no mask of it was read"
    undeclared = replace(page, masks=replace(page.masks, declared=()))
    assert "The experiment description declares no mask." in section_of(undeclared, "masks")


def placed(page, conditions):
    """The page with its images in these conditions, in turn."""
    files = [
        replace(f, labels=(conditions[k % len(conditions)], *f.labels[1:]))
        for k, f in enumerate(page.manifest.files)
    ]
    return replace(page, manifest=replace(page.manifest, files=tuple(files)))


@pytest.mark.parametrize(
    ("few", "conditions", "said"),
    [
        ((0, 2), "ab", " All of them are in a."),
        ((0, 1, 2), "ab", None),
        ((0,), "ab", None),  # one image: the open table says it
        ((0, 1), "abcd", None),  # one image in each
        ((0, 1, 4), "abcd", " All of them are in 2 of the 4 conditions: a, b."),
        ((0, 1, 2, 4), "abcd", None),
        ((0, 1, 4), "abc", None),
        ((0, 1), "a", None),  # a run of one condition
    ],
)
def test_the_card_names_the_conditions_when_the_images_are_in_few(inputs, few, conditions, said):
    page = counted(inputs, {"w": [3 if k in few else 20 for k in range(16)]})
    found = only(placed(page, conditions)).found
    assert found.endswith(said or "the segmentation may have missed some w.")


def test_the_border_is_the_cause_only_where_enough_outlines_are_cut(inputs):
    calm = only(counted(inputs, {"w": [20, 20, 3]}))  # none is cut: cells may be missed
    assert "border is the likely cause" not in calm.found
    assert calm.steps[0].startswith("Open some of these images")
    cut = only(counted(inputs, {"w": [*[(20, 20)] * 4, (4, 9), (2, 8), 3]}))
    assert "w: in 2 of these images, the border cuts so many outlines" in cut.found
    assert "it cuts 50 % of them, median of the images" in cut.found


def test_no_value_is_said_only_for_an_image_without_any_whole_object(inputs):
    said = "An image without any whole outline has no such value at all."
    assert said in only(counted(inputs, {"w": [20, 20, (0, 5)]})).found
    assert said not in only(counted(inputs, {"w": [20, 20, 1]})).found
    assert said not in only(counted(inputs, {"w": [20, 20, [0, 0, 4]]})).found
    # another mask without objects, whose images the card does not name
    assert said not in only(counted(inputs, {"w": [20, 20, 1], "v": [0, 0, 0]})).found


def test_the_label_hint_is_for_one_object_whole_or_cut(inputs):
    hint = "(if you expected more, check that each object has its own label)"
    lines = objects_lines(counted(inputs, {"cut": [(0, 1)] * 3, "two": [(1, 1)] * 3}))
    assert hint in lines[0] and hint not in lines[1]


def test_few_outlines_are_a_note_of_the_section_on_the_objects(inputs):
    page = counted(inputs, {"worms": [12, 12, 3]})
    files = tuple(
        MaskFileState("worms", f"{k}.tif", f.relative_path, CHECKED)
        for k, f in enumerate(page.manifest.files)
    )
    page = replace(page, masks=replace(page.masks, files=files))
    shown = {m.shot.key: Picture(m.shot, png=b"x") for m in mask_shots(page, set())}
    page = replace(page, pictures=shown)
    (noted,) = [a.title for _, a in row_of(page, "objects").noted]
    assert noted == "Few whole outlines: worms in 1 of 3 images"
    figures = Figures([], 10_000, [])
    assert "Red circles" not in row_of(page, "objects", figures).part.figure
    assert "few or no whole outlines" in str(figures.specs)  # said at its point


def test_the_mask_step_writes_the_line_on_the_page(run):
    page = (run.output / "report.html").read_text(encoding="utf-8")
    assert "<li>Cells: median number of whole outlines per image: 2" in page
