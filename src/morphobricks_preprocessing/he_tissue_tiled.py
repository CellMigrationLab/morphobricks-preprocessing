"""The tiled exact route of the H&E tissue mask: its refusals, geometry and memory plan.

Spec ADR 0005, amendment of 12 December 2026 (accepted 13 December 2026), TM1-TM11. The tiled
route is a bounded-memory re-route of the same computation as the whole-plane route, not a new
rule: it writes byte-identical pixels and an identical lineage line. Everything here is decided
from the rule record and the plane's header before any pixel is read; the execution is in
:mod:`.he_tissue_tiles`.

- **Refusals (TM8).** One constructor, :func:`refuse_tiled`, with the closed reasons
  :data:`REASONS`: a rule step without a stated exact tiled method (``rule_step``), a plan over
  the memory budget (``memory``, a :class:`.windows.WindowMemoryError`), a source that cannot
  be read by window (``layout``, a :class:`.windows.WindowLayoutError`) and a window of
  ``2**51`` pixels or more (``window_size``). Each says that nothing was read or written and
  names the whole-plane route; neither route switches to the other by itself (TM10).
- **Halos (TM5)** come from the rule record (:func:`.he_tissue_rule.component_halo`), never
  from a constant: nuclei 16, red cells 15 and background 1003 px for ``he_tissue`` v1 and v2,
  background 1002 px for v3.
- **Geometry.** Core tiles of :data:`TILE` px in row-major order, each computed on its context
  window (the tile grown by a halo and clipped at the plane edge, ADR 0004 EW5's formula); the
  per-pixel stage on the windows of a fixed grid of :data:`SUB_WINDOW` px (each read as its own
  C-contiguous array, TM4); full-width row bands for the source digest and the histogram.
- **Fitting the budget.** :func:`fitted_plan` first makes the source reader's cache smaller,
  then takes fewer workers (neither changes the mask); it never takes more memory than allowed
  nor another tile size, and refuses what still does not fit.
- **Memory (TM9).** :func:`tiled_plan` adds up the terms of :attr:`TiledPlan.parts`. Per
  worker, the larger of its two stages, which never overlap within one worker: the per-pixel
  stage ``A + S^2 * (b_pixel + 3)`` plus one window's read, and the clean-up
  ``A * (b_clean + 2) + 2 T^2`` (``A`` the largest context window's area, ``T`` the tile: a tile
  keeps only copies of its cores, never their contexts). Then the larger of the three passes'
  own terms (the bands, two live at once, with v2's per-pixel histogram buffers; the workers,
  the per-pixel cache and the tiles waiting; the output re-read and its cache), plus, counted
  for every pass (an upper bound): v2's two joint histograms and their counting buffer, the
  source reader's cache and the bookkeeping. :data:`B_PIXEL` and :data:`B_CLEAN` are measured
  (contract §15.3; ``tools/benchmark_tissue_tiles.py --stages``); the clean-up's labels are
  ``int32`` and its piece sizes at most one ``int64`` per 2 x 2 pixels (the most 8-connected
  pieces a map holds), within :data:`B_CLEAN`. The bookkeeping (each grid window's bounds and
  floored count, each core's bounds and digests) grows with the number of windows, so with the
  plane's area; it is counted from the header at a fixed 1 KiB an entry, never left out. The
  plan bounds the working memory of the route's arrays and records, not the process's resident
  memory (the interpreter, the libraries and the allocator's own overhead come on top).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from functools import partial
from typing import Any

from .he_tissue_rule import (
    OPERATORS,
    QUANTITIES,
    SUMS,
    component_halo,
    component_names,
    estimates_white,
    white_share,
)
from .inspection_inventory import MODES, THUMBNAILS
from .inspection_key import keyed_grid
from .inspection_reduce import thumbnail_grid
from .planes import DEFAULT_MEMORY_LIMIT, PlaneMemoryError, format_bytes
from .windows import WindowLayoutError, WindowMemoryError

WHOLE_PLANE, TILED, AUTO = "whole_plane", "tiled", "auto"
ROUTES = (WHOLE_PLANE, TILED)
"""The two routes; :data:`AUTO` lets the fixed rule of :func:`choose_route` decide."""
TILE = 4096
"""The core tile's side in pixels (owner answer 2 of 13 December 2026; execution, not identity)."""
SUB_WINDOW = 1024
"""The side of a per-pixel window in pixels (owner answer 2; execution, not identity)."""
B_PIXEL = 96
"""Peak bytes per pixel of the per-pixel stage on one window (measured 89.3, uint8 input not
counted; normalization's float64 OD and the quantities)."""
B_CLEAN = 16
"""Peak bytes per pixel of one component's clean-up on its context window (measured 13.0
for v2 and 14.0 for v3: the boolean maps, SciPy's int32 labels and the opening's scratch)."""
B_WHOLE = 112
"""Peak bytes per pixel of the whole-plane route after its read (measured 89.1 for the rule;
with the plane, its digest copy and the output)."""
B_HISTOGRAM = 24
"""Peak bytes per pixel of one window's joint histogram (index arrays in ``intp``)."""
JOINT_BYTES = 3 * SUMS * 256 * 8
"""The joint histogram of v2's first pass, whatever the plane's size (about 4.7 MB)."""
OUTPUT_CACHE = 1 << 20
"""The output re-read's cache: an uncompressed file is read from the file, not cached."""
B_INSPECTION = 128
"""Peak bytes per thumbnail pixel of a mask's inspection pictures (reducing the three channels
and the mask, then drawing them; measured 113-117, ``he_tissue_inspection``): at most 128 MiB,
whatever the plane's size, as a thumbnail has at most 1024 x 1024 pixels."""
B_SHOWN = 48
"""More bytes per pixel of :func:`.inspection_key.keyed_grid` for the stain maps and the regions
left out: six ``int64`` sums (``he_tissue_shown``), held from the first pass; with
:data:`B_INSPECTION` the two cover the peak while they are drawn (measured 145 of 176)."""
_COUNTING_BYTES = SUMS * 256 * 8
# one channel's np.bincount output, live while a joint histogram is counted (about 1.6 MB)
_ENTRY_BYTES = 1024
# the bookkeeping of one grid window, core tile or band: its bounds, floored count, digests and
# the sets that check them (test_he_tissue_tiles_integrity measures what they hold)
MAX_WINDOW_PIXELS = 2**51
"""A window holding this many pixels or more is refused: a fraction back to its count is exact
below it (TM6)."""
REASONS = ("rule_step", "memory", "layout", "window_size")
"""The closed reasons of :func:`refuse_tiled` (Spec ADR 0005 TM8)."""
_KNOWN_KEYS = {"id", "version", "status", "input", "colour", "connectivity", "disk"}
_KNOWN_KEYS |= {"components", "combine", "white"}
_WHITE_ESTIMATES = {
    "per channel: median of the pixels whose R+G+B >= percentile(R+G+B, 99.9, "
    "method='linear'), at least 1": 1.0,
    "per channel: median of the pixels whose R+G+B >= 0.95 * percentile(R+G+B, 99.9, "
    "method='linear'), at least 1": 0.95,
}
"""The white estimates with an exact method on tiles (v2's, v3's), and each one's share."""
ALLOW_MORE = "Allow more memory (memory_limit, or --memory-limit)."
"""The advice of a memory refusal whose need is not known (one window over the reader's limit)."""
_WHY = {
    "rule_step": "the rule holds a step without an exact method on tiles",
    "memory": "the tiled plan needs more memory than the budget",
    "layout": "the image cannot be read by window",
    "window_size": "a window would hold 2**51 pixels or more",
}


