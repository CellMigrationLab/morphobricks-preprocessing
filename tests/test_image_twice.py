"""The same field in two images (:mod:`.image_twice`, :mod:`.image_points`): found, or silent."""

from __future__ import annotations

import json
import re
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage

from morphobricks_preprocessing import image_twice
from morphobricks_preprocessing.illumination import GRID, LightImage
from morphobricks_preprocessing.image_checks import beside_text, finding, how_found, image_checks
from morphobricks_preprocessing.image_checks_model import Flag
from morphobricks_preprocessing.image_points import candidates, groups_of, match, spots
from morphobricks_preprocessing.image_twice import Copies
from morphobricks_preprocessing.report_page_model import Picture
from morphobricks_preprocessing.report_page_shots import plan
from morphobricks_preprocessing.small_copy import SmallCopy, packed, unpacked
from report_page_fixtures import row_of
from test_illumination import reduced
from test_image_checks import SIDE, Y, checked, field, taken, usual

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


@pytest.fixture(scope="module")
def others():
    return [taken(field(200 + i), i)[0] for i in range(12)]


@pytest.mark.parametrize(("move", "share"), [(0.0, 1.0), (0.3, 0.7), (0.5, 0.5), (0.65, 0.35)])
def test_a_field_shared_in_part_is_named_with_its_share(others, move, share):
    (pair,), reasons = image_twice.same_fields(kept([*others, *crops(1, 200, move)]))
    assert (pair.first, pair.second, reasons) == ("012", "013", {})
    assert pair.spots.share == pytest.approx(share, abs=0.12)
    assert pair.spots.move == pytest.approx(int(move * SIDE), abs=1.5) and pair.spots.turn < 0.5


@pytest.mark.parametrize("turn", [8.0, -30.0, 90.0])
def test_a_turned_field_is_named_with_its_turn(others, turn):
    planes = [*others, *crops(2, 200, 0.0, turn=turn)]
    (pair,), _ = image_twice.same_fields(kept(planes))
    assert pair.spots.turn == pytest.approx(abs(turn), abs=0.5)
    assert image_twice.same_fields(kept(planes, with_spots=False))[0] == []


def test_a_mirrored_field_is_no_match():
    first, second = crops(2, 200, 0.0)
    assert not match(groups_of(spots(first)), groups_of(spots(second[::-1]))).one_field


def test_spots_at_the_same_place_in_every_image_are_no_field():
    rng = np.random.default_rng(3)
    warm = rng.integers(0, SIDE, (60, 2))
    planes = rng.poisson(100, (12, SIDE, SIDE)).astype(np.uint16)
    planes[:, warm[:, 0], warm[:, 1]] = 4000
    images = kept(planes)
    assert match(*(groups_of(images[i].spots["A"]) for i in (0, 1))).one_field
    assert image_twice.same_fields(images)[0] == []


def test_noise_alone_has_no_spots():
    assert len(spots(np.random.default_rng(0).poisson(200, (512, 512)))) == 0


def test_images_of_another_pixel_size_are_not_compared(others):
    planes = [*others[:3], *crops(1, 200, 0.3)]
    pairs, reasons = image_twice.same_fields(kept(planes, sizes=[0, 0, 0, 0, 1]))
    assert pairs == [] and reasons == {"004": image_twice.OTHER_SIZE}


def test_images_are_compared_in_a_channel_that_both_have():
    first, second = crops(2, 200, 0.0, turn=90)
    images = []
    for i, planes in enumerate(({"A": first}, {"B": second, "A": second}, {"B": first})):
        light = {name: reduced(p) for name, p in planes.items()}
        image = LightImage(str(i), "r", (SIDE, SIDE), tuple(planes), light=light)
        images.append(Copies(image, {name: spots(p) for name, p in planes.items()}))
    pairs, _ = image_twice.same_fields(images)
    found = sorted((p.first, p.second, p.channel) for p in pairs)
    assert found == [("0", "1", "A"), ("1", "2", "B")]


# What quad_match_similarity of NucleiSky gives for these points: how many meet, the turn, the move.
@pytest.mark.parametrize(
    ("seed", "turn", "shift", "matched", "turned", "moved"),
    [
        (1, 0, (200, 60), 41, 0.25, 209.2),
        (2, 30, (20, -40), 74, 29.97, 42.3),
        (3, 90, (0, 0), 109, 90.02, 7.0),
        (4, 170, (100, 0), 83, 170.0, 62.3),
    ],
)
def test_the_matching_gives_what_nucleisky_gives(seed, turn, shift, matched, turned, moved):
    rng = np.random.default_rng(seed)
    first, angle = rng.uniform(0, 400, (120, 2)), np.radians(turn)
    turning = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    second = (first - 200) @ turning.T + 200 + shift + rng.normal(0, 0.3, (120, 2))
    second = second[((second >= 0) & (second <= 400)).all(1) & (rng.random(120) < 0.9)]
    images = [groups_of(first), groups_of(second)]
    found = match(*images)
    assert candidates(images) == [(0, 1)] and found.one_field and found.matched == matched
    assert found.turn == pytest.approx(turned, abs=0.4)
    assert found.move == pytest.approx(moved, abs=1)
    turning, start = found.onto  # where the middle of the first image is in the second
    middle = turning * complex(200, 200) + start
    assert middle == pytest.approx(complex(200 + shift[1], 200 + shift[0]), abs=1)


def test_the_small_copies_come_back_as_they_were_staged():
    copies = {"A": SmallCopy(None, spots(None)), "B": SmallCopy(reduced(Y), spots(Y % 9))}
    back = unpacked(json.loads(json.dumps(packed(copies))))
    assert back["A"].tiles is None and back["A"].spots.shape == (0, 2)
    assert np.array_equal(back["B"].tiles, copies["B"].tiles)
    assert np.array_equal(back["B"].spots, copies["B"].spots)


def test_how_a_pair_was_found_says_the_share_and_the_turn():
    by = {"matched": 40, "shared": 45, "share": 0.42, "turn": 17.2, "shift": 300}
    flag = Flag(("a", "b"), "A", 0.9, measure="same_field_twice", spots=by)
    words = "40 of 45 bright spots meet; about 42% of the field is in both"
    assert how_found(flag) == words + "; turned by 17 degrees"
    assert how_found(replace(flag, spots={**by, "turn": 0.3})) == words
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
    assert "one pixel size" in beside_text(result)
    assert "mosaic" in " ".join(finding(result).steps)
    shown = plan(inputs)
    made = {s.key: Picture(s, png=b"x") for s in shown}
    page = row_of(replace(inputs, pictures=made), "twice").part
    edges = [
        [tuple(map(float, at.split(","))) for at in points.split()]
        for points in re.findall(r'<polygon points="([^"]+)"', page.figure)
    ]
    assert len(edges) == 4 and "Yellow line" in page.legend
    on_first, on_second = (np.array(sorted(edge)) for edge in edges[:2])
    part = 100 * int(0.4 * SIDE) / SIDE  # the second image lies so much further right
    edge = np.array([[0, 0], [0, 100], [100, 0], [100, 100]])
    assert np.allclose(on_first, edge + [part, 0], atol=1)
    assert np.allclose(on_second, edge - [part, 0], atol=1)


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
