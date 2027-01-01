"""Compute the table's rows, one per XYC plane, and the checks on them (contract §4).

Moved from ``run.py`` (PP-3).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from morphobricks_normalization.dtypes import default_bin_count, validate_bin_count
from morphobricks_normalization.histogram import PlaneHistogram, histogram_with_range_check
from morphobricks_normalization.ranges import RangeCheck, range_check_issues
from morphobricks_normalization.records import PlaneRecord

from ..axes import (
    AxisMapping,
)
from ..histogram_pools import compact
from ..illumination import TileMeans, one_image
from ..image_moves import moves
from ..image_points import spots
from ..image_qc import ImageQc, PlaneQc
from ..image_qc_table import QcRow
from ..manifest import (
    NarrowRange,
    RunSettings,
)
from ..plane_blocks import Block, BlockReader
from ..plane_errors import PlaneReadError, image_at_fault
from ..planes import (
    Plane,
    XycPlane,
    iter_xyc_planes,
)
from ..small_copy import SmallCopy, packed
from ..stack_sum import sum_data
from ..validation import ValidationIssue, error, told, warning

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChannelFailure:
    """One channel of one plane whose histogram could not be measured (Spec ADR 0003 HV3).

    Attributes
    ----------
    t, z
        The plane's T and Z index; None when the image has no such axis.
    c
        The channel's C index (source channel ``C<c>``).
    channel
        Its canonical channel ID, from the description.
    cause
        Why it could not be measured, with the image named by its relative path.
    damaged
        Whether that is the image's fault (:func:`..plane_errors.image_at_fault`), not the
        computer's.
    """

    t: int | None
    z: int | None
    c: int
    channel: str
    cause: str
    _damaged: bool = True

    def text(self, rel: str) -> str:
        """Return ``"<rel>, plane t=1, z=0, c=1 (channel GFP): <cause>"`` (absent axes left out)."""
        found = [f"{axis}={index}" for axis, index in (("t", self.t), ("z", self.z), ("c", self.c))]
        plane = ", ".join(entry for entry in found if not entry.endswith("=None"))
        return f"{rel}, plane {plane} (channel {self.channel}): {self.cause}"


class ChannelReadError(PlaneReadError):
    """Raised when channels of an image's planes could not be measured; names every one."""

    def __init__(self, failures: tuple[ChannelFailure, ...]) -> None:
        super().__init__("; ".join(f"t={f.t}, z={f.z}, c={f.c}: {f.cause}" for f in failures))
        self.failures = failures
        self.of_the_image = all(f._damaged for f in failures)


def _read_file(
    path: Path,
    rel: str,
    labels: tuple[str, str, str],
    mapping: AxisMapping,
    settings: RunSettings,
    position: str,
    channels: tuple[str, ...],
    spotted: Mapping[str, int] | None = None,
) -> tuple[list[PlaneRecord], list[NarrowRange], list[QcRow], dict[str, SmallCopy]]:
    """Histogram every XYC plane of ``path``, recording the rows under the source ``rel``.

    One row per plane holds the histograms of all its channels (schema version 5), named by
    ``channels``, the canonical IDs of its unit's confirmed list (entry ``i`` is source
    channel ``C<i>``), binned with the run's histogram range. Also returns the channel planes
    whose range check found the central range too narrow, by channel ID, and the image QC
    row of every channel plane, measured in the same pass (contract §19), and the small copy
    of each channel (:mod:`..small_copy`; the median of its frames), with its bright spots for the
    channels ``spotted``, which are given for an image of one plane only, each with how many pixels
    along a side make one of the reduced image.

    A channel that cannot be measured fails the image (Spec ADR 0003 HV3); the other planes
    are measured still, so that :class:`ChannelReadError` names every failed one.
    """
    planes = iter_xyc_planes(
        path,
        mapping,
        memory_limit=settings.memory_limit,
        bin_count=settings.bin_count,
        histogram_settings=settings.histogram,
    )
    return measured_planes(planes, (path, rel, labels, position), channels, settings, spotted)


def measured_planes(
    planes: Iterable[XycPlane],
    image: tuple[Path, str, tuple[str, str, str], str],
    channels: tuple[str, ...],
    settings: RunSettings,
    spotted: Mapping[str, int] | None = None,
) -> tuple[list[PlaneRecord], list[NarrowRange], list[QcRow], dict[str, SmallCopy]]:
    """Measure the planes of an ``image`` (its file, path, labels and position): :func:`_read_file`.

    A plane image's own, or the sum of the slices of a Z-stack (:mod:`..stack_sum`).
    """
    path, rel, labels, position = image
    records, narrow, failed, qc = [], [], [], []
    light: dict[str, list] = {channel: [] for channel in channels}
    for plane in planes:
        measured, in_blocks = [], []
        for c in range(plane.channel_count):
            try:
                channel_plane = plane.channel(c)
                in_blocks.append(channel_plane.in_blocks)
                measured.append(_measure(channel_plane, settings, (spotted or {}).get(channels[c])))
            except PlaneReadError as exc:
                # Measure on, so that the error names every failed plane (HV3); none of
                # this image's rows is used.
                cause = str(exc).replace(str(path), rel)
                damaged = image_at_fault(exc)
                failed.append(ChannelFailure(plane.t, plane.z, c, channels[c], cause, damaged))
        if failed:
            continue
        record = PlaneRecord(
            rel,
            *labels,
            histograms=tuple(compact(histogram) for histogram, *_ in measured),
            z=plane.z,
            t=plane.t,
            position_id=position,
            channels=channels,
        )
        records.append(record)
        narrow.extend(
            NarrowRange(rel, record.plane_id, channel, check)
            for channel, (_, check, *_) in zip(channels, measured, strict=True)
            if check is not None and check.narrow
        )
        qc.extend(
            QcRow.of(record, channel, blocks, found)
            for channel, blocks, (_, _, found, _) in zip(channels, in_blocks, measured, strict=True)
        )
        for channel, (*_, copy) in zip(channels, measured, strict=True):
            light[channel].append(copy)
    if failed:
        raise ChannelReadError(tuple(failed))
    return records, narrow, qc, {channel: _one_copy(found) for channel, found in light.items()}


