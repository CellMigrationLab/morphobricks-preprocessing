"""The checks of single images (:mod:`.image_checks`): each finds its case, and stays silent.

Every image is made up: cells drawn at random places, with the noise of a camera.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.checks import IntensityCheckSettings
from scipy import ndimage

from described_tree import run_described
from morphobricks_preprocessing import image_twice, prefill_mapping
from morphobricks_preprocessing.illumination import GRID, LightImage
from morphobricks_preprocessing.image_checks import (
    beside_text,
    finding,
    how_found,
    image_checks,
    not_checked_text,
    not_looked_for,
    questions_text,
)
from morphobricks_preprocessing.image_checks_model import (
    CHECK,
    NOT_CHECKED,
    NOTHING,
    PARTLY,
    CheckResult,
    Flag,
    Pair,
)
from morphobricks_preprocessing.image_groups import ALONE, far_flags, far_from_others
from morphobricks_preprocessing.image_outlines import outline_checks
from morphobricks_preprocessing.image_points import spots
from morphobricks_preprocessing.image_twice import Copies
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.mask_scan import MaskReport
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run import twice_step
from morphobricks_preprocessing.whole_objects import ImageObjects, PlaneObjects
from test_illumination import reduced
from tiff_tree import write_data

CYX = prefill_mapping("CYX")
SIDE = 256
Y, X = np.mgrid[:SIDE, :SIDE]


def field(seed, count=45, size=4.0):
    """Return the two channels of one field before the camera: cells, and grains in them."""
    rng = np.random.default_rng(seed)
    cells = np.zeros((SIDE + 40, SIDE + 40))
    grid = np.arange(SIDE + 40)
    for y, x in rng.uniform(0, SIDE + 40, (count, 2)):
        s = size * rng.uniform(0.8, 1.3)
        cells += np.exp(-((grid[:, None] - y) ** 2 + (grid - x) ** 2) / (2 * s * s))
    grain = ndimage.gaussian_filter(rng.normal(size=cells.shape), 0.7)
    cells = np.clip(cells, 0, 1.5)
    return np.stack([150 + 900 * cells, 120 + 260 * cells * (1 + 0.9 * grain)])


def taken(signal, seed, move=(0, 0), light=1.0, blur=0.0):
    """Return the 16-bit image a camera takes of a field, moved, dimmer or blurred."""
    y, x = move
    seen = signal[:, 20 + y : 20 + y + SIDE, 20 + x : 20 + x + SIDE]
    if blur:
        seen = ndimage.gaussian_filter(seen, (0, blur, blur))
    seen = 100 + light * (seen - 100)
    return np.random.default_rng(seed).poisson(np.clip(seen, 0, None)).astype(np.uint16)


def usual(repeats=("r1", "r2"), count=7):
    """Return ordinary images, all of different fields."""
    return {
        f"ctrl/{r}/d1/{i}.tif": taken(field(100 * k + i), 100 * k + i)
        for k, r in enumerate(repeats)
        for i in range(count)
    }


def checked(tmp_path, images):
    """Run preprocessing on ``images`` (a path gives the file to copy); return the page's inputs."""
    root, out = tmp_path / "exp", tmp_path / "out"
    for path, pixels in images.items():
        if isinstance(pixels, str):
            shutil.copyfile(root / pixels, root / path)
        else:
            write_data(root / path, pixels, "CYX")
    assert run_described(root, CYX, output_folder=out).written
    return recorded_page_inputs(out, root, ((), (None, "")))


def named(result):
    return sorted({path for flag in result.flags for path in flag.images})


@pytest.fixture(scope="module")
def odd(tmp_path_factory):
    """One run with one of each case among ordinary images."""
    images = usual()
    images["ctrl/r1/d1/blurred.tif"] = taken(field(50), 50, blur=6.0)
    images["ctrl/r1/d1/exchanged.tif"] = taken(field(51), 51)[::-1]
    images["ctrl/r2/d1/again.tif"] = taken(field(3), 999, move=(9, -7), light=0.8)
    images["ctrl/r2/d1/turned.tif"] = np.rot90(images["ctrl/r1/d1/5.tif"], axes=(1, 2)).copy()
    images["ctrl/r2/d1/copy.tif"] = "ctrl/r2/d1/2.tif"
    return checked(tmp_path_factory.mktemp("odd"), images)


