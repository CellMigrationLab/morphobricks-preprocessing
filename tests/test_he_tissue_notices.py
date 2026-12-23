"""What ``tissue-mask`` tells its user: memory it had to save, and masks to look at (v0.12.0).

- a plan over the memory limit takes a smaller read cache, then fewer workers, never more
  memory; the mask, its line and its pictures are the same, and the command says what was used;
- what still does not fit is refused with the ``--memory-limit`` to type, which is then enough;
- a warning, never a refusal, when nearly the whole image is kept and when no glass is found.
"""

from __future__ import annotations

import html
import re
from functools import partial

import numpy as np
import pytest

pytest.importorskip("skimage")

from he_tissue_tiles_tree import IMAGE, both_routes, he_like  # noqa: E402
from he_tissue_tree import PINK, rgb_run  # noqa: E402
from morphobricks_preprocessing import he_tissue_mask_array  # noqa: E402
from morphobricks_preprocessing import he_tissue_route as route_module  # noqa: E402
from morphobricks_preprocessing.cli import main  # noqa: E402
from morphobricks_preprocessing.cli_run_options import parse_size  # noqa: E402
from morphobricks_preprocessing.he_tissue_glass import (  # noqa: E402
    NEARLY_ALL,
    find_glass,
    tissue_warnings,
)
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import joint_histogram  # noqa: E402
from morphobricks_preprocessing.he_tissue_tiled import (  # noqa: E402
    DEFAULT_MEMORY_LIMIT,
    TiledMemoryRefused,
    fitted_plan,
    fitted_words,
    tiled_plan,
)
from morphobricks_preprocessing.notebook_tissue_advanced import in_card_words  # noqa: E402

MIB = 2**20
SLIDE = (32914, 46000)  # CMU-1's plane; the reads below are its header's
READS = {"band": 36 * MIB, "block": 5 * MIB, "output": 4 * MIB, "cache": 128 * MIB}
HOW = {"white": True, "tile": 4096, "sub_window": 1024}


def slide_plan(workers=1, limit=DEFAULT_MEMORY_LIMIT, inspection=126 * MIB):
    reads = {**READS, "inspection": inspection, "image": "slide.svs"}
    planned = partial(tiled_plan, SLIDE, {"background": 1002}, memory_limit=limit, **HOW)
    return fitted_plan(planned, workers, reads)


# The memory -------------------------------------------------------------------------------------


@pytest.mark.parametrize("workers", [1, 4])
def test_a_whole_slide_fits_the_default_memory_limit(workers):
    plan = slide_plan(workers)
    assert plan.memory_estimate <= plan.memory_limit == DEFAULT_MEMORY_LIMIT
    assert (plan.workers, plan.workers_asked, plan.tile) == (1, workers, 4096)
    assert 0 < plan.parts["reader cache"] < plan.cache_asked == READS["cache"]
    asked = tiled_plan(
        SLIDE, {"background": 1002}, workers=1, memory_limit=DEFAULT_MEMORY_LIMIT,
        reads={**READS, "inspection": 126 * MIB}, **HOW,
    )  # fmt: skip
    assert asked.memory_estimate > DEFAULT_MEMORY_LIMIT  # as asked it did not fit


def test_the_cache_shrinks_first_then_a_worker_goes():
    full = slide_plan(2, limit=8 << 30).memory_estimate
    assert slide_plan(2, limit=full).parts["reader cache"] == READS["cache"]
    less = slide_plan(2, limit=full - 96 * MIB)
    assert (less.workers, less.parts["reader cache"]) == (2, 32 * MIB)  # a quarter: the least
    fewer = slide_plan(2, limit=full - 96 * MIB - 1)
    assert (fewer.workers, fewer.parts["reader cache"]) == (1, READS["cache"])


@pytest.mark.parametrize("inspection", [0, 126 * MIB])
def test_a_refusal_starts_with_a_memory_limit_that_is_enough(inspection):
    with pytest.raises(TiledMemoryRefused) as caught:
        slide_plan(4, limit=700 * MIB, inspection=inspection)
    text = str(caught.value)
    typed, python = re.match(
        r"slide.svs: Type --memory-limit (\w+) \(memory_limit=(\d+) in Python\)\. ", text
    ).groups()
    assert parse_size(typed) == int(python)
    assert slide_plan(4, limit=int(python), inspection=inspection).workers == 1
    need, limit = re.search(r"it needs ([\d,]+) MiB .* memory limit of ([\d,]+) MiB", text).groups()
    assert int(need.replace(",", "")) > int(limit.replace(",", "")) == 700
    assert "--inspection none" not in text  # it would not be enough here
    card = in_card_words(text)
    assert card.startswith("slide.svs: Set the Memory budget under Advanced to ")
    assert "--" not in card and "memory_limit" not in card


