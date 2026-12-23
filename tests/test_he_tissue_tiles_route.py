"""The tiled route's white, reuse, reads, refusals and route choice (Spec ADR 0005 TC4, TC6-TC9).

TC4: v2's white on the tiled route (the sum of its bands' joint histograms) equals the
whole-plane route's, and so does the mask, on grey glass, white glass, no glass, ties at the
percentile, a whole virtual index, one pixel and a constant plane. TC6: a mask written by one
route is reused by the other (a no-op, files and lines unchanged). TC7: the tiled route reads
only windows inside the plane, never the plane whole; the source digest's reads are row bands of
one channel in order; its measured peak stays within its plan and does not grow with the
plane's area. TC8: refusals before any read, with the one constructor and its reason, and an
image changed between passes. TC9: neither route switches to the other by itself.
"""

from __future__ import annotations

import gc
import os
import tracemalloc

import numpy as np
import pytest

pytest.importorskip("skimage")

from he_tissue_tiles_tree import IMAGE, both_routes, he_like, pink  # noqa: E402
from he_tissue_tree import WHITE, rgb_run, tree  # noqa: E402
from morphobricks_preprocessing import (  # noqa: E402
    RunInputs,
    RunInputsError,
    he_tissue_tiles,
    window_tiff,  # noqa: E402
)
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing import he_tissue_route as route_module  # noqa: E402
from morphobricks_preprocessing.he_tissue_glass import plane_white  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import joint_histogram  # noqa: E402
from morphobricks_preprocessing.he_tissue_tiled import (  # noqa: E402
    B_WHOLE,
    REASONS,
    TiledRouteRefused,
    WholePlaneMemoryRefused,
    refuse_tiled,
    whole_plane_estimate,
)
from morphobricks_preprocessing.run_inputs_window import RunWindowReader  # noqa: E402
from morphobricks_preprocessing.windows import WindowLayoutError, WindowMemoryError  # noqa: E402
from test_he_tissue_v2 import core_crop  # noqa: E402

SMALL = TileGeometry(64, 50)
BIG = 8 << 30


