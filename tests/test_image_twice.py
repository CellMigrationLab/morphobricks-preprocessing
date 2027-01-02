"""The same field in two images (:mod:`.image_twice`, :mod:`.image_points`): found, or silent."""

from __future__ import annotations

import re
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import ndimage

from morphobricks_preprocessing import image_twice
from morphobricks_preprocessing.illumination import GRID, LightImage
from morphobricks_preprocessing.image_checks import beside_text, finding, how_found, image_checks
from morphobricks_preprocessing.image_checks_model import Flag
from morphobricks_preprocessing.image_points import spots
from morphobricks_preprocessing.image_twice import Copies
from morphobricks_preprocessing.report_page_images import _edges
from morphobricks_preprocessing.report_page_model import Picture
from morphobricks_preprocessing.report_page_shots import plan
from report_page_fixtures import row_of
from test_illumination import reduced
from test_image_checks import SIDE, checked, field, taken, usual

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
    pairs, reasons, *_ = image_twice.same_fields(small(field(i, count) for i in range(30)))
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
    pairs, reasons, *_ = image_twice.same_fields(images)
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


# What quad_match_similarity of NucleiSky gives for these points: how many meet, the turn, the move.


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


def test_the_edge_of_a_crop_is_drawn_on_the_whole_image():
    files = [
        SimpleNamespace(relative_path=path, shape=(side, side), roles=("Y", "X"))
        for path, side in (("crop", 50), ("whole", 100))
    ]
    inputs = SimpleNamespace(manifest=SimpleNamespace(files=files))
    flag = Flag(("crop", "whole"), "A", 1.0, spots={"share": 1.0, "onto": [0.0, 20.0, 30.0]})
    on_whole = _edges(inputs, flag)[1]
    assert np.allclose(on_whole, [(0.2, 0.3), (0.7, 0.3), (0.7, 0.8), (0.2, 0.8)])
    files[1].shape = (50, 50)
    assert _edges(inputs, flag) == ((), ())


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