def test_ordinary_images_are_not_named(tmp_path):
    checks = image_checks(checked(tmp_path, usual()))
    for name in ("channels", "less_sharp", "repeats_less_sharp", "same_pixels", "same_field"):
        result = getattr(checks, name)
        assert (result.mark, result.checked, result.flags) == (NOTHING, 14, ()), name
        assert finding(result) is None and not_checked_text(result) == ""
    assert checks.outline_number.mark == NOT_CHECKED  # no mask was checked


def test_a_blurred_image_is_named_beside_a_typical_one(odd):
    result = image_checks(odd).less_sharp
    assert named(result) == ["ctrl/r1/d1/blurred.tif"]
    assert {f.channel for f in result.flags} == {"ch1", "ch2"}
    flag = result.flags[0]
    assert flag.score < result.limit < flag.typical_score and flag.typical.startswith("ctrl/r1/")


def test_an_image_less_sharp_in_one_channel_is_listed_and_no_finding(odd):
    # The exchanged image: its channel with fine grains is replaced by the smooth one.
    result = image_checks(odd).less_sharp_in_one_channel
    (flag,) = result.flags
    assert flag.images == ("ctrl/r1/d1/exchanged.tif",) and flag.channel == "ch2"
    assert "one channel only" in beside_text(result)


def test_an_image_of_one_channel_is_named_by_that_channel(odd):
    rows = [row for row in odd.qc_rows if row.key[1] == "ch1"]
    checks = image_checks(replace(odd, qc_rows=rows))
    assert named(checks.less_sharp) == ["ctrl/r1/d1/blurred.tif"]
    assert not checks.less_sharp_in_one_channel.flags


def test_what_a_check_misses_is_said_when_it_names_nothing(tmp_path):
    checks = image_checks(checked(tmp_path, usual(count=2)))
    assert "only the brightness" in beside_text(checks.channels)
    assert beside_text(checks.unlike) == "" and "only part" in not_looked_for()


def test_channels_exchanged_in_one_image_are_named(odd):
    result = image_checks(odd).channels
    assert named(result) == ["ctrl/r1/d1/exchanged.tif"]
    assert {(f.channel, f.measure) for f in result.flags} == {("ch1", "ch2"), ("ch2", "ch1")}


def test_the_same_field_is_named_when_moved_and_dimmer(odd):
    (flag,) = image_checks(odd).same_field.flags
    assert flag.images == ("ctrl/r1/d1/3.tif", "ctrl/r2/d1/again.tif")
    assert flag.score >= image_twice.ALIKE and flag.pair.rank == 1 and not flag.pair.same_unit


def test_a_turned_copy_is_named_by_its_pixels_and_only_there(odd):
    checks = image_checks(odd)
    (flag,) = checks.same_pixels.flags
    assert flag.images == ("ctrl/r1/d1/5.tif", "ctrl/r2/d1/turned.tif")
    assert flag.measure.startswith("turned_") and "turned by" in how_found(flag)
    recorded = odd.run_report[image_twice.FIELD]["pairs"]
    assert sorted(p["found"] for p in recorded) == ["same_field_twice", "same_pixels_twice"]


def test_a_copied_file_is_named_once(odd):
    checks = image_checks(odd)
    both = ("ctrl/r2/d1/2.tif", "ctrl/r2/d1/copy.tif")
    if checks.same_file.checked:  # the run recorded what the files hold
        (flag,) = checks.same_file.flags
    else:
        flag = next(f for f in checks.same_pixels.flags if f.images == both)
    assert flag.images == both and flag.pair.same_unit


def test_a_finding_says_what_it_is_about(odd):
    card = finding(image_checks(odd).same_field)
    assert card.about.code == "same_field_twice" and len(card.about.images) == 2
    assert card.about.pairs == tuple((p, "repeat") for p in card.about.images)
    assert "1 pair of images" in card.title and card.steps


def test_a_repeat_less_sharp_than_the_others_is_named(tmp_path):
    images = usual(count=5)
    images |= {f"ctrl/r3/d1/{i}.tif": taken(field(300 + i), 300 + i, blur=3.0) for i in range(5)}
    checks = image_checks(checked(tmp_path, images))
    assert named(checks.repeats_less_sharp) == [f"ctrl/r3/d1/{i}.tif" for i in range(5)]
    assert not checks.less_sharp.flags  # each is like the others of its repeat


