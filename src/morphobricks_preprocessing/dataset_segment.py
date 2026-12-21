"""Segment a preprocessed dataset with Cellpose, headless: the notebook's batch, for Python.

:func:`segment_dataset` composes the Cellpose notebook's own steps and nothing else: the run
opened with its manifest pinned (:func:`.segmentation_cellpose_run.open_pinned`), the channels
resolved by canonical ID for every image (:func:`.segmentation_handoff.resolve_segmentation`),
the model loaded and verified on the device you name (:func:`.segmentation_cellpose_model.
load_model`; a built-in model's weights fetched from their pinned revision and checked; never
another model or device), then one :class:`.segmentation_cellpose.SegmentationJob` run by
:func:`.segmentation_cellpose.run_batch`: each mask written through the authorised writer, hashed
and recorded in ``segmentation_record.json`` before the next image; existing masks kept unless
``overwrite``. Cellpose and PyTorch are imported only when a model is loaded.

The masks are **not** registered or validated here: register the mask type ``instances``
(:func:`.dataset_masks.register_masks`), run preprocessing again with the masks folder, then
validate the masks (:func:`.dataset_masks.validate_masks`).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .dataset_scan import id_list, path_list, require_bool
from .segmentation_cellpose import BatchResult, SegmentationJob, run_batch
from .segmentation_cellpose_model import LoadedModel, choose_model, load_model
from .segmentation_cellpose_run import check_channel_count, open_pinned
from .segmentation_cellpose_settings import Settings
from .segmentation_handoff import resolve_segmentation, stray_backups, stray_temporaries
from .segmentation_record import SegmentationError


@dataclass(frozen=True, kw_only=True)
class SegmentationChoice:
    """Your choices for one mask type; none is inferred.

    Parameters
    ----------
    mask_type
        The mask type (the folder under the masks folder), for example ``"Cells"``.
    channels
        Canonical channel IDs given to Cellpose, in order (at most three).
    model
        A built-in model name (``"cpsam"``, ...) or a weights file.
    device
        ``"cpu"`` or ``"cuda"``; a missing GPU is refused, never replaced by the CPU.
    settings
        The inference settings (:class:`.segmentation_cellpose_settings.Settings`).
    output, channel_roles
        ``"cells"`` or ``"nuclei"`` and the role of each channel (``"cell"``, ``"nuclear"``),
        recorded with the masks; optional.
    overwrite
        Replace masks already there (default: keep them; a mask not shown to be the latest
        recorded one is reported as needing attention).
    """

    mask_type: str
    channels: Sequence[str]
    model: str | os.PathLike
    device: str
    settings: Settings = field(default_factory=Settings)
    output: str | None = None
    channel_roles: Sequence[str] = ()
    overwrite: bool = False

    def __post_init__(self) -> None:
        """Refuse a choice of the wrong kind: a string for a list, or a non-boolean overwrite."""
        object.__setattr__(self, "channels", id_list("channels", self.channels))
        object.__setattr__(self, "channel_roles", id_list("channel_roles", self.channel_roles))
        require_bool("overwrite", self.overwrite)  # "False" never replaces masks


@dataclass(frozen=True)
class DatasetSegmentation:
    """What :func:`segment_dataset` did: the batch (each image's outcome) and where.

    ``left_over`` lists the hidden files a stopped or killed run left in the type's folder after
    the batch (:func:`.segmentation_handoff.stray_backups`, copies of earlier masks, and
    :func:`.segmentation_handoff.stray_temporaries`, unfinished masks; #760): reported, never
    deleted.
    """

    output_folder: Path
    masks_folder: Path
    mask_type: str
    batch: BatchResult
    left_over: tuple[Path, ...] = ()

    @property
    def counts(self) -> dict[str, int]:
        """How many images were written, skipped, need attention and failed."""
        return self.batch.counts()

    @property
    def complete(self) -> bool:
        """True when no image failed and the batch did not stop."""
        return not self.batch.stopped and self.counts["failed"] == 0


def _same_model(loaded: LoadedModel, choice: SegmentationChoice) -> None:
    """Refuse a loaded model that is not the one chosen, or on another device: never swapped."""
    chosen = choose_model(choice.model)
    if loaded.name != chosen.name or loaded.device != choice.device:
        raise SegmentationError(
            f"The loaded model {loaded.name} on {loaded.device} is not the model chosen "
            f"({chosen.name} on {choice.device}); load the chosen one."
        )


def segment_dataset(
    output_folder: str | os.PathLike,
    choice: SegmentationChoice,
    *,
    masks_folder: str | os.PathLike | None = None,
    images: Sequence[str] | None = None,
    loaded: LoadedModel | None = None,
    progress: Callable[[int, int, str], None] | None = None,
    plane_progress: Callable[[str, int, int], None] | None = None,
) -> DatasetSegmentation:
    """Segment the run's images with Cellpose and record every outcome.

    Parameters
    ----------
    output_folder
        The preprocessing run (it must open: :meth:`.run_inputs.RunInputs.open`).
    choice
        The mask type, channels, model, device and settings (:class:`SegmentationChoice`).
    masks_folder
        Where the masks go; None: the masks folder the run records (refused without one).
    images
        Image paths relative to the experiment folder; None: every image of the run.
    loaded
        A model already loaded with :func:`.segmentation_cellpose_model.load_model` (to reuse
        it across mask types); it must be ``choice.model`` on ``choice.device``.
    progress
        ``progress(done, total, image)`` before each image and once at the end.
    plane_progress
        ``plane_progress(image, done, time points)`` before each time point of a time-lapse
        and once after its last. A time-lapse (T > 1) is segmented one time point at a time,
        each on its own, into one mask with one label plane per time point (axes ``TYX``),
        recorded once all its planes are written; an image with Z > 1 is ``failed``.

    Raises
    ------
    SegmentationError
        For no masks folder, a refused channel list, model, device or masks folder.
    RunInputsError
        When the run cannot be opened, or a channel some images lack (``A_SCOPE_INCOMPLETE``).
    """
    inputs, pinned = open_pinned(str(output_folder))
    folder = masks_folder if masks_folder is not None else inputs.masks_root
    if folder is None:
        raise SegmentationError(
            "The run records no masks folder: give masks_folder (a folder outside the "
            "experiment), then run preprocessing with it once the masks are registered."
        )
    ids = tuple(choice.channels)
    check_channel_count(ids)
    plan = resolve_segmentation(inputs, ids)
    fovs = None
    if images is not None:
        chosen = set(path_list("images", images))
        fovs = [fov for fov in inputs.fovs() if fov.relative_path in chosen]
        missing = sorted(chosen - {fov.relative_path for fov in fovs})
        if missing:
            raise SegmentationError(f"Not images of this run: {', '.join(missing)}.")
    model = loaded if loaded is not None else load_model(choice.model, choice.device)
    _same_model(model, choice)
    job = SegmentationJob(
        inputs,
        plan,
        model,
        choice.settings,
        choice.mask_type,
        Path(folder),
        choice.overwrite,
        tuple(choice.channel_roles),
        choice.output,
        run_manifest_sha256=pinned,
    )
    batch = run_batch(job, fovs, progress=progress, plane_progress=plane_progress)
    kind = choice.mask_type
    left = (*stray_backups(job.masks_root, kind), *stray_temporaries(job.masks_root, kind))
    return DatasetSegmentation(inputs.output_folder, job.masks_root, kind, batch, tuple(left))


__all__ = ["DatasetSegmentation", "SegmentationChoice", "segment_dataset"]
