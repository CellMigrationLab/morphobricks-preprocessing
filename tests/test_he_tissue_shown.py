"""The stain maps and the excluded regions among ``tissue-mask``'s pictures (ADR 0015 I1).

What they show is what the run computed (``preview_he_tissue_mask`` gives the same arrays), the
same bytes on every route, and nothing else the command writes changes with them. Their legend
and caption (``inspection_key``) and the sums over any windows (``BlockSums``) are tested alone.
"""

from __future__ import annotations

import json
import struct
import zlib
from itertools import pairwise

import numpy as np
import pytest

pytest.importorskip("skimage")

from he_tissue_tiles_tree import IMAGE, he_like  # noqa: E402
from he_tissue_tree import identities, rgb_run, synthetic_he  # noqa: E402
from morphobricks_preprocessing import he_tissue_inspection as pictures  # noqa: E402
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing import he_tissue_shown as shown  # noqa: E402
from morphobricks_preprocessing import inspection_key as keyed  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_tiled import (  # noqa: E402
    TiledMemoryRefused,
    whole_plane_estimate,
)
from morphobricks_preprocessing.inspection_reduce import (  # noqa: E402
    BlockSums,
    Grid,
    RenderError,
    grid_within,
    reduce_array,
)
from morphobricks_preprocessing.inspection_render import (  # noqa: E402
    OVERLAY_PALETTE,
    colour_map,
)

KEY = "CTRL/rep1/single/a"


@pytest.fixture(autouse=True)
def verified(monkeypatch):
    monkeypatch.setattr(helper, "code_identities", identities)


def make(run, route="whole_plane", image=IMAGE, mask_id="HET", **options):
    options = {"memory_limit": 8 << 30, "geometry": TileGeometry(64, 50), **options}
    return he_tissue_mask(run, image, output_mask_id=mask_id, route=route, **options)


def decoded(data):
    """Return a PNG's pixels (the writer's own form: unfiltered rows, one IDAT)."""
    width, height, _, colour = struct.unpack(">IIBB", data[16:26])
    size = struct.unpack(">I", data[33:37])[0]
    rows = np.frombuffer(zlib.decompress(data[41 : 41 + size]), np.uint8).reshape(height, -1)
    return rows[:, 1:].reshape(height, width, 3 if colour == 2 else 1)


def picture(run, name, mask_id="HET"):
    """Return a picture without its band, the band and its ``inspection.json`` entry."""
    folder = run.masks_root / mask_id / "inspection"
    entry = json.loads((folder / "inspection.json").read_text("utf-8"))["files"][f"{KEY}/{name}"]
    pixels = decoded((folder / KEY / name).read_bytes())
    height, width = entry["size"]
    assert entry["key"]["size"] == list(pixels.shape[:2]) == [height + 144, max(width, 624)]
    return pixels[:height, :width], pixels[height:], entry


# What the pictures show -----------------------------------------------------------------------


@pytest.mark.parametrize("route", ["whole_plane", "tiled"])
def test_the_excluded_picture_colours_exactly_what_the_mask_leaves_out(tmp_path, route):
    run = rgb_run(tmp_path, {"a.tif": synthetic_he()[0]})
    preview = run.preview_he_tissue_mask(IMAGE, rule="he_tissue_v2")
    make(run, route, rule="he_tissue_v2")
    pixels, band, entry = picture(run, "excluded.png")
    green = np.repeat(preview.rgb[1][..., None], 3, axis=2)
    assert np.array_equal((pixels == green).all(axis=2), preview.components.keep)
    parts = preview.components
    for name, colour in (("nuclei", 1), ("red_cells", 5), ("background", 3)):
        inside = getattr(parts, name)
        assert inside.any()
        outlined = (pixels == OVERLAY_PALETTE[colour]).all(axis=2)
        assert outlined.any() and not (outlined & ~inside).any()
        assert (band == OVERLAY_PALETTE[colour]).all(axis=2).any()  # in the legend
    assert entry["source"]["regions"] == ["nuclei", "red_cells", "background"]
    assert (entry["source"]["mask"], entry["source"]["channel_index"]) == ("HET", 1)


@pytest.mark.parametrize("route", ["whole_plane", "tiled"])
def test_the_stain_maps_show_the_signals_the_rule_compared(tmp_path, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((200, 260), seed=4)})
    preview = run.preview_he_tissue_mask(IMAGE, rule="he_tissue_v2")
    make(run, route, rule="he_tissue_v2")
    for name, signal in (("stain_hematoxylin", preview.H), ("stain_eosin", preview.E)):
        pixels, _band, entry = picture(run, f"{name}.png")
        grey, limits = colour_map(reduce_array(signal)[0], "display_only")
        assert np.array_equal(pixels[..., 0], grey) and entry["colour_scale"] == "display_only"
        assert np.allclose(entry["limits"], limits, atol=1e-8)
        assert entry["source"]["rule"] == "he_tissue_v2"


