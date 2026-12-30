"""Register the new images of an experiment one after another, while they are acquired.

**Experimental**, like :func:`.dataset_field.register_field`, which it calls the steps of.
:class:`FieldSession` is opened once for the experiment. Each new image then becomes the same small
run, with the same refusals, as :func:`.dataset_field.register_field` makes. Only the work that is
the same for every image is done once:

- the description, the settings and the pixel sizes of the experiment are read when the session is
  opened, and again as soon as one of their files changed (a well or a day added, for example);
- the header of the recorded image a new one is compared with is read once;
- the header and the pixels of a new image are read once, also when Cellpose makes its masks first.

**Where the masks come from** is declared when the session is opened, for each mask type:

- *no mask* (field only): no mask is looked for;
- ``folder``: opening checks that the mask is described and the masks folder is there. The mask of
  each image is taken from it, and an image without one is refused (``field_mask_missing``);
- ``cellpose``: opening loads the model and checks that it makes masks as the first ones were
  made. The mask of each image is then made here (:mod:`.field_segment`), never waited for.

A mask of a type declared ``cellpose`` that somebody else saved is never replaced and never used
without a word: the image is refused (``mask_already_there``). One that Cellpose made, as the record
beside it says, is used: that of a first image, or of an image registered again after a stop. It
is refused in the same way when the image changed since, a field taken again for example.

**Messages at once** are given when a *fields folder* is named, which holds the small runs: about
the start (:attr:`FieldSession.at_start`) and about each image once it is registered
(:mod:`.live_checks`). They never stop or drop an image. A session opened again on the same folder
takes over the images registered before (:mod:`.live_images`). Only with limits of your own
(``leave_out``) is an image marked as left out, with the value measured and the limit.
"""

from __future__ import annotations

import os
import time
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

from .axes import AxisMapping
from .dataset_field import (
    FIELD_FILENAME,
    OUTPUT,
    SETTLE_SECONDS,
    Asked,
    RegisteredField,
    field_path,
    register_from,
)
from .field_files import FieldRefused, look, still_written
from .field_segment import FieldSegmenter, RecordedWay
from .field_source import FieldSource, read_source, source_state
from .links import is_inside
from .live_checks import LiveMessage
from .live_images import LiveImages
from .live_limits import LiveQualityLimits
from .run.image_reads import ImageReads

CELLPOSE, FOLDER = "cellpose", "folder"
"""Where the masks of a type come from: made here, or saved by you in the masks folder."""
SOURCES = (CELLPOSE, FOLDER)