def test_an_image_with_other_content_stands_out_in_several_questions(tmp_path):
    images = usual()
    images["ctrl/r1/d1/full.tif"] = taken(field(60, count=700, size=9.0), 60)
    checks = image_checks(checked(tmp_path, images))
    flag = checks.unlike.flags[0]
    assert flag.images == ("ctrl/r1/d1/full.tif",)
    assert len(flag.questions) >= 3 and abs(flag.distance) > checks.unlike.limit
    assert "amount of stain" in questions_text(flag)
    single = [f for f in checks.stands_out.flags if f.images == flag.images]
    assert {q for f in single for q in f.questions} == set(flag.questions)


def test_far_from_the_others_is_the_rule_of_the_brightness_check():
    settings = IntensityCheckSettings()
    values = {str(i): 10.0 + i for i in range(6)}
    assert far_from_others(values, settings) == {}
    assert set(far_from_others({**values, "low": -20.0}, settings)) == {"low"}
    assert far_from_others({**values, "low": -20.0}, settings)["low"] < -settings.outlier_limit
    few = {"a": 1.0, "b": 1.1, "c": 1.2, "far": 99.0}
    assert far_from_others(few, settings) == {}


def test_a_group_is_not_judged_by_a_spread_smaller_than_the_usual_one():
    settings = IntensityCheckSettings()
    narrow = {f"n{i}": 10 + 0.01 * i for i in range(5)} | {"n4": 11.0}
    wide = {("c", r, "A"): {f"{r}{i}": 10.0 + i for i in range(5)} for r in ("r2", "r3")}
    alone = far_flags({("c", "r1", "A"): narrow}, settings, "entropy")
    assert [f.images for f in alone] == [("n4",)]
    assert not far_flags({("c", "r1", "A"): narrow, **wide}, settings, "entropy")
    other = {(c, r, "B"): v for (c, r, _), v in wide.items()}  # another channel lends nothing
    assert far_flags({("c", "r1", "A"): narrow, **other}, settings, "entropy")
    far = far_flags({("c", "r1", "A"): {**narrow, "n4": 90.0}, **wide}, settings, "entropy")
    assert [f.images for f in far] == [("n4",)] and far[0].distance < alone[0].distance * 90


def test_in_one_small_group_what_stands_out_is_listed_and_no_finding(tmp_path):
    images = usual(repeats=("r1",), count=7)
    images["ctrl/r1/d1/full.tif"] = taken(field(60, count=80, size=6.0), 60)
    inputs = checked(tmp_path, images)
    result = image_checks(replace(inputs, findings=_no_brightness(inputs))).unlike
    assert result.flags == () and result.not_checked == ((ALONE, 8),)
    assert result.noted[0].images == ("ctrl/r1/d1/full.tif",)
    assert "badly known" in not_checked_text(result) and finding(result) is None


def _no_brightness(inputs):
    """Return the findings without the run's own check of the brightness, which stays as it is."""
    intensity = replace(inputs.findings.intensity, issues=())
    return replace(inputs.findings, intensity=intensity)


def test_few_images_and_colour_are_not_checked_and_said_so(tmp_path):
    inputs = checked(tmp_path, usual(repeats=("r1",), count=3))
    checks = image_checks(inputs)
    assert checks.less_sharp.not_checked == (("few_images", 3),)
    assert checks.channels.mark == checks.unlike.mark == NOT_CHECKED
    assert checks.repeats_less_sharp.not_checked == (("few_repeats", 3),)
    assert "3 images: too few images" in not_checked_text(checks.less_sharp)
    colour = replace(inputs, manifest=replace(inputs.manifest, image_type=RGB))
    for name in ("less_sharp", "channels", "same_pixels", "same_field"):
        assert getattr(image_checks(colour), name).not_checked == (("colour_images", 3),)


def test_a_run_of_an_earlier_version_is_not_said_to_be_checked(odd):
    older = {k: v for k, v in odd.run_report.items() if k != image_twice.FIELD}
    checks = image_checks(replace(odd, run_report=older))
    assert (
        checks.same_field.not_checked == checks.same_pixels.not_checked == (("not_available", 19),)
    )