def no_whole_reads(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the plane was read whole")

    monkeypatch.setattr(RunInputs, "read_plane", refuse)


def spy_windows(monkeypatch):
    """Record every window the run's readers read: (bounds, channels)."""
    seen = []
    original = RunWindowReader.read_window

    def watched(self, **kwargs):
        seen.append((kwargs["bounds"], tuple(kwargs["channels"])))
        return original(self, **kwargs)

    monkeypatch.setattr(RunWindowReader, "read_window", watched)
    return seen


def white_watch(monkeypatch):
    found = []
    original = route_module.source_passes

    def watched(*args, **kwargs):
        facts = original(*args, **kwargs)
        found.append(facts.white)
        return facts

    monkeypatch.setattr(route_module, "source_passes", watched)
    return found


def tc4_planes():
    rng = np.random.default_rng(4)
    ties = rng.integers(0, 200, (120, 130, 3), dtype=np.uint8)
    ties[:2, :20] = (250, 240, 230)
    ties[2, :20] = (240, 250, 230)  # the same sum
    no_glass = np.clip(rng.normal((225, 150, 190), 10, (150, 140, 3)), 0, 255).astype(np.uint8)
    return {
        "grey glass": core_crop(),
        "white glass": he_like((300, 330), seed=3),
        "no glass": no_glass,
        "ties": ties,
        "whole virtual index": rng.integers(0, 256, (61, 541, 3), dtype=np.uint8),
        "two by two": np.array([[[200, 120, 160], [9, 9, 9]], [[255, 0, 3], [7, 7, 7]]], np.uint8),
        "constant": np.full((40, 50, 3), (127, 135, 145), np.uint8),
    }


@pytest.mark.parametrize("rule", ["he_tissue_v2", "he_tissue_v3"])
@pytest.mark.parametrize("case", list(tc4_planes()))
def test_tc4_the_tiled_white_and_mask_equal_the_whole_planes(tmp_path, monkeypatch, case, rule):
    rgb = tc4_planes()[case]
    whites = white_watch(monkeypatch)
    found = both_routes(tmp_path, rgb, rule, SMALL)
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    white, _glass = plane_white(joint_histogram(pixels), helper.current_rule(rule))
    assert whites == [white]  # floats equal, from the same function
    assert found["whole_plane"][0] == found["tiled"][0]
    assert found["whole_plane"][1] == found["tiled"][1]


def test_tc4_a_one_pixel_plane_has_no_window_layout_so_the_tiled_route_refuses_it(
    tmp_path, monkeypatch
):
    # The window reader cannot split a TIFF page with a side of one pixel (an existing
    # limitation of windows.read_window, found here): the tiled route refuses it (TM8 c) and
    # never reads it whole instead; the whole-plane route computes it. The white of one pixel
    # equals NumPy's (test_he_tissue_white.py).
    run = rgb_run(tmp_path, {"a.tif": np.array([[[200, 120, 160]]], np.uint8)})
    error = _refused(run, monkeypatch, geometry=SMALL)
    assert error.reason == "layout"
    monkeypatch.undo()
    assert run.he_tissue_mask(IMAGE, output_mask_id="HET", route="whole_plane").published


@pytest.mark.parametrize("first", ["whole_plane", "tiled"])
def test_tc6_a_mask_of_one_route_is_reused_by_the_other(tmp_path, monkeypatch, first):
    monkeypatch.setattr(helper, "code_identities", _verified)
    run = rgb_run(tmp_path, {"a.tif": he_like((260, 300), seed=5)})
    second = "tiled" if first == "whole_plane" else "whole_plane"
    made = he_tissue_mask(run, IMAGE, output_mask_id="HET", route=first, geometry=SMALL)
    before = tree(run.masks_root)
    again = he_tissue_mask(run, IMAGE, output_mask_id="HET", route=second, geometry=SMALL)
    assert made.published and not again.published
    assert again.line == made.line and tree(run.masks_root) == before
    assert made.execution["route"] == first and again.execution["route"] == second


def _verified():
    from he_tissue_tree import identities

    return identities()


def test_tc7_the_tiled_route_reads_only_windows_and_bands_in_order(tmp_path, monkeypatch):
    rgb = he_like((300, 410), seed=6)
    run = rgb_run(tmp_path, {"a.tif": rgb})
    no_whole_reads(monkeypatch)
    seen = spy_windows(monkeypatch)
    result = he_tissue_mask(
        run, IMAGE, output_mask_id="HET", route="tiled", geometry=TileGeometry(64, 128)
    )
    rows = 128 * 128 // 410  # band_rows: about sub_window**2 pixels a band
    assert result.execution["route"] == "tiled"
    bands = [(y, min(y + rows, 300), 0, 410) for y in range(0, 300, rows)]
    ids = ("R", "G", "B")
    expected = [(b, ids) for b in bands] + [(b, ("G",)) for b in bands]
    expected += [(b, ("B",)) for b in bands]
    assert seen[: len(expected)] == expected  # R (with G, B for the histogram), then G, then B
    for (y0, y1, x0, x1), channels in seen:
        assert 0 <= y0 < y1 <= 300 and 0 <= x0 < x1 <= 410 and channels
    grid_windows = {bounds for bounds, _ in seen[len(expected) :]}
    assert all(y1 - y0 <= 128 and x1 - x0 <= 128 for y0, y1, x0, x1 in grid_windows)


def _peak(run, geometry):
    gc.collect()
    tracemalloc.start()
    try:
        result = he_tissue_mask(
            run, IMAGE, output_mask_id="HET", route="tiled", geometry=geometry, memory_limit=BIG
        )
        return tracemalloc.get_traced_memory()[1], result
    finally:
        tracemalloc.stop()


def test_tc7_the_measured_peak_is_within_the_plan_and_does_not_grow_with_the_area(tmp_path):
    geometry = TileGeometry(512, 512)
    peaks = {}
    for scale in (1, 2):  # the area quadrupled
        shape = (2600 * scale, 2600 * scale)
        run = rgb_run(tmp_path / str(scale), {"a.tif": pink(shape)})
        peak, result = _peak(run, geometry)
        plan = result.execution["memory_estimate"]
        assert peak <= plan, (scale, peak, plan)
        peaks[scale] = (peak, plan)
    assert peaks[2][1] <= peaks[1][1] * 1.05  # the plan does not grow with the area
    assert peaks[2][0] <= peaks[1][0] * 1.10 + (4 << 20)  # nor does the measured peak


CURRENT_RULE = helper.current_rule


def fill_holes(rule="he_tissue_v2"):
    """A test record, not offered: v2 with hole filling added to the background's clean-up."""
    record = CURRENT_RULE(rule)
    record["components"][2]["cleanup"].append(["fill_holes", 1])
    return record


def _refused(run, monkeypatch, **options):
    no_whole_reads(monkeypatch)
    seen = spy_windows(monkeypatch)
    before = tree(run.masks_root)
    with pytest.raises(TiledRouteRefused) as caught:
        he_tissue_mask(run, IMAGE, output_mask_id="HET", route="tiled", **options)
    assert seen == [] and tree(run.masks_root) == before  # nothing read, nothing written
    text = str(caught.value)
    assert "Nothing was read or written" in text and '"whole_plane"' in text
    return caught.value


def test_tc8a_a_step_without_an_exact_tiled_method_is_refused(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    monkeypatch.setattr(helper, "current_rule", lambda rule: fill_holes())
    error = _refused(run, monkeypatch, geometry=SMALL)
    assert error.reason == "rule_step" and isinstance(error, ValueError)
    assert "fill_holes" in str(error)


def test_tc8b_a_plan_over_the_budget_is_refused_never_lowered(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    error = _refused(run, monkeypatch, memory_limit=2 << 20)
    assert error.reason == "memory" and isinstance(error, WindowMemoryError)
    assert "4096 px" in str(error)  # the owner's tile, never lowered to fit


def test_tc8c_an_image_that_cannot_be_read_by_window_is_refused(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    monkeypatch.setattr(window_tiff, "_tiff_blocking", lambda *args: None)
    error = _refused(run, monkeypatch, geometry=SMALL)
    assert error.reason == "layout" and isinstance(error, WindowLayoutError)


@pytest.mark.parametrize(
    ("error", "reason"),
    [(WindowMemoryError("over the reader's limit"), "memory"), (WindowLayoutError("no"), "layout")],
)
def test_a_refusal_while_planning_the_reads_closes_the_open_reader(
    tmp_path, monkeypatch, error, reason
):
    """Review of PR #669: the reader opened for the plan is closed on every refusal."""
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    closed = []

    def failing(reader, *args):
        real_close = reader.close
        reader.close = lambda: (closed.append(True), real_close())[1]
        raise error

    monkeypatch.setattr(route_module, "_largest_reads", failing)
    refused = _refused(run, monkeypatch, geometry=SMALL)
    assert refused.reason == reason and closed == [True]


def test_a_plan_over_the_budget_closes_the_open_reader(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    closed = []
    original = route_module._largest_reads

    def spying(reader, *args):
        real_close = reader.close
        reader.close = lambda: (closed.append(True), real_close())[1]
        return original(reader, *args)

    monkeypatch.setattr(route_module, "_largest_reads", spying)
    refused = _refused(run, monkeypatch, memory_limit=2 << 20)
    assert refused.reason == "memory" and "4096 px" in str(refused) and closed == [True]


@pytest.mark.parametrize("call", [2, 5])  # after the first pass; after the computing pass
def test_tc8d_an_image_changed_between_passes_is_refused(tmp_path, monkeypatch, call):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 140), seed=7)})
    path = run.experiment_root / IMAGE
    original = he_tissue_tiles.check_unchanged
    calls = []

    def changing(run_, found, when):
        calls.append(when)
        if len(calls) == call:
            stat = path.stat()
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
        return original(run_, found, when)

    monkeypatch.setattr(he_tissue_tiles, "check_unchanged", changing)
    monkeypatch.setattr(route_module, "check_unchanged", changing)
    before = tree(run.masks_root)
    with pytest.raises(RunInputsError, match="changed"):
        he_tissue_mask(run, IMAGE, output_mask_id="HET", route="tiled", geometry=SMALL)
    assert tree(run.masks_root) == before  # nothing published, no temporary file left


def test_refuse_tiled_has_closed_reasons():
    assert REASONS == ("rule_step", "memory", "layout", "window_size")
    with pytest.raises(ValueError, match="unknown"):
        refuse_tiled("other", image="a", detail="b")
    assert refuse_tiled("window_size", image="a", detail="b").reason == "window_size"


def test_tc9_the_whole_plane_route_over_budget_names_the_tiled_route(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    no_whole_reads(monkeypatch)
    seen = spy_windows(monkeypatch)
    before = tree(run.masks_root)
    with pytest.raises(WholePlaneMemoryRefused, match='route "tiled"') as caught:
        he_tissue_mask(
            run,
            IMAGE,
            output_mask_id="HET",
            route="whole_plane",
            memory_limit=80 * 90 * B_WHOLE - 1,
        )
    assert "never switches" in str(caught.value) and "Nothing was read" in str(caught.value)
    assert seen == [] and tree(run.masks_root) == before


def test_tc9_a_refused_tiled_route_does_not_switch_to_the_whole_plane(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    monkeypatch.setattr(helper, "current_rule", lambda rule: fill_holes())
    error = _refused(run, monkeypatch, geometry=SMALL, memory_limit=BIG)  # whole plane fits
    assert error.reason == "rule_step"


def test_auto_takes_the_whole_plane_route_when_it_fits(tmp_path):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    result = run.he_tissue_mask(IMAGE, output_mask_id="HET")
    assert result.execution["route"] == "whole_plane"
    assert result.execution["chosen_by"] == "the whole-plane plan fits the memory budget"


def test_auto_takes_the_tiled_route_over_the_budget_decided_from_the_header(tmp_path, monkeypatch):
    rgb = he_like((300, 310), seed=8)
    run = rgb_run(tmp_path, {"a.tif": rgb})
    no_whole_reads(monkeypatch)
    budget = (
        whole_plane_estimate((300, 310), white=True) - 1
    )  # the whole-plane plan is just over it
    result = he_tissue_mask(
        run, IMAGE, output_mask_id="HET", memory_limit=budget, geometry=SMALL, inspection="none"
    )  # the pictures' memory: test_he_tissue_registered.py
    execution = result.execution
    assert execution["route"] == "tiled" and execution["memory_limit"] == budget
    assert execution["chosen_by"] == "the whole-plane plan is over the memory budget"
    assert execution["whole_plane_estimate"] > budget >= execution["memory_estimate"]
    assert "route" not in result.record and "tiled" not in result.line  # execution, not identity


def test_an_unknown_route_or_worker_count_is_refused_before_anything(tmp_path):
    run = rgb_run(tmp_path, {"a.tif": pink((20, 20))})
    with pytest.raises(ValueError, match='"auto", "whole_plane" or "tiled"'):
        run.he_tissue_mask(IMAGE, output_mask_id="HET", route="tiles")
    with pytest.raises(ValueError, match="workers"):
        run.he_tissue_mask(IMAGE, output_mask_id="HET", workers=0)
    assert not (run.masks_root / "HET").exists()


def test_the_preview_is_whole_plane_and_refuses_a_plane_over_the_budget(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": pink((80, 90))})
    no_whole_reads(monkeypatch)
    with pytest.raises(WholePlaneMemoryRefused, match="tissue_mask_thumbnail"):
        run.preview_he_tissue_mask(IMAGE, memory_limit=80 * 90 * B_WHOLE - 1)


def test_white_glass_is_white(tmp_path):
    rgb = pink((50, 60))
    rgb[:5] = WHITE
    found = both_routes(tmp_path, rgb, "he_tissue_v2", SMALL)
    assert found["whole_plane"][1] == found["tiled"][1]


# The command line and generate_tissue_masks take the same route (ADR 0014 S4) ------------------


def test_the_command_line_takes_the_route_and_prints_it(tmp_path, capsys):
    from morphobricks_preprocessing.cli import main

    rgb = he_like((200, 230), seed=9)
    run = rgb_run(tmp_path, {"a.tif": rgb})
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HET", "--route", "tiled"]
    assert main(args) == 0
    printed = capsys.readouterr().out
    assert f"{IMAGE}: mask saved to HET/{IMAGE}; retained area:" in printed
    assert "computed on the tiled route" in printed
    tiled = (run.masks_root / "HET" / IMAGE).read_bytes()
    python = he_tissue_mask(run, IMAGE, output_mask_id="HET2", route="whole_plane")
    assert (run.masks_root / python.path).read_bytes() == tiled  # the same mask either way


def test_the_command_line_refuses_an_unknown_route(tmp_path, capsys):
    from morphobricks_preprocessing.cli import main

    with pytest.raises(SystemExit) as stopped:
        main(["tissue-mask", "--output", str(tmp_path), "--to", "HET", "--route", "tiles"])
    assert stopped.value.code == 2


def test_the_command_line_takes_a_memory_budget_and_workers(tmp_path, capsys, monkeypatch):
    """Review of PR #669: ``--memory-limit`` and ``--workers`` reach every mask."""
    from morphobricks_preprocessing.cli import main

    run = rgb_run(tmp_path, {"a.tif": he_like((200, 230), seed=9)})
    args = ["tissue-mask", "--output", str(run.output_folder), "--to"]
    budget = 200 * 230 * B_WHOLE - 1  # the whole-plane plan is just over it
    assert main([*args, "HET", "--route", "whole_plane", "--memory-limit", str(budget)]) == 1
    assert 'route "tiled"' in capsys.readouterr().out
    assert not (run.masks_root / "HET").exists()
    monkeypatch.setattr(route_module, "whole_plane_estimate", lambda shape, **_: 2**40)  # a slide
    assert main([*args, "HET", "--memory-limit", "2GiB", "--workers", "2"]) == 0
    assert "computed on the tiled route" in capsys.readouterr().out
    monkeypatch.undo()
    python = he_tissue_mask(run, IMAGE, output_mask_id="HET2", route="whole_plane")
    tiled = (run.masks_root / "HET" / IMAGE).read_bytes()
    assert (run.masks_root / python.path).read_bytes() == tiled  # the same mask either way


@pytest.mark.parametrize(
    ("option", "value"),
    [("--memory-limit", "1.5"), ("--memory-limit", "0"), ("--workers", "auto"), ("--workers", "0")],
)
def test_the_command_line_refuses_a_budget_or_workers_it_cannot_use(tmp_path, option, value):
    from morphobricks_preprocessing.cli import main

    with pytest.raises(SystemExit) as stopped:
        main(["tissue-mask", "--output", str(tmp_path), "--to", "HET", option, value])
    assert stopped.value.code == 2  # as run's own --memory-limit and --workers


def test_a_route_choice_checks_its_budget_and_workers():
    from morphobricks_preprocessing.dataset_tissue import RouteChoice

    assert RouteChoice() == RouteChoice("auto", 2**30, 1)
    for bad in ({"memory_limit": 0}, {"memory_limit": True}, {"workers": 0}, {"workers": 1.0}):
        with pytest.raises(ValueError, match="whole number of at least 1"):
            RouteChoice(**bad)
    with pytest.raises(ValueError, match='"auto", "whole_plane" or "tiled"'):
        RouteChoice("tiles")


def test_generate_tissue_masks_takes_a_route_choice(tmp_path):
    from morphobricks_preprocessing.dataset_tissue import RouteChoice, generate_tissue_masks

    run = rgb_run(tmp_path, {"a.tif": pink((20, 20))})
    choice = RouteChoice("tiled", memory_limit=3 * 2**30, workers=2)
    made = generate_tissue_masks(run, mask_id="HET", route=choice)
    execution = made.written[0].execution
    assert made.complete and execution["route"] == "tiled" and execution["workers"] == 2
    assert execution["memory_limit"] == 3 * 2**30


def test_generate_tissue_masks_refuses_an_unknown_route_before_anything(tmp_path):
    from morphobricks_preprocessing.dataset_tissue import (
        PREREQUISITE,
        TissueMasksRefused,
        generate_tissue_masks,
    )

    run = rgb_run(tmp_path, {"a.tif": pink((20, 20))})
    before = tree(run.masks_root)
    with pytest.raises(TissueMasksRefused) as caught:
        generate_tissue_masks(run, mask_id="HET", route="tiles")
    assert caught.value.code == PREREQUISITE and tree(run.masks_root) == before
    made = generate_tissue_masks(run, mask_id="HET", route="tiled")
    assert made.complete and made.written[0].execution["route"] == "tiled"


def test_the_slide_preview_is_the_inspection_thumbnail_of_the_written_mask(tmp_path, monkeypatch):
    from morphobricks_preprocessing.he_tissue_thumbnail import tissue_mask_thumbnail
    from morphobricks_preprocessing.inspection_render import reduce_array, render_channel

    run = rgb_run(tmp_path, {"a.tif": he_like((1300, 2100), seed=10)})
    result = he_tissue_mask(run, IMAGE, output_mask_id="HET", route="tiled")
    no_whole_reads(monkeypatch)
    thumbnail = tissue_mask_thumbnail(run, result)
    assert thumbnail.grid.shape == (434, 700) and thumbnail.grid.factor == 3  # at most 1024 px
    assert thumbnail.limits == (0.0, 1.0) and thumbnail.colour_scale == "measured"
    import tifffile

    whole = tifffile.imread(run.masks_root / result.path)  # the same bytes as one array
    (reduced,) = reduce_array(whole)
    assert thumbnail.png == render_channel(reduced, "measured", (0.0, 1.0)).png