class TiledRouteRefused(Exception):
    """A refusal of the tiled route (TM8); ``reason`` is one of :data:`REASONS`."""

    reason: str


class TiledRuleRefused(TiledRouteRefused, ValueError):
    """The tiled route refuses the rule record or the window size; nothing was read."""


class TiledMemoryRefused(TiledRouteRefused, WindowMemoryError):
    """The tiled plan is over the memory budget; nothing was read."""


class TiledLayoutRefused(TiledRouteRefused, WindowLayoutError):
    """The image cannot be read by window; nothing was read."""


class WholePlaneMemoryRefused(PlaneMemoryError):
    """The whole-plane plan is over the memory budget; nothing was read (TM10)."""


def refuse_tiled(
    reason: str, *, image: str, detail: str, advice: str = ALLOW_MORE
) -> TiledRouteRefused:
    """Return the tiled route's refusal for ``reason``: the one constructor (TM8, BM9's rule).

    A ``memory`` refusal starts with ``advice``: what to type for the mask to be made.

    Raises
    ------
    ValueError
        For a reason that is not one of :data:`REASONS` (a bug).
    """
    if reason not in REASONS:
        raise ValueError(f"unknown tiled refusal reason {reason!r}")
    cls = {"memory": TiledMemoryRefused, "layout": TiledLayoutRefused}.get(reason, TiledRuleRefused)
    first = f"{advice} The mask is the same. Why: the" if reason == "memory" else "the"
    error = cls(
        f"{image}: {first} tiled route of the H&E tissue mask is refused: {_WHY[reason]} "
        f"({detail}). Nothing was read or written for this image. The whole-plane route (route "
        f'"{WHOLE_PLANE}") computes the same mask when the plane fits in memory; the tiled '
        "route never switches to it by itself."
    )
    error.reason = reason
    return error


