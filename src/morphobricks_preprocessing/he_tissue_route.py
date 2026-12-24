"""Which route computes an H&E tissue mask, and the tiled route's write (Spec ADR 0005 TM1-TM10).

``RunInputs.he_tissue_mask`` comes here. Every refusal that needs no pixel runs first
(:func:`.he_tissue_mask.prepared`), then the route is chosen **before any pixel is read**, from
the request and the headers only (TM10), and recorded on the result
(:attr:`.he_tissue_mask.TissueMaskResult.execution`), never in the lineage line (TM2):

- ``route="auto"`` (the default, owner answer 1 of 13 December 2026, in force since TC1-TC10
  pass): the whole-plane route when its plan fits ``memory_limit``, the tiled route otherwise;
- ``route="whole_plane"``: the canonical computation; a plan over the budget is refused naming
  the tiled route;
- ``route="tiled"``: :mod:`.he_tissue_tiled`'s plan and :mod:`.he_tissue_tiles`' passes; a
  refusal (TM8) names the whole-plane route.

Neither route switches to the other after a refusal. Both write byte-identical pixels and an
identical lineage line, so a mask written by one is reused by the other (BM15's comparator).
"""

from __future__ import annotations

import dataclasses
import functools
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from .he_tissue_file import STRIP_BYTES
from .he_tissue_inspection import Pictures, check_mode, kept_note, pictures_of, published, stage
from .he_tissue_mask import (
    OUTPUT_AXES,
    SOURCE_AXES,
    Prepared,
    TissueMaskResult,
    _result,
    prepared,
    published_result,
    whole_plane_mask,
)
from .he_tissue_reuse import BatchChecks, collision, differences, refuse_other_rule
from .he_tissue_rule import COMPONENT_NAMES, DEFAULT_RULE, estimates_white
from .he_tissue_run_facts import whole_plane_plan
from .he_tissue_shown import shown_sums
from .he_tissue_tiled import (
    AUTO,
    SUB_WINDOW,
    TILE,
    WHOLE_PLANE,
    RouteChoice,
    TiledPlan,
    TiledRouteRefused,
    band_rows,
    choose_route,
    fitted_plan,
    inspection_bytes,
    refuse_tiled,
    refuse_whole_plane,
    tiled_halos,
    tiled_plan,
)
from .he_tissue_tiles import (
    check_unchanged,
    compress,
    mask_reduced,
    output_digest,
    source_passes,
    write_tiles,
)
from .inspection_inventory import NONE, THUMBNAILS
from .lineage_schema import BM15_LINE_KEYS, EXPERIMENT_ROOT
from .mask_lineage import TEMP_SUFFIX, digest_record, publish_file, roll_back_pending
from .planes import DEFAULT_MEMORY_LIMIT, PlaneReadError
from .windows import WindowLayoutError, WindowMemoryError

if TYPE_CHECKING:
    from .run_inputs import RunInputs
    from .run_inputs_window import RunWindowReader


@dataclass(frozen=True)
class TileGeometry:
    """The tiled route's core tile, per-pixel window sides and threads (execution, never identity).

    The sides' defaults are the owner's (13 December 2026). Smaller values are for tests, which
    make every structure cross a tile border; the output is the same for any geometry (TC1) and
    any number of ``workers`` (threads computing tiles).
    """

    tile: int = TILE
    sub_window: int = SUB_WINDOW
    workers: int = 1


def he_tissue_mask(
    run: RunInputs,
    fov: object,
    *,
    output_mask_id: str,
    rule: str = DEFAULT_RULE,
    route: str = AUTO,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
    geometry: TileGeometry | None = None,
    inspection: str = THUMBNAILS,
) -> TissueMaskResult:
    """Write one position's tissue mask with its lineage line, on the route chosen first.

    With ``inspection`` other than ``"none"``, its inspection pictures are written in the
    mask type's ``inspection/`` (:mod:`.he_tissue_inspection`); a reused mask keeps the
    inspection it was written with.

    Raises
    ------
    ValueError
        Every refusal of :mod:`.he_tissue_mask`; an unknown route, memory budget or worker
        count (:class:`.he_tissue_tiled.RouteChoice`); the tiled
        route's ``rule_step`` and ``window_size`` refusals (:mod:`.he_tissue_tiled`).
    PlaneMemoryError
        The whole-plane plan over ``memory_limit`` (naming the tiled route), or the tiled plan
        over it (``memory``, a ``WindowMemoryError``, naming the whole-plane route).
    WindowLayoutError
        The tiled route's ``layout`` refusal.
    RunInputsError
        An image that is not the run's, or that changed since the run or between passes.
    """
    geometry = geometry or TileGeometry()
    choice = RouteChoice(route, memory_limit, geometry.workers)  # refused first when unknown
    choice = dataclasses.replace(choice, inspection=check_mode(inspection))
    return write_tissue_mask(run, fov, output_mask_id, rule, choice, geometry)


