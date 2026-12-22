"""The tiled exact route of the H&E tissue mask: its passes over windows (Spec ADR 0005 TM1-TM9).

:mod:`.he_tissue_tiled` plans the route from the headers; this module runs the plan. Pixels are
read **only** by window, through one ``RunInputs.window_reader`` of the source (never
``read_plane``), and the output only through a window reader of the written file:

1. **Source passes (TM3, TM7).** Full-width row bands, top to bottom, once per channel: the
   source digest (BM12's ``content_sha256`` of the ``CYX`` plane) is fed the canonical header,
   then every row of R, of G, of B, in that order, never holding a whole channel. The first pass
   reads the three channels and, for v2 and v3, adds each band's exact joint histogram: the white is
   :func:`.he_tissue_rule.white_from_histogram` of the sum, the one implementation both routes
   call. The image's fingerprint is checked before the first pass and after each pass.
2. **Computing pass (TM4-TM6).** Core tiles in row-major order, each on its context window.
   The per-pixel stage runs on the windows of a fixed grid (each read as its own C-contiguous
   array, :func:`.he_tissue_compute.window_components`); its results are kept, packed in one
   byte per pixel, in a bounded cache, so a grid window shared by neighbouring tiles is not
   always computed again (a recomputation gives the same bits). Each component is cleaned on
   its own context window (the tile grown by its halo) with :func:`.he_tissue_rule.clean_up`
   and only the core is kept. Counts are integers: the kept pixels and each component's are
   summed over the cores, and normalization's floored fraction of each grid window is turned
   back into its count once per window. Tiles may run in threads; their results are written
   in tile order, so the output is the same for any number of workers.
3. **Output (TM7, Spec ADR 0015 I3).** The cores are written at their place in an
   uncompressed working file (one strip, never published). It is re-read by row bands through
   a window reader: its digest is computed in C order and every core's digest is compared with
   the one computed in memory, so a file that does not hold what was computed is never
   published. It is then compressed band by band (:func:`compress`) into the mask file, laid
   out exactly as the whole-plane route writes it (``he_tissue_file``: the same bytes for the
   same pixels), whose digest must equal the working file's. Before any read, the stored
   file's header is checked to be the one the plan writes (:func:`check_written` for the mask:
   one page of the planned ``(Y, X)``, ``uint8``, deflate strips of the planned height;
   :func:`check_scratch` for the working file). The digest is seeded from the planned shape
   and dtype only once the file is known to hold them, so a file that is larger, of another
   dtype or of another layout is never taken for the mask, even when its planned rectangle
   holds the same bytes (an existing mask is then not reused).
"""

from __future__ import annotations

import functools
import hashlib
import threading
from collections import OrderedDict, deque
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import tifffile

from .axes import AxisMapping
from .he_tissue_compute import window_components
from .he_tissue_file import check_scratch, check_written, write_mask
from .he_tissue_glass import shows_glass
from .he_tissue_inspection import reduced_channel
from .he_tissue_rule import (
    COMPONENT_NAMES,
    clean_up,
    component_names,
    joint_histogram,
    white_from_histogram,
)
from .he_tissue_shown import GREEN, Sums, add_stains
from .he_tissue_tiled import OUTPUT_CACHE, Bounds, TiledPlan, context_bounds, grid
from .inspection_reduce import Reduced, read_reduced
from .mask_lineage import digest_start
from .run_inputs_error import RunInputsError
from .window_reader import WindowReader

if TYPE_CHECKING:
    from .run_inputs import Fov, RunInputs
    from .run_inputs_window import RunWindowReader

OUTPUT_MAPPING = AxisMapping("YX", "YX")
"""How the written ``(Y, X)`` mask is read back by window."""
BITS = {name: bit for bit, name in enumerate(COMPONENT_NAMES)}
"""Each component's bit in the per-pixel cache's packed bytes."""


@dataclass(frozen=True)
class SourceFacts:
    """What the source passes give: the source digest, the white and each channel reduced.

    ``white`` and ``glass`` (:func:`.he_tissue_glass.shows_glass`) are None for v1;
    ``channels`` None unless the run writes inspection pictures.
    """

    content_sha256: str
    white: tuple[float, float, float] | None
    channels: tuple[Reduced, ...] | None = None
    glass: bool | None = None


@dataclass(frozen=True)
class TileTotals:
    """What the computing pass counted, and each core's digest in tile order."""

    counts: Mapping[str, int]
    floored: int
    tile_sha256: tuple[str, ...]