def _advice(need: int, limit: int, pictures: int) -> str:
    """Return what to type for a plan that needs ``need`` bytes at the least to fit."""
    if need > 2**30:
        count, unit, size = math.ceil(need / 2**30), "GiB", 2**30
    else:  # a small budget: the next 64 MiB
        count, unit, size = 64 * math.ceil(need / 2**26), "MiB", 2**20
    text = f"Type --memory-limit {count}{unit} (memory_limit={count * size} in Python)."
    if pictures and need - pictures <= limit:
        text += ' Or write no pictures: inspection = "none" (--inspection none).'
    return text


def refuse_whole_plane(
    image: str, estimate: int, budget: int, *, preview: bool
) -> PlaneMemoryError:
    """Return the whole-plane route's refusal of a plan over the budget, naming the tiled one."""
    what = "previewing" if preview else "computing"
    advice = (
        "A preview holds whole-plane arrays, so it has no tiled route. Write the mask instead "
        f'(route "{TILED}", or "{AUTO}"): the notebook card then shows the written mask\'s '
        "picture, and in Python he_tissue_thumbnail.tissue_mask_thumbnail renders it. Or, in "
        "Python, give a larger memory_limit."
        if preview
        else f'The tiled route (route "{TILED}") computes the same mask in bounded memory; the '
        "whole-plane route never switches to it by itself. Ask for it, or allow more memory."
    )
    return WholePlaneMemoryRefused(
        f"{image}: {what} the H&E tissue mask on the whole plane needs about "
        f"{format_bytes(estimate)}, over the memory budget of {format_bytes(budget)}. Nothing "
        f"was read or written. {advice}"
    )


def tiled_halos(record: Mapping[str, Any], *, image: str) -> dict[str, int]:
    """Return each component's halo, refusing a record the tiled route cannot compute exactly.

    Every key, quantity, operator, clean-up step and the combination must be ones with a
    stated exact method on tiles (TM3-TM6); the white estimate must be v2's or v3's, whose
    exact method is the joint histogram. Anything else is refused (``rule_step``) before any read.

    Raises
    ------
    TiledRuleRefused
        ``rule_step``.
    """
    extra = sorted(set(record) - _KNOWN_KEYS)
    problem = f"unknown rule keys {extra}" if extra else None
    try:
        names = component_names(record)
    except ValueError as exc:
        names, problem = (), problem or str(exc)
    if problem is None and record.get("combine") != f"keep = not ({' or '.join(names)})":
        problem = f"the combination {record.get('combine')!r}"
    if problem is None and estimates_white(record):
        estimate = record["white"].get("estimate")
        if _WHITE_ESTIMATES.get(estimate) != white_share(record):
            problem = f"the white estimate {estimate!r}"
    halos = {}
    for component in record.get("components", ()) if problem is None else ():
        for quantity, operator, _threshold in component["pixel"]:
            if quantity not in QUANTITIES or operator not in OPERATORS:
                problem = f"the comparison {quantity} {operator}"
        try:
            halos[component["name"]] = component_halo(component)
        except ValueError as exc:
            problem = str(exc)
    if problem is not None:
        raise refuse_tiled("rule_step", image=image, detail=problem)
    return halos