def write_tissue_mask(
    run: RunInputs,
    fov: object,
    output_mask_id: str,
    rule: str,
    choice: RouteChoice,
    geometry: TileGeometry,
    checks: BatchChecks | None = None,
) -> TissueMaskResult:
    """Write one position's tissue mask as :func:`he_tissue_mask`, from its checked settings.

    ``checks`` is what a batch of images checked once (:class:`.he_tissue_reuse.BatchChecks`);
    None for one image alone.
    """
    memory_limit, inspection = choice.memory_limit, choice.inspection
    ready = prepared(run, fov, output_mask_id, rule, inspection, checks)
    image = ready.found.relative_path
    inspect = ready.existing is None and ready.inspection != NONE
    white = estimates_white(ready.record)
    whole = whole_plane_plan(run, image, white=white, inspection=inspect)
    chosen, why = choose_route(choice.route, whole, memory_limit)
    if chosen == WHOLE_PLANE:
        if whole > memory_limit:
            raise refuse_whole_plane(image, whole, memory_limit, preview=False)
        result = whole_plane_mask(run, ready, memory_limit)
        execution: dict[str, Any] = {"route": WHOLE_PLANE, "memory_estimate": whole}
        execution["memory_limit"] = memory_limit
    else:
        plan, reader = _planned_tiles(run, ready, memory_limit, geometry)
        with reader:
            result = _tiled_mask(run, ready, plan, reader)
        execution = {**plan.execution(), "whole_plane_estimate": whole}
    execution["chosen_by"] = why
    written = result.published and inspection != NONE
    return dataclasses.replace(
        result,
        execution=MappingProxyType(execution),
        inspection=pictures_of(ready.found, ready.relative) if written else None,
        inspection_note=None
        if result.published
        else kept_note(run, ready.found, result.record, inspection, checks),
    )


