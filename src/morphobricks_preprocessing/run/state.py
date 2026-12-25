"""What one run works with: its options and, once its header checks are done, its state.

Moved from :mod:`.pipeline`, which holds the run's steps; :mod:`.outputs` writes what the state
describes.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from ..consumer_check import ConsumerOutcome
from ..consumer_request import ConsumerRequest
from ..content_memo import ContentMemo
from ..fingerprint import Fingerprint
from ..lab_links import LabLinks
from ..manifest import RunManifest
from ..mask_record import mask_manifest
from ..metadata import TiffMetadata
from .description_run import RunDescription
from .expected import ExpectedSources
from .preflight import Preflight
from .recorded import ResolvedInputs
from .steps import Checked
from .workers import Workers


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
    headers: Mapping[str, tuple[Fingerprint, TiffMetadata]] = field(default_factory=dict)
    """The headers this run already read, when it started again without the images it found
    damaged when it read them (:mod:`.damaged_step`)."""
    already_read: frozenset[str] = frozenset()
    """The images whose rows this run already read and staged, likewise."""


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
        self.compared = compared  # a key of changed_sources.CHANGE_TEXTS (mask_binding's for masks)
        self.masks = masks
