"""One field in two images, moved, turned or in part, found by its spots (:mod:`.image_points`).

The images are those of :mod:`test_image_checks`: made-up cells, with the noise of a camera.
"""

from __future__ import annotations

import json
from functools import partial

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import image_twice
from morphobricks_preprocessing.illumination import LightImage, TileMeans
from morphobricks_preprocessing.image_points import candidates, groups_of, match, reductions, spots
from morphobricks_preprocessing.image_twice import Copies
from morphobricks_preprocessing.manifest import FileEntry
from morphobricks_preprocessing.run import resume
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run.spot_stain import SAMPLE, SpotStain
from morphobricks_preprocessing.small_copy import SmallCopy, packed, unpacked
from test_illumination import reduced
from test_image_checks import CYX, SIDE, Y, field, taken, usual
from test_image_twice import crops, kept
from tiff_tree import write_data


@pytest.fixture(scope="module")
def others():
    return [taken(field(200 + i), i)[0] for i in range(12)]


def places(seed, count, side=SIDE):
    return np.random.default_rng(seed).uniform(0, side, (count, 2))


def drawn(cells, side, seed):
    """Return the image a camera takes of round cells at ``(row, column)`` places."""
    signal, grid = np.zeros((side, side)), np.arange(side)
    for y, x in cells:
        signal += np.outer(*(np.exp(-((grid - at) ** 2) / 32) for at in (y, x)))
    return np.random.default_rng(seed).poisson(150 + 900 * signal).astype(np.uint16)