def test_images_not_read_again_keep_their_pairs_and_are_compared_with_new_ones(tmp_path):
    images = usual(repeats=("r1",), count=4)
    images["ctrl/r2/d1/again.tif"] = taken(field(3), 999, move=(9, -7))
    checked(tmp_path, images)
    root, out = tmp_path / "exp", tmp_path / "out"
    write_data(root / "ctrl/r2/d1/new.tif", taken(field(70), 70), "CYX")
    assert run_described(root, CYX, output_folder=out).written
    first = ("ctrl/r1/d1/3.tif", "ctrl/r2/d1/again.tif")
    result = image_checks(recorded_page_inputs(out, root, ((), (None, "")))).same_field
    assert [f.images for f in result.flags] == [first] and result.not_checked == ()
    write_data(root / "ctrl/r3/d1/later.tif", taken(field(2), 998, move=(12, 5)), "CYX")
    assert run_described(root, CYX, output_folder=out).written
    result = image_checks(recorded_page_inputs(out, root, ((), (None, "")))).same_field
    assert {f.images for f in result.flags} == {first, ("ctrl/r1/d1/2.tif", "ctrl/r3/d1/later.tif")}


def test_a_run_again_without_new_images_says_the_same(tmp_path):
    images = usual(repeats=("r1",), count=4)
    images["ctrl/r2/d1/again.tif"] = taken(field(3), 999, move=(9, -7))
    images["ctrl/r2/d1/few.tif"] = taken(field(8, count=2), 8)
    checked(tmp_path, images)
    report, found = tmp_path / "out" / "discovery_report.json", []
    for _ in range(2):
        found.append(json.loads(report.read_text())[image_twice.FIELD])
        assert run_described(tmp_path / "exp", CYX, output_folder=tmp_path / "out").written
    assert found[0] == found[1] and found[0]["not_compared"] == {
        "ctrl/r2/d1/few.tif": image_twice.EMPTY
    }


def test_an_earlier_run_without_spots_is_said(tmp_path):
    checked(tmp_path, usual(repeats=("r1",), count=4))
    root, out = tmp_path / "exp", tmp_path / "out"
    report = json.loads((out / "discovery_report.json").read_text())
    report[image_twice.FIELD]["spots"] = {}
    (out / "discovery_report.json").write_text(json.dumps(report))
    write_data(root / "ctrl/r2/d1/new.tif", taken(field(2), 70, move=(12, 5)), "CYX")
    assert run_described(root, CYX, output_folder=out).written
    result = image_checks(recorded_page_inputs(out, root, ((), (None, "")))).same_field
    assert result.flags == () and result.not_checked == (("images_not_read", 4),)


def test_equal_histograms_of_other_pixels_are_no_copy(tmp_path):
    images = usual(repeats=("r1",), count=2)
    pixels = images["ctrl/r1/d1/0.tif"].reshape(2, -1)
    mixed = np.random.default_rng(1).permutation(pixels, axis=1).reshape(2, SIDE, SIDE)
    images["ctrl/r1/d1/mixed.tif"] = mixed
    assert not image_checks(checked(tmp_path, images)).same_pixels.flags


def test_images_too_large_to_compare_are_named_by_their_values(tmp_path, monkeypatch):
    monkeypatch.setattr(twice_step, "_channels", lambda *_: None)
    images = usual(repeats=("r1",), count=2)
    images["ctrl/r1/d1/turned.tif"] = images["ctrl/r1/d1/0.tif"][:, ::-1].copy()
    (flag,) = image_checks(checked(tmp_path, images)).same_pixels.flags
    assert flag.measure == "same_values"


# Small copies only -------------------------------------------------------------------------


def small(signals):
    """Return one-channel images, by their number, from fields before the camera; no spots."""
    return kept([taken(s, i)[0] for i, s in enumerate(signals)], with_spots=False)


def kept(planes, with_spots=True, sizes=None):
    """Return what a run keeps of one-channel images, named 000, 001, ..."""
    return [
        Copies(
            LightImage(f"{i:03}", "r", p.shape, ("A",), light={"A": reduced(p)}),
            {"A": spots(p)} if with_spots else {},
            sizes[i] if sizes else 0,
        )
        for i, p in enumerate(planes)
    ]


@pytest.mark.parametrize("count", [0, 1, 3])
def test_nearly_empty_fields_are_not_compared(count):
    pairs, reasons = image_twice.same_fields(small(field(i, count) for i in range(30)))
    assert pairs == [] and set(reasons.values()) == {image_twice.EMPTY} and len(reasons) >= 29