def test_the_limit_is_the_rule_record_s_and_marked_only_on_the_scale():
    plane = np.linspace(0, 0.2, 900, dtype=np.float32).reshape(30, 30)
    none = np.zeros((30, 30), bool)
    parts = helper.TissueComponents(none, none, none, ~none)
    rule = helper.current_rule("he_tissue_v2")
    orange = OVERLAY_PALETTE[0]
    for limit, words, marked in ((0.05, "0.05 or more (orange mark)", True),
                                 (0.5, "0.5 or more (off this scale)", False)):  # fmt: skip
        rule["components"][0]["pixel"][0][2] = limit
        sums = shown.plane_shown(np.zeros((3, 30, 30), np.uint8), plane, plane, parts)
        made = shown.shown_pictures(sums, rule)["stain_hematoxylin"]()
        assert made.key.lines[0] == f"Nuclei: {words}."
        assert (decoded(made.png) == orange).all(axis=2).any() == marked


def test_the_eosin_caption_gives_the_red_cells_own_eosin_and_hematoxylin_limits():
    plane = np.linspace(0, 0.04, 900, dtype=np.float32).reshape(30, 30)
    none = np.zeros((30, 30), bool)
    parts = helper.TissueComponents(none, none, none, ~none)
    sums = shown.plane_shown(np.zeros((3, 30, 30), np.uint8), plane, plane, parts)
    made = shown.shown_pictures(sums, helper.current_rule("he_tissue_v2"))["stain_eosin"]()
    assert made.key.lines == (
        "Red blood cells: 0.06 or more (off this scale),",
        "strongly red, little hematoxylin (under 0.03).",
        "Limits are for single pixels; points are averages.",
        "Brighter = more stain. Scale set for this image.",
    )


@pytest.mark.parametrize(
    ("pair", "top"),
    [(("nuclei", "red_cells"), 5), (("nuclei", "background"), 3), (("red_cells", "background"), 3)],
)
def test_empty_space_is_drawn_on_top_then_red_cells(pair, top):
    area = np.zeros((30, 30), bool)
    area[10:20, 10:20] = True
    none = np.zeros((30, 30), bool)
    parts = {n: area if n in pair else none for n in ("nuclei", "red_cells", "background")}
    plane = np.zeros((30, 30), np.float32)
    sums = shown.plane_shown(np.full((3, 30, 30), 128, np.uint8), plane, plane,
                             helper.TissueComponents(**parts, keep=~area))  # fmt: skip
    made = shown.shown_pictures(sums, helper.current_rule("he_tissue_v2"))["excluded"]()
    assert tuple(decoded(made.png)[10, 10]) == OVERLAY_PALETTE[top]  # the shared outline


def test_the_legend_says_when_no_red_blood_cell_was_found(monkeypatch):
    names = []
    original = shown.render_named_regions

    def watched(reduced, regions, *rest):
        names.append([name for name, *_ in regions])
        return original(reduced, regions, *rest)

    monkeypatch.setattr(shown, "render_named_regions", watched)
    one, none = np.zeros((30, 30), bool), np.zeros((30, 30), bool)
    one[3, 3] = True
    plane = np.zeros((30, 30), np.float32)
    for red in (none, one):
        parts = helper.TissueComponents(none, red, none, ~red)
        sums = shown.plane_shown(np.zeros((3, 30, 30), np.uint8), plane, plane, parts)
        shown.shown_pictures(sums, helper.current_rule("he_tissue_v2"))["excluded"]()
    assert names == [["Nuclei", "Red blood cells (none)", "Empty space"],
                     ["Nuclei", "Red blood cells", "Empty space"]]  # fmt: skip


def test_a_tiled_plan_over_the_budget_says_how_to_need_less_memory(tmp_path):
    run = rgb_run(tmp_path, {"a.tif": he_like((200, 260), seed=4)})
    without = 'write no pictures: inspection = "none" (--inspection none)'
    for inspection in ("thumbnails", "none"):
        with pytest.raises(TiledMemoryRefused) as caught:
            make(run, "tiled", memory_limit=1 << 20, inspection=inspection)
        text = str(caught.value)
        assert ": Type --memory-limit " in text and "with one worker" in text
        assert without not in text  # even without pictures it would not fit


# Nothing else changes -------------------------------------------------------------------------


def test_every_route_budget_and_worker_count_writes_the_same_files(tmp_path):
    # Factors 2 (the channels) and 3 (the pictures with a legend) split the 300 px windows.
    shape = (1900, 1100)
    run = rgb_run(tmp_path, {"a.tif": he_like(shape, seed=8)})
    small = whole_plane_estimate(shape, white=True, inspection=True) - 1
    found = []
    for options in (
        {"route": "whole_plane"},
        {"route": "tiled", "geometry": TileGeometry(512, 300)},
        {"route": "tiled", "geometry": TileGeometry(700, 256, 3)},
        {"route": "auto", "memory_limit": small, "geometry": TileGeometry(512, 300)},
    ):
        made = make(run, **options)
        folder = run.masks_root / "HET"
        found.append({p.relative_to(folder): p.read_bytes() for p in folder.rglob("*.*")})
        folder.rename(tmp_path / f"kept{len(found)}")
    assert made.execution["route"] == "tiled"
    assert all(files == found[0] for files in found[1:]) and len(found[0]) == 12


