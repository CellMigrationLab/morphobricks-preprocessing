"""Make the masks of one new image with Cellpose, as the experiment's other masks were made.

**Experimental**, like :func:`.dataset_field.register_field`. While a microscope is still saving
images, :class:`FieldSegmenter` segments each new one, so that its objects can be measured at once.

**No setting is asked or guessed.** The images already there were segmented with your choices, and
the record beside their masks (``segmentation_record.json``) holds them: the model and the SHA-256
of its file, the channels, the diameter, the thresholds and the device. A new image is segmented
the same way. Every setting that reaches Cellpose is compared with the record once the model is
loaded, and any difference is refused, so the experiment never holds masks made in two ways without
your knowing. A missing GPU is refused too, never replaced by the CPU.

The steps are the existing ones: the image is registered without masks
(:func:`.dataset_field.register_field`), segmented by :func:`.dataset_segment.segment_dataset` with
the model already loaded, and its mask is written and recorded in the experiment's masks folder. A
mask already there is kept. The image can then be registered again, with its masks.
"""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .axes import AxisMapping
from .dataset_field import (
    IMAGES,
    SETTLE_SECONDS,
    Asked,
    experiment_masks,
    image_seen,
    register_from,
)
from .dataset_segment import SegmentationChoice, segment_dataset
from .field_files import FieldRefused, look
from .field_masks import masks_of
from .field_source import FieldSource, read_source
from .run.image_reads import ImageReads
from .run_inputs import RunInputsError
from .segmentation_cellpose import TOOL
from .segmentation_cellpose_eval import inference_parameters
from .segmentation_cellpose_model import LoadedModel, load_model
from .segmentation_cellpose_settings import Settings
from .segmentation_record import (
    SegmentationBatch,
    SegmentationError,
    SegmentationRecord,
    mask_sha256,
    read_record,
)

OF_THE_SESSION = ("weights_downloaded", "dinov3_installed")
"""Recorded parameters that say what one session fetched, not how a mask was made."""
OF_THE_CHOICE = ("channel_roles", "output")
"""Recorded parameters that label the channels; they do not reach Cellpose."""


@dataclass(frozen=True)
class RecordedWay:
    """How the masks of one type were made: your choice, and the batch that recorded it."""

    choice: SegmentationChoice
    batch: SegmentationBatch


def _way(batch: SegmentationBatch) -> str:
    """Return what must be equal for two batches to have made their masks the same way."""
    left_out = (*OF_THE_SESSION, *OF_THE_CHOICE)
    values = {name: value for name, value in batch.parameters.items() if name not in left_out}
    made = [batch.tool, batch.tool_version, batch.model_sha256, batch.device, values]
    return json.dumps([*made, list(batch.channel_ids)], sort_keys=True)


def _as_recorded(folder: Path, mask_type: str, record: SegmentationRecord, image: str) -> bool:
    """Return whether a mask of the image is still the file its latest recorded batch wrote."""
    found = record.latest(image)
    return found is not None and any(
        mask_sha256(folder / path) == found[1].mask_sha256
        for path in masks_of(folder, image, mask_type)
    )


def _made_so(
    folder: Path, mask_type: str, image: str, way: RecordedWay
) -> SegmentationBatch | None:
    """Return the batch that made the mask there, None unless it is recorded and of this way."""
    try:
        record = read_record(folder, mask_type)
    except SegmentationError:  # removed or damaged: nothing says who made the mask
        return None
    if not _as_recorded(folder, mask_type, record, image):
        return None
    batch = record.latest(image)[0]
    return batch if _way(batch) == _way(way.batch) else None


def _check_image(source: FieldSource, image: str, batch: SegmentationBatch, mask: Path) -> None:
    """Refuse a mask unless the image is still the file that its recorded run read."""
    seen = image_seen(Path(batch.run_folder), image, source)
    if seen == look(source.root / image):
        return
    why = (
        f"the run it was made from ({batch.run_folder}) no longer says which image it read, so the "
        "image may have changed since"
        if seen is None
        else "the image changed since the mask was made (its size or modification time differs), "
        "for example because it was taken again under the same name"
    )
    raise FieldRefused(
        "mask_already_there",
        f"{image} already has a mask that Cellpose made ({mask}), but {why}. "
        "The mask is neither used nor replaced.",
        "Move this mask file away, then register the image again: Cellpose makes a new mask from "
        "the image as it is now.",
    )