BAND = 256
"""The rows of a sum measured at once: the numbers are the same, in less memory."""


def _in_bands(pixels: np.ndarray, c: int) -> Plane:
    """Return a plane held in memory that is given in bands of rows."""

    def read() -> Iterator[Block]:
        for y in range(0, len(pixels), BAND):
            yield Block(y, 0, pixels[y : y + BAND])

    return Plane(None, c, None, None, reader=BlockReader(pixels.shape, pixels.dtype, read))


def measured_sum(
    sums: Sequence[np.ndarray],
    image: tuple[Path, str, tuple[str, str, str], str],
    channels: tuple[str, ...],
    settings: RunSettings,
    spotted: Mapping[str, int],
) -> dict | None:
    """Return what the sum of a Z-stack's slices says (:mod:`..stack_sum`); None without one."""
    if not sums:
        return None
    settings = replace(settings, bin_count=default_bin_count(sums[0].dtype))
    plane = XycPlane(None, None, len(sums), lambda c: _in_bands(sums[c], c))
    try:
        rows, _, qc, light = measured_planes([plane], image, channels, settings, spotted)
    except PlaneReadError:  # the page says that this Z-stack was not compared
        logger.warning("Cannot measure the sum of the slices of %s", image[1], exc_info=True)
        return None
    return {**sum_data(rows, qc), "light": packed(light)}


def _one_copy(frames: list[SmallCopy]) -> SmallCopy:
    """Return the small copy of a channel, over the frames of the image."""
    tiles = [frame.tiles for frame in frames]
    return replace(frames[0], tiles=one_image(tiles), moved=moves(tiles) if tiles[1:] else ())


def _measure(
    plane: Plane, settings: RunSettings, by: int | None = None
) -> tuple[PlaneHistogram, RangeCheck | None, ImageQc, SmallCopy]:
    """Return a channel plane's histogram, range check, QC metrics and small copy, in one read.

    Its bright spots are looked for in the plane reduced by ``by``, if any. The QC sums and
    the small copy are taken from the blocks of the histogram's first pass over the plane, so no
    pixel is read again for them (contract §19).
    """
    transposed = plane.reader is not None and plane.reader.transposed
    qc = PlaneQc(plane.shape, plane.dtype, transposed)
    tiles = TileMeans(plane.shape, plane.dtype)
    grid = tuple(max(1, side // (by or 1)) for side in plane.shape)
    reduced = TileMeans(plane.shape, plane.dtype, grid) if by else None
    passes = []

    def blocks() -> Iterator[np.ndarray]:
        """Yield the plane's blocks; the first pass also adds them to the sums."""
        tap = not passes
        passes.append(tap)
        for block in plane.blocks():
            if tap:
                qc.add(block.y, block.x, block.pixels)
                tiles.add(block.y, block.x, block.pixels)
                if reduced is not None:
                    reduced.add(block.y, block.x, block.pixels)
            yield block.pixels

    histogram, check = histogram_with_range_check(
        blocks, plane.dtype, settings.bin_count, settings=settings.histogram
    )
    copy = SmallCopy(tiles.finish(), spots(None if reduced is None else reduced.means()), by or 1)
    return histogram, check, qc.finish(histogram), copy


def _bin_count(dtype, bin_count: int | None) -> tuple[int | None, list[ValidationIssue]]:  # noqa: ANN001
    if bin_count is None:
        return default_bin_count(dtype), []
    try:
        return validate_bin_count(dtype, bin_count), []
    except ValueError as exc:
        return None, [
            error(
                "invalid_bin_count",
                str(exc),
                action="Choose a bin count in the allowed range, or use the default.",
            )
        ]


def _range_issues(narrow: list[NarrowRange]) -> list[ValidationIssue]:
    """Return the brick's ``narrow_histogram_range`` warnings, one per channel (N60)."""
    found = range_check_issues((entry.plane_id, entry.channel, entry.check) for entry in narrow)
    return [warning(issue.code, issue.message, issue.items, issue.action) for issue in found]


def _pixel_issues(records: list[PlaneRecord]) -> list[ValidationIssue]:
    # Every channel of every row is checked.
    channels = [(r.source_relative_path, h) for r in records for h in r.histograms]
    issues = []
    with_non_finite = sorted({rel for rel, h in channels if h.non_finite_pixel_count})
    if with_non_finite:
        total = sum(h.non_finite_pixel_count for _, h in channels)
        issues.append(
            told("non_finite_pixels", with_non_finite, n=len(with_non_finite), pixels=total)
        )
    empty = [rel for rel, h in channels if h.is_empty]
    if empty and len(empty) == len(channels):
        issues.append(
            error(
                "no_usable_planes",
                "No plane has any finite pixel value, so no statistics can be calculated.",
                sorted(set(empty)),
                "Check that these are the right images and that they were exported correctly.",
            )
        )
    elif empty:
        planes = {r.plane_id for r in records if any(h.is_empty for h in r.histograms)}
        issues.append(told("no_finite_pixels", sorted(set(empty)), n=len(planes)))
    return issues


def _row_order(record: PlaneRecord) -> tuple:
    return (record.source_relative_path, record.z, record.t)
