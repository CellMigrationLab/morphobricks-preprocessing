"""Uneven light and fixed shadows (:mod:`.illumination`): known answers, and the run's report.

The images are drawn: cells at random places, multiplied by a known light. What must be found,
and what must not, is therefore known.
"""

from __future__ import annotations

import base64
import json
import re
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from described_tree import check_masks, run_described
from morphobricks_preprocessing import RunInputs, RunStoppedError, prefill_mapping, report_page
from morphobricks_preprocessing import illumination as light
from morphobricks_preprocessing.discovery_report import REPORT_FILENAME, REPORT_TEXT_FILENAME
from morphobricks_preprocessing.illumination import FIELD, LightImage, TileMeans, illumination_data
from morphobricks_preprocessing.illumination_text import (
    EVERY_REPEAT,
    FEW_IMAGES,
    LIMITS,
    NOT_IN_RUN,
    NOTHING,
    NOTHING_SOME,
    ONE_REPEAT,
    WHY,
    light_lines,
    observations,
)
from morphobricks_preprocessing.image_check_limits import LIGHT_FEWEST
from morphobricks_preprocessing.preview_render import png_pixels
from morphobricks_preprocessing.report_kit import esc
from morphobricks_preprocessing.report_page import render_page
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_illumination import (
    NO_ROOM,
    illumination_overview,
    light_card,
    light_text,
)
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run import resume
from morphobricks_preprocessing.run.modes import RunMode
from tiff_tree import write_data

SIDE = 192
AXIS = (np.arange(SIDE) + 0.5) / SIDE * 2 - 1
Y, X = np.meshgrid(AXIS, AXIS, indexing="ij")
FLAT = np.ones((SIDE, SIDE))
VIGNETTE = 1 - 0.25 * (X**2 + Y**2)
"""The corners have about half the light of the centre."""
SHADOW = np.where((abs(Y - 0.3) < 0.12) & (abs(X + 0.3) < 0.2), 0.6, 1.0)
"""A dark bar over 2.4 % of the image, 40 % darker."""
SPARSE, CONFLUENT = 4, 60


def cells(rng, count):
    """Return one field: background 1 and about ``count`` round cells up to three times brighter.

    Cells lie beyond the edges too; otherwise the edges would really be darker.
    """
    field = np.ones((SIDE, SIDE))
    for y, x in rng.uniform(-1.5, 1.5, (round(count * 2.25), 2)):
        field += rng.uniform(0.8, 2.0) * np.exp(-((Y - y) ** 2 + (X - x) ** 2) / 0.02)
    return field


def picture(rng, count, pattern, exposure=400.0):
    """Return one uint16 image: a camera offset, the lit field and noise."""
    lit = 50 + exposure * rng.uniform(0.7, 1.4) * pattern * cells(rng, count)
    return rng.poisson(lit).astype(np.uint16)


def reduced(pixels):
    tiles = TileMeans(pixels.shape, pixels.dtype)
    tiles.add(0, 0, pixels)
    return tiles.finish()


def group(pattern, count=20, images=40, seed=0, channel="A", repeat="r1"):
    rng = np.random.default_rng(seed)
    return [
        LightImage(
            f"{repeat}/{i:03}.tif",
            repeat,
            (SIDE, SIDE),
            (channel,),
            light={channel: reduced(picture(rng, count, pattern))},
        )
        for i in range(images)
    ]


def only(images, **options):
    """Return the one entry of a group."""
    (entry,) = illumination_data(images, **options)["groups"]
    return entry


