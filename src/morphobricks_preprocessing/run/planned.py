"""The input changes a run would report, named before it runs (design v0.4 §1, PP-10).

:func:`recorded_inputs` gives the inputs the earlier run recorded, as a run given none
would use them, so the notebook can start from them (audit I4). It also works out, from
the headers only, how each image's planes would be read within
the memory limit (:func:`plane_layouts`, :func:`memory_plan`), for the notebook's "What
will happen".

A run uses every input it is given and takes the others from the earlier run in its output
folder; its report names each input given that differs from the recorded one, with its
effect (:mod:`.recorded`). :func:`planned_changes` names them before the run, from the same
functions, so the notebook can show what a run would change. It reads only the earlier
run's manifest; it writes nothing.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from morphobricks_normalization.ranges import HistogramSettings

from ..axes import AxisMapping
from ..calibration import CalibrationReview
from ..manifest import MANIFEST_FILENAME, RunManifest
from ..over_limit_advice import conversion_need as conversion_need  # for the notebook (G8)
from ..over_limit_advice import notebook_advice as notebook_advice
from ..planes import PlaneLayout, PlaneReadError, plane_layout
from ..versions import recompute_reason, versions_known
from ..versions import restart_text as restart_text  # for the notebook (G8)
from .execution import recorded_limits
from .newer_run import older_run_issues as older_run_issues
from .recorded import (
    GivenInputs,
    InputChange,
    ResolvedInputs,
    calibration_change,
    recorded_mask_axes,
    recorded_masks_folder,
    resolve_inputs,
    usable,
)
from .reuse import read_previous, recorded_generation

REREAD_TIME = (
    "This took about 7 to 17 minutes per 1,000 images of 3 channels and 2048 x 2048 pixels in "
    "our tests; larger images and network drives take longer."
)
"""Roughly how long reading every image takes (measured on local files, pull request #823)."""


_READ: dict[Path, tuple[tuple[int, ...], tuple[RunManifest | None, str | None]]] = {}


def earlier_run(output: Path) -> tuple[RunManifest | None, str | None]:
    """Return :func:`.reuse.read_previous`, the manifest parsed once for each file (#102).

    The notebook builds its plan again after every settings edit. A manifest is only ever
    replaced by another file, so the one read is kept while the file's identity, size and times
    are the same. For the plan only: a run reads the manifest itself.
    """
    try:
        found = (output / MANIFEST_FILENAME).stat()
    except OSError:
        return read_previous(output)
    now = (found.st_ino, found.st_size, found.st_mtime_ns, found.st_ctime_ns)
    if output not in _READ or _READ[output][0] != now:
        _READ.clear()  # one output folder at a time
        _READ[output] = (now, read_previous(output))
    return _READ[output][1]


def planned_changes(
    given: GivenInputs,
    output_folder: str | os.PathLike,
    *,
    calibration: CalibrationReview | None = None,
) -> tuple[InputChange, ...]:
    """Return the input changes a run given these inputs would report.

    Parameters
    ----------
    given
        The inputs the run would be given (:class:`.recorded.GivenInputs`).
    output_folder
        The run's output folder.
    calibration
        The pixel sizes as the run would record them (after
        :func:`.preflight.fit_calibration`), or None to leave the calibration out.

    Returns
    -------
    tuple of InputChange
        As :attr:`.result.RunResult.input_changes`; empty without a usable earlier run.
    """
    output = Path(output_folder).resolve()
    previous = earlier_run(output)[0] if output.is_dir() else None
    changes = resolve_inputs(given, previous, recorded_limits(output)).changes
    calibrated = () if calibration is None else calibration_change(usable(previous), calibration)
    return (*changes, *calibrated)


def recorded_inputs(
    output_folder: str | os.PathLike, experiment_root: Path | None = None
) -> ResolvedInputs | None:
    """Return the inputs a run given none would take from the earlier run in the folder.

    The run's own rule (:func:`.recorded.resolve_inputs`) with nothing given but the
    experiment folder, so a caller showing these values as its defaults gives the run
    the recorded inputs, and only an edit is a change. It reads only the earlier run's
    manifest and its report limits; it writes nothing.

    Parameters
    ----------
    output_folder
        The run's output folder.
    experiment_root
        The experiment folder the run would be given, resolved, or None.

    Returns
    -------
    ResolvedInputs or None
        None without a usable earlier run (none, unreadable, or of an older version).
    """
    output = Path(output_folder).resolve()
    previous = usable(read_previous(output)[0]) if output.is_dir() else None
    if previous is None:
        return None
    return resolve_inputs(
        GivenInputs(experiment_root=experiment_root), previous, recorded_limits(output)
    )


def recorded_snapshot(
    output_folder: str | os.PathLike, experiment_root: Path | None = None, *, attempts: int = 3
) -> tuple[str, ResolvedInputs | None]:
    """Return the earlier run's generation and its :func:`recorded_inputs`, read as one.

    The generation (:func:`.reuse.recorded_generation`, the SHA-256 of ``run_manifest.json``)
    is taken before and after the inputs are read; the pair is returned when both agree, so
    the inputs are those of that generation (review bw, blocker B2). When another route keeps
    publishing, the last generation taken *before* the read is returned with what was read:
    a run bound to it is refused (``earlier_run_changed``) if the manifest changed since, so
    values read from a later manifest are never run as that generation's.
    """
    output = Path(output_folder).resolve()
    for _ in range(attempts):
        before = recorded_generation(output)
        inputs = recorded_inputs(output, experiment_root)
        if recorded_generation(output) == before:
            break
    return before, inputs


@dataclass(frozen=True)
class PlannedMasks:
    """The masks a run would use: given, else recorded by the earlier run.

    Attributes
    ----------
    folder
        The masks folder the run would use, or None (only OME-Zarr label images, if any).
    mask_axes
        The mask axes stated per mask type: those given, added to the recorded ones.
    recorded_folder
        The masks folder the earlier run in the output folder recorded, or None.
    recorded_axes
        The mask axes the earlier run recorded, ``{type: roles}``.
    """

    folder: Path | None
    mask_axes: dict[str, str]
    recorded_folder: Path | None = None
    recorded_axes: dict[str, str] = field(default_factory=dict)


def planned_masks(given: GivenInputs, output_folder: str | os.PathLike) -> PlannedMasks:
    """Return the masks folder and mask axes a run given these inputs would use.

    The run's own rule (:func:`.recorded.resolve_inputs`, design v0.4 §1): a masks folder
    given is used; none given reuses the one the earlier run recorded, and ``False``
    drops it; stated mask axes add to the recorded ones. It reads only the earlier run's
    manifest; it writes nothing.

    Parameters
    ----------
    given
        The inputs the run would be given; only ``masks_folder`` and ``mask_axes`` count.
    output_folder
        The run's output folder.

    Returns
    -------
    PlannedMasks
    """
    output = Path(output_folder).resolve()
    previous = usable(read_previous(output)[0]) if output.is_dir() else None
    masks = GivenInputs(masks_folder=given.masks_folder, mask_axes=given.mask_axes)
    resolved = resolve_inputs(masks, previous)
    if previous is None:
        return PlannedMasks(resolved.masks_folder, resolved.mask_axes)
    return PlannedMasks(
        resolved.masks_folder,
        resolved.mask_axes,
        recorded_masks_folder(previous),
        recorded_mask_axes(previous),
    )


def reread_text(recorded: Mapping[str, str]) -> str | None:
    """Say, before a ``restart`` run, that the versions make it read every image again, or None.

    Parameters
    ----------
    recorded
        :attr:`.manifest.RunManifest.versions` of the earlier run.

    Returns
    -------
    str or None
        What will happen, why (:func:`.versions.recompute_reason`) and roughly how long.
    """
    reason = recompute_reason(recorded)
    if reason is None:
        return None
    later = (
        " Runs after this one read only new or changed images, except kept Z-stacks, which every "
        "run reads."
        if versions_known()
        else ""
    )
    return f"Every image will be read again: {reason}. {REREAD_TIME}{later}"


def plane_layouts(
    root: Path,
    file_mappings: Mapping[str, AxisMapping],
    *,
    memory_limit: int,
    bin_count: int | None = None,
    histogram_settings: HistogramSettings | None = None,
) -> dict[str, PlaneLayout]:
    """Return how each image's planes would be read, from its header only.

    Parameters
    ----------
    root
        The experiment folder.
    file_mappings
        Each image's axis mapping (:attr:`.axes.AxisReview.file_mappings`).
    memory_limit, bin_count, histogram_settings
        As :func:`.planes.plane_layout`.

    Returns
    -------
    dict
        ``{relative path: layout}``, in path order; an image whose layout cannot be worked
        out is left out (the run reports it as ``unsupported_layout``).
    """
    layouts = {}
    for rel, mapping in sorted(file_mappings.items()):
        try:
            layouts[rel] = plane_layout(
                root / rel,
                mapping,
                memory_limit=memory_limit,
                bin_count=bin_count,
                histogram_settings=histogram_settings,
            )
        except PlaneReadError:
            continue
    return layouts


@dataclass(frozen=True)
class MemoryPlan:
    """Which images the memory limit makes the run read in blocks, or stop on.

    Attributes
    ----------
    blocked
        Images with planes too large to read whole, read in blocks (same histograms).
    largest
        The most memory a plane of ``blocked`` needs whole, in bytes (0 without any).
    over
        Images whose smallest readable piece is over the limit: the run stops on them.
    need
        The most memory the smallest piece of a plane of ``over`` needs, in bytes (0
        without any).
    """

    blocked: tuple[str, ...] = ()
    largest: int = 0
    over: tuple[str, ...] = ()
    need: int = 0


def memory_plan(layouts: Mapping[str, PlaneLayout]) -> MemoryPlan:
    """Return which images are read in blocks and which cannot be read within the limit.

    Parameters
    ----------
    layouts
        Each image's layout (:func:`plane_layouts`).

    Returns
    -------
    MemoryPlan
    """
    blocked = {rel: lay for rel, lay in layouts.items() if lay.fits and lay.in_blocks}
    over = {rel: lay for rel, lay in layouts.items() if not lay.fits}
    return MemoryPlan(
        tuple(blocked),
        max((lay.memory_estimate for lay in blocked.values()), default=0),
        tuple(over),
        max((lay.min_memory_estimate for lay in over.values()), default=0),
    )