@pytest.mark.parametrize("images", [4, 30])
def test_uneven_light_shared_by_all_images_is_no_field(images):
    shade = 1 - 0.5 * ((np.arange(SIDE + 40) / (SIDE + 40) - 0.5) ** 2 * 4)
    shade = shade[:, None] * shade
    for count in (0, 45):
        assert not image_twice.same_fields(small(field(i, count) * shade for i in range(images)))[0]


def test_many_different_fields_are_silent_and_the_one_repeat_is_found():
    grids = np.random.default_rng(0).normal(size=(600, GRID, GRID))
    grids = np.exp(0.4 * ndimage.gaussian_filter(grids, (0, 1.2, 1.2)) * 4)
    grids[-1] = np.roll(grids[7], (4, -6), (0, 1))
    images = [
        Copies(LightImage(f"{i:03}", "r", (SIDE, SIDE), ("A",), light={"A": g.astype("f2")}), {})
        for i, g in enumerate(grids)
    ]
    pairs, reasons = image_twice.same_fields(images)
    assert [(p.first, p.second) for p in pairs] == [("007", "599")] and reasons == {}


def test_every_channel_must_agree():
    one, other = field(1), field(2)
    light = [
        {"A": reduced(taken(one, 1)[0]), "B": reduced(taken(one, 2)[1])},
        {"A": reduced(taken(one, 3)[0]), "B": reduced(taken(other, 4)[1])},
    ]
    images = [
        Copies(LightImage(str(i), "r", (SIDE, SIDE), ("A", "B"), light=g), {})
        for i, g in enumerate(light)
    ]
    assert image_twice.same_fields(images)[0] == []