@pytest.mark.parametrize("count", [SPARSE, 20, CONFLUENT])
@pytest.mark.parametrize(
    ("pattern", "uneven", "shadow"),
    [
        (FLAT, False, False),
        (VIGNETTE, True, False),
        (SHADOW, False, True),
        (VIGNETTE * SHADOW, True, True),
    ],
    ids=["flat", "vignette", "shadow", "both"],
)
def test_the_known_light_is_found_and_nothing_else(pattern, uneven, shadow, count):
    found = only(group(pattern, count))
    if count == SPARSE and pattern is FLAT:  # even background: said to be not assessed
        assert found["reason"] == light.NO_LIGHT
        return
    assert found["status"] == light.ASSESSED and found["images_used"] == 40
    assert (found["uneven"], found["shadow"]) == (uneven, shadow)
    assert ("picture" in found) == (uneven or shadow)
    if uneven:  # the corner tiles hold 0.53 to 0.6 of the light; the camera offset hides a little
        assert 0.5 < found["darkest_corner"] < 0.7
    if shadow:
        assert 0.25 < found["shadow_depth"] < 0.47  # the darkest place, noise included
        assert 0.012 < found["shadow_area"] < 0.035


def test_the_picture_shows_the_shadow_where_it_is():
    found = only(group(SHADOW))["picture"]
    shown = png_pixels(base64.b64decode(found["png"])) / 255.0
    shown = found["low"] + shown * (found["high"] - found["low"])
    assert shown.shape == (light.GRID, light.GRID)
    row, col = int((0.3 + 1) / 2 * 64), int((-0.3 + 1) / 2 * 64)
    assert shown[row, col] < 0.75 < 0.9 < shown[64 - row, 64 - col]


def test_under_ten_images_nothing_is_judged_however_dark_the_corners():
    found = only(group(VIGNETTE, images=LIGHT_FEWEST - 1))
    assert (found["status"], found["reason"]) == (light.NOT_ASSESSED, light.FEW)
    assert "uneven" not in found and "picture" not in found


@pytest.mark.parametrize("images", [LIGHT_FEWEST, light.MIN_IMAGES - 1])
def test_with_ten_to_29_images_only_uneven_light_is_judged(images):
    for pattern, uneven in ((FLAT, False), (SHADOW, False), (VIGNETTE, True)):
        found = only(group(pattern, images=images))
        assert (found["status"], found["uneven"]) == (light.ASSESSED, uneven)
        assert found["shadow"] is found["shadow_area"] is found["shadow_depth"] is None
        assert ("picture" in found) == uneven


def test_corners_between_the_two_limits_are_named_only_from_30_images():
    slight = 1 - 0.145 * (X**2 + Y**2)
    few, many = (only(group(slight, images=n)) for n in (light.MIN_IMAGES - 1, light.MIN_IMAGES))
    assert 0.7 < few["darkest_corner"] < 0.8 and 0.7 < many["darkest_corner"] < 0.8
    assert not few["uneven"] and few["shadow"] is None
    assert many["uneven"] and many["shadow"] is False


def test_a_very_dark_edge_is_not_told_from_the_sample_with_few_images():
    """A sample that always lies in the middle; from 30 images the rule is as it was."""
    middle = np.exp(-1.2 * (X**2 + Y**2))
    few, many = (only(group(middle, images=n)) for n in (20, light.MIN_IMAGES))
    assert (few["status"], few["reason"]) == (light.NOT_ASSESSED, light.SAME_SCENE)
    assert many["status"] == light.ASSESSED and many["uneven"]


def test_an_earlier_version_gives_its_values_only_from_30_images():
    many, few = group(VIGNETTE, images=30), group(VIGNETTE, images=12, repeat="r2")
    earlier = {**illumination_data([*many, *few]), "version": "1"}
    unread = [replace(image, light=None) for image in (*many, *few)]
    kept, other = illumination_data(unread, earlier=earlier)["groups"]
    assert kept == earlier["groups"][0] and kept["uneven"]
    assert other["reason"] == light.REUSED