def test_a_refusal_offers_no_pictures_only_when_that_is_enough():
    with pytest.raises(TiledMemoryRefused, match="--inspection none"):
        slide_plan(limit=850 * MIB)
    assert slide_plan(limit=850 * MIB, inspection=0).workers == 1


def test_the_mask_is_the_same_with_less_memory_and_the_budget_is_kept(tmp_path):
    run = rgb_run(tmp_path, {"a.tif": he_like((700, 800), seed=6)})
    # a compressed copy has pieces to cache; the plan is made to fit just under what was asked
    geometry = TileGeometry(256, 128, 4)
    made = {}
    limits = {"asked": 8 << 30}
    for name in ("asked", "less"):
        made[name] = he_tissue_mask(
            run, IMAGE, output_mask_id="HET", route="tiled", geometry=geometry,
            memory_limit=limits[name],
        )  # fmt: skip
        folder = run.masks_root / "HET"
        limits["less"] = made["asked"].execution["memory_estimate"] - 1
        made[name, "files"] = {
            p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()
        }
        folder.rename(tmp_path / name)
    asked, less = made["asked"].execution, made["less"].execution
    assert asked["workers"] == asked["workers_asked"] == 4
    assert less["memory_estimate"] <= less["memory_limit"] == limits["less"]
    lowered = less["workers"] < 4 or less["reader_cache"] < less["reader_cache_asked"]
    assert lowered and "to stay within the memory limit" in fitted_words(less)
    assert fitted_words(asked) == "with 4 workers"
    assert made["asked"].line == made["less"].line
    assert made["asked", "files"] == made["less", "files"]


def test_the_command_says_what_it_used(tmp_path, capsys, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((200, 230), seed=9)})
    args = ["tissue-mask", "--output", str(run.output_folder), "--route", "tiled"]
    assert main([*args, "--to", "HET", "--workers", "3"]) == 0
    assert "computed on the tiled route with 3 workers" in capsys.readouterr().out
    real, asked = route_module.tiled_plan, []
    monkeypatch.setattr(  # one byte under what was asked for
        route_module, "tiled_plan",
        lambda *a, **k: real(*a, **{**k, "memory_limit": asked[0]})
        if asked.append(real(*a, **k).memory_estimate - 1) is None else None,
    )  # fmt: skip
    assert main([*args, "--to", "HET2", "--workers", "3"]) == 0
    printed = capsys.readouterr().out
    assert "to stay within the memory limit of" in printed


# The warnings -----------------------------------------------------------------------------------


def joint(rgb):
    return joint_histogram(np.ascontiguousarray(np.moveaxis(rgb, -1, 0)))


def tissue(shape=(300, 300), seed=0, light=(255, 255, 255)):
    """Tissue from edge to edge, seen in ``light``: colours spread as a stain spreads them."""
    rng = np.random.default_rng(seed)
    depth = rng.uniform(0.2, 1.0, shape)[..., None]
    rgb = (255 - depth * (255 - np.array(PINK, float)) * 2).clip(0, 255) * np.array(light) / 255
    return np.rint(rgb).astype(np.uint8)


@pytest.mark.parametrize("glass", [(255, 255, 255), (127, 135, 145), (221, 228, 220)])
def test_glass_is_found_from_one_percent_of_the_image(glass):
    rgb = tissue(light=glass)
    assert find_glass(joint(rgb)) is None
    rgb[:2] = glass  # 0.7 %
    assert find_glass(joint(rgb)) is None
    rgb[:4] = glass  # 1.3 %
    assert find_glass(joint(rgb)) == glass


def test_the_warnings_are_for_nearly_everything_kept_and_for_no_glass():
    fine = {"kept": NEARLY_ALL - 0.001}
    assert tissue_warnings(fine, True) == tissue_warnings(fine, None) == ()
    (kept,) = tissue_warnings({"kept": NEARLY_ALL}, True)
    assert kept.startswith("Nearly the whole image is kept (95.0 %)")
    (glass,) = tissue_warnings(fine, False)
    assert glass.startswith("No clear area of bare glass was found")
    assert len(tissue_warnings({"kept": 1.0}, False)) == 2


