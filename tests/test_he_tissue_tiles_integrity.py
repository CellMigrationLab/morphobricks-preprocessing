"""The tiled route's reuse integrity, memory plan, white boundary and command words (ChatGPT pd).

Review of PR #669 (preprocessing, 13 December 2026), each found on main first:

- R1: an existing mask is reused by the tiled route only when the stored file is the one the
  plan writes: one page, ``(Y, X)``, ``uint8``, in deflate strips of the planned height (Spec
  ADR 0015 I3, roadmap B3; uncompressed, in one strip, before). A file of another shape, dtype
  or layout whose planned rectangle holds the same bytes is not reused.
- M1: the whole-plane plan counts v2's joint histogram, a fixed allocation of about 6 MB.
- M2: the tiled plan counts the source passes' two joint histograms and their counting buffer,
  two bands live at once, the output re-read's cache and the bookkeeping that grows with the
  number of windows (from the header); a tile keeps only its cores, never their contexts.
- N1: :func:`.he_tissue_rule.white_from_histogram` refuses counts no RGB plane has.
- N2: the command line says "computed" only for a mask it computed.
"""

from __future__ import annotations

import gc
import tracemalloc

import numpy as np
import pytest
import tifffile

pytest.importorskip("skimage")

from he_tissue_tiles_tree import IMAGE, he_like, pink  # noqa: E402
from he_tissue_tree import identities, rgb_run, tree  # noqa: E402
from morphobricks_preprocessing import (
    RunInputs,  # noqa: E402
    he_tissue_tiles,  # noqa: E402
)
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing import he_tissue_route as route_module  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import (  # noqa: E402
    LEVELS,
    SUMS,
    clean_up,
    joint_histogram,
    white_from_histogram,
)
from morphobricks_preprocessing.he_tissue_tiled import (  # noqa: E402
    B_CLEAN,
    B_WHOLE,
    JOINT_BYTES,
    SUB_WINDOW,
    TILE,
    TiledRouteRefused,
    WholePlaneMemoryRefused,
    grid,
    tiled_plan,
    whole_plane_estimate,
)

SMALL = TileGeometry(64, 50)
BIG = 8 << 30