def test_a_group_of_few_images_is_worded_without_a_word_on_shadows_found_or_not():
    many = group(FLAT, images=30, repeat="r2")
    for pattern in (FLAT, VIGNETTE):
        data = illumination_data([*group(pattern, images=12), *many])
        page = SimpleNamespace(run_report={FIELD: data})
        shown, lines = illumination_overview(page)[2], "\n".join(light_lines({FIELD: data}))
        assert esc(FEW_IMAGES) in shown and FEW_IMAGES in lines
        assert "not judged" in shown and NOTHING not in lines and esc(NOTHING) not in shown
        assert (NOTHING_SOME in lines) == (pattern is FLAT)
    (action,) = light_card(page)
    assert FEW_IMAGES in action.found and "always darker" not in action.found


def test_a_time_lapse_is_one_image_so_its_still_cells_are_no_shadow():
    rng = np.random.default_rng(3)
    still = cells(rng, 20)
    frames = [reduced(rng.poisson(400 * still).astype(np.uint16)) for _ in range(60)]
    movie = LightImage(
        "r1/movie.tif", "r1", (SIDE, SIDE), ("A",), light={"A": light.one_image(frames)}
    )
    assert only([movie])["reason"] == light.FEW


def test_one_position_saved_as_many_images_is_told_from_a_shadow():
    rng = np.random.default_rng(4)
    still = cells(rng, 12)
    images = [
        LightImage(
            f"t{i:03}.tif",
            "r1",
            (SIDE, SIDE),
            ("A",),
            light={"A": reduced(rng.poisson(400 * still).astype(np.uint16))},
        )
        for i in range(40)
    ]
    assert only(images)["reason"] == light.SAME_SCENE


def test_black_colour_small_and_kept_stacks_say_why_they_are_not_assessed():
    black = np.zeros((SIDE, SIDE), np.uint16)
    assert reduced(black) is None
    dark = [replace(image, light={"A": None}) for image in group(FLAT, images=31)]
    assert only(dark)["reason"] == light.NO_VALUES and only(dark)["images_used"] == 0
    even = np.full((SIDE, SIDE), 100, np.uint16)
    assert only([replace(i, light={"A": reduced(even)}) for i in dark])["reason"] == light.NO_LIGHT
    assert only(dark, colour=True)["reason"] == light.COLOUR
    assert only([replace(i, volume=True, light=None) for i in dark])["reason"] == light.VOLUME
    assert only([replace(i, size=(100, 900)) for i in dark])["reason"] == light.SMALL


@pytest.mark.parametrize("border", [6, 13])
def test_a_black_border_is_named_as_the_reason(border):
    rng, images = np.random.default_rng(5), []
    for image in group(FLAT, images=30):
        pixels = picture(rng, 20, FLAT)
        pixels[:border] = 0
        images.append(replace(image, light={"A": reduced(pixels)}))
    assert only(images)["reason"] == light.ZEROS


def test_a_shadow_in_every_repeat_is_not_said_to_differ_between_them():
    images = group(SHADOW, repeat="r1") + group(SHADOW, repeat="r2", seed=1)
    for told in observations(illumination_data(images)):
        assert EVERY_REPEAT in told.sentences and ONE_REPEAT not in told.sentences


def test_each_repeat_channel_and_image_size_is_its_own_group():
    images = group(SHADOW, repeat="r1") + group(FLAT, repeat="r2", seed=1)
    images += [replace(i, path=i.path + "x", size=(400, 400)) for i in group(FLAT, repeat="r2")]
    data = illumination_data(images)
    told = {(e["repeat_group"], *e["size"]): e["shadow"] for e in data["groups"]}
    assert told == {("r1", 192, 192): True, ("r2", 192, 192): False, ("r2", 400, 400): False}
    (one,) = observations(data)
    assert one.group == "r1" and any("cannot be told apart" in s for s in one.sentences)
    alone = observations(illumination_data(group(SHADOW)))[0]
    assert not any("cannot be told apart" in s for s in alone.sentences)  # nothing to compare