Bounds = tuple[int, int, int, int]


def grid(shape: tuple[int, int], side: int) -> tuple[Bounds, ...]:
    """Return the ``side`` px windows covering a plane, row-major (the last ones smaller)."""
    height, width = shape
    return tuple(
        (y, min(y + side, height), x, min(x + side, width))
        for y in range(0, height, side)
        for x in range(0, width, side)
    )


def context_bounds(bounds: Bounds, halo: int, shape: tuple[int, int]) -> Bounds:
    """Return a tile grown by ``halo`` on every side and clipped at the plane (ADR 0004 EW5)."""
    y0, y1, x0, x1 = bounds
    return (
        max(0, y0 - halo),
        min(shape[0], y1 + halo),
        max(0, x0 - halo),
        min(shape[1], x1 + halo),
    )


def band_rows(width: int, sub_window: int) -> int:
    """Return the rows of one full-width band: about ``sub_window**2`` pixels, at least one row."""
    return max(1, sub_window * sub_window // width)


@dataclass(frozen=True)
class TiledPlan:
    """What the tiled route holds at most, worked out before any pixel is read (TM9).

    ``parts`` names each term of ``memory_estimate`` in bytes (for the refusal and the record).
    """

    shape: tuple[int, int]
    tile: int
    sub_window: int
    halos: Mapping[str, int]
    workers: int
    passes: int
    band_rows: int
    block_cache_blocks: int
    memory_estimate: int
    memory_limit: int
    parts: Mapping[str, int] = field(default_factory=dict)
    workers_asked: int = 0
    cache_asked: int = 0

    def execution(self) -> dict[str, Any]:
        """Return the execution record of this plan (never part of an identity, TM2)."""
        return {
            "route": TILED,
            "tile": self.tile,
            "sub_window": self.sub_window,
            "halos": dict(self.halos),
            "passes": self.passes,
            "workers": self.workers,
            "workers_asked": self.workers_asked or self.workers,
            "reader_cache": self.parts["reader cache"],
            "reader_cache_asked": self.cache_asked or self.parts["reader cache"],
            "memory_estimate": self.memory_estimate,
            "memory_limit": self.memory_limit,
        }


def tiled_plan(
    shape: tuple[int, int],
    halos: Mapping[str, int],
    *,
    white: bool,
    tile: int,
    sub_window: int,
    workers: int,
    reads: Mapping[str, int],
    memory_limit: int,
) -> TiledPlan:
    """Return the tiled route's memory plan, which may be over ``memory_limit`` (TM8 d, TM9).

    ``reads`` holds, from the headers, the largest working memory of one window read for the
    bands (``"band"``), the per-pixel windows (``"block"``) and the written output's bands
    (``"output"``), and the reader's cache (``"cache"``). ``white`` is True for a rule with a
    first pass (v2). ``reads["inspection"]``, when given, is the memory of the inspection
    pictures (:func:`inspection_bytes`), counted for every pass (an upper bound).

    Raises
    ------
    TiledRuleRefused
        ``window_size``, for a window of :data:`MAX_WINDOW_PIXELS` or more.
    """
    image = reads.get("image", "the image")
    height, width = shape
    halo = max(halos.values())
    context = min(tile + 2 * halo, height) * min(tile + 2 * halo, width)
    rows = band_rows(width, sub_window)
    if max(context, sub_window * sub_window, rows * width) >= MAX_WINDOW_PIXELS:
        raise refuse_tiled("window_size", image=image, detail=f"a context of {context} pixels")
    tiles = math.ceil(height / tile) * math.ceil(width / tile)
    windows = math.ceil(height / sub_window) * math.ceil(width / sub_window)
    per_side = math.ceil(min(tile + 2 * halo, max(height, width)) / sub_window) + 1
    blocks = per_side * per_side + workers * per_side
    core = min(tile, height) * min(tile, width)
    per_worker = max(
        context * 1 + sub_window**2 * (B_PIXEL + 3) + reads["block"],  # per-pixel stage
        context * (B_CLEAN + 2) + core * 2,  # clean-up of the largest context, the core kept
    )
    parts = {
        # two bands live at once: the next is read while the last is still held
        "first passes": rows * width * (2 * 3 + (B_HISTOGRAM if white else 0)) + reads["band"],
        # the sum, one band's own and its counting buffer
        "joint histogram": 2 * JOINT_BYTES + _COUNTING_BYTES if white else 0,
        "workers": workers * per_worker,
        "per-pixel cache": blocks * sub_window * sub_window,
        "tiles waiting": (2 * workers + 1) * core,
        "output re-read": rows * width * 2 + reads["output"] + OUTPUT_CACHE,
        "reader cache": reads["cache"],
        "bookkeeping": _ENTRY_BYTES * (windows + 2 * tiles + math.ceil(height / rows)),
        "inspection": reads.get("inspection", 0),
    }
    compute = parts["workers"] + parts["per-pixel cache"] + parts["tiles waiting"]
    estimate = (
        max(parts["first passes"], compute, parts["output re-read"])
        + parts["joint histogram"]
        + parts["reader cache"]
        + parts["bookkeeping"]
        + parts["inspection"]
    )
    # Three ordered passes for the source digest (the first also counts v2's histogram), then
    # the computing pass; the written output is re-read once more.
    return TiledPlan(
        shape, tile, sub_window, dict(halos), workers, 4, rows, blocks, estimate, memory_limit,
        parts,
    )  # fmt: skip


def fitted_plan(
    shape: tuple[int, int],
    halos: Mapping[str, int],
    *,
    white: bool,
    tile: int,
    sub_window: int,
    workers: int,
    reads: Mapping[str, int],
    memory_limit: int,
) -> TiledPlan:
    """Return the plan within ``memory_limit``, or refuse it (TM8 b); the mask is the same.

    A plan (:func:`tiled_plan`, its arguments) over the budget is made to fit by two things that
    change the time only: the source reader's cache is made smaller, down to a quarter of
    ``reads["cache"]`` (less, and every worker decodes the same pieces again and again); then one
    worker fewer is tried, again from the full cache. The last worker may go without a cache. The
    budget, the tiles and the pictures asked for are never changed. The plan records what was
    asked (``workers_asked``, ``cache_asked``).

    Raises
    ------
    TiledMemoryRefused
        ``memory``, when one worker without a cache does not fit: the refusal starts with the
        ``--memory-limit`` to type.
    """
    asked = reads["cache"]
    planned = partial(tiled_plan, shape, halos, white=white, tile=tile, sub_window=sub_window,
                      memory_limit=memory_limit)  # fmt: skip
    for count in range(workers, 0, -1):
        plan = planned(workers=count, reads=reads)
        least = min(asked, 1 if count == 1 else math.ceil(asked / 4))
        cache = min(asked, asked - (plan.memory_estimate - memory_limit))
        if cache >= least:
            plan = planned(workers=count, reads={**reads, "cache": cache})
            return replace(plan, workers_asked=workers, cache_asked=asked)
    need = plan.memory_estimate - asked + 1
    parts = {**plan.parts, "reader cache": 0}
    terms = ", ".join(f"{name} {in_mib(size)}" for name, size in parts.items() if size)
    raise refuse_tiled(
        "memory",
        image=reads.get("image", "the image"),
        detail=f"it needs {in_mib(need)} with one worker and no read cache, over the memory limit "
        f"of {in_mib(memory_limit)}: {terms}; tiles stay {plan.tile} px, never made smaller to fit",
        advice=_advice(need, memory_limit, plan.parts["inspection"]),
    )


def in_mib(size: int) -> str:
    """Return a size in whole MiB, rounded up, so that a need never reads as its limit."""
    return f"{math.ceil(size / 2**20):,} MiB"


def fitted_words(execution: Mapping[str, Any]) -> str:
    """Return how the tiled route ran, for the user: its workers and what was lowered to fit."""
    workers, asked = execution["workers"], execution["workers_asked"]
    text = f"with {workers} worker{'' if workers == 1 else 's'}"
    cache, cache_asked = execution["reader_cache"], execution["reader_cache_asked"]
    lowered = [f"{asked} workers asked for"] if workers < asked else []
    if cache < cache_asked:
        lowered.append(f"read cache {in_mib(cache)}, not {in_mib(cache_asked)}")
    if not lowered:
        return text
    limit = in_mib(execution["memory_limit"])
    return f"{text} to stay within the memory limit of {limit} ({'; '.join(lowered)})"


def inspection_bytes(shape: tuple[int, int], *, inspection: bool) -> int:
    """Return the memory of a mask's inspection pictures, 0 when they are not written.

    :data:`B_INSPECTION` per pixel of the thumbnail grid, :data:`B_SHOWN` per pixel of the grid
    of the pictures with a legend (contract §23).
    """
    if not inspection:
        return 0
    rows, cols = thumbnail_grid(shape).shape
    shown = keyed_grid(shape).shape
    return rows * cols * B_INSPECTION + shown[0] * shown[1] * B_SHOWN


def whole_plane_estimate(shape: tuple[int, int], *, white: bool, inspection: bool = False) -> int:
    """Return the whole-plane route's peak memory, its read included.

    :data:`B_WHOLE` per pixel, plus, for a rule that estimates its white (``white``, v2), the
    joint histogram and its counting buffer, whatever the plane's size (about 6.3 MB), plus the
    inspection pictures when they are written (:func:`inspection_bytes`).
    """
    fixed = JOINT_BYTES + _COUNTING_BYTES if white else 0
    return shape[0] * shape[1] * B_WHOLE + fixed + inspection_bytes(shape, inspection=inspection)


@dataclass(frozen=True)
class RouteChoice:
    """How each mask of a batch is computed: the route, the memory budget and the threads.

    Execution only, never part of a mask's identity (TM2); so is ``inspection``, the pictures
    written beside each mask (Spec ADR 0015 I2, auxiliary outputs: ``"thumbnails"``, ``"none"``
    or ``"full"``). Checked when made: an unknown route or inspection, a budget or a worker
    count that is not a whole number of at least 1 is a ``ValueError``.
    """

    route: str = AUTO
    memory_limit: int = DEFAULT_MEMORY_LIMIT
    workers: int = 1
    inspection: str = THUMBNAILS

    def __post_init__(self) -> None:
        choose_route(self.route, 0, 0)
        if self.inspection not in MODES:
            raise ValueError(f"inspection is one of {', '.join(MODES)}; got {self.inspection!r}")
        for name in ("memory_limit", "workers"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} is a whole number of at least 1; got {value!r}")


def choose_route(requested: str, whole_estimate: int, memory_limit: int) -> tuple[str, str]:
    """Return the route and why: as requested, or by the fixed rule from the headers (TM10).

    With :data:`AUTO` (owner answer 1, in force once TC1-TC10 pass): the whole-plane route when
    its plan fits ``memory_limit``, the tiled route otherwise. Never changed after a refusal.

    Raises
    ------
    ValueError
        For a route that is not :data:`AUTO` or one of :data:`ROUTES`.
    """
    if requested == AUTO:
        route = WHOLE_PLANE if whole_estimate <= memory_limit else TILED
        return route, "the whole-plane plan is over the memory budget" if route == TILED else (
            "the whole-plane plan fits the memory budget"
        )
    if requested not in ROUTES:
        raise ValueError(f'The route is "{AUTO}", "{WHOLE_PLANE}" or "{TILED}"; got {requested!r}.')
    return requested, "requested"