def _planned_tiles(
    run: RunInputs, ready: Prepared, memory_limit: int, geometry: TileGeometry
) -> tuple[TiledPlan, RunWindowReader]:
    """Plan the tiled route from the rule record and the headers; refuse it before any read.

    The plan may take a smaller read cache and fewer workers than asked, to stay within
    ``memory_limit`` (:func:`.he_tissue_tiled.fitted_plan`).
    """
    found, record = ready.found, ready.record
    image = found.relative_path
    halos = tiled_halos(record, image=image)
    shape = run.plane_shape(image)
    ids = list(found.channel_ids)
    try:
        wanted = run.window_cache_plan(
            image, window=(geometry.sub_window,) * 2, margin=(0, 0), channels=ids
        ).cache_bytes
        cache = max(1, min(wanted, memory_limit // 8))
        reader = run.window_reader(image, cache_bytes=cache, memory_limit=memory_limit)
    except (WindowLayoutError, WindowMemoryError) as exc:
        raise _refused(exc, image) from None
    inspect = ready.existing is None and ready.inspection != NONE
    pictures = inspection_bytes(shape, inspection=inspect)
    try:  # the reader is closed on every refusal or error once it is open
        reads = _largest_reads(reader, shape, ids, geometry)
        planned = functools.partial(
            tiled_plan,
            shape,
            halos,
            white=estimates_white(record),
            tile=geometry.tile,
            sub_window=geometry.sub_window,
            memory_limit=memory_limit,
        )
        reads |= {"cache": cache, "image": image, "inspection": pictures}
        plan = fitted_plan(planned, geometry.workers, reads)
        if plan.parts["reader cache"] < cache:  # nothing was read yet: open it with the smaller one
            reader.close()
            cache = plan.parts["reader cache"]
            reader = run.window_reader(image, cache_bytes=cache, memory_limit=memory_limit)
    except BaseException as exc:
        reader.close()
        if isinstance(exc, (WindowLayoutError, WindowMemoryError)):
            raise _refused(exc, image) from None
        raise
    return plan, reader


def _refused(exc: Exception, image: str) -> Exception:
    """Return the tiled route's refusal for a window reader's layout or memory error."""
    if isinstance(exc, TiledRouteRefused):
        return exc  # the plan's own refusal, already named
    reason = "layout" if isinstance(exc, WindowLayoutError) else "memory"
    return refuse_tiled(reason, image=image, detail=str(exc))


def _largest_reads(
    reader: RunWindowReader, shape: tuple[int, int], ids: list[str], geometry: TileGeometry
) -> dict[str, int]:
    """Return the largest window read of the bands and of the per-pixel grid, from the headers.

    Raises
    ------
    WindowLayoutError, WindowMemoryError
        As the reader's ``window_plan`` (a layout that cannot be read by window, a window over
        the reader's limit).
    """
    cache = reader.stats().max_bytes
    rows = band_rows(shape[1], geometry.sub_window)
    side = geometry.sub_window
    bands = ((y, min(y + rows, shape[0]), 0, shape[1]) for y in range(0, shape[0], rows))
    blocks = (
        (y, min(y + side, shape[0]), x, min(x + side, shape[1]))
        for y in range(0, shape[0], side)
        for x in range(0, shape[1], side)
    )  # generators: nothing that grows with the plane is built before the budget is checked
    found = {}
    for name, windows in (("band", bands), ("block", blocks)):
        found[name] = max(
            reader.window_plan(t=0, z=0, bounds=bounds, channels=ids).memory_estimate - cache
            for bounds in windows
        )
    # the working file's bands and the strips made of them (its compression), or the mask's
    found["output"] = 2 * rows * shape[1] + 3 * max(STRIP_BYTES, shape[1])
    return found


def _tiled_mask(
    run: RunInputs, ready: Prepared, plan: TiledPlan, reader: RunWindowReader
) -> TissueMaskResult:
    """Run the tiled route's passes and publish the mask, or return the existing one (TM2)."""
    found, record, relative = ready.found, ready.record, ready.relative
    image = found.relative_path
    inspect = ready.existing is None and ready.inspection != NONE
    sums = shown_sums(plan.shape) if inspect else None
    facts = source_passes(run, found, reader, plan, rule=record, sums=sums)
    height, width = plan.shape
    planned = ready.planned
    source = {"root": EXPERIMENT_ROOT, "image": found.relative_path, "axes": SOURCE_AXES}
    source |= {"shape": [3, height, width], "dtype": "|u1", "content_sha256": facts.content_sha256}
    output = planned["output"]
    known = {**planned, "source": source}
    known["output"] = digest_record(
        output["mask_id"], relative, OUTPUT_AXES, plan.shape, "|u1", None
    )
    existing = ready.existing
    if existing is not None:  # BM15's comparator ignores the output digest and the fractions
        found_differences = differences(existing.record, known)
        if not found_differences:
            stored = _stored_file_difference(run, relative, plan, existing.record)
            if stored is None:
                return _result(image, existing.text, published=False, glass=facts.glass)
            found_differences = [stored]
        raise collision(relative, found_differences)
    totals: list = []
    staged: list = []

    def write(temporary: Path) -> None:
        # the tiles go in place into an uncompressed working file, checked, then compressed
        scratch = temporary.with_name(temporary.name[: -len(TEMP_SUFFIX)] + ".work" + TEMP_SUFFIX)
        try:
            totals.append(write_tiles(scratch, reader, found, record, plan, facts.white, sums))
            totals.append(output_digest(scratch, plan, totals[0].tile_sha256, scratch=True))
            compress(scratch, temporary, plan)
            line = {**known, "output": {**known["output"], "content_sha256": totals[1]}}
            staged.append(
                stage(
                    run,
                    found,
                    line,
                    ready.inspection,
                    lambda: Pictures(facts.channels, mask_reduced(scratch, plan), sums),
                )
            )
        finally:  # fmt: skip
            scratch.unlink(missing_ok=True)

    def finish(temporary: Path) -> Mapping[str, Any]:
        check_unchanged(run, found, "while it was read")
        digest = output_digest(temporary, plan, None)
        if digest != totals[1]:
            raise ValueError(f"{relative} did not re-read as computed; nothing was published")
        line = {**known, "fractions": _fractions(totals[0], height * width)}
        line["output"] = {**known["output"], "content_sha256": digest}
        return {key: line[key] for key in BM15_LINE_KEYS}

    roll_back_pending(run.masks_root, relative)
    published(run, found, relative, staged,
              lambda: publish_file(run.masks_root, relative, write, finish,
                                   lambda: refuse_other_rule(run, output["mask_id"], record)),
              ready.checks)  # fmt: skip
    return published_result(run, found.relative_path, relative, facts.glass)


def _fractions(totals: object, pixels: int) -> dict[str, float]:
    """Return the lineage ``fractions`` from integer counts over the plane (TM6).

    ``count / pixels`` in float64 is NumPy's ``mean`` of the whole-plane boolean: its sum of
    zeros and ones is exact below 2**53 pixels, then divided once by the pixel count.
    """
    found = {"kept": totals.counts["kept"] / pixels}
    found.update({name: totals.counts[name] / pixels for name in COMPONENT_NAMES})
    found["od_floored"] = totals.floored / pixels
    return found


def _stored_file_difference(
    run: RunInputs, relative: str, plan: TiledPlan, record: Mapping[str, Any]
) -> str | None:
    """Return what keeps an existing output from being reused, or None when nothing does.

    The stored file's header must be the planned one (:func:`.he_tissue_file.check_written`:
    one page, the planned shape, ``uint8``, deflate strips) before its digest, read by window, is
    compared with its line's; a mask of the earlier, uncompressed layout is never reused.
    """
    try:
        digest = output_digest(run.masks_root / relative, plan, None)
    except (OSError, ValueError, PlaneReadError) as exc:
        return f"the stored file ({exc})"
    if digest != record["output"]["content_sha256"]:
        return "the stored file's pixels (output content_sha256)"
    return None