def check_unchanged(run: RunInputs, found: Fov, when: str) -> None:
    """Refuse an image changed since the run, before or between passes (TM7).

    Raises
    ------
    RunInputsError
        Naming the image; nothing is published.
    """
    if not run._unchanged(run._entry(found.relative_path)):
        raise RunInputsError(f"{found.relative_path} changed {when}; nothing is written.")


def source_passes(
    run: RunInputs,
    found: Fov,
    reader: RunWindowReader,
    plan: TiledPlan,
    *,
    white: float | None,
    sums: Sums | None = None,
) -> SourceFacts:
    """Read the source by full-width row bands once per channel: its digest and its white.

    ``white`` is the rule's :func:`.he_tissue_rule.white_share`, or None for a rule with a fixed
    white (v1), which needs no histogram.

    With ``sums`` (a run that writes inspection pictures), each channel's bands are also reduced
    for its thumbnail as they are read (never read again), and the green ones added to ``sums``.
    """
    height, width = plan.shape
    ids = tuple(found.channel_ids)
    digest = digest_start("CYX", "|u1", (3, height, width))
    joint = np.zeros((3, 766, 256), np.int64) if white is not None else None
    reduced = []
    check_unchanged(run, found, "since the run")

    def bands(channel: int) -> Iterator[tuple[int, np.ndarray]]:
        asked = list(ids) if channel == 0 and joint is not None else [ids[channel]]
        for y0 in range(0, height, plan.band_rows):
            bounds = (y0, min(y0 + plan.band_rows, height), 0, width)
            band = reader.read_window(t=0, z=0, bounds=bounds, channels=asked)
            digest.update(band[0].tobytes())
            if joint is not None and channel == 0:
                joint[...] += joint_histogram(band)
            if sums is not None and channel == GREEN:
                sums["green"].add(bounds, band[0])
            yield y0, band[0]

    for channel in range(3):
        if sums is not None:
            reduced.append(reduced_channel(plan.shape, bands(channel)))
        else:
            for _ in bands(channel):
                pass
        check_unchanged(run, found, "while it was read")
    found_white = None if joint is None else white_from_histogram(joint, height * width, white)
    glass = None if joint is None else shows_glass(joint)
    return SourceFacts(digest.hexdigest(), found_white, tuple(reduced) if reduced else None, glass)


class _PixelCache:
    """The per-pixel stage's results by grid window, packed one byte per pixel, bounded.

    Thread-safe. Each grid window's floored count is recorded the first time it is computed,
    so every window of the plane counts once, however often it is computed again.
    """

    def __init__(self, capacity: int, compute: Callable[[Bounds], tuple[np.ndarray, int]]) -> None:
        self._capacity, self._compute = capacity, compute
        self._held: OrderedDict[Bounds, np.ndarray] = OrderedDict()
        self.floored: dict[Bounds, int] = {}
        self._lock = threading.Lock()

    def get(self, bounds: Bounds) -> np.ndarray:
        """Return one grid window's packed results, computing them when not held."""
        with self._lock:
            if bounds in self._held:
                self._held.move_to_end(bounds)
                return self._held[bounds]
        packed, floored = self._compute(bounds)
        with self._lock:
            self.floored.setdefault(bounds, floored)
            self._held[bounds] = packed
            self._held.move_to_end(bounds)
            while len(self._held) > self._capacity:
                self._held.popitem(last=False)
        return packed


def _grid_cell(
    reader: RunWindowReader,
    ids: tuple[str, ...],
    record: Mapping[str, Any],
    white: tuple[float, float, float] | None,
    bounds: Bounds,
    sums: Sums | None = None,
) -> tuple[np.ndarray, int]:
    """Return the per-pixel stage of one grid window: packed components and floored count.

    With ``sums``, the window's stain signals are added to them (once, however often computed).
    """
    pixels = reader.read_window(t=0, z=0, bounds=bounds, channels=list(ids))
    stains = None if sums is None else functools.partial(add_stains, sums, bounds)
    components, floored = window_components(pixels, record, white, stains)
    packed = np.zeros(pixels.shape[1:], np.uint8)
    for name, inside in components.items():
        packed |= inside.view(np.uint8) << BITS[name]
    # normalization's fraction of this window back to its count: exact below 2**51 (TM6)
    return packed, int(np.rint(floored * pixels.shape[1] * pixels.shape[2]))


