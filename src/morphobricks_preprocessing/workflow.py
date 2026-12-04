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

Strict (per-acquisition) answers are :class:`DraftAnswers` with :class:`UnitAnswer`,
:class:`ChannelAnswer`, :class:`ConditionAnswer`, :class:`RepeatAnswer` and :class:`MaskAnswer`;
a changed published description is answered from :attr:`DatasetScan.published_answers` and
each removed group of folders confirmed with a :class:`Removal`.
"""

from __future__ import annotations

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
from .run.description_file import DraftExists, Publication, PublicationRefused
from .run.lock import OutputLockedError

__all__ = [
    "ALREADY_PUBLISHED",
    "AXES_MISFIT",
    "AXES_NEEDED",
    "CANNOT_DESCRIBE",
    "GIVEN",
    "HEADERS",
    "NO_IMAGES",
    "RECORDED",
    "SPEC_COMMIT",
    "ChannelAnswer",
    "ConditionAnswer",
    "DatasetCheck",
    "DatasetDescription",
    "DatasetScan",
    "DescribeRefused",
    "Draft",
    "DraftAnswers",
    "DraftError",
    "DraftExists",
    "DraftIncomplete",
    "FastStatements",
    "LayoutAnswer",
    "MaskAnswer",
    "OpenQuestion",
    "OutputLockedError",
    "PreprocessingPlan",
    "Publication",
    "PublicationRefused",
    "Removal",
    "RemovalQuestion",
    "RepeatAnswer",
    "UnitAnswer",
    "describe_dataset",
    "plan_preprocessing",
    "preprocess_dataset",
    "register_dataset",
    "scan_dataset",
    "validate_dataset",
]
