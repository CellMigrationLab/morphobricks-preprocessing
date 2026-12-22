"""The segmentation hand-off's public names, re-exported for the package's top level.

They are listed here, not in ``__init__``, to keep that file under the code rules' line limit
(as :mod:`.cross_brick_names` does for the entry kit).
"""

from __future__ import annotations

from .segmentation_handoff import (
    SegmentationPlan,
    images_to_segment,
    mask_path,
    resolve_segmentation,
    segmentation_input,
    stray_backups,
    write_mask,
)
from .segmentation_record import (
    SegmentationBatch,
    SegmentationError,
    SegmentationRecord,
    SegmentedImage,
    mask_sha256,
    new_batch_id,
    read_record,
    write_record,
)

__all__ = [
    "SegmentationBatch",
    "SegmentationError",
    "SegmentationPlan",
    "SegmentationRecord",
    "SegmentedImage",
    "images_to_segment",
    "mask_path",
    "mask_sha256",
    "new_batch_id",
    "read_record",
    "resolve_segmentation",
    "segmentation_input",
    "stray_backups",
    "write_mask",
    "write_record",
]
