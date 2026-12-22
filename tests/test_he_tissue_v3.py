"""The rule ``he_tissue_v3``: all tissue, only the bare glass left out (v0.12.0).

``he_tissue_v2`` leaves out nuclei and red blood cells on purpose (it was written for fibre
measurements) and pale stroma by accident (its limit, ``max(OD) < 0.08``, is high): not a tissue
mask. v3 leaves out glass only.

- the record: one component, the white's share, v1 and v2 unchanged (their canonical digests);
- known answers: nuclei, red cells, pale stroma and a dark fold kept; glass, a large lumen and
  dust left out; a small gap filled; the same on white, grey, blue- and green-tinted glass;
- the limits: the 8-bit colours on each side of the OD limit, pieces of 799/800 and 199/200 px;
- the white is the glass's, not that of a few brighter, coloured pixels;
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
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import (  # noqa: E402
    DEFAULT_RULE,
    HE_TISSUE_V3,
    component_halo,
    joint_histogram,
    rule_record,
    white_from_histogram,
)
from morphobricks_preprocessing.he_tissue_tiled import (  # noqa: E402
    DEFAULT_MEMORY_LIMIT,
    tiled_halos,
    tiled_plan,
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
    put("pale stroma", disc(shape, (100, 90), 30), (240, 222, 235))  # max OD 0.060: v2 drops it
    put("nucleus", disc(shape, (180, 80), 7), NUCLEUS)
    put("red cell", disc(shape, (180, 120), 5), RED_CELL)
    put("fold", disc(shape, (180, 180), 25), (40, 10, 45))
    put("lumen", disc(shape, (100, 200), 30), (255, 255, 255))  # 2821 px
    put("gap", disc(shape, (100, 260), 8), (255, 255, 255))  # 197 px
    put("dust", disc(shape, (150, 350), 5), (90, 90, 90))  # 81 px, on the glass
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
            "pixel": [["max(OD_R,OD_G,OD_B)", "<", 0.04]],
            "cleanup": [
                ["open_disk_radius_px", 2],
                ["remove_pieces_smaller_than_px", 800],
                ["absorb_islands_smaller_than_px", 200],
            ],
        }
    ]
    assert v3["combine"] == "keep = not (background)"
    assert v3["white"]["share_of_brightest"] == 0.95
    assert "0.95 * percentile(R+G+B, 99.9" in v3["white"]["estimate"]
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
    for name in ("pale stroma", "nucleus", "red cell", "fold"):
        assert not keep[parts[name]].any(), name  # the fault v3 answers


def test_the_limits_of_the_rule_on_both_sides():
    shape = (200, 300)
    rgb = np.empty((*shape, 3), np.uint8)
    rgb[:] = PINK
    rgb[100:] = 255  # the glass
    inside = place(rgb, glass_piece(shape, 5, 5, 800), (255, 233, 255))  # OD 0.0392
    darker = place(rgb, glass_piece(shape, 5, 60, 800), (255, 232, 255))  # OD 0.0411
    small = place(rgb, glass_piece(shape, 5, 120, 799), (255, 255, 255))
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


# The white --------------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_the_white_is_the_median_of_the_pixels_near_the_brightest(seed):
    rgb = np.random.default_rng(seed).integers(150, 256, (97, 131, 3), dtype=np.uint8)
    flat = rgb.reshape(-1, 3).astype(np.int64)
    limit = 0.95 * np.percentile(flat.sum(axis=1), 99.9)
    expected = tuple(float(np.median(flat[flat.sum(axis=1) >= limit][:, c])) for c in range(3))
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    assert white_from_histogram(joint_histogram(pixels), len(flat), 0.95) == expected


def test_a_few_brighter_coloured_pixels_do_not_become_the_glass():
    # As on the Hamamatsu slide: glare inside the tissue is brighter and pinker than the glass,
    # so v2's white is pink and the green glass then reads as faintly stained.
    rgb, parts = section(GLASS["green"])
    rgb[55:65, 45:75] = (238, 219, 230)  # 300 px of 120 000
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    found = {
        rule: helper.rule_on_plane(pixels, helper.current_rule(rule), image="slide")
        for rule in (V3, "he_tissue_v2")
    }
    assert found[V3].white == GLASS["green"]
    assert found["he_tissue_v2"].white == (238, 219, 230)
    assert not found[V3].components.keep[parts["glass"]].any()


def test_glare_more_than_5_percent_brighter_than_the_glass_is_taken_as_the_white():
    # A stated limit: the glass is then outside the pixels looked at, and reads as tissue.
    rgb, parts = section((200, 210, 200))
    rgb[55:65, 45:75] = 255
    assert mask(rgb)[parts["glass"]].all()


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


def test_a_whole_slide_fits_the_default_memory_budget_as_v2_does():
    parts = {"band": 50 << 20, "block": 20 << 20, "output": 100 << 20, "cache": 64 << 20}
    plans = {
        rule: tiled_plan(
            (76288, 79872), tiled_halos(record(rule), image="slide"), white=True, tile=4096,
            sub_window=1024, workers=1, reads=parts, memory_limit=DEFAULT_MEMORY_LIMIT,
        ).memory_estimate
        for rule in (V3, "he_tissue_v2")
    }  # fmt: skip
    assert plans[V3] <= plans["he_tissue_v2"]
