"""The checks on the signal of a run's images, and the read they need of colour images (§14.2).

The histogram table holds each colour on its own, and the tissue rule needs the three together:
which pixels are as bright as the glass in ``R + G + B``. So the images of a run of 8-bit colour
images are read once more, block by block, with the run's own reader; an image taken over from the
earlier run keeps its recorded values.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from pathlib import Path

import numpy as np

from ..discovery_report import REPORT_FILENAME
from ..he_tissue_rule import LEVELS, SUMS, joint_histogram
from ..he_tissue_share import TissueShare, tissue_share
from ..image_type import RGB
from ..intensity import IntensityReport
from ..manifest import RunSettings
from ..planes import PlaneReadError, iter_xyc_planes
from ..signal_checks import FIELD, recorded_tissue, signal_checked
from .reuse import recorded_generation
from .state import RunState
from .steps import Rows

logger = logging.getLogger(__name__)


def colour_tissue(run: RunState, rows: Rows, settings: RunSettings) -> dict[str, TissueShare]:
    """Return ``{image: its tissue}`` of a run of 8-bit colour images; empty for any other run.

    An image whose rows are the earlier run's keeps the values that run recorded, when the rule is
    the same: it is not read again.

    Empty too when an image can no longer be read: the checks of all pixels are then kept, and
    the run's last check of its images says what changed.
    """
    images = {r.source_relative_path: tuple(r.channels) for r in rows.records}
    if run.inputs.image_type != RGB:
        return {}
    kept = set(images) - set(rows.read) - set(rows.resumed)
    found = recorded_tissue(run.signal, {path: images[path] for path in kept})
    for path, channels in sorted(images.items()):
        if path in found:
            continue
        try:
            joint = _joint(run, path, settings)
        except PlaneReadError:
            logger.warning("Cannot read %s again for its tissue", path, exc_info=True)
            return {}
        if joint is None:
            return {}
        found[path] = tissue_share(joint, channels)
    return {path: found[path] for path in sorted(found)}


def recorded_signal(output: Path) -> Mapping | None:
    """Return the signal checks of the run recorded in ``output``; None without its report.

    Read before a run writes its own report there; only from the report of the recorded manifest.
    """
    try:
        report = json.loads((output / REPORT_FILENAME).read_text(encoding="utf-8"))
        return report[FIELD] if report["manifest_sha256"] == recorded_generation(output) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _joint(run: RunState, path: str, settings: RunSettings) -> np.ndarray | None:
    """Return the joint histogram of all planes of an image; None when it is not 8-bit."""
    joint = np.zeros((3, SUMS, LEVELS), np.int64)
    for plane in iter_xyc_planes(
        run.pre.discovery.root / path,
        run.checked.review.file_mappings[path],
        memory_limit=settings.memory_limit,
        bin_count=settings.bin_count,
        histogram_settings=settings.histogram,
    ):
        colours = [plane.channel(c) for c in range(plane.channel_count)]
        if len(colours) != 3 or any(c.dtype != np.uint8 for c in colours):
            return None
        for blocks in zip(*(c.blocks() for c in colours), strict=True):
            joint += joint_histogram(np.stack([b.pixels for b in blocks]))
    return joint


def signal_step(
    run: RunState, rows: Rows, settings: RunSettings, intensity: IntensityReport
) -> tuple[IntensityReport, dict]:
    """Return a run's intensity report with the checks on its signal, and what they recorded."""
    tissue = colour_tissue(run, rows, settings)
    return signal_checked(intensity, rows.qc, run.inputs.image_type, tissue)


__all__ = ["FIELD", "colour_tissue", "recorded_signal", "signal_step"]
