"""Benchmark the H&E tissue mask's two routes on a synthetic plane (Spec ADR 0005 TM9; B4).

Usage::

    python tools/benchmark_tissue_tiles.py [--folder DIR] [--side 6000] [--rule he_tissue_v2]
        [--routes whole_plane tiled] [--workers 1] [--tile 4096] [--sub-window 1024]
    python tools/benchmark_tissue_tiles.py --stages

The first form writes (once, into ``--folder``) a described run of one H&E-like RGB plane of
``side`` x ``side`` px (the tests' ``he_tissue_tiles_tree.he_like``), then computes its mask on
each route in a **fresh process** and prints, as JSON per route: the wall time, the peak memory
NumPy allocated (``tracemalloc``), the process's peak resident memory (Linux ``VmHWM``, which also
holds the interpreter, the libraries and ``tracemalloc``'s own records), the route's planned
estimate and the lineage line's ``output.content_sha256``. Routes are comparable only when their
digests are equal (TM1).

``--stages`` measures the constants of the tiled plan (contract §15.3): the peak bytes per
pixel of the per-pixel stage on a 1024 x 1024 window (``b_pixel``), of the background clean-up
on a 4096 x 4096 map (``b_clean``) and of the whole-plane rule on a 2048 x 2048 plane, each with
``tracemalloc`` (its input not counted). Timings are indicative: they depend on the computer and
its load.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

import numpy as np  # noqa: E402

IMAGE = "CTRL/rep1/a.tif"


def build(folder: Path, side: int) -> None:
    """Write the run once (``folder/run``)."""
    from he_tissue_tiles_tree import he_like
    from he_tissue_tree import rgb_run

    if (folder / "run" / "output").is_dir():
        return
    shutil.rmtree(folder / "run", ignore_errors=True)
    rgb_run(folder / "run", {"a.tif": he_like((side, side), seed=1)})


def one(folder: Path, route: str, rule: str, workers: int, tile: int, sub_window: int) -> dict:
    """Compute one route in this process and return its measures."""
    from morphobricks_preprocessing import RunInputs
    from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask

    run = RunInputs.open(folder / "run" / "output")
    shutil.rmtree(run.masks_root / "BENCH", ignore_errors=True)
    tracemalloc.start()
    start = time.perf_counter()
    result = he_tissue_mask(
        run, IMAGE, output_mask_id="BENCH", rule=rule, route=route, memory_limit=64 << 30,
        workers=workers, geometry=TileGeometry(tile, sub_window),
    )  # fmt: skip
    seconds = time.perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    shutil.rmtree(run.masks_root / "BENCH")
    return {
        "route": route,
        "seconds": round(seconds, 2),
        "tracemalloc_peak_mib": round(peak / 2**20, 1),
        "peak_rss_mib": round(_peak_rss() / 2**20, 1),
        "planned_mib": round(result.execution["memory_estimate"] / 2**20, 1),
        "output_sha256": result.record["output"]["content_sha256"],
        "execution": dict(result.execution),
    }


def _peak_rss() -> int:
    """Return this process's peak resident memory in bytes (``VmHWM``; reset by ``exec``).

    ``ru_maxrss`` is not used: after ``fork`` it can report the parent's peak.
    """
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("no VmHWM in /proc/self/status (Linux only)")


def stages() -> dict:
    """Return the measured bytes per pixel of the plan's constants."""
    from he_tissue_tiles_tree import he_like
    from morphobricks_preprocessing.he_tissue_compute import window_components
    from morphobricks_preprocessing.he_tissue_mask import current_rule, rule_on_plane
    from morphobricks_preprocessing.he_tissue_rule import clean_up

    record = current_rule("he_tissue_v2")
    found = {}
    window = np.ascontiguousarray(np.moveaxis(he_like((1024, 1024)), -1, 0))
    plane = np.ascontiguousarray(np.moveaxis(he_like((2048, 2048)), -1, 0))
    background = np.random.default_rng(0).random((4096, 4096)) < 0.3
    for name, call, pixels in (
        ("b_pixel", lambda: window_components(window, record, (250.0, 249.0, 251.0)), 1024**2),
        ("b_clean", lambda: clean_up(background, record["components"][2]["cleanup"]), 4096**2),
        ("b_whole_rule", lambda: rule_on_plane(plane, record, image="bench"), 2048**2),
    ):
        tracemalloc.start()
        call()
        found[name] = round(tracemalloc.get_traced_memory()[1] / pixels, 2)
        tracemalloc.stop()
    return found


def main() -> None:
    """Parse the options and print the measures as JSON."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--folder", type=Path, default=Path("benchmark_tissue_tiles"))
    parser.add_argument("--side", type=int, default=6000)
    parser.add_argument("--rule", default="he_tissue_v2")
    parser.add_argument("--routes", nargs="+", default=["whole_plane", "tiled"])
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--tile", type=int, default=4096)
    parser.add_argument("--sub-window", type=int, default=1024)
    parser.add_argument("--stages", action="store_true")
    parser.add_argument("--one", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stages:
        print(json.dumps(stages(), indent=2))
        return
    if args.one:
        found = one(args.folder, args.one, args.rule, args.workers, args.tile, args.sub_window)
        print(json.dumps(found))
        return
    build(args.folder, args.side)
    results = []
    for route in args.routes:
        command = [sys.executable, __file__, "--one", route, "--folder", str(args.folder)]
        command += ["--rule", args.rule, "--workers", str(args.workers), "--tile", str(args.tile)]
        command += ["--sub-window", str(args.sub_window)]
        done = subprocess.run(command, capture_output=True, text=True, check=True)
        results.append(json.loads(done.stdout.strip().splitlines()[-1]))
    digests = {r["output_sha256"] for r in results}
    print(
        json.dumps({"side": args.side, "same_output": len(digests) == 1, "runs": results}, indent=2)
    )


if __name__ == "__main__":
    main()
