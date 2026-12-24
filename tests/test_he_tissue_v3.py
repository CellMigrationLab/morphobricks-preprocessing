"""The rule ``he_tissue_v3``: every kind of tissue, only the bare glass left out (v0.12.0).

``he_tissue_v2`` leaves out nuclei and red blood cells on purpose (it was written for fibre
measurements) and pale stroma by accident (its limit, ``max(OD) < 0.08``, is high): not a tissue
mask. v3 leaves out glass only.

- the record: one component, how the glass is found, v1 and v2 unchanged (their canonical digests);
- known answers: nuclei, red cells, pale stroma and a dark fold kept; glass, a large lumen and
  dust left out; a small gap filled; the same on white, grey, blue- and green-tinted glass;
- the limits: the greys on each side of 3.5 % darker than the glass, pieces of 799/800
  and 199/200 px;
- the glass is the largest narrow peak: not glare, a white border or fill, a black fill or tissue;
- a crop of a real core (see ``test_he_tissue_v2.py``): every dark nuclear pixel kept;
- the tiled route writes the whole-plane route's mask byte for byte.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pytest
import tifffile
from scipy import ndimage

pytest.importorskip("skimage")

from he_tissue_tiles_tree import (  # noqa: E402
    IMAGE,
    bar,
    both_routes,
    he_like,
    place,
)
from he_tissue_tree import NUCLEUS, PINK, RED_CELL, disc, identities, rgb_run  # noqa: E402
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing import he_tissue_mask_array  # noqa: E402
from morphobricks_preprocessing.he_tissue_glass import plane_white  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import (  # noqa: E402
    DEFAULT_RULE,
    HE_TISSUE_V3,
    component_halo,
    joint_histogram,
    rule_record,
)
from test_he_tissue_v2 import blank, core_crop  # noqa: E402

V3 = HE_TISSUE_V3
GLASS = {
    "white": (255, 255, 255),
    "grey": (127, 135, 145),
    "blue": (135, 147, 167),  # core 1B_F3
    "green": (221, 228, 220),  # Hamamatsu-2
}


def record(rule):
    return rule_record(rule, hed_source="skimage.color.hed_from_rgb", hed_sha256="0" * 64)


def mask(rgb, rule=V3):
    return he_tissue_mask_array(rgb, rule=rule).mask


def grain(rgb, where):
    """Vary the colours at ``where``, as tissue's do: flat paint is one colour, like glass."""
    noise = np.random.default_rng(5).integers(-12, 13, rgb.shape) * where[..., None]
    rgb[:] = np.clip(rgb + noise, 0, 255)


def section(glass=GLASS["white"], shape=(300, 400)):
    """A pink section on glass, and its parts; colours are what the stain lets through."""
    light = np.array(glass, float) / 255
    rgb = np.empty((*shape, 3), np.uint8)
    rgb[:] = glass
    parts = {}

    def put(name, part, colour):
        parts[name] = place(rgb, part, np.rint(np.array(colour) * light))

    tissue = np.zeros(shape, bool)
    tissue[50:250, 40:300] = True
    put("stroma", tissue, PINK)
    put("pale stroma", disc(shape, (100, 90), 30), (240, 222, 235))  # 8.9 % darker: v2 drops it
    put("nucleus", disc(shape, (180, 80), 7), NUCLEUS)
    put("red cell", disc(shape, (180, 120), 5), RED_CELL)
    put("fold", disc(shape, (180, 180), 25), (40, 10, 45))
    put("lumen", disc(shape, (100, 200), 30), (255, 255, 255))  # 2821 px
    put("gap", disc(shape, (100, 260), 8), (255, 255, 255))  # 197 px
    put("dust", disc(shape, (150, 350), 5), (90, 90, 90))  # 81 px, on the glass
    grain(rgb, tissue & ~parts["lumen"] & ~parts["gap"])
    parts["glass"] = ~tissue & ~parts["dust"]
    return rgb, parts


def glass_piece(shape, top, left, size):
    """A union of disks of radius 2, so the opening keeps every pixel of it."""
    height, width = {800: (28, 29), 799: (22, 37)}[size]  # less 3 px a corner, or 6 px at one
    centres = np.zeros(shape, bool)
    centres[top + 2 : top + height - 2, left + 2 : left + width - 2] = True
    centres[top + 2, left + 2] = size == 800
    piece = ndimage.binary_dilation(centres, disc((5, 5), (2, 2), 2))
    assert piece.sum() == size
    return piece


