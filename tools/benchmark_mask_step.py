"""Benchmark the mask step's two routes on a synthetic whole-slide tissue mask (roadmap B5).

Usage::

    python tools/benchmark_mask_step.py [--folder DIR] [--side 40000]
        [--routes whole_plane windowed] [--memory-limit 1GiB]
    python tools/benchmark_mask_step.py --stages

The first form writes (once, into ``--folder``) an experiment of one ``side`` x ``side`` image
and its ``uint8`` binary tissue-like mask (255 on tissue, holes and gaps crossing many bands),
both as tiled deflate TIFFs written tile by tile, then scans the mask in a **fresh process** per
route (``scan_masks``: the whole-plane route unplanned, ``memory_limit=None``; the windowed route
with ``--memory-limit``) and prints, as JSON per route: the wall time, the peak memory NumPy
allocated (``tracemalloc``), the process's peak resident memory (Linux ``VmHWM``), the plan and
the SHA-256 of the report's bytes without its ``versions``. Routes are comparable only when the
digests are equal.

``--stages`` measures the plans' constants with ``tracemalloc`` (inputs not counted): the
whole-plane scan's peak bytes per pixel of one plane with few labels, by pixel type
(``B_PIXEL``, ``B_PIXEL_ITEM``), per pair of labels sharing a pixel (``B_PAIR``) and per label
(``B_LABEL``, from a plane of distinct labels); and one band's bytes per pixel (``B_BAND``) on
masks of several kinds. Timings depend on the computer and its load.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

import numpy as np  # noqa: E402

TILE = 512


def tissue_tile(y0: int, x0: int, side: int) -> np.ndarray:
    """Return one tile of the synthetic tissue mask: an ellipse with holes and cut lines."""
    y, x = np.ogrid[y0 : y0 + TILE, x0 : x0 + TILE]
    centre = side / 2
    inside = ((y - centre) / (0.42 * side)) ** 2 + ((x - centre) / (0.35 * side)) ** 2 < 1
    holes = ((y // 37) % 11 == 0) & ((x // 53) % 13 == 0)
    cuts = (y % 4099 == 0) | ((x + y) % 7919 == 0)
    tile = np.where(inside & ~holes & ~cuts, 255, 0).astype(np.uint8)
    return tile[: max(0, side - y0), : max(0, side - x0)]


def build(folder: Path, side: int) -> None:
    """Write the experiment once (``folder/exp``, ``folder/masks``)."""
    import tifffile

    image, mask = folder / "exp" / "a.tif", folder / "masks" / "Tissue" / "a.tif"
    if mask.is_file():
        return
    image.parent.mkdir(parents=True, exist_ok=True)
    mask.parent.mkdir(parents=True, exist_ok=True)
    blank = np.zeros((TILE, TILE), np.uint8)
    corners = [(y, x) for y in range(0, side, TILE) for x in range(0, side, TILE)]
    tiles = dict(shape=(side, side), dtype=np.uint8, tile=(TILE, TILE), compression="zlib")
    tiles["metadata"] = {"axes": "YX"}
    tifffile.imwrite(image, (blank for _ in corners), **tiles)
    full = (np.pad(tissue_tile(y, x, side), _pad(y, x, side)) for y, x in corners)
    tifffile.imwrite(mask, full, **tiles)


def _pad(y: int, x: int, side: int) -> tuple[tuple[int, int], tuple[int, int]]:
    return ((0, TILE - min(TILE, side - y)), (0, TILE - min(TILE, side - x)))


def one(folder: Path, route: str, limit: int) -> dict:
    """Scan the mask on one route in this process and return its measures."""
    from morphobricks_preprocessing import preflight, scan_masks
    from morphobricks_preprocessing.mask_scan_windows import plan_reads

    root = folder / "exp"
    inventory = preflight(root, masks_folder=folder / "masks", bind_headers=True).masks
    plan = plan_reads(inventory, root.resolve(), limit)["a.tif"]
    tracemalloc.start()
    start = time.perf_counter()
    report = scan_masks(inventory, root, memory_limit=None if route == "whole_plane" else limit)
    seconds = time.perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    data = report.to_dict()
    data.pop("versions")
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    return {
        "route": route,
        "seconds": round(seconds, 1),
        "tracemalloc_peak_mib": round(peak / 2**20, 1),
        "peak_rss_mib": round(_hwm() / 2**20, 1),
        "planned": {"route": plan.route, "rows": plan.rows, "estimate": plan.estimate},
        "memory_limit": None if route == "whole_plane" else limit,
        "report_sha256": digest,
        "tissue_pieces_median": data["masks"]["Tissue"]["median_pieces_per_label"],
    }


def _hwm() -> int:
    """Return this process's peak resident memory in bytes (0 when the system gives none)."""
    from benchmark_memory import peak_rss  # tools/, next to this script

    try:
        return peak_rss()[0]
    except OSError:
        return 0


