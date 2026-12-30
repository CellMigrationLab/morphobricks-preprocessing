"""What the report page shows of the masks and of the whole experiment (design 3b and 7).

One small experiment with a known truth: nuclei are bright in the second channel only, three images
have their own outlines and one has those of another image. What these tests hold: the outlines are
drawn on the channel they follow, whatever its name; the wrong mask file is named, as an
observation that changes no result of the run; and the first card's numbers are those of the files.
"""

from __future__ import annotations

import json
import re
from base64 import b64encode
from dataclasses import replace
from html import unescape

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import report_page_more as more
from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.inspection_display import box_grid, read_labels, read_labels_on
from morphobricks_preprocessing.report_kit_style import CSS
from morphobricks_preprocessing.report_page import _checked_card
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_design import picture_html, repeats_question
from morphobricks_preprocessing.report_page_findings import standing_out
from morphobricks_preprocessing.report_page_front import in_named_series
from morphobricks_preprocessing.report_page_mask_shots import (
    CONDITIONS,
    IN_COLOUR,
    PER_CONDITION,
    PICTURES,
    mask_shots,
)
from morphobricks_preprocessing.report_page_masks import astray_card, mask_cards
from morphobricks_preprocessing.report_page_model import CHECKED, NOT_CHECKED, Picture, Shot
from morphobricks_preprocessing.report_page_saturation import (
    GLASS,
    percent,
    saturation_html,
    saturation_line,
)
from morphobricks_preprocessing.report_page_shots import plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_summary import experiment_card, names_card
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run.modes import RunMode
from report_page_fixtures import intensity, with_findings
from volume_tree import CALIBRATED, write_ome

SQUARE = {k: v for k, v in CALIBRATED.items() if "Z" not in k}
SQUARE |= {"PhysicalSizeY": SQUARE["PhysicalSizeX"], "PhysicalSizeYUnit": "µm"}
PATHS = ["ctrl/rep1/a.ome.tif", "ctrl/rep2/b.ome.tif", "drug/rep1/c.ome.tif", "drug/rep2/d.ome.tif"]
WRONG = PATHS[3]
OBSERVED = "The outlines of Nuclei may not match the image in d.ome.tif"