# The record -------------------------------------------------------------------------------------


def test_v3_is_the_default_and_leaves_out_the_background_only():
    v3 = record(V3)
    assert DEFAULT_RULE == V3
    assert (v3["id"], v3["version"], v3["status"]) == ("he_tissue", 3, "provisional")
    assert v3["components"] == [
        {
            "name": "background",
            "pixel": [["(R+G+B)/glass(R+G+B), 1 where R=G=B=0", ">=", 0.965]],
            "cleanup": [
                ["open_disk_radius_px", 2],
                ["fill_gaps_smaller_than_px", 800],
                ["absorb_islands_smaller_than_px", 200],
            ],
        }
    ]
    assert v3["combine"] == "keep = not (background)"
    peak = {"band": 0.02, "least_share": 0.01, "largest_spread": 0.04, "least_of_brightest": 0.3}
    assert v3["white"]["peak"] == {**peak, "without": "the pixels at [255, 255, 255]"}
    assert v3["white"]["estimate"].startswith("glass: per channel, the median of the largest")
    assert component_halo(v3["components"][0]) == 4 + 799 + 199


@pytest.mark.parametrize(
    ("rule", "digest"),
    [
        ("he_tissue_v1", "5ea3e46aa8d4e64e3494efe9195a358313e658a84e85697cc8c9024c0620a7c4"),
        ("he_tissue_v2", "29c82ae77a776e70e6868a9d41ec2c96607edc2e0239b602d0b28067434b2f34"),
    ],
)
def test_the_earlier_rules_records_are_unchanged(rule, digest):
    # The digests of v0.11.3: a mask written then is still this same computation.
    text = json.dumps(record(rule), sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(text.encode()).hexdigest() == digest


# Known answers ----------------------------------------------------------------------------------


@pytest.mark.parametrize("glass", GLASS)
def test_all_tissue_is_kept_and_glass_left_out_on_any_glass(glass):
    rgb, parts = section(GLASS[glass])
    keep = mask(rgb)
    for name in ("pale stroma", "nucleus", "red cell", "fold", "gap"):
        assert keep[parts[name]].all(), name
    for name in ("lumen", "glass", "dust"):
        assert not keep[parts[name]].any(), name
    assert np.array_equal(keep, ~(parts["glass"] | parts["lumen"] | parts["dust"]))


def test_v2_leaves_out_what_v3_keeps():
    rgb, parts = section()
    keep = mask(rgb, "he_tissue_v2")
    for name in ("nucleus", "red cell", "fold"):
        assert not keep[parts[name]].any(), name  # the fault v3 answers
    assert not keep[parts["pale stroma"]].all()


def test_the_limits_of_the_rule_on_both_sides():
    shape = (200, 300)
    rgb = np.empty((*shape, 3), np.uint8)
    rgb[:] = PINK
    grain(rgb, np.ones(shape, bool))
    rgb[100:] = 254  # the glass
    inside = place(rgb, glass_piece(shape, 5, 5, 800), (255, 226, 255))  # 736 / 762 = 0.9659
    darker = place(rgb, glass_piece(shape, 5, 60, 800), (255, 225, 255))  # 735 / 762 = 0.9646
    small = place(rgb, glass_piece(shape, 5, 120, 799), (254, 254, 254))
    kept, dropped = bar(shape, 140, 10, 200), bar(shape, 170, 10, 199)
    for piece in (kept, dropped):  # three pixels wide, or the opening of the glass covers them
        piece[:] = False
    kept[130:140, 10:30] = True  # 200 px
    dropped[160:170, 10:30] = True
    dropped[160, 10] = False  # 199 px
    place(rgb, kept | dropped, NUCLEUS)
    keep = mask(rgb)
    assert not keep[inside].any() and keep[darker].all() and keep[small].all()
    assert keep[kept].all() and not keep[dropped].any()


@pytest.mark.parametrize("glass", GLASS)
@pytest.mark.parametrize("noise", [0, 2])
def test_a_blank_slide_keeps_nothing(glass, noise):
    colour = GLASS[glass]
    assert not mask(blank(colour, noise)).any()


# The glass --------------------------------------------------------------------------------------


def glass_of(rgb, rule=V3):
    joint = joint_histogram(np.ascontiguousarray(np.moveaxis(rgb, -1, 0)))
    return plane_white(joint, record(rule))


@pytest.mark.parametrize("glass", GLASS)
def test_the_glass_is_found_with_its_noise(glass):
    rgb, parts = section(GLASS[glass])
    noise = np.random.default_rng(1).integers(-2, 3, rgb.shape)
    rgb = np.clip(rgb + noise * parts["glass"][..., None], 0, 255).astype(np.uint8)
    white, found = glass_of(rgb)
    assert found and np.abs(np.array(white) - GLASS[glass]).max() <= 2


@pytest.mark.parametrize("glass", ["grey", "blue", "green"])
@pytest.mark.parametrize("fill", ["white border", "white fifth", "glare", "black fifth"])
def test_filling_and_glare_are_not_the_glass(glass, fill):
    rgb, parts = section(GLASS[glass])
    expected = mask(rgb)
    part = np.zeros(rgb.shape[:2], bool)
    if fill == "white border":
        part[:5] = part[-5:] = part[:, :5] = part[:, -5:] = True
    elif fill == "glare":
        part[55:65, 45:75] = True  # in the tissue
    else:
        part[:, 320:] = True
    rgb[part] = 0 if fill == "black fifth" else 255
    assert glass_of(rgb) == (GLASS[glass], True)
    assert np.array_equal(mask(rgb)[~part], expected[~part]) or fill == "glare"
    assert not mask(rgb)[parts["glass"] & ~part].any()


@pytest.mark.parametrize("level", [244, 247, 249])
@pytest.mark.parametrize("noise", [0, 1.5, 2.5])
def test_white_filling_larger_than_a_nearly_white_glass_is_not_the_glass(level, noise):
    # Review of PR #865: pure white outnumbered a glass of 243 to 249, and all of it was kept.
    rgb = np.full((600, 1000, 3), float(level)) + np.random.default_rng(0).normal(
        0, noise, (600, 1000, 1)
    )
    rgb = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    rgb[200:400, 50:250] = (200, 120, 170)
    rgb[:, 400:] = 255
    keep = mask(rgb)
    assert keep[203:397, 53:247].all() and keep.mean() < 0.0675


@pytest.mark.parametrize("shape", [(300, 400), (700, 900)])
def test_a_black_fill_is_empty_space_on_both_routes(tmp_path, shape):
    # Review of PR #865: the canvas of a stitched image is exact black.
    rgb, _parts = section(GLASS["grey"], shape=shape)
    expected = mask(rgb)
    rgb[:, 320:] = 0
    keep = mask(rgb)
    assert not keep[:, 320:].any() and np.array_equal(keep[:, :310], expected[:, :310])
    found = both_routes(tmp_path, rgb, V3, TileGeometry(512, 300))
    assert found["whole_plane"][:2] == found["tiled"][:2]


def test_dark_tissue_and_small_black_spots_are_kept():
    rgb, parts = section(GLASS["grey"])
    rgb[parts["fold"]] = (1, 0, 0)  # as dark as tissue gets, not filling
    rgb[100:110, 60:70] = 0  # under 800 px, in the tissue
    keep = mask(rgb)
    assert keep[parts["fold"]].all() and keep[100:110, 60:70].all()


def test_a_saturated_scan_takes_pure_white_as_its_glass():
    rgb, parts = section((251, 251, 251))
    rgb[:, :39] = 255  # most of the glass clipped
    rgb[:, 305:] = 255
    assert glass_of(rgb) == ((255, 255, 255), True)
    assert not mask(rgb)[parts["glass"]].any()


def test_glare_brighter_and_pinker_than_the_glass_is_v2s_white_only():
    # As on the Hamamatsu slide: v2's white is pink and the green glass reads as faintly stained.
    rgb, _parts = section(GLASS["green"])
    rgb[55:65, 45:75] = (238, 219, 230)  # 300 px of 120 000
    assert glass_of(rgb)[0] == GLASS["green"]
    assert glass_of(rgb, "he_tissue_v2")[0] == (238, 219, 230)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_without_a_peak_the_white_is_that_of_the_brightest_pixels(seed):
    rgb = np.random.default_rng(seed).integers(150, 256, (97, 131, 3), dtype=np.uint8)
    flat = rgb.reshape(-1, 3).astype(np.int64)
    limit = 0.95 * np.percentile(flat.sum(axis=1), 99.9)
    expected = tuple(float(np.median(flat[flat.sum(axis=1) >= limit][:, c])) for c in range(3))
    assert glass_of(rgb) == (expected, False)


def test_uneven_light_is_not_solved():
    # A stated limit (docs/advanced/masks.md), held here so that a change of it is seen.
    rgb, parts = section(GLASS["grey"], shape=(300, 800))
    light = np.linspace(1, 0.8, 800)[None, :, None]
    assert mask(np.rint(rgb * light).astype(np.uint8))[parts["glass"]].mean() > 0.1


# A real core ------------------------------------------------------------------------------------


def test_a_real_core_keeps_its_nuclei_and_leaves_out_its_glass():
    rgb = core_crop()
    dark = rgb[..., 0] < 80  # the audits' nuclear pixels
    assert dark.sum() > 1000
    assert mask(rgb, "he_tissue_v2")[dark].mean() < 0.1
    keep = mask(rgb)
    assert keep[dark].all()
    assert not keep[:120, :90].any()  # the glass left of the core


# The run's routes, record and pictures ----------------------------------------------------------


def test_the_components_a_rule_does_not_exclude_are_empty():
    found = he_tissue_mask_array(section()[0]).record.fractions
    assert found["nuclei"] == found["red_cells"] == 0.0
    assert found["kept"] + found["background"] == 1.0


@pytest.mark.parametrize("grey", [False, True])
def test_the_tiled_route_equals_the_whole_plane_route(tmp_path, grey):
    rgb = he_like((2600, 2700), seed=3, grey=grey)
    found = both_routes(tmp_path, rgb, V3, TileGeometry(512, 300), workers=3)
    assert found["whole_plane"][0] == found["tiled"][0]
    assert found["whole_plane"][1] == found["tiled"][1]
    assert found["tiled"][2].execution["halos"] == {"background": 1002}
    assert 0.2 < found["tiled"][2].fractions["kept"] < 0.95


@pytest.mark.parametrize("route", ["whole_plane", "tiled"])
def test_pieces_on_tile_borders_are_as_on_the_whole_plane(tmp_path, route):
    shape = (700, 700)
    rgb = np.full((*shape, 3), 255, np.uint8)
    answers = {}
    for index, (size, kept) in enumerate(((199, False), (200, True))):
        for place_at, (y, x) in enumerate(((95, 90), (195, 190), (0, 400), (690, 500))):
            part = np.zeros(shape, bool)
            top, left = min(y + 200 * index * (y not in (0, 690)), 690), x + 100 * index
            part[top : top + 10, left : left + 20] = True
            part[top, left] = size == 200
            answers[size, place_at] = (place(rgb, part, NUCLEUS), kept)
    run = rgb_run(tmp_path, {"a.tif": rgb})
    result = he_tissue_mask(run, IMAGE, output_mask_id="HET", rule=V3, route=route,
                            memory_limit=8 << 30, geometry=TileGeometry(97, 100))  # fmt: skip
    keep = tifffile.imread(run.masks_root / result.path).astype(bool)
    for name, (part, kept) in answers.items():
        assert keep[part].all() if kept else not keep[part].any(), name


@pytest.mark.parametrize("route", ["whole_plane", "tiled"])
def test_the_pictures_show_the_empty_space_only(tmp_path, monkeypatch, route):
    monkeypatch.setattr(helper, "code_identities", identities)
    run = rgb_run(tmp_path, {"a.tif": section()[0]})
    he_tissue_mask(run, IMAGE, output_mask_id="HET", route=route, memory_limit=8 << 30,
                   geometry=TileGeometry(97, 100))  # fmt: skip
    folder = run.masks_root / "HET" / "inspection"
    files = json.loads((folder / "inspection.json").read_text("utf-8"))["files"]
    left_out = files["CTRL/rep1/single/a/excluded.png"]
    assert left_out["source"]["regions"] == ["background"]
    assert left_out["source"]["rule"] == V3
    assert not any("Overlaps" in line for line in left_out["key"]["lines"])
    for stain in ("hematoxylin", "eosin"):
        lines = files[f"CTRL/rep1/single/a/stain_{stain}.png"]["key"]["lines"]
        assert lines[0] == "For information: this rule does not use the stains,"
        assert not any("Limits" in line for line in lines)
