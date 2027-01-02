"""The checks on the signal of a run's images, and the read they need of colour images (§14.2).

The histogram table holds each colour on its own, and the tissue rule needs the three together:
which pixels are as bright as the glass in ``R + G + B``. So the images of a run of 8-bit colour
images are read once more, block by block, with the run's own reader; an image taken over from the
earlier run keeps its recorded values.
"""

from __future__ import annotations

import logging
from dataclasses import replace

import numpy as np

from ..he_tissue_rule import LEVELS, SUMS, joint_histogram
from ..he_tissue_share import TissueShare, tissue_share
from ..image_type import RGB
from ..image_unlike import with_unlike
from ..intensity import IntensityReport
from ..manifest import RunSettings
from ..planes import PlaneReadError, iter_xyc_planes
from ..signal_checks import FIELD, recorded_tissue, signal_checked
from .light_step import light_step
from .series_step import series_step
from .state import RunState
from .steps import Rows
from .twice_step import twice_step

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
    found = recorded_tissue(run.earlier.get(FIELD), {path: images[path] for path in kept})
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
    """Return a run's intensity report with the checks on its signal, and the report's fields.

    The fields are what the signal checks, the light check (:mod:`.light_step`), the search for
    images that are there twice (:mod:`.twice_step`) and :mod:`.series_step` recorded.
    """
    tissue = colour_tissue(run, rows, settings)
    intensity = replace(intensity, limits=run.inputs.report_limits)
    intensity, signal = signal_checked(intensity, rows.qc, run.inputs.image_type, tissue)
    told = {FIELD: signal, **light_step(run, rows), **twice_step(run, rows, settings)}
    return with_unlike(intensity, rows.qc), told | series_step(run, rows)


__all__ = ["colour_tissue", "signal_step"]