def recorded_way(folder: Path, mask_type: str) -> RecordedWay:
    """Return how the masks of ``mask_type`` in the masks folder were made.

    Raises
    ------
    FieldRefused
        ``masks_not_recorded`` when no mask there is recorded, or none is still the file that was
        recorded, ``masks_made_differently`` when they were made in more than one way,
        ``masks_not_from_cellpose`` for another program's.
    """
    try:
        record = read_record(folder, mask_type)
    except SegmentationError as error:
        raise FieldRefused(
            "masks_not_recorded",
            f"How the masks {mask_type} in {folder} were made is not recorded. {error}",
            "Segment the images already there with the Cellpose notebook or segment_dataset; or "
            "save the masks of new images yourself.",
        ) from error
    images = {entry.image for batch in record.batches for entry in batch.images}
    there = [image for image in sorted(images) if masks_of(folder, image, mask_type)]
    ways = {_way(found[0]): found[0] for i in there if (found := record.latest(i)) is not None}
    if not ways:
        raise FieldRefused(
            "masks_not_recorded",
            f"The record of the masks {mask_type} in {folder} names no mask that is there.",
            "Segment the images already there first.",
        )
    # One is enough, and the search stops there: the others may be corrected by hand.
    if not any(_as_recorded(folder, mask_type, record, image) for image in there):
        raise FieldRefused(
            "masks_not_recorded",
            f"All masks {mask_type} in {folder} were replaced or changed since their segmentation "
            "settings were recorded, so how the masks there now were made is not known.",
            "Save the masks of new images yourself; or segment the images again with overwrite, "
            "which replaces the masks there now, hand corrections included (keep a copy).",
        )
    if len(ways) > 1:
        raise FieldRefused(
            "masks_made_differently",
            f"The masks {mask_type} in {folder} were made in {len(ways)} ways (another model, "
            "channels, setting or device), so which one a new image needs is not known.",
            "Segment every image again in one way, with overwrite.",
        )
    (batch,) = ways.values()
    if batch.tool != TOOL:
        raise FieldRefused(
            "masks_not_from_cellpose",
            f"The masks {mask_type} in {folder} were made with {batch.tool}, not Cellpose.",
            "Save the masks of new images with that program.",
        )
    return RecordedWay(_choice(batch, mask_type), batch)


def _choice(batch: SegmentationBatch, mask_type: str) -> SegmentationChoice:
    """Return the recorded batch as the choice that made it."""
    values = batch.parameters
    builtin = values.get("weights_source") is not None
    try:
        settings = Settings(
            diameter=values["diameter"],
            flow_threshold=values["flow_threshold"],
            cellprob_threshold=values["cellprob_threshold"],
            batch_size=values["batch_size"],
        )
    except (KeyError, SegmentationError) as error:
        raise FieldRefused(
            "masks_not_recorded",
            f"The record of the masks {mask_type} does not hold a usable setting: {error}",
            "Segment the images already there again.",
        ) from error
    return SegmentationChoice(
        mask_type=mask_type,
        channels=batch.channel_ids,
        model=batch.model_name if builtin else batch.model_file or batch.model_name,
        device=batch.device,
        settings=settings,
        output=values.get("output"),
        channel_roles=tuple(role["role"] for role in values.get("channel_roles") or ()),
    )


def _check_same(way: RecordedWay, loaded: LoadedModel) -> None:
    """Refuse when Cellpose would be given anything other than what the record says."""
    choice, recorded = way.choice, way.batch.parameters
    now: dict[str, Any] = {
        **inference_parameters(loaded, choice.settings, choice.channels),
        "model file (SHA-256)": loaded.sha256,
    }
    now = json.loads(json.dumps(now))  # as the record holds it: lists, not tuples
    then = {**recorded, "model file (SHA-256)": way.batch.model_sha256}
    left_out = {*OF_THE_SESSION, *OF_THE_CHOICE}
    names = sorted({*now, *then} - left_out)
    if other := [name for name in names if now.get(name) != then.get(name)]:
        raise FieldRefused(
            "segmentation_differs",
            f"The masks {choice.mask_type} already there cannot be made the same way now: "
            f"{', '.join(other)} differ(s) from their record.",
            "Use the same versions and model file, or segment every image again.",
        )


