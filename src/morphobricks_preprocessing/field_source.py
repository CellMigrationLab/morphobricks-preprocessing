"""The experiment a new image belongs to, as its description and its run record it.

:mod:`.dataset_field` takes the answers for one new image from here. Reading the description and
the run's manifest opens no image, but it takes longer with every image the run recorded, so a
session (:mod:`.field_session`) reads them once, and again when one of these files changed
(:func:`source_state`).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .added_folders import _PLAN_FILENAME
from .calibration import Calibration
from .calibration_io import CALIBRATION_FILENAME, CalibrationFormatError, read_calibration
from .description_file import DESCRIPTION_FILENAME
from .field_files import FieldRefused
from .field_masks import FieldMasks, declared_masks
from .folder_order import ORDER_FILENAME
from .manifest import MANIFEST_FILENAME, RunManifest
from .report_limits import ReportLimits
from .run.description_run import RunDescription, load_description
from .run.execution import EXECUTION_FILENAME, recorded_limits
from .run.recorded import recorded_masks_folder
from .run.reuse import read_previous, recorded_generation

SOURCE_FILES = (
    MANIFEST_FILENAME,
    EXECUTION_FILENAME,
    DESCRIPTION_FILENAME,
    CALIBRATION_FILENAME,
    _PLAN_FILENAME,
    ORDER_FILENAME,
)
"""The files of an experiment's run that say how a new image is registered."""


@dataclass(frozen=True)
class FieldSource:
    """The experiment as its published description and its run record it."""

    root: Path
    output: Path
    described: RunDescription
    recorded: RunManifest
    manifest_sha256: str
    sizes: Calibration | None
    limits: ReportLimits | None = None

    def masks(self, masks: Iterable[str]) -> FieldMasks:
        """Return where the experiment's masks of these IDs are found, or refuse them."""
        folder = recorded_masks_folder(self.recorded)
        return declared_masks(self.described.description, folder, self.output, masks)


def read_source(experiment_run: Path) -> FieldSource:
    """Read the experiment's description and run manifest; neither opens an image.

    Raises
    ------
    FieldRefused
        ``experiment_not_preprocessed``, ``experiment_not_described`` or
        ``calibration_not_readable``.
    """
    generation = recorded_generation(experiment_run)  # before it is read
    recorded, missing = read_previous(experiment_run)
    if recorded is None:
        raise FieldRefused(
            "experiment_not_preprocessed",
            f"{experiment_run} holds no run of the experiment: {missing}.",
            "Describe and preprocess the experiment first, on the images already there.",
        )
    described, issues = load_description(experiment_run)
    if described is None:
        raise FieldRefused(
            "experiment_not_described",
            f"The published description in {experiment_run} is missing or cannot be read.",
            "Describe the experiment first, or correct the description as the issues say.",
            issues,
        )
    root, sizes = Path(recorded.experiment_root), _stated_sizes(experiment_run)
    limits = recorded_limits(experiment_run)
    return FieldSource(root, experiment_run, described, recorded, generation, sizes, limits)


def _stated_sizes(experiment_run: Path) -> Calibration | None:
    """Return the experiment's pixel-size statements, or None without any."""
    path = experiment_run / CALIBRATION_FILENAME
    if not path.exists():
        return None
    try:
        return read_calibration(path)[0]
    except (CalibrationFormatError, OSError) as error:
        raise FieldRefused(
            "calibration_not_readable",
            f"The pixel sizes stated in {path} cannot be read: {error}",
            "Correct that file, or state the pixel sizes of the experiment again.",
        ) from error


def source_state(experiment_run: Path) -> tuple[tuple[int, ...] | None, ...]:
    """Return what changes when the experiment is described, calibrated or preprocessed again.

    The file itself, its size and its times: each is replaced whole when it is written.
    """
    found = []
    for name in SOURCE_FILES:
        try:
            stat = (experiment_run / name).stat()
        except OSError:
            found.append(None)
        else:
            found.append((stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
    return tuple(found)


__all__ = ["SOURCE_FILES", "FieldSource", "read_source", "source_state"]