def text(markup):
    markup = re.sub(r"<(script|style).*?</\1>", " ", markup, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", markup)))


def scene(seed):
    """Return ``(image, labels)``: two channels, nuclei bright in the second one only."""
    random = np.random.default_rng(seed)
    image, labels = random.integers(80, 120, (2, 128, 128)), np.zeros((128, 128), np.uint16)
    for n, place in enumerate(random.permutation(64)[:12], 1):
        y, x = 16 * (place // 8) + 3, 16 * (place % 8) + 3
        labels[y : y + 9, x : x + 9] = n
    image[1][labels > 0] += 700
    return image.astype(np.uint16), labels


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("masks")
    for seed, path in enumerate(PATHS):
        image, labels = scene(seed)
        write_ome(folder / "exp" / path, image, "CYX", **SQUARE)
        labels = scene(99)[1] if path == WRONG else labels
        write_ome(folder / "masks" / "Nuclei" / path, labels, "YX")
    result = run_described(
        folder / "exp",
        AxisMapping("CYX", "CYX"),
        output_folder=folder / "out",
        masks_folder=folder / "masks",
        mode=RunMode("restart", workers=1),
    )
    assert result.written, result.issues
    before = (folder / "out" / "report.html").read_text(encoding="utf-8")
    describe_masks(prepare_mask_step(folder / "exp", folder / "out"))
    return folder, before, (folder / "out" / "report.html").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def inputs(run):
    folder = run[0]
    step = prepare_mask_step(folder / "exp", folder / "out")
    found = recorded_page_inputs(folder / "out", folder / "exp", ((), (step_report(step), "")))
    follows = pictures.read_follows(found, folder / "exp", step.masks)
    return replace(found, follows=follows)


def step_report(step):
    return describe_masks(step).report


def test_nuclei_are_drawn_on_the_channel_they_follow_without_its_name(inputs):
    shots = mask_shots(inputs, set())
    assert {m.shot.channels for m in shots} == {(inputs.manifest.files[0].channel_ids[1],)}
    (_, strongest), (_, other) = inputs.follows.channels("Nuclei")
    assert strongest > 0.99 and other < 0.2


def test_the_wrong_mask_file_is_named_and_shown_first(run, inputs):
    assert [i.path for i in inputs.follows.astray()] == [WRONG]
    for page in run[1:]:  # after the run, and after the mask step
        assert f"<h2>{OBSERVED}</h2>" in page
        assert "Look here first" in page and "It is not a warning of the run" in page
    shown = text(run[2])
    first = shown.index("Before you analyse:")
    assert shown.index(OBSERVED, first) < shown.index("Do the masks follow", first)
    assert mask_shots(inputs, set())[0].shot.path == WRONG
    (card,) = astray_card(inputs, [])
    assert re.search(
        rf"{WRONG}: Nuclei\. In \w+ the mean of the reduced picture is \d+ inside", card.body
    )


def test_the_observation_is_no_finding_of_the_run(run):
    out = run[0] / "out"
    for name in ("run_manifest.json", "discovery_report.json", "mask_relationships.json"):
        recorded = (out / name).read_text(encoding="utf-8")
        assert "astray" not in recorded and "may not match" not in recorded
    assert not json.loads((out / "run_manifest.json").read_text(encoding="utf-8")).get("excluded")


def test_masks_that_all_fit_give_no_observation(inputs):
    fits = tuple(i for i in inputs.follows.found if i.path != WRONG)
    fine = replace(inputs, follows=replace(inputs.follows, found=fits))
    assert not any("may not match" in card.title for card in mask_cards(fine, set()))


def test_the_wrong_mask_card_says_no_more_than_was_measured(inputs):
    (card,) = astray_card(inputs, [])
    assert "no channel is clearly brighter or dimmer" in card.found
    assert "the stain is weak or absent, such as in a negative control or a knock-out" in card.found
    assert "needs most masks of a kind to be right" in card.body
    assert not any("other masks" in step for step in card.steps)  # this run has one mask
    assert "do not match" not in card.title + card.found + text(experiment_card(inputs))
    said = more._checked_headline(4, 4, 0, 0, 1)
    assert "in 1 image the outlines may not match" in said and "was not checked" not in said


def test_an_image_in_doubt_keeps_the_row_that_says_fit_was_not_checked(inputs):
    files = tuple(replace(f, state="checked") for f in inputs.masks.files)
    page = replace(inputs, masks=replace(inputs.masks, files=files))
    section = more.masks_section(page)
    assert section.chips == ("check", "format")
    row = _checked_card(page, [section], [], ())  # the other masks were not checked for their fit
    assert "Not checked, or only in part" in row and "Fit not checked" in row
    assert "in 1 image the outlines may not match" in row
    fits = tuple(i for i in inputs.follows.found if i.path != WRONG)
    fine = replace(page, follows=replace(inputs.follows, found=fits))
    assert more.masks_section(fine).chips == ("format",)


def test_partly_checked_masks_keep_both_statements(inputs):
    files = tuple(
        replace(f, state=CHECKED if i else NOT_CHECKED) for i, f in enumerate(inputs.masks.files)
    )
    page = replace(inputs, masks=replace(inputs.masks, files=files))
    section = more.masks_section(page)
    assert section.chips == ("check", "partial")
    row = _checked_card(page, [section], [], ())
    assert "1 not checked yet" in row and "in 1 image the outlines may not match" in row


def test_with_two_images_the_card_speaks_of_the_other_one(inputs):
    (card,) = astray_card(inputs, [])
    assert "In at least half of the other images one is." in card.found
    two = tuple(i for i in inputs.follows.found if i.path in (WRONG, PATHS[0]))
    (card,) = astray_card(replace(inputs, follows=replace(inputs.follows, found=two)), [])
    assert "In the other image one is." in card.found


def test_the_other_masks_of_a_named_image_are_to_be_checked_too(inputs):
    files = tuple(replace(f, mask_id="Cells") for f in inputs.masks.files)
    declared = (*inputs.masks.declared, ("Cells", "Cells", "instances"))
    masks = replace(inputs.masks, declared=declared, files=(*inputs.masks.files, *files))
    (card,) = astray_card(replace(inputs, masks=masks), [])
    assert "Doubt also Cells there" in card.found
    assert card.title.startswith("The outlines of Cells, Nuclei may not match")


def test_most_images_are_read_in_the_channel_of_their_mask_only(run, inputs, monkeypatch):
    folder, read, whole = run[0], [], inputs.follows
    step = prepare_mask_step(folder / "exp", folder / "out")
    monkeypatch.setattr(pictures, "RUN_IMAGES", 1)
    reading = pictures._Reader.read
    monkeypatch.setattr(
        pictures._Reader, "read", lambda r, s, *a, **k: read.append(s) or reading(r, s, *a, **k)
    )
    found = pictures.read_follows(inputs, folder / "exp", step.masks)
    first, second = inputs.manifest.files[0].channel_ids
    paths = sorted(f.relative_path for f in inputs.manifest.files)
    # the sample in every channel, the others in one; the rest only of the image its mask does not
    # follow, and no image twice in one channel
    others = [(p, (second,)) for p in paths[1:]]
    assert sorted((s.path, s.channels) for s in read) == sorted(
        [(paths[0], (first, second)), *others, (WRONG, (first,))]
    )
    assert [i.path for i in found.astray()] == [i.path for i in whole.astray()] == [WRONG]
    assert (found.images, found.compared) == (4, 4) and found.channel(
        "Nuclei", (first, second)
    ) == (second)
    by_path = {i.path: i for i in whole.found}
    assert all(i.channels[second] == by_path[i.path].channels[second] for i in found.found)


@pytest.mark.parametrize(("sparse", "side"), [(False, 16), (True, 32)])
def test_a_mask_of_few_pixels_is_compared_on_a_finer_plane_read_once(
    run, inputs, monkeypatch, sparse, side
):
    folder, planes = run[0], []
    step = prepare_mask_step(folder / "exp", folder / "out")
    monkeypatch.setattr(pictures, "FOLLOW_SIDE", 16)
    monkeypatch.setattr(pictures, "SPARSE_SIDE", 32)
    monkeypatch.setattr(pictures, "LEAST", 1000 if sparse else 1)
    reading, ranked = pictures._Reader._channels, pictures.ranked
    opened = []
    monkeypatch.setattr(
        pictures._Reader, "_channels", lambda r, p, *a: opened.append(p) or reading(r, p, *a)
    )
    monkeypatch.setattr(pictures, "ranked", lambda v: planes.append(max(v.shape)) or ranked(v))
    pictures.read_follows(inputs, folder / "exp", step.masks)
    assert set(planes) == {side}
    assert len(opened) == len(set(opened)) == len(inputs.manifest.files)


def test_labels_on_two_grids_are_the_same_as_read_for_each():
    labels = np.arange(47 * 31).reshape(47, 31)
    box = (3, 47, 2, 31)

    def read(b):
        return labels[b[0] : b[1], b[2] : b[3]]

    grids = [box_grid(box, side) for side in (9, 15)]
    assert [g.factor for g in grids] == [5, 3]
    for rows in (1, 7, 100):
        both = read_labels_on(read, box, grids, rows)
        for on, grid in zip(both, grids, strict=True):
            assert np.array_equal(on, labels[3:, 2:][:: grid.factor, :: grid.factor])
            assert np.array_equal(on, read_labels(read, box, grid, rows)) and on.shape == grid.shape


def test_a_run_compares_few_images_and_the_mask_step_all(run, inputs):
    folder = run[0]
    step = prepare_mask_step(folder / "exp", folder / "out")
    some = pictures.read_follows(inputs, folder / "exp", step.masks, images=2)
    assert (some.images, some.compared, len(some.found)) == (4, 2, 2)
    shown = {m.shot.key: Picture(m.shot, png=b"x") for m in mask_shots(inputs, set())}
    cards = mask_cards(replace(inputs, follows=some, pictures=shown), set())
    assert "2 of 4 images were compared with their outlines" in cards[-1].body


def many(inputs, conditions, each):
    """The inputs with this many images, each with a mask file that fits."""
    base, mask = inputs.manifest.files[0], inputs.masks.files[0]
    files = tuple(
        replace(base, relative_path=f"c{c:02}/r{i}/x.tif", labels=(f"c{c:02}", f"r{i}", "single"))
        for c in range(conditions)
        for i in range(each)
    )
    masks = tuple(replace(mask, path=f"m/{f.relative_path}", image=f.relative_path) for f in files)
    return replace(
        inputs,
        manifest=replace(inputs.manifest, files=files),
        masks=replace(inputs.masks, files=masks),
        follows=type(inputs.follows)(),
    )


def test_each_condition_has_several_images_within_the_limit(inputs):
    three = mask_shots(many(inputs, 3, 8), set())
    each = [sum(m.condition == f"c{c:02}" for m in three) for c in range(3)]
    assert each == [2] * 3 and len(three) <= PICTURES
    assert len({m.shot.path for m in three}) == 6  # another repeat each time
    two = mask_shots(many(inputs, 2, 8), set())
    assert [sum(m.condition == f"c{c:02}" for m in two) for c in range(2)] == [PER_CONDITION] * 2
    large = mask_shots(many(inputs, 40, 3), set())
    assert (
        len({m.condition for m in large}) == len(large) == CONDITIONS
    )  # the first round is always whole
    assert {m.shot.side for m in large} == {256} and {m.shot.side for m in three} == {512}
    colour = many(inputs, 1, 9)
    colour = replace(
        colour,
        manifest=replace(
            colour.manifest,
            image_type=RGB,
            files=tuple(replace(f, channel_ids=("R", "G", "B")) for f in colour.manifest.files),
        ),
    )
    shots = mask_shots(colour, set())
    assert len(shots) <= IN_COLOUR
    assert {m.shot.masks[0].colour for m in shots} == {3}  # never the blue of a stain


def test_every_condition_has_its_mask_picture_before_the_pictures_that_can_go(inputs):
    page = many(inputs, 9, 3)
    keys = [s.key for s in plan(page)]
    first = {m.condition for m in mask_shots(page, set()) if m.shot.key in keys[:9]}
    assert len(first) == 9  # the page leaves out pictures from the end


def test_the_pictures_planned_are_those_the_card_shows_also_beside_small_differences(inputs):
    page = many(inputs, 3, 3)
    typical = mask_shots(page, set())[0].shot.path
    page = replace(page, findings=replace(page.findings, smaller=(typical,)))
    planned = [s for s in plan(page) if s.key.startswith("mask-")]
    shown = {s.key: Picture(s, png=s.path.encode()) for s in planned}
    (card,) = [a for a in actions(replace(page, pictures=shown), ()) if a.kind == "look"]
    for s in planned:
        assert b64encode(s.path.encode()).decode() in card.body
    # A key is one mask on one image, whatever other images were chosen.
    owners = {}
    for m in mask_shots(page, set()) + mask_shots(page, {typical}):
        assert owners.setdefault(m.shot.key, (m.mask_id, m.shot.path)) == (m.mask_id, m.shot.path)


def test_a_dark_time_point_of_a_film_in_files_leaves_no_picture_out(inputs):
    """Its time points are no images to check, but the plan avoids the dark one all the same."""
    values = {c: {"r1": [(100, 500 + i) for i in range(12)]} for c in ("c00", "c01")}
    values["c00"]["r1"][0] = (20, 60)
    found, names = intensity(values), {}
    for s in found.summaries:
        folder, _, name = s.source_relative_path.rpartition("/")
        names[s.source_relative_path] = f"{folder}/movie_t{int(name[:2]) + 1:03}.tif"
    found = replace(
        found,
        summaries=tuple(
            replace(s, source_relative_path=names[s.source_relative_path]) for s in found.summaries
        ),
        issues=tuple(
            replace(i, items=tuple(names.get(p, p) for p in i.items)) for i in found.issues
        ),
    )
    page = many(inputs, 2, 12)
    files = tuple(
        replace(f, relative_path=path, labels=(*path.split("/")[:2], "single"))
        for f, path in zip(page.manifest.files, names.values(), strict=True)
    )
    masks = tuple(
        replace(m, path=f"m/{f.relative_path}", image=f.relative_path)
        for m, f in zip(page.masks.files, files, strict=True)
    )
    page = replace(
        with_findings(page, found),
        manifest=replace(page.manifest, files=files),
        masks=replace(page.masks, files=masks),
    )
    dark = "c00/r1/movie_t001.tif"
    assert dark in {i.path for i in standing_out(found)} & in_named_series(page)
    planned = [s for s in plan(page) if s.key.startswith("mask-")]
    assert planned and dark not in {s.path for s in planned}
    shown = {s.key: Picture(s, png=s.path.encode()) for s in planned}
    (card,) = [a for a in actions(replace(page, pictures=shown), ()) if a.kind == "look"]
    assert card.body.count("<figure") == len(planned)


def test_a_condition_without_its_picture_is_named(inputs):
    page = many(inputs, 3, 1)
    shots = mask_shots(page, set())
    pictures = {m.shot.key: Picture(m.shot, png=b"x") for m in shots}
    all_shown = mask_cards(replace(page, pictures=pictures), set())[-1].body
    assert "Not shown:" not in all_shown and "conditions with masks are shown" not in all_shown
    for m in shots:
        if m.condition == "c01":
            pictures[m.shot.key] = Picture(m.shot, reason="no room")
    body = mask_cards(replace(page, pictures=pictures), set())[-1].body
    assert "2 of 3 conditions with masks are shown" in body and "without one: c01." in body


# The first card -----------------------------------------------------------------------------------


def test_the_first_card_has_a_row_for_each_condition(run, inputs):
    card = experiment_card(inputs)
    assert "Every image has 128 × 128 pixels (height × width)" in card
    ids = inputs.manifest.files[0].channel_ids
    assert f"in the order of the file (as Fiji shows them): 1 {ids[0]}, 2 {ids[1]}" in card
    rows = re.findall(r"<tr>(.*?)</tr>", card.split("<tbody>")[1])
    unchecked = "missing outlines not checked: Nuclei"
    assert [re.findall(r"<td[^>]*>(.*?)</td>", r) for r in rows] == [
        ["ctrl", "2", "2", "12", "0", unchecked],
        [
            "drug",
            "2",
            "2",
            "12",
            "0",
            f"the outlines of Nuclei may be wrong in 1 image; {unchecked}",
        ],
    ]
    alone = "no image flagged (too few images to compare them with each other)"
    assert "1 image whose outlines may not match; " in card and alone in card
    assert "the order can differ" in card and "alphabetical" not in card
    assert text(run[2]).index("What is in this experiment?") < text(run[2]).index(
        "What was checked"
    )
    assert "Run the mask step to see the number of outlines per image" in run[1]


def test_a_run_without_masks_and_one_of_one_image_say_so(inputs):
    assert "No mask is recorded" not in experiment_card(inputs)
    none = replace(inputs.masks, files=(), relationships=None)
    one = replace(inputs.manifest, files=inputs.manifest.files[:1])
    shown = experiment_card(replace(inputs, masks=none, manifest=one))
    assert (
        "No mask is recorded in this run." in shown and "1 image. The image has 128 × 128" in shown
    )


def test_what_is_never_checked_is_said_in_the_open(run):
    shown = text(run[2])
    assert "Not judged in any image: focus, debris, bleed-through" in shown and "stitching" in shown
    assert "Your images were not changed." in shown


def test_conditions_that_differ_never_share_one_number(inputs):
    counts = [3, 5, 40, 60]
    report = inputs.masks.relationships
    objects = tuple(
        replace(o, planes=(replace(o.planes[0], objects=n),))
        for o, n in zip(sorted(report.objects, key=lambda o: o.image), counts, strict=True)
    )
    masks = replace(inputs.masks, relationships=replace(report, objects=objects))
    card = experiment_card(replace(inputs, masks=masks))
    assert "4 (3 to 5)" in card and "50 (40 to 60)" in card


def test_a_z_stack_has_the_objects_of_the_whole_stack(inputs):
    report = inputs.masks.relationships
    objects = tuple(replace(o, planes=None, volume=(7,)) for o in report.objects)
    masks = replace(inputs.masks, relationships=replace(report, objects=objects))
    card = experiment_card(replace(inputs, masks=masks))
    assert "Nuclei per image" in card and re.search(r"<td[^>]*>7</td>", card)
    assert "number of different labels in the whole Z-stack" in card


def test_undescribed_repeats_are_asked_for_and_not_counted(inputs):
    files = tuple(
        replace(f, labels=("single", "single", "single"), relative_path=f"{i}.tif")
        for i, f in enumerate(inputs.manifest.files)
    )
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert "separate patients, animals or cultures?" in repeats_question(page)
    assert "not described" in experiment_card(page)
    assert repeats_question(inputs) == ""


def test_channels_named_by_a_number_are_asked_for(inputs):
    def named(*ids):
        files = tuple(replace(f, channel_ids=ids) for f in inputs.manifest.files)
        page = replace(inputs, manifest=replace(inputs.manifest, files=files), description=None)
        return [a.title for a in names_card(page)]

    assert named("ch0", "ch1") == ["Name the channels: ch0, ch1 say nothing about the stain"]
    assert named("DNA", "C2") == ["Name the channels: C2 says nothing about the stain"]
    assert named("DNA", "H2B", "p53", "CNA35") == []
    (card,) = names_card(replace(inputs, manifest=_with_ids(inputs, "ch0", "C2"), description=None))
    steps = " ".join(card.steps)
    # ``describe --channels`` refuses a published description, which every reader of a page has;
    # test_notebook_channel_guide_flows.py takes the notebook's route.
    assert "--channels" not in steps
    assert "Channels (step 3) click Change the labels" in steps and "“shown as”" in steps


def _with_ids(inputs, *ids):
    files = tuple(replace(f, channel_ids=ids) for f in inputs.manifest.files)
    return replace(inputs.manifest, files=files)


def test_the_channels_of_colour_images_are_not_numbered(inputs):
    manifest = replace(_with_ids(inputs, "R", "G", "B"), image_type="rgb")
    card = text(experiment_card(replace(inputs, manifest=manifest)))
    assert "Colour images, with the channels R, G, B." in card and "Fiji" not in card


# Saturation, ratios and the scale bar -------------------------------------------------------------


def test_the_saturated_share_of_an_image_under_the_limit_is_shown(inputs):
    found = intensity({"A": {"day1": [(100, 900), (100, 900)]}})
    some = replace(
        found,
        summaries=(replace(found.summaries[0], saturated_fraction=(0.0004,)), found.summaries[1]),
    )
    shown = saturation_html(with_findings(inputs, some))
    assert "0.04 %" in shown and "The other 1 of 2 image channels have none" in shown
    none = saturation_html(with_findings(inputs, found))
    line = saturation_line(with_findings(inputs, found))
    assert line.startswith("No saturated pixels found. Highest value: ch1 119, ch2 819 of")
    for said in (none, shown):  # a camera's limit is looked for, others are not seen
        assert "12-bit camera at 4,095" in said and "no saturation" not in said
        assert "piled up at 1,023, 4,095 and 16,383, and" in said
    assert "None of the 2 image channels has one" in none
    every = tuple(replace(s, saturated_fraction=(0.0004,)) for s in found.summaries)
    every = saturation_html(with_findings(inputs, replace(found, summaries=every)))
    assert "Every image channel measured has some." in every and "The other 0" not in every
    assert [percent(s) for s in (0, 1e-9, 0.01)] == ["0 %", "less than 0.001 %", "1 %"]


def test_the_saturated_share_of_a_movie_is_said_to_be_of_all_its_time_points(inputs):
    found = intensity({"A": {"day1": [(100, 900)]}})
    summary = replace(found.summaries[0], saturated_fraction=(0.0004,))
    page = with_findings(inputs, replace(found, summaries=(summary,)))
    entry = replace(inputs.manifest.files[0], relative_path=summary.source_relative_path)
    page = replace(page, manifest=replace(inputs.manifest, files=(entry,)))
    assert "time points" not in saturation_line(page)
    page = replace(page, manifest=replace(inputs.manifest, files=(replace(entry, t_count=43),)))
    assert "its 43 time points together, one alone can have more" in saturation_line(page)


def test_a_colour_that_is_full_alone_is_not_called_glass(inputs):
    found = intensity({"A": {"day1": [(100, 255)]}}, ("B", "G", "R"))
    summary = replace(found.summaries[0], saturated_fraction=(0.0, 0.0, 0.0013))
    page = with_findings(inputs, replace(found, summaries=(summary,)))
    page = replace(page, manifest=replace(inputs.manifest, image_type=RGB))
    assert GLASS in saturation_html(page) and "in all three colours" in GLASS
    assert GLASS not in saturation_html(with_findings(page, found))  # nothing is saturated
    assert GLASS not in saturation_html(replace(page, manifest=inputs.manifest))


@pytest.mark.parametrize(
    ("across", "said", "width"),
    [(100.0, "20 µm", "20.00%"), (4.1, "1 µm", "24.39%"), (12_000.0, "2 mm", "16.67%")],
)
def test_the_scale_bar_has_the_length_it_says(across, said, width):
    shot = Shot("k", "a.tif", ("c",))
    shown = picture_html(Picture(shot, png=b"x", across=across), "a")
    assert f'style="width:{width}">{said}<' in shown
    without = picture_html(Picture(shot, png=b"x"), "a")
    assert 'class="scale"' not in without and "no scale bar: pixel size not known" in without
    assert "no scale bar" not in shown


def test_a_picture_names_its_channels_and_its_grey_range():
    one = Picture(Shot("k", "a.tif", ("D<NA",)), png=b"x", low=12.0, high=3400.5)
    shown = picture_html(one, "a")
    assert '<span class="channel" title="D&lt;NA">D&lt;NA</span>' in shown
    assert "grey range 12 to 3,400" in shown
    wide = picture_html(replace(one, low=6621.0, high=50730.0), "a")
    assert "grey range 6,621 to 50,730" in wide  # the page's own number(), no exponent
    colour = picture_html(Picture(Shot("k", "a.tif", ("DNA", "ACTIN", "ER")), png=b"x"), "a")
    assert "red: DNA · green: ACTIN · blue: ER" in colour and "grey range" not in colour
    slide = picture_html(Picture(Shot("k", "a.tif", ("R", "G", "B")), png=b"x"), "a")
    assert '">colour image</span>' in slide and "each colour stretched for display" in slide
    absent = picture_html(Picture(Shot("k", "a.tif", ("DNA",)), reason="gone"), "a")
    assert 'class="channel"' not in absent and "no scale bar" not in absent


def test_a_long_channel_name_takes_one_line_on_a_dark_band():
    name = "a" * 73
    shown = picture_html(Picture(Shot("k", "a.tif", (name,)), png=b"x"), "a")
    assert f'<span class="channel" title="{name}">{name}</span>' in shown  # whole on hover
    (rule,) = re.findall(r"\n\.channel \{([^}]*)\}", CSS)
    for part in ("white-space: nowrap", "text-overflow: ellipsis", "background: rgba(0, 0, 0,"):
        assert part in rule


def test_the_scale_bar_follows_the_part_of_the_image_shown(run, inputs):
    folder = run[0]
    path = inputs.manifest.files[0].relative_path
    channel = inputs.manifest.files[0].channel_ids[:1]
    shots = [Shot("whole", path, channel), Shot("part", path, channel, within=64)]
    found = pictures.read_pictures(inputs, shots, folder / "exp", None)
    size = SQUARE["PhysicalSizeX"]
    assert found["whole"].across == pytest.approx(128 * size)
    assert found["part"].across == pytest.approx(64 * size)


def test_masks_without_any_outline_are_said(inputs):
    counts = inputs.masks.relationships
    none = replace(
        counts,
        objects=tuple(
            replace(o, planes=tuple(replace(p, objects=0, cut=0) for p in o.planes))
            for o in counts.objects
        ),
    )
    empty = replace(inputs, masks=replace(inputs.masks, relationships=none))
    titles = [card.title for card in mask_cards(empty, set())]
    assert "No outline in any image: Nuclei" in titles
    assert not any("No outline" in card.title for card in mask_cards(inputs, set()))