def test_the_order_of_the_images_changes_nothing():
    images = group(VIGNETTE * SHADOW)
    assert illumination_data(images) == illumination_data(images[::-1])


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.int16, np.uint32, np.float32])
def test_tile_means_are_the_same_from_blocks_as_from_the_whole_plane(dtype):
    pixels = np.random.default_rng(0).integers(0, 120, (200, 333)).astype(dtype)
    blocks = TileMeans(pixels.shape, pixels.dtype)
    for y in range(0, 200, 37):
        for x in range(0, 333, 50):
            blocks.add(y, x, pixels[y : y + 37, x : x + 50])
    whole = reduced(pixels)
    assert np.array_equal(blocks.finish(), whole)
    first = np.mean(pixels[0:3, 0:5], dtype=np.float64)
    assert whole[0, 0] == pytest.approx(first / np.median(_means(pixels)), rel=1e-3)
    pixels = pixels.astype(np.float32)
    pixels[5, 5] = np.nan
    assert reduced(pixels) is None


def _means(pixels):
    edges = [np.arange(65) * side // 64 for side in pixels.shape]
    return [
        [
            pixels[a:b, c:d].mean(dtype=np.float64)
            for c, d in zip(edges[1], edges[1][1:], strict=False)
        ]
        for a, b in zip(edges[0], edges[0][1:], strict=False)
    ]


# The run ------------------------------------------------------------------------------------

YX = prefill_mapping("YX")


def write_images(root, repeats=("r1",), images=16, seed=0):
    """Write two conditions per repeat, the shadow only in ``r1``; return the paths."""
    rng, paths = np.random.default_rng(seed), []
    for condition in ("ctrl", "drug"):
        for repeat in repeats:
            for i in range(images):
                pattern = SHADOW if repeat == "r1" else FLAT
                pixels = picture(rng, 8, pattern)
                paths.append(f"{condition}/{repeat}/{i:02}.tif")
                write_data(root / paths[-1], pixels, "YX")
    return paths


def write_masks(root, paths):
    """Write one label image per image, as the mask step needs; return the masks folder."""
    folder = root.parent / "masks"
    labels = np.zeros((SIDE, SIDE), np.uint16)
    labels[40:80, 40:80], labels[100:140, 100:140] = 1, 2
    for path in paths:
        write_data(folder / "Nuclei" / path, labels, "YX")
    return folder


def report(out):
    return json.loads((out / REPORT_FILENAME).read_text(encoding="utf-8"))


def with_page(out, root):
    return recorded_page_inputs(out, root, ((), (None, "")))


def card(out, root):
    inputs = recorded_page_inputs(out, root, ((), (None, "")))
    return illumination_overview(inputs)[2]


@pytest.fixture(scope="module")
def ran(tmp_path_factory):
    base = tmp_path_factory.mktemp("light")
    masks = write_masks(base / "exp", write_images(base / "exp", ("r1", "r2")))
    result = run_described(base / "exp", YX, output_folder=base / "out", masks_folder=masks)
    assert result.written
    return base / "exp", base / "out", result


def test_a_run_reports_the_shadow_of_one_repeat_as_an_observation(ran):
    root, out, result = ran
    data = report(out)
    entries = {e["repeat_group"]: e for e in data[FIELD]["groups"]}
    assert data["report_version"] == "1" and data[FIELD]["version"] == light.VERSION
    assert entries["r1"]["shadow"] and not entries["r2"]["shadow"]
    assert entries["r1"]["images"] == 32  # both conditions of the repeat
    assert not any("light" in i["code"] or "shadow" in i["code"] for i in data["issues"])
    assert not any("shadow" in issue.message for issue in result.issues)
    text = (out / REPORT_TEXT_FILENAME).read_text(encoding="utf-8")
    assert "A fixed shadow in the images: repeat r1" in text and "flat-field" in text
    manifest = (out / "run_manifest.json").read_text(encoding="utf-8")
    assert FIELD not in json.loads(manifest)
    RunInputs.open(out)


def test_the_page_card_shows_the_finding_and_stays_after_the_mask_step(ran):
    root, out, _ = ran
    before = card(out, root)
    assert 'id="light"' in before and before.count("<img") == 1
    assert "repeat r1" in before and "cannot be told apart" in before
    assert "A fixed shadow in the images: repeat r2" not in before
    check_masks(out)
    assert card(out, root) == before


def test_the_page_holds_the_card_and_leaves_its_picture_out_last(ran, monkeypatch):
    root, out, _ = ran
    page = (out / "report.html").read_text(encoding="utf-8")
    assert page.count('id="light"') == 1
    assert page.index('id="light"') < page.index('id="details"')
    inputs = recorded_page_inputs(out, root, ((), (None, "")))
    full = render_page(inputs, ())
    assert not any(p.png for p in inputs.pictures.values()) and 'alt="Repeat r1' in full
    monkeypatch.setattr(report_page, "NOTEBOOK_BYTES", len(full.encode()) - 1)
    small = render_page(inputs, ())
    assert 'alt="Repeat r1' not in small and NO_ROOM in small
    assert len(small.encode()) < len(full.encode())


def test_a_run_that_reuses_every_row_keeps_the_values(ran):
    root, out, _ = ran
    before = report(out)[FIELD]
    again = run_described(root, output_folder=out)
    assert again.written and again.read == ()
    assert report(out)[FIELD] == before


def test_a_report_of_an_older_version_opens_and_says_not_assessed(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    masks = write_masks(root, write_images(root))
    assert run_described(root, YX, output_folder=out, masks_folder=masks).written
    data = report(out)
    del data[FIELD]
    (out / REPORT_FILENAME).write_text(json.dumps(data), encoding="utf-8")
    RunInputs.open(out)
    check_masks(out)
    assert NOT_IN_RUN in card(out, root)
    again = run_described(root, output_folder=out)  # nothing read, nothing to take over
    assert again.written and again.read == ()
    (entry,) = report(out)[FIELD]["groups"]
    assert entry["reason"] == light.REUSED
    full = run_described(root, output_folder=out, mode="full")
    assert full.written and report(out)[FIELD]["groups"][0]["shadow"]


def test_a_report_of_version_1_opens_and_its_page_is_written_again_as_it_was_meant(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    masks = write_masks(root, write_images(root, images=6))
    assert run_described(root, YX, output_folder=out, masks_folder=masks).written
    data = report(out)
    (entry,) = data[FIELD]["groups"]
    assert (data[FIELD]["version"], entry["status"], entry["shadow"]) == ("2", "assessed", None)
    keep = ("repeat_group", "channel", "size", "images", "images_sha256")
    old = {**{key: entry[key] for key in keep}, "status": "not_assessed", "reason": "few_images"}
    data[FIELD] = {**data[FIELD], "version": "1", "groups": [old]}
    (out / REPORT_FILENAME).write_text(json.dumps(data), encoding="utf-8")
    RunInputs.open(out)
    check_masks(out)
    for shown in (card(out, root), (out / "report.html").read_text(encoding="utf-8")):
        assert "fewer than 30 images: this run was made by an earlier version" in shown
        assert "fewer than 10 images" not in shown and esc(NOTHING) not in shown
    full = run_described(root, output_folder=out, mode="full")
    assert full.written and report(out)[FIELD]["groups"] == [entry]


def test_images_added_to_a_repeat_are_not_assessed_until_all_are_read(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_images(root)
    assert run_described(root, YX, output_folder=out).written
    write_data(root / "ctrl/r1/99.tif", picture(np.random.default_rng(9), 8, SHADOW), "YX")
    result = run_described(root, output_folder=out)
    assert result.written and len(result.read) == 1
    assert report(out)[FIELD]["groups"][0]["reason"] == light.REUSED


def test_an_interrupted_run_gives_the_values_of_an_uninterrupted_one(tmp_path, monkeypatch):
    root = tmp_path / "exp"
    paths = write_images(root)
    assert run_described(root, YX, output_folder=tmp_path / "whole").written
    read, calls = resume._read_file, []

    def stopped(*args, **kwargs):
        calls.append(args[1])
        if len(calls) == 20:
            raise KeyboardInterrupt
        return read(*args, **kwargs)

    monkeypatch.setattr(resume, "_read_file", stopped)
    with pytest.raises(KeyboardInterrupt):
        run_described(root, YX, output_folder=tmp_path / "out", mode=RunMode(workers=1))
    monkeypatch.setattr(resume, "_read_file", read)
    result = run_described(root, YX, output_folder=tmp_path / "out")
    assert result.written and len(result.resumed) == 19 and len(result.read) == len(paths) - 19
    assert report(tmp_path / "out")[FIELD] == report(tmp_path / "whole")[FIELD]


@pytest.mark.parametrize("workers", [1, 4])
def test_blocks_and_workers_change_no_value(ran, tmp_path, workers):
    root, out, _ = ran
    result = run_described(
        root, YX, output_folder=tmp_path / "out", mode=RunMode(workers=workers), memory_limit=2**24
    )
    assert result.written
    assert report(tmp_path / "out")[FIELD] == report(out)[FIELD]


def test_the_finding_is_a_card_near_the_top_and_in_both_summaries(ran, monkeypatch):
    root, out, _ = ran
    inputs = with_page(out, root)
    page = render_page(inputs, ())
    title = "A fixed shadow: a cell looks dimmer at some places of the image"
    todo = page[page.index('id="todo"') : page.index('id="checked"')]
    assert title in todo
    checked = page[page.index('id="checked"') : page.index('id="action-1"')]
    assert "A fixed shadow in 1 repeat, which changes the intensities measured per cell" in checked
    line = page[page.index("In one line:") : page.index('id="todo"')]
    assert "a fixed shadow in 1 repeat" in line
    (found,) = light_card(inputs)
    assert found.kind == "check" and "repeat r1" in found.found
    assert "An intensity measured per cell then depends on where the cell lies." in found.found
    assert "flat-field" in " ".join(found.steps)
    assert next(a for a in actions(inputs, ()) if a.kind == "check") == found
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", 1000)
    tiny = render_page(inputs, ())
    ids = set(re.findall(r'id="([^"]+)"', tiny))
    assert title in tiny and set(re.findall(r'href="#([^"]+)"', tiny)) <= ids


def test_a_stopped_report_with_the_key_is_refused_as_without_it(ran, tmp_path):
    """The one reader of the report for the bricks ignores a key it does not know."""
    _, out, _ = ran
    issue = {"code": "x", "severity": "error", "message": "m", "paths": [], "action": "a"}
    refusals = []
    for extra in ({}, {FIELD: report(out)[FIELD]}):
        data = {"report_version": "1", "step": "run", "status": "stopped", "provisional": False}
        folder = tmp_path / str(len(extra))
        folder.mkdir()
        text = json.dumps({**data, "issues": [issue], **extra})
        (folder / REPORT_FILENAME).write_text(text, encoding="utf-8")
        with pytest.raises(RunStoppedError) as raised:
            RunInputs.open(folder)
        refusals.append(raised.value.issues)
    assert refusals[0] == refusals[1] and refusals[0]


def test_nothing_found_is_said_only_for_what_was_assessed():
    clean = SimpleNamespace(run_report={FIELD: illumination_data(group(FLAT))})
    few = SimpleNamespace(run_report={FIELD: illumination_data(group(FLAT, images=5))})
    assert esc(NOTHING) in illumination_overview(clean)[2]
    assert esc(LIMITS[0]) in illumination_overview(clean)[2]
    assert set(WHY) == light.REASONS
    assert esc(NOTHING) not in illumination_overview(few)[2]
    assert "fewer than 10 images" in illumination_overview(few)[2]
    assert light_card(clean) == light_card(few) == []
    assert light_text(clean) == NOTHING and "fewer than 10 images" in light_text(few)