class FieldSession:
    """Register new images of one experiment (see the module docstring).

    Parameters
    ----------
    experiment_run
        The output folder of the experiment's preprocessing run, as
        :func:`.dataset_field.register_field` takes it.
    masks
        ``{mask ID: source}`` for each mask an image must have, a source being one of
        :data:`SOURCES`. Without it no mask is looked for.
    axes
        The axis roles of the images, one letter per axis, when their headers do not name them.
    segmented_folder
        Needed for a mask from Cellpose: a folder outside the experiment. It gets one numbered
        small run for each image segmented, which the record of its mask names.
    fields_folder
        A folder outside the experiment, for the small runs of every image registered. Naming it
        turns the messages on; every ``field_folder`` is then inside it.
    leave_out
        Your limits that leave an image out automatically (:func:`.settings.live_limits`); without
        them no image is left out. Needs ``fields_folder``.

    Raises
    ------
    ValueError
        For a source that is not one of :data:`SOURCES`, no ``segmented_folder``, or limits
        without a ``fields_folder``.
    FieldRefused
        When the experiment has no usable run or does not have a mask declared here
        (:func:`.dataset_field.experiment_masks`), or Cellpose cannot make one as the first ones
        were made (:class:`.field_segment.FieldSegmenter`).
    """

    def __init__(
        self,
        experiment_run: str | os.PathLike[str],
        masks: Mapping[str, str] = MappingProxyType({}),
        *,
        axes: AxisMapping | str | None = None,
        segmented_folder: str | os.PathLike[str] | None = None,
        fields_folder: str | os.PathLike[str] | None = None,
        leave_out: LiveQualityLimits | None = None,
    ) -> None:
        if wrong := {name: of for name, of in masks.items() if of not in SOURCES}:
            raise ValueError(f"masks: a source is one of {', '.join(SOURCES)}; found {wrong}")
        self._run, self._axes = Path(experiment_run).resolve(), axes
        self.sources: Mapping[str, str] = MappingProxyType(dict(masks))
        made = tuple(name for name, of in masks.items() if of == CELLPOSE)
        if made and segmented_folder is None:
            raise ValueError("segmented_folder: give a folder, for the masks Cellpose makes")
        if leave_out is not None and fields_folder is None:
            raise ValueError("fields_folder: give a folder, for the record of each image left out")
        self._segmented = Path(segmented_folder or "").resolve()
        self._read: tuple[object, FieldSource] | None = None
        self._headers: dict = {}
        source = self._experiment()
        source.masks(self.sources)
        self._live: LiveImages | None = None
        if fields_folder is not None:
            self._live = LiveImages(Path(fields_folder).resolve(), tuple(masks), leave_out)
            self._live.use(source)
        self._segmenter = FieldSegmenter(self._run, made) if made else None

    def _experiment(self) -> FieldSource:
        """Return the experiment as it is described and recorded now, read when it changed."""
        state = self.state()
        if self._read is None or self._read[0] != state:
            self._read = None  # nothing of an experiment that cannot be read is used further
            source = read_source(self._run)
            if self.state() != state:  # described or run at this moment: read again next time
                return source
            self._read = state, source
        return self._read[1]

    def state(self) -> object:
        """Return what changes when the experiment is described, calibrated or run again."""
        return source_state(self._run)

    @property
    def at_start(self) -> tuple[LiveMessage, ...]:
        """What to know before the first new image; empty without a ``fields_folder``."""
        return () if self._live is None else self._live.at_start

    def messages(self) -> Mapping[str, tuple[LiveMessage, ...]]:
        """Return the messages about each image registered so far, by its path.

        Compared with every image there is now: an image can stand out only once others are there.
        Images registered by an earlier session on the same ``fields_folder`` are among them.
        """
        return {} if self._live is None else self._live.messages()

    @property
    def ways(self) -> Mapping[str, RecordedWay]:
        """How Cellpose makes each mask declared so: the model, the channels and the settings."""
        return {} if self._segmenter is None else self._segmenter.ways

    @property
    def masks_folder(self) -> Path:
        """The masks folder of the experiment.

        Raises
        ------
        FieldRefused
            As when the session is opened.
        """
        return self._experiment().masks(self.sources).folder

    def mask_files(self, image: str) -> dict[str, tuple[str, ...]]:
        """Return the files, relative to the masks folder, of each mask to wait for.

        These are the masks from the folder, never those that Cellpose makes. ``image`` is
        relative to the experiment; a mask without a file is not there yet.
        """
        waited = [name for name, of in self.sources.items() if of == FOLDER]
        return self._experiment().masks(waited).files(image)

    def register(
        self,
        image: str | os.PathLike,
        field_folder: str | os.PathLike,
        *,
        settle_seconds: float = SETTLE_SECONDS,
        allow_zero_planes: bool = False,
    ) -> RegisteredField:
        """Register one new image, its masks made first where Cellpose makes them.

        Parameters are those of :func:`.dataset_field.register_field`.

        Returns
        -------
        RegisteredField
            :attr:`~.dataset_field.RegisteredField.segmented` says how long Cellpose took;
            ``messages`` and ``left_out`` are given with a ``fields_folder``.

        Raises
        ------
        FieldRefused
            As :func:`.dataset_field.register_field` and
            :meth:`.field_segment.FieldSegmenter.segment`, and ``mask_already_there``.
        ValueError
            For a ``field_folder`` outside the session's ``fields_folder``.
        """
        source = self._experiment()
        if self._live is not None:
            if not is_inside(Path(field_folder).resolve(), self._live.folder):
                raise ValueError(f"field_folder: give a folder inside {self._live.folder}")
            self._live.use(source)
        reads = ImageReads(dict(self._headers))
        asked = Asked(self._axes, tuple(self.sources), settle_seconds, allow_zero_planes)
        path, name = field_path(source, image)
        made = self._registered(source, path, name, field_folder, asked, reads)
        return made if self._live is None else self._live.add(made)

    def _registered(
        self,
        source: FieldSource,
        path: Path,
        name: str,
        field_folder: str | os.PathLike,
        asked: Asked,
        reads: ImageReads,
    ) -> RegisteredField:
        """Register one image, its masks made first where Cellpose makes them."""
        try:
            if self._segmenter is None or self._segmenter.made_already(source, name):
                return register_from(source, path, field_folder, asked, reads)
            before, started = look(path), time.monotonic()
            folder = self._next_folder()
            self._segmenter.segment_from(source, path, folder, replace(asked, masks=()), reads)
            took = time.monotonic() - started
            if look(path) != before:  # its mask is of the image as it was
                raise still_written(path)
            again = replace(asked, settle_seconds=0)
            made = register_from(source, path, field_folder, again, reads)
            return replace(made, segmented=took)
        finally:  # those of the recorded images: a new image is compared with one of them
            self._headers = {rel: of for rel, of in reads.headers.items() if rel != name}

    def _next_folder(self) -> Path:
        """Return the numbered folder for the next image segmented."""
        taken = [int(old.name) for old in self._segmented.glob("*") if old.name.isdigit()]
        return self._segmented / f"{max(taken, default=0) + 1:06d}"


__all__ = [
    "CELLPOSE",
    "FIELD_FILENAME",
    "FOLDER",
    "OUTPUT",
    "SETTLE_SECONDS",
    "SOURCES",
    "FieldRefused",
    "FieldSession",
    "RegisteredField",
]
