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
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_model import CHECKED, MaskFileState, Picture
from morphobricks_preprocessing.report_page_more import masks_section
from morphobricks_preprocessing.report_page_objects import how_counted, objects_card, objects_lines
from morphobricks_preprocessing.report_page_shots import field_shots
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.whole_objects import ImageObjects, PlaneObjects

SPECKS = (
    "Every object counts, however small: specks left by the segmentation count too, so an image "
    "with few real objects can be missed."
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
    return replace(
        inputs,
        manifest=replace(inputs.manifest, files=tuple(files)),
        masks=replace(inputs.masks, declared=declared, relationships=report),
    )


def only(inputs):
    (found,) = objects_card(inputs)
    return found


def text(card):
    return " ".join((card.title, card.found, *card.steps, card.body))


def test_the_card_names_the_images_with_few_whole_objects(inputs):
    card = only(counted(inputs, {"worms": [(12, 3), (9, 5), 10, 30, 0]}))
    assert (card.kind, card.sections) == ("know", ("masks",))
    assert card.title == "Few whole objects of worms in 2 of 5 images"
    assert card.found == (
        "A typical image has 10 whole objects of worms; the images in the table have fewer than "
        "10. With so few, one unusual object can change an image's typical value, so that value "
        "is uncertain. This is a count: it does not say that the images or the masks are wrong. "
        "An image without any whole object has no such value at all. All of them are in ctrl."
    )
    assert card.steps == (
        "Keep these images: few objects can be an effect of the condition.",
        "See in the table which conditions and repeats they are in, and open some of them with "
        "their mask: were objects missed or merged?",
        "Summarise each image by one value, then compare biological repeats: objects are "
        "individuals, and images of one repeat are not replicates.",
    )
    rows = card.body.split("<tbody>")[1].split("</tbody>")[0].split("<tr>")[1:]
    assert len(rows) == 2
    assert "004.tif" in rows[0] and '<td class="num">0</td><td class="num">0</td>' in rows[0]
    assert "001.tif" in rows[1] and '<td class="num">9</td><td class="num">14</td>' in rows[1]
    assert "an object that touches the image border is cut, not whole" in card.body
    assert "An object in several pieces is one object." in card.body
    assert SPECKS in card.body
    assert "time" not in text(card)
    for word in ("cells", "nuclei", "quality", "statistic"):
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
        "Few whole objects in some images: A in 1 of 3 images, B in 1 of 2 images, D in 1 of 3 "
        "images"
    )
    assert card.found.startswith(
        "A typical image has 12 whole objects of A, 24 whole objects of B, 50 whole objects of D;"
    )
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
        "one: a typical image has 1 whole object (if you expected more, check that each object "
        "has its own label); the image border cuts 0 % of its objects. "
        "1 image without a checked mask not counted",
        "some: a typical image has 7 whole objects (4 to 12); the image border cuts 12 % of its "
        "objects. 1 image without a checked mask not counted",
        "none: a typical image has 0 whole objects",
        "half: a typical image has about 11 whole objects (10 to 13); the image border cuts 38 % "
        "of its objects. 2 images without a checked mask not counted",
    ]


@pytest.mark.parametrize(
    ("cut", "said"), [(1, "less than 1 %"), (999, "more than 99 %"), (1000, "100 %"), (0, "0 %")]
)
def test_a_share_is_0_or_100_percent_only_when_exact(inputs, cut, said):
    (line,) = objects_lines(counted(inputs, {"worms": [(1000 - cut, cut)]}))
    assert line.endswith(f"the image border cuts {said} of its objects")


def test_masks_without_separate_objects_are_not_checked(inputs):
    kinds = {"tissue": "binary", "mito": "parent_labels"}
    masks = {"tissue": [20, 20, 1], "mito": [20, 20, 1], "deep": ["depth"] * 3}
    page = counted(inputs, masks, kinds=kinds)
    assert objects_card(page) == []
    assert objects_lines(page) == [
        "tissue: whole objects not checked, a binary mask has no separate objects",
        "mito: whole objects not checked, its labels say which object each part belongs to",
        "deep: whole objects not checked, the masks have depth slices",
    ]
    assert how_counted(page) == ""
    body = masks_section(page).body
    assert "<li>deep: whole objects not checked, the masks have depth slices</li>" in body
    assert "How objects are counted" not in body


def test_a_binary_mask_with_depth_slices_is_said_to_be_binary(inputs):
    page = counted(inputs, {"tissue": ["depth"] * 3}, kinds={"tissue": "binary"})
    assert objects_lines(page) == [
        "tissue: whole objects not checked, a binary mask has no separate objects"
    ]


def test_a_time_lapse_counts_each_time_point_and_uses_the_middle_one(inputs):
    page = counted(inputs, {"worms": [[20, 22, 1], [(3, 1), (4, 2), (40, 0)], [15, 15, 15]]})
    card = only(page)
    assert card.title == "Few whole objects of worms in 1 of 3 images"
    assert '<td class="num">4</td><td class="num">6</td>' in card.body
    assert "each time point is counted; the middle value is used" in card.body
    assert "each time point is counted" in how_counted(page)