def crops(seed, count, move, turn=0.0, light=0.8):
    """Return two one-channel images of one large field: the second moved by a part, or turned."""
    rng = np.random.default_rng(seed)
    side = 2 * SIDE
    cells, grid = np.zeros((side, side)), np.arange(side)
    for y, x in rng.uniform(0, side, (count, 2)):
        s = rng.uniform(3.2, 5.2)
        cells += np.exp(-((grid[:, None] - y) ** 2 + (grid - x) ** 2) / (2 * s * s))
    signal = 150 + 900 * np.clip(cells, 0, 1.5)
    at = int(move * SIDE)
    second = ndimage.rotate(signal, turn, reshape=False, order=1, mode="reflect")
    window = slice(SIDE // 2, SIDE // 2 + SIDE)
    first = signal[window, SIDE // 2 : SIDE // 2 + SIDE]
    second = second[window, SIDE // 2 + at : SIDE // 2 + at + SIDE]
    return [
        rng.poisson(np.clip(100 + b * (a - 100), 0, None)).astype(np.uint16)
        for a, b in ((first, 1.0), (second, light))
    ]


def test_how_a_pair_was_found_says_the_share_and_the_turn():
    by = {"matched": 40, "shared": 45, "share": 0.42, "turn": 17.2, "shift": 300}
    by |= {"alike": [], "differ": []}
    flag = Flag(("a", "b"), "A", 0.9, measure="same_field_twice", spots=by)
    words = "40 of 45 bright spots meet; about 42% of the field is in both"
    assert how_found(flag) == words + "; turned by 17 degrees"
    assert how_found(replace(flag, spots={**by, "turn": 0.3})) == words
    other = {**by, "turn": 0, "alike": ["A", "B"], "differ": ["C"]}
    assert how_found(replace(flag, spots=other)).startswith(f"{words}; alike in A, B, not in C")
    assert how_found(replace(flag, spots=None)) == "the same field"


def test_a_partly_shared_and_a_turned_field_are_named_in_a_run(tmp_path):
    images = usual(count=5)
    images["ctrl/r1/d1/part.tif"], images["ctrl/r2/d1/part.tif"] = (
        np.stack([p, p // 2]) for p in crops(1, 200, 0.4)
    )
    images["ctrl/r1/d1/turn.tif"], images["ctrl/r1/d1/turn2.tif"] = (
        np.stack([p, p // 2]) for p in crops(2, 200, 0.0, turn=20)
    )
    inputs = checked(tmp_path, images)
    result = image_checks(inputs).same_field
    assert sorted(f.images for f in result.flags) == [
        ("ctrl/r1/d1/part.tif", "ctrl/r2/d1/part.tif"),
        ("ctrl/r1/d1/turn.tif", "ctrl/r1/d1/turn2.tif"),
    ]
    assert {round(f.spots["turn"]) for f in result.flags} == {0, 20}
    assert "one pixel size" in beside_text(result) and "mirrored" in beside_text(result)
    assert "mosaic" in " ".join(finding(result).steps)


def test_images_all_alike_are_linked_once():
    pairs = [
        image_twice.Alike(a, b, s)
        for a, b, s in (("1", "2", 0.9), ("1", "3", 0.6), ("2", "3", 0.8))
    ]
    assert [(p.first, p.second) for p in image_twice.chained(pairs)] == [("1", "2"), ("2", "3")]


@pytest.mark.parametrize("name", image_twice.TURNS)
def test_every_turn_and_mirror_is_recognised(name):
    image = np.arange(35).reshape(5, 7)
    copies = [turned for turn in image_twice.TURNS.values() for turned in [turn(image)]]
    turned = next(c for c in copies if image_twice.same_pixels([image], [c]) == name)
    assert np.array_equal(image_twice.TURNS[name](turned), image)


# Outlines and the shared type ---------------------------------------------------------------


def with_masks(inputs, counts):
    """Return the page's inputs with ``{image: (outlines, cut)}`` of one mask."""
    objects = tuple(ImageObjects(p, "cells", (PlaneObjects(*n),)) for p, n in counts.items())
    report = MaskReport(images=len(counts), objects=objects)
    declared = (("cells", "cells", "instances"),)
    return replace(inputs, masks=replace(inputs.masks, relationships=report, declared=declared))


def test_an_unusual_number_and_share_of_outlines_are_named(odd):
    paths = [f.relative_path for f in odd.manifest.files if f.relative_path.startswith("ctrl/r1/")]
    others = [f.relative_path for f in odd.manifest.files if f.relative_path.startswith("ctrl/r2/")]
    counts = {path: (50 + i, 8 + i % 3) for i, path in enumerate(sorted(paths))}
    counts |= {path: (50 + i, 8 + i % 3) for i, path in enumerate(others)}
    assert not any(r.flags for r in outline_checks(with_masks(odd, counts)))
    few, cut = sorted(paths)[:2]
    number, share = outline_checks(with_masks(odd, {**counts, few: (12, 2), cut: (52, 40)}))
    assert named(number) == [few] and named(share) == [cut]
    assert number.flags[0].distance < 0 < share.flags[0].distance
    assert number.mark == CHECK and number.not_checked == ()
    assert finding(number).about.masks == ("cells",)


def test_outlines_of_one_small_group_are_noted_only(odd):
    paths = sorted(f.relative_path for f in odd.manifest.files)
    first, second = ([p for p in paths if p.startswith(f"ctrl/{r}/")][:7] for r in ("r1", "r2"))
    counts = {path: (50 + i, 8) for i, path in enumerate(first)} | {first[0]: (12, 2)}
    number, _ = outline_checks(with_masks(odd, counts))
    assert number.flags == () and named(replace(number, flags=number.noted)) == [first[0]]
    assert (ALONE, 7) in number.not_checked
    more = {path: (50 + i, 8) for i, path in enumerate(second)}
    number, _ = outline_checks(with_masks(odd, counts | more))
    assert named(number) == [first[0]] and number.noted == ()


def test_the_marks_and_the_places_of_a_pair():
    assert CheckResult("c", 3, 3).mark == NOTHING and CheckResult("c", 2, 3).mark == PARTLY
    assert CheckResult("c", 0, 3).mark == NOT_CHECKED
    assert CheckResult("c", 0, 3, flags=(Flag(("a",)),)).mark == CHECK
    places = [("a", "b"), ("1", "1"), ("w", "w")], [("a", "a"), ("1", "2"), ("w", "w")]
    assert [Pair(*p).rank for p in places] == [0, 1]
    assert Pair(("a", "a"), ("1", "1"), ("w", "v")).rank == 2


def test_the_record_is_plain_data(odd):
    assert (
        json.loads(json.dumps(odd.run_report[image_twice.FIELD]))["version"] == image_twice.VERSION
    )
