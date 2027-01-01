"""What one run works with: its options and, once its header checks are done, its state.

A run that finds damaged images starts again without them (:func:`_without_damaged`).
Moved from :mod:`.pipeline`, which holds the run's steps; :mod:`.outputs` writes what the state
describes.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from ..consumer_check import ConsumerOutcome
from ..consumer_request import ConsumerRequest
from ..content_memo import ContentMemo
from ..fingerprint import Fingerprint
from ..image_bank import copy_outlines
from ..lab_links import LabLinks
from ..manifest import FileEntry, RunManifest
from ..mask_record import mask_manifest
from ..metadata import TiffMetadata
from ..validation import ValidationIssue
from ._damaged_step import damaged_headers
from .description_run import RunDescription
from .expected import ExpectedSources
from .image_reads import ImageReads, known_headers
from .modes import RunMode
from .preflight import Preflight
from .recorded import ResolvedInputs
from .steps import Checked, Reporting, Rows
from .workers import Workers, default_workers


@dataclass(frozen=True)
class RunOptions:
    """The run's options that are not recorded inputs."""

    mode: str
    memory_limit: int
    progress: Callable[[int, int, str], None] | None
    lab_links: LabLinks | None = None
    workers: Workers = field(default_factory=Workers)
    checking: Callable[[str, int, int, str], None] | None = None
    """The progress of the run's own folder and header check (:func:`.preflight.preflight`)."""
    memo: ContentMemo | None = None
    """The content SHA-256s one notebook press already took (:attr:`.modes.RunMode.memo`)."""
    expected: ExpectedSources | None = None
    """The generation the run's images must be (:attr:`.modes.RunMode.expected`)."""
    recorded_manifest: str | None = None
    """The earlier run the settings were resolved against (``RunMode.recorded_manifest``)."""
    consumer: ConsumerRequest | None = None
    """The consumer pick and bundles (``RunMode.consumer``, Spec ADR 0009); None: no check."""
    page: bool = True
    """Whether the report page is made (:attr:`.modes.RunMode.page`)."""
    reads: ImageReads | None = None
    """What was already read of the image (:attr:`.modes.RunMode.reads`)."""
    _headers: Mapping[str, tuple[Fingerprint, TiffMetadata]] = field(default_factory=dict)
    """The headers this run already read, when it started again without the images it found
    damaged when it read them (:mod:`._damaged_step`)."""
    _outlines: tuple[ValidationIssue, ...] | None = None
    """The warnings of copying the masks into the image bank, once this run did it."""
    _already_read: frozenset[str] = frozenset()
    """The images whose rows this run already read and staged, likewise."""

    @property
    def known_headers(self) -> dict[str, tuple[Fingerprint, TiffMetadata]]:
        """The headers that need not be read again while their images are unchanged."""
        return known_headers(self.reads, self._headers)

    @property
    def reporting(self) -> Reporting:
        """Who is told of each read, and the images already read."""
        return Reporting(self.progress, self.checking, self.memo, self._already_read, self.reads)


def run_options(
    chosen: RunMode, memory_limit: int, progress: Callable[[int, int, str], None] | None
) -> RunOptions:
    """Return the options of a run in the ``chosen`` mode."""
    reading = Workers(chosen.workers, chosen.max_ram)
    if chosen.workers is None:  # unset: the default of every route
        reading = default_workers()
    return RunOptions(
        mode=chosen.name,
        memory_limit=memory_limit,
        progress=progress,
        lab_links=chosen.lab_links,
        workers=reading,
        checking=chosen.checking,
        memo=chosen.memo,
        expected=chosen.expected,
        recorded_manifest=chosen.recorded_manifest,
        consumer=chosen.consumer,
        page=chosen.page,
        reads=chosen.reads,
    )


@dataclass(frozen=True)
class RunState:
    """What one run works with once its header checks are done."""

    output: Path
    pre: Preflight
    inputs: ResolvedInputs
    mode: str
    checked: Checked
    previous: tuple[RunManifest | None, str | None]
    found: frozenset[str]
    """The names in the output folder before the run wrote anything."""
    mask_content: Mapping[str, str | None] = field(default_factory=dict)
    """In a ``verify_content`` run, each mask's content SHA-256 taken after the header checks."""
    description: RunDescription | None = None
    """The published experiment description the run works with; None when it was refused."""
    lab_links: LabLinks | None = None
    consumer: ConsumerOutcome = field(default_factory=ConsumerOutcome)
    """The consumer check (:mod:`..consumer_check`): its pin and the record the run publishes."""
    earlier: Mapping = field(default_factory=dict)
    """The earlier run's own report (:func:`.reuse.earlier_report`): images taken over keep the
    values it recorded."""
    checking: Callable[[str, int, int, str], None] | None = None
    """As :attr:`.modes.RunMode.checking`: here told each picture of the report page."""
    page: bool = True
    """As :attr:`.modes.RunMode.page`."""
    reads: ImageReads | None = None
    """As :attr:`.modes.RunMode.reads`."""

    def mask_entry(self) -> dict | None:
        """Return the manifest's ``masks`` entry; None for a run without masks."""
        masks = self.pre.masks
        if masks is None:
            return None
        return mask_manifest(masks, self.pre.discovery.root, self.mask_content)


class SourcesChangedError(Exception):
    """Raised inside the publication when images or masks changed since the run checked them."""

    def __init__(
        self, paths: list[str], compared: str = "fingerprint", *, masks: bool = False
    ) -> None:
        super().__init__(", ".join(paths))
        self.paths = paths
        self.compared = compared  # a key of CHANGE_TEXTS (mask_binding's for masks)
        self.masks = masks


def with_outlines(options: RunOptions, pre: Preflight) -> RunOptions | None:
    """Copy the masks of a run on an image bank into it; return the options of the same run.

    None when there is nothing to copy, or this run did it (:mod:`..image_bank`).
    """
    if options._outlines is not None or pre.masks is None:
        return None
    files, root = {f.relative_path: f for f in pre.metadata.files}, pre.discovery.root
    limit = options.memory_limit
    found = copy_outlines(pre.masks, files, root, limit, options.checking)
    return None if found is None else replace(options, _outlines=tuple(found))


def _without_damaged(options: RunOptions, pre: Preflight, rows: Rows) -> RunOptions | None:
    """Return the options of the same run without the images just found damaged.

    None when there is none, when no other image is left, or when anything else stops the run:
    another image that changed or that the computer could not read.
    """
    if not rows._damaged or rows.refused or rows.changed or set(rows.failed) != set(rows._damaged):
        return None
    if len(rows._damaged) == len(pre.metadata.files):
        return None
    bound = pre.header_fingerprints
    headers = {f.relative_path: (bound[f.relative_path], f) for f in pre.metadata.files}
    found = [
        {
            "relative_path": rel,
            "reason": "; ".join(rows.failures[rel]),
            **headers[rel][0].to_data(),
        }
        for rel in rows._damaged
    ]
    return replace(
        options,
        _headers={**options._headers, **headers, **damaged_headers(found)},
        _already_read=options._already_read | set(rows.read),
    )


def _every_source(pre: Preflight, rows: Rows) -> dict[str, FileEntry | Mapping]:
    """Return what the run recorded of every image it read, the damaged ones too."""
    return {**rows.entries, **{entry["relative_path"]: entry for entry in pre._damaged}}