def test_a_smaller_image_is_said_only_when_height_or_width_differ(inputs):
    said = "The images differ in size, and a smaller image can hold fewer objects."
    counts = {"worms": [12, 12, 3]}
    same = counted(inputs, counts)
    assert said not in only(same).found
    channels = [replace(f, shape=(k + 1, 64, 64)) for k, f in enumerate(same.manifest.files)]
    other = replace(same, manifest=replace(same.manifest, files=tuple(channels)))
    assert said not in only(other).found  # another number of channels is not another size
    assert only(counted(inputs, counts, shapes=[(64, 64), (64, 64), (32, 64)])).found.endswith(said)
    unknown = [replace(f, shape=None) for f in same.manifest.files]
    older = replace(same, manifest=replace(same.manifest, files=tuple(unknown)))
    assert said not in only(older).found


def test_masks_of_images_outside_the_run_are_not_counted(inputs):
    page = counted(inputs, {"worms": [12, 12, 12, 3]})
    fewer = replace(page, manifest=replace(page.manifest, files=page.manifest.files[:3]))
    assert objects_card(fewer) == []
    assert objects_lines(fewer) == [
        "worms: a typical image has 12 whole objects; the image border cuts 0 % of its objects"
    ]


def test_many_images_are_folded_and_names_are_escaped(inputs):
    assert "<details>" not in only(counted(inputs, {"w": [3] * 10 + [20] * 11})).body
    card = only(counted(inputs, {"<w>": [3] * 11 + [20] * 12}))
    assert "<details><summary>All 11 images</summary>" in card.body
    assert "&lt;w&gt;: whole" in card.body and "<w>" not in card.body


def test_before_the_mask_step_the_page_says_not_counted_yet(inputs):
    page = counted(inputs, {"worms": [12, 12, 3]})
    for by_mask_step, said in (
        (False, "Not counted yet: run the mask step."),
        (True, "Not counted yet: the mask step read masks that are not the ones the run recorded. "
         "Run preprocessing again, then the mask step."),
    ):  # fmt: skip
        masks = replace(page.masks, relationships=None, written_by_mask_step=by_mask_step)
        before = replace(page, masks=masks)
        assert objects_card(before) == [] and objects_lines(before) == []
        heading = '<h3>Whole objects per image</h3><p class="note">'
        assert f"{heading}{said}</p>" in masks_section(before).body


@pytest.mark.parametrize("mode", ["restart", "full"])
def test_a_repeated_run_says_the_objects_are_to_be_counted_again(tmp_path, mode):
    clean = make_clean_run(tmp_path, mask_types=("Cells",))
    page = clean.output / "report.html"
    assert "Cells: a typical image has 2 whole" in page.read_text(encoding="utf-8")
    again = run_experiment(clean.experiment, output_folder=clean.output, mode=mode)
    assert again.ok
    text = page.read_text(encoding="utf-8")
    assert "Not counted yet: run the mask step." in text
    assert "a typical image has" not in text


def test_a_mask_that_was_not_read_is_said(inputs):
    page = counted(inputs, {"worms": [12, 12, 3], "gone": [None] * 3})
    assert objects_lines(page)[1] == "gone: whole objects not checked, no mask of it was read"
    undeclared = replace(page, masks=replace(page.masks, declared=()))
    assert "the experiment description declares no mask" in masks_section(undeclared).body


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
    assert found.endswith(said or "the masks are wrong.")


def test_no_value_is_said_only_for_an_image_without_any_whole_object(inputs):
    said = "An image without any whole object has no such value at all."
    assert said in only(counted(inputs, {"w": [20, 20, (0, 5)]})).found
    assert said not in only(counted(inputs, {"w": [20, 20, 1]})).found
    assert said not in only(counted(inputs, {"w": [20, 20, [0, 0, 4]]})).found
    # another mask without objects, whose images the card does not name
    assert said not in only(counted(inputs, {"w": [20, 20, 1], "v": [0, 0, 0]})).found


def test_the_label_hint_is_for_one_object_whole_or_cut(inputs):
    hint = "(if you expected more, check that each object has its own label)"
    lines = objects_lines(counted(inputs, {"cut": [(0, 1)] * 3, "two": [(1, 1)] * 3}))
    assert hint in lines[0] and hint not in lines[1]


def test_the_card_is_on_the_page_before_the_outlines(inputs):
    page = counted(inputs, {"worms": [12, 12, 3]})
    files = tuple(
        MaskFileState("worms", f"{k}.tif", f.relative_path, CHECKED)
        for k, f in enumerate(page.manifest.files)
    )
    page = replace(page, masks=replace(page.masks, files=files))
    shown = {s.key: Picture(s, png=b"x") for _, s in field_shots(page, set())}
    titles = [a.title for a in actions(replace(page, pictures=shown), [])]
    card = titles.index("Few whole objects of worms in 1 of 3 images")
    assert titles[card + 1] == "See whether the masks follow the image"


def test_the_mask_step_writes_the_line_on_the_page(run):
    page = (run.output / "report.html").read_text(encoding="utf-8")
    assert "<h3>Whole objects per image</h3><ul><li>Cells: a typical image has 2 whole" in page
