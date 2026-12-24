"""What the mask step's report page takes from the histogram table, read in parts (roadmap A3).

The page the mask step writes again (:func:`.report_page_source.recorded_page_inputs`) needs,
from ``plane_histograms.parquet``: the identity of every row's channels (checked against
``image_qc.csv``), and, when the findings can be recomputed, each image's summary (the intensity
checks) and each biological repeat's pooled pixels per channel (the "Biological repeats" and
"Conditions" sections). :func:`scan_table` makes them in one pass over the table's parts
(:mod:`.histogram_parts`), holding the histograms of one part, one image and one pool per
repeat and channel at a time, never the whole table. The histograms' memory then grows with
the repeats and channels (each pool's distinct values), not with the planes; a whole read held
about 3.6 GiB for 600 three-channel 16-bit images. Small per-image records (the QC identities,
the image summaries, the checked plane IDs) still grow with the images.

Normalization's ``iter_image_summaries`` (public, the same summaries from rows grouped by image)
could later replace :class:`_Images`; it is not used yet because it raises for rows apart, where
this module must send the table to the whole read instead.

It checks what :func:`.run_inputs_checks.read_records` checks, in the same order and with the
same refusals: every rule of the table (PQ4), its content digest (PQ6), then each row's
channels against the manifest. Any other problem, or rows that are not in the order the run
writes them (an image's planes together), raises :class:`.histogram_parts.PartsUnusable`: the
caller then reads the table whole, as before, so the page and its refusals are the same.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
from pathlib import Path

from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.summaries import ImageSummary, image_summaries, summary_order

from .camera_limit import CameraLimit, CameraLimits
from .histogram_parts import PartsUnusable, content_sha256_in_parts, record_parts
from .histogram_pools import RepeatPools
from .image_qc_table import QcRow
from .intensity import IntensityReport, summaries_report
from .manifest import RunManifest
from .report_page_films import film_paths
from .report_page_groups import time_summaries
from .run_inputs_checks import (
    check_content,
    check_row_planes,
    check_table_version,
    other_channels,
    recorded_channels,
)
from .zero_cut import ZeroCut, ZeroCuts


@dataclass
class TableScan:
    """What :func:`scan_table` found.

    Attributes
    ----------
    identities
        ``QcRow.identity_of`` of every channel of every row, in the table's order.
    intensity
        The intensity checks with the settings given, or None when none were given.
    pools
        Each biological repeat's pixels per channel, or None when no settings were given.
    times
        The summary of each time point of the films, by path.
    limits
        The images cut off at a camera's limit.
    zeros
        The images with many pixels at 0.
    """

    identities: list[tuple[str, ...]] = field(default_factory=list)
    intensity: IntensityReport | None = None
    pools: RepeatPools | None = None
    times: dict[str, tuple[ImageSummary, ...]] = field(default_factory=dict)
    limits: tuple[CameraLimit, ...] = ()
    zeros: tuple[ZeroCut, ...] = ()


class _Images:
    """Each image's summary, made when its last plane is read (an image's planes together)."""

    def __init__(self, films: Collection[str] = ()) -> None:
        self.films, self.times = frozenset(films), {}
        self.limits, self.zeros = CameraLimits(), ZeroCuts()
        self.summaries: list[ImageSummary] = []
        self.planes: list[PlaneRecord] = []
        self.current: tuple[str, ...] | None = None
        self.seen: set[str] = set()

    def add(self, record: PlaneRecord) -> None:
        """Add one row; summarise the image before it when this row starts another one."""
        key = record.group_key("image")
        if key != self.current:
            self.close()
            if record.source_relative_path in self.seen:  # apart, or under two sets of labels
                raise PartsUnusable(f"the planes of {record.source_relative_path} are not together")
            self.seen.add(record.source_relative_path)
            self.current = key
        self.planes.append(record)
        self.limits.add(record)
        self.zeros.add(record)

    def close(self) -> list[ImageSummary]:
        """Summarise the image being read; return every summary in ``image_summaries``' order."""
        if self.planes:
            self.summaries += image_summaries(self.planes)
            path = self.planes[0].source_relative_path
            if path in self.films:
                self.times[path] = time_summaries(self.planes)
            self.planes = []
        return sorted(self.summaries, key=summary_order)


def scan_table(
    table: Path,
    manifest: RunManifest,
    settings: IntensityCheckSettings | None,
    budget: int | None = None,
) -> TableScan:
    """Check the table as ``read_records`` does and make the page's figures from its parts.

    Parameters
    ----------
    table
        The run's ``plane_histograms.parquet`` (its file SHA-256 already checked).
    manifest
        The run manifest.
    settings
        The intensity checks' recorded limits; None when the findings are not recomputed
        (then no image is summarised and nothing is pooled).
    budget
        The dense histograms of one part at most, in bytes (None:
        :data:`.histogram_parts.PART_BYTES`).

    Raises
    ------
    RunInputsError
        For a table of another version, another content digest, or a row whose channels are
        not the ones the manifest records for its image, or rows that are not its planes,
        as ``read_records``.
    PartsUnusable
        For anything else: read the table whole.
    """
    check_table_version(table.parent, manifest)
    recorded = recorded_channels(manifest)
    scan = TableScan(pools=None if settings is None else RepeatPools())
    images, other, rows, planes = _Images(film_paths(manifest.files)), None, 1, []
    for _, records in record_parts(table, budget):
        rows = max(rows, len(records))
        for record in records:
            if other is None and record.channels != recorded.get(record.source_relative_path):
                other = record
            planes.append((record.source_relative_path, record.t, record.z))
            scan.identities += [QcRow.identity_of(record, c) for c in record.channels]
            if scan.pools is not None:
                _add(images, scan.pools, record)
    check_content(table, content_sha256_in_parts(table, rows), manifest)
    if other is not None:
        raise other_channels(other, recorded)
    check_row_planes(planes, manifest)
    if settings is not None:
        scan.intensity = _intensity(images, settings)
        scan.times = dict(sorted(images.times.items()))
        scan.limits, scan.zeros = images.limits.found(), images.zeros.found()
    return scan


def _add(images: _Images, pools: RepeatPools, record: PlaneRecord) -> None:
    """Add one row to its image and its repeat's pools; any refusal: read the table whole."""
    try:
        images.add(record)
        pools.add(record)
    except PartsUnusable:
        raise
    except Exception as exc:  # the whole table's read says it, in its own order
        raise PartsUnusable(f"{type(exc).__name__}: {exc}") from exc


def _intensity(images: _Images, settings: IntensityCheckSettings) -> IntensityReport:
    """Return the intensity checks of every image; any refusal: read the table whole."""
    try:
        return summaries_report(images.close(), settings)
    except Exception as exc:
        raise PartsUnusable(f"{type(exc).__name__}: {exc}") from exc


__all__ = ["TableScan", "scan_table"]