def no_whole_reads(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the plane was read whole")

    monkeypatch.setattr(RunInputs, "read_plane", refuse)


# R1: the stored file itself is checked before it is reused ------------------------------------


def _taller(path, stored):
    tifffile.imwrite(path, np.vstack([stored, stored[-1:]]), photometric="minisblack")


def _wider(path, stored):
    tifffile.imwrite(path, np.hstack([stored, stored[:, -1:]]), photometric="minisblack")


def _int8(path, stored):
    tifffile.imwrite(path, stored.astype(np.int8), photometric="minisblack")


def _uncompressed(path, stored):  # the layout tissue-mask wrote before compression (B3)
    tifffile.imwrite(path, stored, photometric="minisblack", metadata={"axes": "YX"})


def _other_strips(path, stored):
    tifffile.imwrite(
        path, stored, photometric="minisblack", compression="zlib", rowsperstrip=7,
        metadata={"axes": "YX"},
    )  # fmt: skip


def _tiled_tiff(path, stored):
    tifffile.imwrite(path, stored, photometric="minisblack", tile=(16, 16))


def _two_pages(path, stored):
    tifffile.imwrite(path, np.stack([stored, stored]), photometric="minisblack")


def _one_pixel_changed(path, stored):
    changed = stored.copy()
    changed[-1, -1] ^= 1
    tifffile.imwrite(path, changed, photometric="minisblack", metadata={"axes": "YX"})


REPLACED = {
    "one more row": _taller,
    "one more column": _wider,
    "int8": _int8,
    "uncompressed": _uncompressed,
    "other strips": _other_strips,
    "tiled TIFF": _tiled_tiff,
    "two pages": _two_pages,
    "one pixel changed": _one_pixel_changed,
}


@pytest.mark.parametrize("second", ["tiled", "whole_plane"])
@pytest.mark.parametrize("first", ["whole_plane", "tiled"])
@pytest.mark.parametrize("case", list(REPLACED))
def test_r1_a_stored_file_not_as_planned_is_never_reused_by_either_route(
    tmp_path, monkeypatch, case, first, second
):
    monkeypatch.setattr(helper, "code_identities", identities)
    run = rgb_run(tmp_path, {"a.tif": he_like((260, 300), seed=5)})
    made = he_tissue_mask(run, IMAGE, output_mask_id="HET", route=first, geometry=SMALL)
    path = run.masks_root / made.path
    REPLACED[case](path, tifffile.imread(path))
    before = tree(run.masks_root)
    if second == "tiled":
        no_whole_reads(monkeypatch)
    with pytest.raises(ValueError, match="A different mask already exists") as caught:
        he_tissue_mask(run, IMAGE, output_mask_id="HET", route=second, geometry=SMALL)
    assert "it differs in: )" not in str(caught.value)  # the reason is named
    assert tree(run.masks_root) == before  # nothing written, the file left as it is


@pytest.mark.parametrize("first", ["whole_plane", "tiled"])
def test_r1_the_file_as_written_is_still_reused_by_either_route(tmp_path, monkeypatch, first):
    monkeypatch.setattr(helper, "code_identities", identities)
    run = rgb_run(tmp_path, {"a.tif": he_like((260, 300), seed=5)})
    made = he_tissue_mask(run, IMAGE, output_mask_id="HET", route=first, geometry=SMALL)
    before = tree(run.masks_root)
    for second in ("tiled", "whole_plane"):
        again = he_tissue_mask(run, IMAGE, output_mask_id="HET", route=second, geometry=SMALL)
        assert not again.published and again.line == made.line
    assert tree(run.masks_root) == before


def test_r1_a_missing_mask_is_computed_again_on_the_tiled_route(tmp_path, monkeypatch):
    monkeypatch.setattr(helper, "code_identities", identities)
    run = rgb_run(tmp_path, {"a.tif": he_like((260, 300), seed=5)})
    made = he_tissue_mask(run, IMAGE, output_mask_id="HET", route="whole_plane", geometry=SMALL)
    path = run.masks_root / made.path
    written = path.read_bytes()
    path.unlink()
    again = he_tissue_mask(run, IMAGE, output_mask_id="HET", route="tiled", geometry=SMALL)
    assert again.published and path.read_bytes() == written


def test_r1_the_thumbnail_refuses_a_stored_file_of_another_shape(tmp_path):
    from morphobricks_preprocessing.he_tissue_thumbnail import tissue_mask_thumbnail

    run = rgb_run(tmp_path, {"a.tif": he_like((260, 300), seed=5)})
    result = he_tissue_mask(run, IMAGE, output_mask_id="HET", route="tiled", geometry=SMALL)
    path = run.masks_root / result.path
    _taller(path, tifffile.imread(path))
    with pytest.raises(ValueError, match="not the mask"):
        tissue_mask_thumbnail(run, result)  # never a crop shown as the whole mask


# M1: the whole-plane plan counts the fixed histogram ------------------------------------------


def test_m1_the_whole_plane_plan_counts_v2s_fixed_histogram(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    per_pixel = 80 * 90 * B_WHOLE
    estimate = whole_plane_estimate((80, 90), white=1.0)
    assert estimate >= per_pixel + 3 * SUMS * LEVELS * 8  # the joint histogram alone
    no_whole_reads(monkeypatch)
    for budget in (per_pixel, per_pixel + (1 << 20), estimate - 1):  # once accepted by main
        with pytest.raises(WholePlaneMemoryRefused):
            he_tissue_mask(
                run,
                IMAGE,
                output_mask_id="HET",
                route="whole_plane",
                memory_limit=budget,
                inspection="none",
            )  # fmt: skip  (the pictures' memory: test_he_tissue_registered.py)
        with pytest.raises(WholePlaneMemoryRefused):
            run.preview_he_tissue_mask(IMAGE, memory_limit=budget)
    assert not (run.masks_root / "HET").exists()
    monkeypatch.undo()
    result = he_tissue_mask(
        run,
        IMAGE,
        output_mask_id="HET",
        route="whole_plane",
        memory_limit=estimate,
        inspection="none",
    )  # fmt: skip  (the exact threshold fits)
    assert result.published and result.execution["memory_estimate"] == estimate


def test_m1_v1_has_no_histogram_so_its_plan_is_per_pixel_only():
    assert whole_plane_estimate((80, 90), white=False) == 80 * 90 * B_WHOLE
    assert whole_plane_estimate((80, 90), white=1.0) > 80 * 90 * B_WHOLE + JOINT_BYTES


def test_m1_auto_plans_the_tiled_route_when_only_the_histogram_is_over(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((300, 310), seed=8)})
    budget = 300 * 310 * B_WHOLE + (1 << 20)  # main took the whole plane here
    no_whole_reads(monkeypatch)
    with pytest.raises(TiledRouteRefused) as caught:  # the tiled plan does not fit either
        he_tissue_mask(run, IMAGE, output_mask_id="HET", memory_limit=budget, geometry=SMALL)
    assert caught.value.reason == "memory" and not (run.masks_root / "HET").exists()


def test_m1_the_measured_peak_of_a_small_v2_plane_is_within_its_plan(tmp_path):
    # 200 x 200 px: main planned 4.5 MB and the route peaked at 7.5 MB, the histogram's 6.3 MB
    # uncounted. (On a plane of a few thousand pixels the reader's own fixed buffers dominate;
    # the reader plans and refuses those itself, outside this plan.)
    run = rgb_run(tmp_path, {"a.tif": he_like((200, 200), seed=2)})
    gc.collect()
    tracemalloc.start()
    try:
        result = he_tissue_mask(run, IMAGE, output_mask_id="HET", route="whole_plane")
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak <= result.execution["memory_estimate"], peak


# M2: the tiled plan counts what is live -------------------------------------------------------


def _plan(run, geometry, white=1.0):
    ready = helper.prepared(run, IMAGE, "HET", "he_tissue_v2" if white else "he_tissue_v1")
    plan, reader = route_module._planned_tiles(run, ready, BIG, geometry)
    return ready, plan, reader


def test_m2_the_source_passes_stay_within_their_planned_terms(tmp_path):
    run = rgb_run(tmp_path, {"a.tif": he_like((400, 300), seed=11)})
    ready, plan, reader = _plan(run, TileGeometry(64, 128))
    with reader:
        gc.collect()
        tracemalloc.start()
        try:
            he_tissue_tiles.source_passes(run, ready.found, reader, plan, rule=ready.record)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    parts = plan.parts
    planned = parts["first passes"] + parts["joint histogram"] + parts["reader cache"]
    assert peak <= planned, (peak, dict(parts))


def test_m2_the_plan_counts_the_bookkeeping_that_grows_with_the_windows():
    shape = (120_000, 90_000)  # a large slide's header; nothing is read
    reads = {"band": 0, "block": 0, "output": 0, "cache": 0}
    plan = tiled_plan(
        shape, {"nuclei": 16, "red_cells": 15, "background": 1003}, white=True, tile=TILE,
        sub_window=SUB_WINDOW, workers=1, reads=reads, memory_limit=BIG,
    )  # fmt: skip
    gc.collect()
    tracemalloc.start()
    try:  # what the passes keep for the whole plane: windows, floored counts, core digests
        windows = grid(shape, SUB_WINDOW)
        floored = {bounds: 2**40 + i for i, bounds in enumerate(windows)}
        cores = grid(shape, TILE)
        digests = [f"{i:064x}" for i in range(len(cores))]
        found = [f"{i:064x}" for i in range(len(cores))]
        check = set(floored), set(grid(shape, SUB_WINDOW))
        held = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    del windows, floored, cores, digests, found, check
    assert plan.parts["bookkeeping"] >= held, (plan.parts["bookkeeping"], held)
    bigger = tiled_plan(
        (2 * shape[0], 2 * shape[1]), {"nuclei": 16, "red_cells": 15, "background": 1003},
        white=True, tile=TILE, sub_window=SUB_WINDOW, workers=1, reads=reads, memory_limit=BIG,
    )  # fmt: skip
    assert bigger.parts["bookkeeping"] > 3 * plan.parts["bookkeeping"]  # it is in the plan


def test_m2_a_tile_keeps_only_its_cores_not_their_contexts(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((300, 300), seed=12)})
    ready, plan, reader = _plan(run, TileGeometry(64, 50))
    kept = []
    original = he_tissue_tiles.clean_up

    def watched(mask, steps):
        result = original(mask, steps)
        kept.append(result)
        return result

    monkeypatch.setattr(he_tissue_tiles, "clean_up", watched)
    with reader:
        cache = he_tissue_tiles._PixelCache(
            plan.block_cache_blocks,
            lambda b: he_tissue_tiles._grid_cell(
                reader, tuple(ready.found.channel_ids), ready.record, None, b
            ),
        )
        cleaned = he_tissue_tiles._cores(cache, plan, ready.record, (128, 192, 128, 192))
    for result in kept:  # every context result may be freed once its core is taken
        assert all(not np.shares_memory(core, result) for core in cleaned.values())