@pytest.mark.parametrize("route", ["whole_plane", "tiled"])
def test_the_mask_and_its_line_are_the_same_with_and_without_pictures(tmp_path, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((200, 260), seed=4)})
    found = []
    for inspection in ("thumbnails", "none"):
        made = make(run, route, inspection=inspection)
        found.append((made.line, (run.masks_root / made.path).read_bytes()))
        (run.masks_root / "HET").rename(tmp_path / inspection)
    assert found[0] == found[1]


def test_a_folder_with_the_six_earlier_pictures_takes_new_images_and_is_not_changed(
    tmp_path, monkeypatch
):
    run = rgb_run(tmp_path, {f"{n}.tif": he_like((90, 80), seed=3) for n in "ab"})
    with monkeypatch.context() as earlier:  # as tissue-mask wrote before these pictures
        earlier.setattr(
            pictures, "INVENTORY", {k: pictures.INVENTORY[k] for k in ("input", "tissue")}
        )
        earlier.setattr(pictures, "shown_pictures", lambda sums, rule: {})
        pictures.declaration.cache_clear()
        make(run)
    pictures.declaration.cache_clear()
    folder = run.masks_root / "HET/inspection/CTRL/rep1/single"
    before = {p.name: p.read_bytes() for p in (folder / "a").iterdir()}
    assert len(before) == 6
    make(run, image="CTRL/rep1/b.tif")
    assert len(list((folder / "b").iterdir())) == 9
    again = make(run)
    assert not again.published and again.inspection_note is None
    assert {p.name: p.read_bytes() for p in (folder / "a").iterdir()} == before


# The legend and the sums ----------------------------------------------------------------------


def test_a_picture_with_its_band_stays_within_1024_pixels():
    for shape in ((2048, 2048), (1024, 1024), (881, 10), (880, 1024), (10, 5000), (30000, 20000)):
        grid = keyed.keyed_grid(shape)
        assert grid.shape[0] + keyed.KEY_ROWS <= 1024 and grid.shape[1] <= 1024
        smaller = grid.factor - 1
        if smaller:  # the smallest factor that fits
            assert -(-shape[0] // smaller) > 880 or -(-shape[1] // smaller) > 1024


def test_the_letters_are_fixed_and_a_text_that_cannot_be_drawn_is_refused():
    reduced = reduce_array(np.full((4, 4), 0.25, np.float32))[0]

    def band(title):
        key = keyed.Key(title, ())
        made = keyed.render_signal(reduced, "display_only", key, 1.0, off_scale=key)
        return decoded(made.png)[4:, :, 0]

    # "L": a full left column and a full bottom row of 5 x 7 dots, each 2 x 2 pixels
    letter = band("L")[8:22, 8:18] == 0
    assert letter[:, :2].all() and letter[12:, :].all() and letter.sum() == 4 * (7 + 4)
    assert len({band(c).tobytes() for c in keyed._LETTERS}) == len(keyed._LETTERS)
    assert len(keyed._DOTS) == 5 * len(keyed._LETTERS)
    for text in ("é", "a" * 52):
        with pytest.raises(RenderError):
            band(text)


def test_the_sums_do_not_depend_on_the_windows_and_refuse_a_plane_not_covered():
    rng = np.random.default_rng(5)
    grid = grid_within((101, 77), (30, 30))
    assert grid == Grid((101, 77), 4, (26, 20))
    for plane in (rng.random((101, 77), np.float32) * 1e-3 + 1e-7, rng.random((101, 77)) < 0.3,
                  rng.integers(0, 256, (101, 77), np.uint8)):  # fmt: skip
        found = []
        for rows, cols in (([0, 101], [0, 77]), ([0, 33, 50, 101], [0, 5, 6, 70, 77])):
            sums = BlockSums(grid)
            windows = [(*y, *x) for y in pairwise(rows) for x in pairwise(cols)]
            for y0, y1, x0, x1 in [*windows[::-1], windows[0]]:  # the first one again
                sums.add((y0, y1, x0, x1), plane[y0:y1, x0:x1])
            found.append(sums.reduced().values)
        assert np.array_equal(*found)
        blocks = [plane[y : y + 4, x : x + 4].mean(dtype=float) for y in range(0, 101, 4)
                  for x in range(0, 77, 4)]  # fmt: skip
        assert np.allclose(found[0].ravel(), blocks, rtol=0, atol=1e-9)
    sums = BlockSums(grid)
    sums.add((0, 50, 0, 77), np.zeros((50, 77), bool))
    with pytest.raises(RenderError, match="do not cover"):
        sums.reduced()
    with pytest.raises(RenderError, match="not finite"):
        sums.add((50, 101, 0, 77), np.full((51, 77), np.nan, np.float32))