@pytest.mark.parametrize("route", ["whole_plane", "tiled"])
def test_both_routes_warn_and_write_the_mask(tmp_path, capsys, route):
    white_border = tissue()
    white_border[:4] = 255  # tissue from edge to edge and a white border: nearly all is kept
    on_glass = tissue()
    on_glass[:100] = 255
    run = rgb_run(tmp_path, {"a.tif": white_border, "b.tif": tissue(), "c.tif": on_glass})
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HET", "--route", route]
    for state in ("saved", "already"):  # a reused mask is warned of too
        assert main(args) == 0 or state == "already"
        printed = capsys.readouterr().out
        if state == "already" and "already saved" not in printed:
            break  # an unverified development install is never reused
        lines = printed.splitlines()
        after = {
            n: "".join(lines[i + 1 : i + 3])
            for i, x in enumerate(lines)
            for n in "abc"
            if f"/{n}.tif: " in x
        }
        assert after["a"].startswith("  Warning: Nearly the whole image is kept")
        assert "  Warning: No clear area of bare glass" in after["b"]
        assert "Warning" not in after["c"]
    assert len(list((run.masks_root / "HET").rglob("*.tif"))) == 3


@pytest.mark.parametrize("glass", [243, 200])
def test_more_white_than_the_glass_taken_is_warned_of_on_both_routes(tmp_path, glass):
    # Review of PR #865: pale tissue on clipped glass looks like a pale glass in white filling.
    rgb = np.full((1000, 1000, 3), 255, np.uint8)
    rgb[100:400] = glass
    rgb[600:700, 100:300] = (150, 80, 140)
    made = both_routes(tmp_path, rgb, "he_tissue_v3", TileGeometry(512, 300))
    for _bytes, _line, result in made.values():
        assert result.glass_found == "unsure"
        (text,) = result.warnings
        assert "pale tissue may be missing" in text and "supply your own mask" in text
    assert made["whole_plane"][:2] == made["tiled"][:2]
    rgb[400:600] = glass
    rgb[700:900] = glass  # now more of it than of the white
    assert he_tissue_mask_array(rgb).warnings == ()


def test_the_array_function_and_the_preview_warn_too(tmp_path):
    assert he_tissue_mask_array(tissue()).warnings
    assert not he_tissue_mask_array(tissue(), rule="he_tissue_v1").warnings  # its white is fixed
    run = rgb_run(tmp_path, {"a.tif": tissue()})
    assert run.preview_he_tissue_mask(IMAGE).warnings == he_tissue_mask_array(tissue()).warnings


# Very small images ------------------------------------------------------------------------------


@pytest.mark.parametrize("side", [2, 5, 20, 28, 40])
@pytest.mark.parametrize("glass", [(255, 255, 255), (127, 135, 145)])
def test_a_blank_image_of_any_size_has_no_tissue(tmp_path, side, glass):
    rgb = np.full((side, side + 1, 3), glass, np.uint8)
    assert not he_tissue_mask_array(rgb).mask.any()
    run = rgb_run(tmp_path, {"a.tif": rgb})
    made = he_tissue_mask(run, IMAGE, output_mask_id="HET", route="tiled",
                          geometry=TileGeometry(7, 5))  # fmt: skip
    assert made.fractions["kept"] == 0


def test_a_small_gap_in_a_small_image_is_still_tissue():
    rgb = tissue((40, 40))
    below = rgb[19].copy()
    rgb[:20] = 255  # 800 px: glass
    assert not he_tissue_mask_array(rgb).mask[:18].any()
    rgb[19] = below  # 760 px: a gap
    assert he_tissue_mask_array(rgb).mask.all()


# The notebook card ------------------------------------------------------------------------------


def test_the_card_warns_and_forgets_the_picture_of_another_rule(tmp_path):
    pytest.importorskip("ipywidgets")
    from morphobricks_preprocessing.notebook_tissue_mask import TissueMaskCard

    run = rgb_run(tmp_path, {"a.tif": tissue()})
    card = TissueMaskCard()
    card.refresh(run.output_folder)
    card.preview()
    assert card.picture.layout.display != "none"
    assert "No clear area of bare glass" in html.unescape(card.numbers.value)
    card.advanced.rule.value = "he_tissue_v2"
    assert card.picture.layout.display == "none" and card.numbers.value == ""
    card.positions.value = card.positions.options
    card.name.value = "HET"
    card.advanced.route.value = "tiled"
    assert card.write()
    text = html.unescape(card.status.value)
    assert (
        "No clear area of bare glass" in text and "tiled route with 1 worker" in card.result.value
    )
    assert card.picture.layout.display != "none"
    card.advanced.rule.value = "he_tissue_v3"
    assert card.picture.layout.display == "none" and "The picture shows" not in card.numbers.value
    assert card.status.value  # what was written stays said