def _assembled(cache: _PixelCache, plan: TiledPlan, bounds: Bounds) -> np.ndarray:
    """Return the packed per-pixel results of one context window, from the grid's windows."""
    y0, y1, x0, x1 = bounds
    side = plan.sub_window
    out = np.empty((y1 - y0, x1 - x0), np.uint8)
    for gy in range(y0 // side * side, y1, side):
        for gx in range(x0 // side * side, x1, side):
            cell = (gy, min(gy + side, plan.shape[0]), gx, min(gx + side, plan.shape[1]))
            packed = cache.get(cell)
            ty0, ty1, tx0, tx1 = (
                max(y0, cell[0]),
                min(y1, cell[1]),
                max(x0, cell[2]),
                min(x1, cell[3]),
            )
            out[ty0 - y0 : ty1 - y0, tx0 - x0 : tx1 - x0] = packed[
                ty0 - gy : ty1 - gy, tx0 - gx : tx1 - gx
            ]
    return out


def _cores(
    cache: _PixelCache, plan: TiledPlan, record: Mapping[str, Any], core: Bounds
) -> dict[str, np.ndarray]:
    """Return each component cleaned on its context window, cropped to the core (a copy).

    The copy lets each context's result be freed as soon as its core is taken: a view would keep
    the whole context alive until the tile ends, which the memory plan does not count.
    """
    widest = context_bounds(core, max(plan.halos.values()), plan.shape)
    packed = _assembled(cache, plan, widest)
    y0, y1, x0, x1 = core
    cleaned = {}
    for component in record["components"]:
        name = component["name"]
        cy0, cy1, cx0, cx1 = context_bounds(core, plan.halos[name], plan.shape)
        window = packed[cy0 - widest[0] : cy1 - widest[0], cx0 - widest[2] : cx1 - widest[2]]
        mask = np.ascontiguousarray((window >> BITS[name]) & 1).view(bool)
        result = clean_up(mask, component["cleanup"])
        cleaned[name] = result[y0 - cy0 : y1 - cy0, x0 - cx0 : x1 - cx0].copy()
        del mask, result
    return cleaned


def _tile(
    cache: _PixelCache,
    plan: TiledPlan,
    record: Mapping[str, Any],
    sums: Sums | None,
    core: Bounds,
) -> tuple[np.ndarray, dict[str, int], str]:
    """Compute one core tile: the ``uint8`` kept pixels, its counts and the core's digest.

    With ``sums``, the cleaned components of the core are added to them.
    """
    cleaned = _cores(cache, plan, record, core)
    names = component_names(record)
    for name in names if sums is not None else ():
        sums[name].add(core, cleaned[name])
    keep = ~np.logical_or.reduce([cleaned[name] for name in names])
    counts = {"kept": int(keep.sum()), **{name: int(cleaned[name].sum()) for name in names}}
    output = np.ascontiguousarray(keep, dtype=np.uint8)
    return output, counts, hashlib.sha256(output.tobytes()).hexdigest()


def _in_order(
    cores: tuple[Bounds, ...], work: Callable[[Bounds], tuple], workers: int
) -> Iterator[tuple]:
    """Yield ``work(core)`` in the cores' order, ``workers`` threads, ``2 * workers`` in flight.

    Not :func:`.window_map.map_windows`: it hands each call one window read by the reader, while
    a tile reads its context from the shared cache of per-pixel grid windows (:class:`_PixelCache`).
    """
    if workers == 1:
        yield from (work(core) for core in cores)
        return
    with ThreadPoolExecutor(workers, thread_name_prefix="he_tissue_tiles") as pool:
        pending: deque = deque()
        try:
            for core in cores:
                pending.append(pool.submit(work, core))
                if len(pending) >= 2 * workers:
                    yield pending.popleft().result()
            while pending:
                yield pending.popleft().result()
        finally:
            for future in pending:
                future.cancel()


def write_tiles(
    temporary: Path,
    reader: RunWindowReader,
    found: Fov,
    record: Mapping[str, Any],
    plan: TiledPlan,
    white: tuple[float, float, float] | None,
    sums: Sums | None = None,
) -> TileTotals:
    """Compute every core tile and write it in place in ``temporary`` (the computing pass).

    ``temporary`` is the route's uncompressed working file (:func:`compress` makes the mask of
    it): each core's rows are written at their place, so no row band is ever held whole.
    ``sums`` are completed with what the inspection pictures show of it.
    """
    height, width = plan.shape
    offset, size = tifffile.imwrite(
        temporary,
        shape=(height, width),
        dtype=np.uint8,
        photometric="minisblack",
        metadata={"axes": "YX"},
        returnoffset=True,
    )
    if size != height * width:  # one uncompressed strip, written in place
        raise ValueError(f"{found.relative_path}: the mask file is not laid out as expected")
    cache = _PixelCache(
        plan.block_cache_blocks,
        functools.partial(_grid_cell, reader, tuple(found.channel_ids), record, white, sums=sums),
    )
    counts = dict.fromkeys(("kept", *COMPONENT_NAMES), 0)
    digests = []
    cores = grid(plan.shape, plan.tile)
    with open(temporary, "r+b") as stream:
        for core, (output, found_counts, digest) in zip(
            cores,
            _in_order(cores, functools.partial(_tile, cache, plan, record, sums), plan.workers),
            strict=True,
        ):
            y0, _y1, x0, _x1 = core
            for row in range(output.shape[0]):
                stream.seek(offset + (y0 + row) * width + x0)
                stream.write(output[row].tobytes())
            for name, value in found_counts.items():
                counts[name] += value
            digests.append(digest)
    if set(cache.floored) != set(grid(plan.shape, plan.sub_window)):
        raise ValueError(f"{found.relative_path}: a window of the plane was not computed (a bug)")
    return TileTotals(counts, sum(cache.floored.values()), tuple(digests))


def output_digest(
    path: Path, plan: TiledPlan, tile_sha256: tuple[str, ...] | None, *, scratch: bool = False
) -> str:
    """Re-read a written mask by row bands: its digest, every core's checked when given.

    The stored header is checked first (:func:`.he_tissue_file.check_written`, or
    :func:`.he_tissue_file.check_scratch` for the working file), so the digest's header, seeded
    from the planned shape and dtype, is the file's own.

    Raises
    ------
    ValueError
        When the stored file is not laid out as planned, or a core does not re-read as
        computed (the file is not published).
    """
    (check_scratch if scratch else check_written)(path, plan.shape)
    height, width = plan.shape
    digest = digest_start("YX", "|u1", (height, width))
    cores = grid(plan.shape, plan.tile)
    found: list[str] = []
    with WindowReader(
        path, OUTPUT_MAPPING, cache_bytes=OUTPUT_CACHE, memory_limit=plan.memory_limit
    ) as reader:
        for row0 in range(0, height, plan.tile):
            row1 = min(row0 + plan.tile, height)
            hashers = [hashlib.sha256() for x0 in range(0, width, plan.tile)]
            for y0 in range(row0, row1, plan.band_rows):
                bounds = (y0, min(y0 + plan.band_rows, row1), 0, width)
                band = reader.read_window(bounds=bounds, channels=(0,))[0]
                digest.update(band.tobytes())
                for index, x0 in enumerate(range(0, width, plan.tile)):
                    hashers[index].update(
                        np.ascontiguousarray(band[:, x0 : x0 + plan.tile]).tobytes()
                    )
            found += [hasher.hexdigest() for hasher in hashers]
    if tile_sha256 is not None and tuple(found) != tile_sha256:
        wrong = next(i for i, (a, b) in enumerate(zip(found, tile_sha256, strict=True)) if a != b)
        raise ValueError(
            f"the tile at {cores[wrong]} did not re-read as computed; nothing was published"
        )
    return digest.hexdigest()


def _reader(path: Path, plan: TiledPlan) -> WindowReader:
    """Return a window reader of a written mask (or working file), its cache the plan's."""
    return WindowReader(
        path, OUTPUT_MAPPING, cache_bytes=OUTPUT_CACHE, memory_limit=plan.memory_limit
    )


def compress(scratch: Path, temporary: Path, plan: TiledPlan) -> None:
    """Write the mask file (:func:`.he_tissue_file.write_mask`) from the working file's bands.

    The working file is read by full-width row bands, top to bottom, through a window reader:
    the same strips, so the same bytes, as the whole-plane route writes from the mask it holds.
    """
    height, width = plan.shape
    with _reader(scratch, plan) as reader:
        bands = (
            reader.read_window(bounds=(y0, min(y0 + plan.band_rows, height), 0, width),
                               channels=(0,))[0]
            for y0 in range(0, height, plan.band_rows)
        )  # fmt: skip
        write_mask(temporary, plan.shape, bands)


def mask_reduced(scratch: Path, plan: TiledPlan) -> Reduced:
    """Reduce the checked working file for the mask's inspection thumbnail, by windows."""
    with _reader(scratch, plan) as reader:
        (reduced,) = read_reduced(
            lambda bounds: reader.read_window(bounds=bounds, channels=(0,))[0].astype(bool),
            plan.shape,
        )
    return reduced