class FieldSegmenter:
    """Segment new images of an experiment as its other images were, the model kept loaded.

    Parameters
    ----------
    experiment_run
        The output folder of the experiment's preprocessing run, made with its masks folder.
    masks
        The mask IDs to make, as the experiment's description declares them.

    Raises
    ------
    FieldRefused
        As :func:`.dataset_field.experiment_masks` and :func:`recorded_way`;
        ``segmentation_not_available`` when the model cannot be loaded on the recorded device, and
        ``segmentation_differs`` when it, or a version, is not the recorded one.
    """

    def __init__(self, experiment_run: str | os.PathLike[str], masks: Iterable[str]) -> None:
        self._run = Path(experiment_run).resolve()
        found = experiment_masks(self._run, masks)
        self.ways: Mapping[str, RecordedWay] = {
            name: recorded_way(found.folder, kind) for name, kind in found.types.items()
        }
        self._loaded: dict[tuple[str, str], LoadedModel] = {}
        for way in self.ways.values():
            _check_same(way, self._model(way.choice))

    def _model(self, choice: SegmentationChoice) -> LoadedModel:
        """Return the choice's model, loaded once for every mask type that uses it."""
        key = os.fspath(choice.model), choice.device
        if key not in self._loaded:
            try:
                self._loaded[key] = load_model(*key)
            except SegmentationError as error:
                raise FieldRefused(
                    "segmentation_not_available",
                    f"The masks {choice.mask_type} cannot be made here. {error}",
                    "Correct that, or save the masks of new images yourself.",
                ) from error
        return self._loaded[key]

    def segment(
        self,
        image: str | os.PathLike,
        field_folder: str | os.PathLike,
        *,
        axes: AxisMapping | str | None = None,
        settle_seconds: float = SETTLE_SECONDS,
        allow_zero_planes: bool = False,
    ) -> tuple[str, ...]:
        """Make the masks one image does not have yet, in the experiment's masks folder.

        Parameters
        ----------
        image, axes, settle_seconds, allow_zero_planes
            As for :func:`.dataset_field.register_field`.
        field_folder
            A folder that does not exist yet. It gets the small run the image was segmented from,
            which the segmentation record names. The copy of the image is removed afterwards. The
            run stays when Cellpose fails too, so give another folder to try again; after an
            interrupt it stays only when a mask was made from it.

        Returns
        -------
        tuple of str
            The mask IDs made; those already there are not among them, and are kept.

        Raises
        ------
        FieldRefused
            As :func:`.dataset_field.register_field`, and ``field_not_segmented`` when Cellpose
            fails on the image.
        """
        asked = Asked(axes, (), settle_seconds, allow_zero_planes)
        return self.segment_from(read_source(self._run), image, field_folder, asked, ImageReads())

    def made_already(self, source: FieldSource, image: str) -> bool:
        """Return whether Cellpose made every mask of the image, as the records say.

        Raises
        ------
        FieldRefused
            ``mask_already_there`` for a mask that is not the one recorded, was made in another
            way, or was made before the image changed.
        """
        masks, missing = source.masks(self.ways), False
        for name, files in masks.files(image).items():
            if not files:
                missing = True
                continue
            kind = masks.types[name]
            if (batch := _made_so(masks.folder, kind, image, self.ways[name])) is not None:
                _check_image(source, image, batch, masks.folder / files[0])
                continue
            raise FieldRefused(
                "mask_already_there",
                f"{image} already has a mask {kind} in {masks.folder} ({files[0]}) that Cellpose "
                "did not make here as the others: it was changed since, or comes from elsewhere. "
                "It is neither used nor replaced.",
                f"To use your own masks {kind}, say that they come from the folder; or move this "
                "file away, and Cellpose makes a new one.",
            )
        return not missing

    def segment_from(
        self,
        source: FieldSource,
        image: str | os.PathLike,
        field_folder: str | os.PathLike,
        asked: Asked,
        reads: ImageReads,
    ) -> tuple[str, ...]:
        """Make the masks as :meth:`segment`, for an experiment already read."""
        masks = source.masks(self.ways)
        field = register_from(source, image, field_folder, asked, reads)
        there, made = masks.files(field.image), []
        try:
            for name in (name for name in self.ways if not there[name]):
                self._segment(field.image, field.output_folder, masks.folder, name)
                made.append(name)
        except KeyboardInterrupt:
            if masks.files(field.image) == there:  # else the record of a mask names this run
                shutil.rmtree(field.record.parent, ignore_errors=True)  # this call's own
            raise
        finally:
            shutil.rmtree(field.record.parent / IMAGES, ignore_errors=True)
        return tuple(made)

    def _segment(self, image: str, run: Path, folder: Path, name: str) -> None:
        """Make, write and record one mask, or refuse the image with Cellpose's reason."""
        choice = self.ways[name].choice
        try:
            done = segment_dataset(run, choice, masks_folder=folder, loaded=self._model(choice))
        except (RunInputsError, SegmentationError) as error:  # a channel it lacks, for example
            why = str(error)
        else:
            if done.complete:
                return
            failed = " ".join(m for _, status, m in done.batch.rows() if status == "failed")
            why = failed or done.batch.stopped
        raise FieldRefused(
            "field_not_segmented",
            f"Cellpose made no mask {choice.mask_type} of {image}: {why}",
            "Read the reason; segment the image yourself, or leave it out.",
        )


__all__ = ["FieldSegmenter", "RecordedWay", "recorded_way"]