def stages() -> dict:
    """Return the measured constants of the whole-plane plan and of one band (bytes)."""
    from morphobricks_preprocessing.mask_scan import _scan_plane, mask_thresholds
    from morphobricks_preprocessing.mask_stream import PairStream, PieceStream, Tally, label_sizes

    limits = mask_thresholds(None)
    rng = np.random.default_rng(0)
    side = 512
    shape, pixels = (side, side), side * side
    alternating = np.indices(shape).sum(0) % 2 + 1
    few = {  # per pixel, whatever the labels: 2 to 255 labels, as few pairs
        np.dtype(t).name: max(
            _peak(_scan_plane, {"A": m, "B": np.ascontiguousarray(m[::-1])}, limits)
            for m in (alternating.astype(t), rng.integers(0, 256, shape).astype(t))
        )
        / pixels
        for t in (np.uint8, np.uint16, np.uint32, np.int64)
    }
    noise = rng.integers(0, 4097, shape).astype(np.uint16)  # a pair of labels per pixel
    other = rng.permutation(noise.ravel()).reshape(shape)
    per_pair = _peak(_scan_plane, {"A": noise, "B": other}, limits) - few["uint16"] * pixels
    per_pair /= _pairs(noise, other)
    distinct = (rng.permutation(pixels) + 1).reshape(shape).astype(np.uint32)
    per_label = _peak(_scan_plane, {"A": distinct, "B": np.ascontiguousarray(distinct.T)}, limits)
    per_label -= few["uint32"] * pixels + per_pair * _pairs(distinct, distinct.T)
    per_label /= 2 * pixels
    found = {
        "whole_bytes_per_pixel": {name: round(value, 1) for name, value in few.items()},
        "whole_bytes_per_pair": round(per_pair, 1),
        "whole_bytes_per_label": round(per_label, 1),
    }
    kinds = {
        "binary": (rng.random((1000, 1000)) < 0.5).astype(np.uint8),
        "alternating": (np.indices((1000, 1000)).sum(0) % 2 + 1).astype(np.uint8),
        "blocks": (np.arange(10**6).reshape(1000, 1000) // 7 + 1).astype(np.int32),
        "distinct": rng.integers(1, 2**31 - 1, (1000, 1000)).astype(np.uint32),
    }
    for name, mask in kinds.items():
        band, other_band = mask[:200], mask[::-1][:200].copy()
        warm = (PieceStream(), Tally(), PairStream())  # carrying one band's state
        warm[0].add(band)
        warm[1].add(*label_sizes(band))
        warm[2].add(band, other_band)
        band_peak = max(
            _peak(warm[0].add, band),
            _peak(_add_sizes, warm[1], band),
            _peak(warm[2].add, band, other_band),
        )
        found[f"band_bytes_per_pixel_{name}"] = round(band_peak / band.size, 1)
    return found


def _pairs(child: np.ndarray, parent: np.ndarray) -> int:
    """Return how many pairs of labels share a pixel."""
    both = (child != 0) & (parent != 0)
    keys = child[both].astype(np.int64) << 32 | parent[both].astype(np.int64)
    return int(np.unique(keys).size)


def _add_sizes(tally: object, band: np.ndarray) -> None:
    tally.add(*label_sizes_of(band))


def label_sizes_of(band: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return a band's labels and sizes (``mask_stream.label_sizes``)."""
    from morphobricks_preprocessing.mask_stream import label_sizes

    return label_sizes(band)


def _peak(function: Callable[..., object], *args: object) -> int:
    tracemalloc.start()
    try:
        function(*args)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def main(argv: list[str] | None = None) -> int:
    """Build the experiment once and scan it on each route in a fresh process; or ``--stages``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, default=Path("mask_step_benchmark"))
    parser.add_argument("--side", type=int, default=40_000)
    parser.add_argument("--routes", nargs="+", default=["whole_plane", "windowed"])
    parser.add_argument("--memory-limit", default="1GiB")
    parser.add_argument("--stages", action="store_true")
    parser.add_argument("--one", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.stages:
        print(json.dumps(stages(), indent=2))
        return 0
    from morphobricks_preprocessing.cli_run_options import parse_size

    limit = parse_size(args.memory_limit)
    if args.one:
        print(json.dumps(one(args.folder, args.one, limit)))
        return 0
    build(args.folder, args.side)
    for route in args.routes:
        command = [sys.executable, __file__, "--folder", str(args.folder), "--one", route]
        command += ["--memory-limit", args.memory_limit]
        done = subprocess.run(command, capture_output=True, text=True, check=False)
        print(done.stdout.strip() or done.stderr.strip().splitlines()[-1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