def kept_whole(planes):
    """Return what a run keeps of images of any size and, as a mapping, of any channels."""
    planes = [plane if isinstance(plane, dict) else {"A": plane} for plane in planes]
    sizes = [next(iter(of.values())).shape for of in planes]
    images = []
    for i, (of, size, by) in enumerate(zip(planes, sizes, reductions(sizes), strict=True)):
        small = {n: TileMeans(size, p.dtype, tuple(s // by for s in size)) for n, p in of.items()}
        for name, means in small.items():
            means.add(0, 0, of[name])
        light = LightImage(
            f"{i:03}", "", size, tuple(of), light={n: reduced(p) for n, p in of.items()}
        )
        images.append(Copies(light, {n: spots(m.means()) for n, m in small.items()}, 0, by))
    return images


@pytest.mark.parametrize(("move", "share"), [(0.0, 1.0), (0.3, 0.7), (0.5, 0.5), (0.65, 0.35)])
def test_a_field_shared_in_part_is_named_with_its_share(others, move, share):
    (pair,), reasons, *_ = image_twice.same_fields(kept([*others, *crops(1, 200, move)]))
    assert (pair.first, pair.second, reasons) == ("012", "013", {})
    assert pair.spots.share == pytest.approx(share, abs=0.12)
    assert pair.spots.move == pytest.approx(int(move * SIDE), abs=1.5) and pair.spots.turn < 0.5


@pytest.mark.parametrize("turn", [8.0, -30.0, 90.0])
def test_a_turned_field_is_named_with_its_turn(others, turn):
    planes = [*others, *crops(2, 200, 0.0, turn=turn)]
    (pair,), _, *_ = image_twice.same_fields(kept(planes))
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


def test_an_image_mostly_of_one_value_has_only_its_real_spots():
    plane = np.full((300, 300), 1234.5)
    assert len(spots(plane)) == 0
    plane[40:44, 50:54] = plane[200:204, 90:94] = 9000
    assert sorted(map(tuple, spots(plane).round())) in (
        [(41, 51), (201, 91)],
        [(42, 52), (202, 92)],
    )


def test_images_of_another_pixel_size_are_not_compared(others):
    planes = [*others[:3], *crops(1, 200, 0.3), others[3]]
    pairs, reasons, *_ = image_twice.same_fields(kept(planes, sizes=[0, 0, 0, 0, 1, 1]))
    assert pairs == [] and reasons == dict.fromkeys(["004", "005"], image_twice.OTHER_SIZE)


def test_images_of_one_pixel_size_are_reduced_alike_unless_far_larger():
    whole, crop, mosaic = (1080, 1080), (540, 400), (9000, 9000)
    assert reductions([whole, whole, crop, mosaic]) == [2, 2, 2, 18]


@pytest.mark.parametrize("side", [768, 512, 400])
def test_a_crop_is_found_in_the_larger_image(side):
    large = [drawn(places(i, 80, 1024), 1024, i) for i in range(6)]
    large.append(large[2][200 : 200 + side, 150 : 150 + side])
    (pair,), reasons, *_ = image_twice.same_fields(kept_whole(large))
    assert (pair.first, pair.second, reasons) == ("002", "006", {})
    assert pair.spots.share == pytest.approx((side / 1024) ** 2, abs=0.12)


def test_a_crop_too_small_to_compare_is_said():
    large = [drawn(places(i, 500, 1024), 1024, i) for i in range(4)]
    crop = large[2][200:400, 200:400]
    pairs, reasons, *_ = image_twice.same_fields(kept_whole([*large, crop, crop[::-1]]))
    assert pairs == [] and reasons == dict.fromkeys(["004", "005"], image_twice.IMAGE_SIZE)


def test_a_field_with_another_stain_or_an_empty_channel_is_named_in_place():
    rng = np.random.default_rng(0)
    planes = [{"A": taken(field(i), i)[0], "B": taken(field(50 + i), i)[0]} for i in range(12)]
    planes[1] = {"A": taken(field(0), 90)[0], "B": taken(field(80), 90)[0]}
    planes[3] = {"A": taken(field(2), 91)[0], "B": rng.poisson(100, (SIDE, SIDE)).astype("u2")}
    pairs, _, *_ = image_twice.same_fields(kept_whole(planes))
    found = {(p.first, p.second): (p.channel, p.alike) for p in pairs}
    assert found == {("000", "001"): ("A", ("A",)), ("002", "003"): ("A", ("A",))}
    assert next(p for p in pairs if p.first == "000").differ == ("B",)


def test_few_cells_at_the_same_place_are_said_and_not_named():
    planes = [drawn(places(i, 12), SIDE, i) for i in [*range(11), 10]]
    planes[-1] = drawn(places(10, 12), SIDE, 99)
    pairs, reasons, *_ = image_twice.same_fields(kept_whole(planes))
    assert pairs == [] and reasons == dict.fromkeys(["010", "011"], image_twice.IN_PLACE)


def test_images_without_signal_among_ordinary_ones_are_not_named(others):
    empty = np.random.default_rng(0).poisson(200, (4, SIDE, SIDE)).astype("u2")
    pairs, reasons, *_ = image_twice.same_fields(kept([*others, *empty]))
    assert pairs == [] and reasons == {f"{12 + i:03}": image_twice.EMPTY for i in range(4)}


def test_an_image_with_too_few_spots_in_the_channel_compared_is_said(others):
    images = [{"A": plane, "B": plane // 2} for plane in others[:6]]
    images[5]["A"] = np.random.default_rng(0).poisson(200, (SIDE, SIDE)).astype("u2")
    whole = [i._replace(spots={"A": i.spots["A"]}) for i in kept_whole(images)]
    assert image_twice.same_fields(whole)[:2] == ([], {"005": image_twice.FEW_SPOTS})


@pytest.mark.parametrize("stopped", [False, True])
def test_the_spots_add_no_file_to_a_finished_run(tmp_path, monkeypatch, stopped):
    names = []
    for with_spots in (True, False):
        root, out = tmp_path / str(with_spots) / "exp", tmp_path / str(with_spots) / "out"
        for path, pixels in usual(count=3).items():
            write_data(root / path, pixels, "CYX")
        read, left = resume._read_file, [2]

        def reading(*args, read=read, left=left):
            left[0] -= 1
            if stopped and left[0] == 0:
                raise MemoryError("simulated")
            return read(*args)

        with monkeypatch.context() as patch:
            patch.setattr(resume, "_read_file", reading)
            if not with_spots:
                patch.setattr(resume.SpotStain, "wanted", lambda self, path: {})
            if stopped:
                with pytest.raises(MemoryError):
                    run_described(root, CYX, output_folder=out)
            assert run_described(root, CYX, output_folder=out).written
        report = json.loads((out / "discovery_report.json").read_text())
        assert len(report[image_twice.FIELD]["spots"]) == (6 if with_spots else 0)
        assert len(report["resumed"]) == (1 if stopped else 0)
        names.append(sorted(str(p.relative_to(out)) for p in out.rglob("*")))
    assert names[0] == names[1] and not any(".staging" in name for name in names[0])


def test_a_field_taken_four_times_and_a_mosaic_are_all_linked(others):
    cells = places(1, 300, 700)
    moves = [
        (0, 0),
        (20, 9),
        (-15, 30),
        (3, -25),
        (0, 150),
        (0, -150),
    ]  # the last two share nothing
    planes = [drawn(cells - 220 - np.array(move), SIDE, i) for i, move in enumerate(moves)]
    pairs, reasons, *_ = image_twice.same_fields(kept([*others, *planes]))
    assert len(pairs) == 5 and reasons == {}


def test_images_are_compared_in_a_channel_that_both_have():
    first, second = crops(2, 200, 0.0, turn=90)
    images = []
    for i, planes in enumerate(({"A": first}, {"B": second, "A": second}, {"B": first})):
        light = {name: reduced(p) for name, p in planes.items()}
        image = LightImage(str(i), "r", (SIDE, SIDE), tuple(planes), light=light)
        images.append(Copies(image, {name: spots(p) for name, p in planes.items()}))
    pairs, _, *_ = image_twice.same_fields(images)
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
    assert candidates(images)[0] == [(0, 1)] and found.one_field and found.matched == matched
    assert found.turn == pytest.approx(turned, abs=0.4)
    assert found.move == pytest.approx(moved, abs=1)


def entries_of(rows, planes=1):
    """Return manifest entries of images ``condition/repeat/name``, from their channels."""
    return {
        p: FileEntry(
            p,
            1,
            1,
            (*p.split("/")[:2], ""),
            "CYX",
            roles=("C", "Y", "X"),
            shape=(len(c), SIDE, SIDE),
            plane_count=planes,
            channel_ids=c,
        )
        for p, c in rows.items()
    }


def test_spots_are_looked_for_in_one_channel_after_a_sample():
    rows = {f"c/r/{i:02}": ("A", "B") for i in range(SAMPLE + 4)} | {"c/r/98": ("A", "C")}
    films = entries_of({"c/r/film": ("A", "B")}, planes=4)
    stain = SpotStain(films | entries_of(rows), [*films, *rows])
    apart, close = np.argwhere(np.ones((5, 5))) * 40.0, np.argwhere(np.ones((5, 5))) * 4.0
    copies = {"A": SmallCopy(None, close), "B": SmallCopy(None, apart)}
    assert sorted(stain.order) == sorted([*films, *rows])
    for path in stain.order[:SAMPLE]:
        assert stain.wanted(path) == {"A": 1, "B": 1}
        stain.seen(path, {} if path == stain.order[0] else copies)  # one could not be read
    assert stain.wanted("c/r/10") == {"B": 1} and stain.wanted("c/r/film") == {}
    assert stain.wanted("c/r/98") == {"A": 1, "C": 1}  # it has no such channel
    left = stain.only("c/r/10", copies)
    assert (len(left["A"].spots), len(left["B"].spots)) == (0, 25)


@pytest.mark.parametrize("conditions", [1, 3, 20])
def test_the_sample_is_spread_over_conditions_and_repeats(conditions):
    rows = {f"{c:02}/{r}/{i}": ("A",) for c in range(conditions) for r in "xyz" for i in range(9)}
    order = SpotStain(entries_of(rows), list(rows)).order
    places = [tuple(p.split("/")[:2]) for p in order[:SAMPLE]]
    assert len({c for c, _ in places}) == min(conditions, SAMPLE)
    assert {r for _, r in places} == set("xyz")
    assert len(set(places)) == min(3 * conditions, SAMPLE)


def test_the_channel_with_the_spots_depends_on_the_list_of_images_only(tmp_path, monkeypatch):
    images = usual(count=6)
    for path in [p for p in images if "/r1/" in p]:
        images[path][0] = 100  # no stain in the repeat that comes first
    images["ctrl/r2/d1/turn.tif"] = np.stack([np.rot90(p) for p in images["ctrl/r2/d1/2.tif"]])
    images["ctrl/r2/d1/turn.tif"][:, :9] = 100  # not the same pixels
    read, found = resume._read_file, []

    def stopped(path, *args):
        if path.name == "turn.tif":
            raise MemoryError("simulated")
        return read(path, *args)

    for name, workers in (("one", 1), ("four", 4), ("resumed", 1)):
        folder = tmp_path / name
        for path, pixels in images.items():
            write_data(folder / "exp" / path, pixels, "CYX")
        mode = RunMode("restart", workers=workers)
        run = partial(run_described, folder / "exp", CYX, output_folder=folder / "out", mode=mode)
        if name == "resumed":
            with monkeypatch.context() as patch, pytest.raises(MemoryError):
                patch.setattr(resume, "_read_file", stopped)
                run()
        run()
        report = json.loads((folder / "out" / "discovery_report.json").read_text())
        found.append((report[image_twice.FIELD], (folder / "out/image_qc.csv").read_bytes()))
    assert len(report["resumed"]) == len(images) - 1
    assert found[0] == found[1] == found[2]
    (pair,) = found[0][0]["pairs"]
    assert round(pair["spots"]["turn"]) == 90


def test_the_small_copies_come_back_as_they_were_staged():
    copies = {"A": SmallCopy(None, spots(None)), "B": SmallCopy(reduced(Y), spots(Y % 9), 3)}
    back = unpacked(json.loads(json.dumps(packed(copies))))
    assert back["A"].tiles is None and back["A"].spots.shape == (0, 2)
    assert np.array_equal(back["B"].tiles, copies["B"].tiles)
    assert (back["A"].by, back["B"].by) == (1, 3)
    assert np.array_equal(back["B"].spots, copies["B"].spots)


def test_the_most_alike_pair_under_the_limit_is_kept_with_the_number_of_pairs(others):
    fields = image_twice.same_fields(kept(others))
    assert fields.pairs == [] and fields.compared == len(others) * (len(others) - 1) // 2
    assert fields.closest is None or not fields.closest.spots.one_field