def test_m2_the_clean_up_of_isolated_pieces_stays_within_b_clean():
    # The most 8-connected pieces a map can hold: one pixel in every 2 x 2 block.
    side = 1024
    mask = np.zeros((side, side), bool)
    mask[::2, ::2] = True
    record = helper.current_rule("he_tissue_v2")
    for component in record["components"]:
        gc.collect()
        tracemalloc.start()
        try:
            clean_up(mask, component["cleanup"])
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert peak <= side * side * B_CLEAN, (component["name"], peak / side / side)


# N1: the white's histogram boundary ------------------------------------------------------------


def _histogram(seed=1, shape=(20, 30)):
    pixels = np.random.default_rng(seed).integers(0, 256, (3, *shape), dtype=np.uint8)
    return joint_histogram(pixels), shape[0] * shape[1]


def test_n1_negative_counts_balanced_by_positive_ones_are_refused():
    joint, count = _histogram()
    joint[:, 10, 3] -= 1
    joint[:, 12, 4] += 1  # every channel still totals count
    assert joint.min() < 0
    with pytest.raises(ValueError, match="negative"):
        white_from_histogram(joint, count)


def test_n1_channels_whose_sum_counts_disagree_are_refused():
    joint, count = _histogram()
    s = int(np.flatnonzero(joint[1].sum(axis=1))[0])
    v = int(np.flatnonzero(joint[1, s])[0])
    joint[1, s, v] -= 1
    joint[1, s + 1, v] += 1  # the channel's total is kept, not its R + G + B counts
    with pytest.raises(ValueError, match="R \\+ G \\+ B"):
        white_from_histogram(joint, count)


