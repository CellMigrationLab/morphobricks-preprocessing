"""The dataset workflow from Python: every public name of it, in one place.

The command line (``describe``, ``check``, ``run``) and these functions run the same code::

    import morphobricks_preprocessing as mp

    scan = mp.scan_dataset("experiment")  # folders only; nothing written
    statements = mp.FastStatements(
        channels=["COL", "FN"],
        image_type="channels",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-12-04",
    )
    preview = mp.describe_dataset(scan, statements)  # checked; nothing written
    registered = mp.register_dataset(scan, statements)  # morphobricks.toml published
    check = mp.validate_dataset("experiment")  # as ``check``
    plan = mp.plan_preprocessing("experiment")  # what the run will use
    result = mp.preprocess_dataset(plan)  # the run (``run_experiment``)

The steps, and what each reads and writes:

==========================  ==========================================  ====================
Function                    Reads                                       Writes
==========================  ==========================================  ====================
:func:`scan_dataset`        folder names (headers when published)       nothing
:func:`describe_dataset`    headers (no pixel)                          nothing
:func:`register_dataset`    headers (no pixel)                          the description
:func:`validate_dataset`    headers (no pixel)                          the check report
:func:`plan_preprocessing`  headers (no pixel)                          nothing
:func:`preprocess_dataset`  pixels (new or changed images only)         the run's outputs
==========================  ==========================================  ====================

:func:`register_field` registers one new image of a described, preprocessed experiment as a small
run of its own, while others are still being acquired (experimental).

Two functions do all of the above in one call, for a short form in an image viewer:
:func:`prepare_open_image` (the image that is open, as a run folder of one image) and
:func:`prepare_folder` (:class:`FolderAnswers`; with ``check`` it only looks).

After preprocessing: :func:`register_masks` (``declare-masks``), :func:`validate_masks`
(``masks``), :func:`generate_tissue_masks` (``tissue-mask``) and :func:`segment_dataset` (the
Cellpose notebook's batch); stated pixel sizes (:func:`calibration_entry`,
:func:`update_calibration`) and copies or Z projections (:func:`preview_conversion`,
:func:`convert_experiment`, :class:`Projection`) are here too.

Strict (per-acquisition) answers are :class:`DraftAnswers` with :class:`UnitAnswer`,
:class:`ChannelAnswer`, :class:`ConditionAnswer`, :class:`RepeatAnswer` and :class:`MaskAnswer`;
a changed published description is answered from :attr:`DatasetScan.published_answers` and
each removed group of folders confirmed with a :class:`Removal`.
"""

from __future__ import annotations

from .calibration import Calibration, CalibrationEntry, calibration_entry, review_calibration
from .calibration_io import read_calibration
from .conversion import ConversionResult, convert_experiment
from .conversion_plan import ConversionPreview, preview_conversion
from .dataset_check import DatasetCheck, validate_dataset
from .dataset_describe import (
    ALREADY_PUBLISHED,
    CANNOT_DESCRIBE,
    DatasetDescription,
    DescribeRefused,
    FastStatements,
    describe_dataset,
    register_dataset,
)
from .dataset_field import FieldRefused, RegisteredField, register_field
from .dataset_folder import FolderAnswers, FolderRow, PreparedFolder, prepare_folder
from .dataset_mask_convert import MaskConversion, MasksNotConverted, convert_masks
from .dataset_masks import (
    NO_MASKS,
    UNUSABLE,
    MaskRegistration,
    MasksNotRegistered,
    MaskValidation,
    check_mask_step,
    register_masks,
    validate_masks,
)
from .dataset_open_image import PreparedImage, prepare_open_image
from .dataset_prepare import NotPrepared
from .dataset_run import (
    AXES_MISFIT,
    AXES_NEEDED,
    GIVEN,
    HEADERS,
    NO_IMAGES,
    RECORDED,
    PreprocessingPlan,
    plan_preprocessing,
    preprocess_dataset,
)
from .dataset_scan import DatasetScan, scan_dataset
from .dataset_segment import DatasetSegmentation, SegmentationChoice, segment_dataset
from .dataset_tissue import (
    MASKS_FOLDER_RECORDED,
    MASKS_FOLDER_REFUSED,
    NO_RGB,
    PREREQUISITE,
    TissueMasks,
    TissueMasksRefused,
    generate_tissue_masks,
)
from .description_removal import Removal, RemovalQuestion
from .draft import Draft, DraftError, OpenQuestion
from .draft_answers import (
    ChannelAnswer,
    ConditionAnswer,
    DraftAnswers,
    DraftIncomplete,
    LayoutAnswer,
    MaskAnswer,
    RepeatAnswer,
    UnitAnswer,
)
from .draft_format import SPEC_COMMIT
from .mask_declare import MaskDeclaration
from .projection import Projection
from .run.calibrate import update_calibration, write_calibration
from .run.description_file import DraftExists, Publication, PublicationRefused
from .run.lock import OutputLockedError

__all__ = [
    "ALREADY_PUBLISHED",
    "AXES_MISFIT",
    "AXES_NEEDED",
    "CANNOT_DESCRIBE",
    "GIVEN",
    "HEADERS",
    "MASKS_FOLDER_RECORDED",
    "MASKS_FOLDER_REFUSED",
    "NO_IMAGES",
    "NO_MASKS",
    "NO_RGB",
    "PREREQUISITE",
    "RECORDED",
    "SPEC_COMMIT",
    "UNUSABLE",
    "Calibration",
    "CalibrationEntry",
    "ChannelAnswer",
    "ConditionAnswer",
    "ConversionPreview",
    "ConversionResult",
    "DatasetCheck",
    "DatasetDescription",
    "DatasetScan",
    "DatasetSegmentation",
    "DescribeRefused",
    "Draft",
    "DraftAnswers",
    "DraftError",
    "DraftExists",
    "DraftIncomplete",
    "FastStatements",
    "FolderAnswers",
    "FolderRow",
    "LayoutAnswer",
    "MaskAnswer",
    "MaskConversion",
    "FieldRefused",
    "MaskDeclaration",
    "MaskRegistration",
    "MasksNotConverted",
    "MaskValidation",
    "MasksNotRegistered",
    "NotPrepared",
    "OpenQuestion",
    "OutputLockedError",
    "PreparedFolder",
    "PreparedImage",
    "PreprocessingPlan",
    "Projection",
    "Publication",
    "PublicationRefused",
    "RegisteredField",
    "Removal",
    "RemovalQuestion",
    "RepeatAnswer",
    "SegmentationChoice",
    "TissueMasks",
    "TissueMasksRefused",
    "UnitAnswer",
    "calibration_entry",
    "check_mask_step",
    "convert_masks",
    "convert_experiment",
    "describe_dataset",
    "generate_tissue_masks",
    "plan_preprocessing",
    "prepare_folder",
    "prepare_open_image",
    "preprocess_dataset",
    "preview_conversion",
    "read_calibration",
    "register_dataset",
    "register_field",
    "register_masks",
    "review_calibration",
    "scan_dataset",
    "segment_dataset",
    "update_calibration",
    "validate_dataset",
    "validate_masks",
    "write_calibration",
]