def test_n1_a_value_no_sum_can_hold_is_refused():
    joint, count = _histogram()
    for c in range(3):  # move one pixel of each channel to channel value 255 at sum 0
        s = int(np.flatnonzero(joint[c].sum(axis=1))[0])
        v = int(np.flatnonzero(joint[c, s])[0])
        joint[c, s, v] -= 1
        joint[c, 0, 255] += 1
    with pytest.raises(ValueError, match="cannot hold"):
        white_from_histogram(joint, count)


@pytest.mark.parametrize("count", [2**53, True, 1.0])
def test_n1_a_pixel_count_outside_the_exact_range_is_refused(count):
    joint, _ = _histogram()
    with pytest.raises(ValueError):
        white_from_histogram(joint, count)


def test_n1_real_histograms_are_still_accepted():
    for seed in range(5):
        joint, count = _histogram(seed)
        assert len(white_from_histogram(joint, count)) == 3


# N2: the command line's words for a reused mask ----------------------------------------------


@pytest.mark.parametrize("route", ["tiled", "whole_plane"])
def test_n2_the_command_line_does_not_say_computed_for_a_reused_mask(
    tmp_path, capsys, monkeypatch, route
):
    from morphobricks_preprocessing.cli import main

    monkeypatch.setattr(helper, "code_identities", identities)
    run = rgb_run(tmp_path, {"a.tif": he_like((200, 230), seed=9)})
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HET", "--route", route]
    assert main(args) == 0
    first = capsys.readouterr().out
    assert f"computed on the {route.replace('_', '-')} route" in first
    assert main(args) == 0
    again = capsys.readouterr().out
    assert "already saved" in again and "computed" not in again
    assert f"reused; checked on the {route.replace('_', '-')} route" in again
