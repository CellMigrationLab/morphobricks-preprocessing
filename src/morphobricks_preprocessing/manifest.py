"""The run manifest: what a run read, with which settings, and what it wrote.

``run_manifest.json`` sits next to ``plane_histograms.parquet``. It records the confirmed folder
labels and axis mapping, the settings, the package versions, and each source file's
fingerprint (size and modification time, and for an OME-Zarr folder its inventory). The next
run compares these with the experiment folder to find new, changed and deleted files, and
reads again only those (``docs/developer/plan.md`` §7). The fingerprint is metadata: a file
rewritten with the same size and its modification time set back is not seen as changed, unless
the run verifies content (``verify_content``: each source's SHA-256 is recorded and must match). The
format is described in ``docs/advanced/contract.md`` §9.

The manifest also records, for information only, each file's channel names and
significant bits, the SHA-256 of the experiment design used (so later bricks can check it
was not changed), the image type the user confirmed (which later bricks normalize by), the
limits of the intensity and channel-identity checks, the histogram range the table was binned
with, and the planes whose central intensity range was too narrow (follow-up P6), so a later
run that keeps their rows still reports them. For projected copies it records the projection.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path

from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings
from morphobricks_normalization.table_format import SCHEMA_VERSION

from ._io import file_sha256 as file_sha256  # re-exported (moved)
from ._io import write_text_atomic
from .axes import AxisMapping
from .channel_identity_model import ChannelIdentitySettings, recorded_settings, settings_entry
from .consumer_record import KEY as CONSUMER_KEY
from .consumer_record import ConsumerRecordError, recorded_consumer_check
from .description_record import KEY as DESCRIPTION_KEY
from .description_record import SectionDigestsError, UnitRecordError, recorded_description
from .ignored_masks import MANIFEST_KEY as IGNORED_KEY
from .ignored_masks import recorded_ignored
from .image_qc_record import KEY as IMAGE_QC_KEY
from .image_qc_record import recorded_image_qc
from .intensity_defaults import defaulted_limits
from .lab_links import KEY as LAB_LINKS_KEY
from .lab_links import recorded_lab_links
from .manifest_checks import recorded_checks
from .manifest_closed import closed_problem, normalization_misfit, recorded_small_copies
from .manifest_errors import ManifestFormatError as ManifestFormatError  # re-exported (moved)
from .manifest_errors import ManifestSectionDigestsError as ManifestSectionDigestsError
from .manifest_errors import ManifestUnitRecordError as ManifestUnitRecordError
from .manifest_errors import ManifestVersionError as ManifestVersionError
from .manifest_fields import (
    optional_text,
    recorded_flag,
    recorded_masks,
    with_universal_newlines,
)
from .manifest_files import (
    AXES_FROM as AXES_FROM,  # re-exported (moved)
)
from .manifest_files import (
    FileEntry as FileEntry,  # re-exported (moved)
)
from .manifest_files import (
    file_dict,
    file_from_data,
)
from .manifest_files import (
    file_entry_for as file_entry_for,  # re-exported (moved)
)
from .manifest_files import (
    file_entry_with as file_entry_with,  # re-exported (moved)
)
from .manifest_versions import (
    EARLIER_VERSION,
    RERUN,
    TABLE_DIGESTS,
    UnsupportedVersionError,
    check_version,
    recorded_or_current,
    recorded_version,
)
from .manifest_versions import MANIFEST_VERSION as MANIFEST_VERSION
from .manifest_versions import READ_VERSIONS_TEXT as READ_VERSIONS_TEXT
from .manifest_volume import check_run_record
from .narrow_ranges import NarrowRange
from .projection_run import KEY as PROJECTION_KEY
from .projection_run import recorded_projection
from .records_file import unique_object
from .run_folder_errors import run_folder_version
from .versions import package_versions as package_versions  # re-exported (moved)

MANIFEST_FILENAME = "run_manifest.json"
_LABEL_KEYS = ("folder", "condition", "biological_repeat", "technical_repeat")


@dataclass(frozen=True)
class RunSettings:
    """Settings that decide the content of the histogram table.

    Attributes
    ----------
    bin_count
        Number of bins of every plane.
    memory_limit
        Working-memory limit per plane, in bytes. It changes no histogram row, but it sets the
        blocks of planes read in blocks, which the image QC metrics depend on (contract §19):
        another limit recomputes the rows when planes are read in blocks (``run.reuse``).
    missing_as_singleton
        Whether the user confirmed that files lacking axes have one plane along
        them.
    exclude
        Relative paths of images the user excluded from the run, sorted.
    histogram
        The histogram range of histograms that are not exact, with the limits of
        the range check (the normalization brick's ``HistogramSettings``); always recorded.
    verify_content
        Strict reuse (CLI ``--verify-content``): each source's content SHA-256 is recorded
        (:attr:`FileEntry.content_sha256`) and must match before its staged or earlier rows
        are reused. False: the fingerprint only. Always recorded.
    """

    bin_count: int
    memory_limit: int
    missing_as_singleton: bool = False
    exclude: tuple[str, ...] = ()
    histogram: HistogramSettings = field(default_factory=HistogramSettings)
    verify_content: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "exclude", tuple(sorted(set(self.exclude))))


@dataclass(frozen=True)
class RunManifest:
    """Everything a run records about its inputs and output.

    Attributes
    ----------
    experiment_root
        Absolute path of the experiment folder, for information.
    dtype
        Pixel type of the experiment.
    settings
        The run settings.
    mapping
        The confirmed experiment axis mapping.
    files
        One entry per analysed file, sorted by path.
    histogram_table_sha256
        SHA-256 of the bytes of the histogram table written with this manifest
        (``plane_histograms.parquet``): its integrity, so a table changed or replaced
        afterwards is detected. In a version 5 manifest, its ``csv_sha256`` (of
        ``plane_histograms.csv``). None, as the next one, when every image is a volume: no
        table is written (Spec ADR 0010 VC1).
    histogram_table_content_sha256
        The table's content digest (Spec ADR 0008 PQ6): its identity, the same whatever
        ``pyarrow`` version or platform wrote the bytes; what consumers record as provenance.
        None only in a version 5 manifest, which has none.
    versions
        Versions of this package, NumPy, tifffile and Python.
    written_at
        When the manifest was written (UTC, ISO 8601).
    experiment_design_sha256
        SHA-256 of the ``experiment_design.csv`` written with this run, or None when the run
        had no experiment design (or in manifests written before it was recorded).
    masks
        The masks of the images when masks were given (contract §15): the masks
        folder, the mask types and one entry per mask (image, type, path,
        source); None otherwise. The key is left out of the file when None.
    image_type
        ``"fluorescence"`` or ``"rgb"``, as the user confirmed it (:mod:`.image_type`); None
        when the run was not given one (or in manifests written before it was recorded).
    channels_from_rgb_samples
        True when the channel axis is the RGB samples axis of images stored as
        RGB colour; None in manifests written before it was recorded.
    intensity_checks
        The intensity checks' limits (:mod:`.intensity`); None in manifests older than them.
    channel_identity
        The limits of the channel-identity check (:mod:`.channel_identity`); None before it.
    narrow_ranges
        The channel planes whose central intensity range covered fewer bins
        than the range check's limit (``narrow_histogram_range``), sorted by
        plane and channel; empty when there were none (and in manifests
        written before they were recorded).
    conversion_record_sha256
        SHA-256 of the conversion record in the experiment root, when the experiment is
        a copy tree of named-axis copies (design v0.4 §5); None otherwise.
    calibration_sha256
        SHA-256 of the output folder's ``calibration.csv`` as the run read it (the pixel
        sizes the user stated, design v0.4 §3); None when there was none.
    experiment_description
        What the run records about its published ``morphobricks.toml``
        (:mod:`.description_record`). Every manifest carries it; None is refused when written.
    projection
        The Z projection of the images (:mod:`.projection_run`); None (key left out) if none.
    lab_links
        The lab-tool links the user gave the run (:mod:`.lab_links`), provenance only; None
        (key left out) if none.
    image_qc
        The image QC table written with the run (:mod:`.image_qc_record`: file, SHA-256,
        metric version and settings). Null in version 7 when every image is a volume; None in
        an older manifest without the key.
    ignored_masks
        The mask types the run skipped and the SHA-256 of ``ignored_masks.toml``
        (:mod:`.ignored_masks`, v0.10.1); None (key left out) when the run skipped none.
    consumer_check
        The consumer check (Spec ADR 0009, :mod:`.consumer_record`): the checked form when the
        run was checked for a consumer, else ``{"consumer": None, "available": [...]}``.
        Required in a version 7 manifest; None only in a version 6 or 5 manifest read back.
    checks, statistics_artifacts, z_handling
        The recorded warnings (:mod:`.manifest_checks`), whether the tables were computed, and
        whether Z-stacks were kept or projected (:mod:`.manifest_volume`): Spec ADR 0010 VC5,
        VC1, VZ32. Required in version 7 and derived from the entries; None before it.
    small_copies
        Reserved for the report's small pictures: required in version 7 and null.
    schema_version
        Version of the histogram table format, as text: ``"6"`` (``"5"`` in a version 5
        manifest).
    manifest_version
        Version of the manifest format (:mod:`.manifest_versions`): ``"7"``, the only one
        written; ``"6"`` and ``"5"`` are read too, any other is refused.
    """

    experiment_root: str
    dtype: str
    settings: RunSettings
    mapping: AxisMapping
    files: tuple[FileEntry, ...]
    histogram_table_sha256: str | None
    histogram_table_content_sha256: str | None = None
    versions: dict[str, str] = field(default_factory=dict)
    written_at: str = ""
    experiment_design_sha256: str | None = None
    masks: dict | None = None
    image_type: str | None = None
    channels_from_rgb_samples: bool | None = None
    intensity_checks: IntensityCheckSettings | None = None
    channel_identity: ChannelIdentitySettings | None = None
    narrow_ranges: tuple[NarrowRange, ...] = ()
    conversion_record_sha256: str | None = None
    calibration_sha256: str | None = None
    experiment_description: dict | None = None
    projection: dict | None = None
    lab_links: dict | None = None
    image_qc: dict | None = None
    ignored_masks: dict | None = None
    consumer_check: dict | None = None
    checks: tuple[dict, ...] | None = None
    statistics_artifacts: dict | None = None
    z_handling: str | dict | None = None
    small_copies: None = None
    schema_version: str = str(SCHEMA_VERSION)
    manifest_version: str = MANIFEST_VERSION
    intensity_defaulted: tuple[str, ...] = field(default=(), compare=False)  # read only, fo F2

    @property
    def leaves(self) -> dict[str, tuple[str, str, str]]:
        """Labels of each leaf folder, keyed by its relative path."""
        return {
            _parent(entry.relative_path): entry.labels
            for entry in sorted(self.files, key=lambda e: e.relative_path)
        }

    def file(self, relative_path: str) -> FileEntry | None:
        """Return the entry of one file, or None if the run did not analyse it."""
        return next((f for f in self.files if f.relative_path == relative_path), None)

    def to_dict(self) -> dict:
        """Return the manifest as JSON-compatible data.

        Raises
        ------
        ValueError
            If it is not a version 7 manifest (the only one written) with its
            ``consumer_check`` and ``checks``, its tables and Z record do not agree with its
            entries (:func:`.manifest_volume.check_run_record`), or its version does not match
            its content verification (:func:`.manifest_versions.check_version`): the reader
            would refuse it.
        """
        self._check_written()
        data = {
            "manifest_version": self.manifest_version,
            "schema_version": self.schema_version,
            "written_at": self.written_at,
            "experiment_root": self.experiment_root,
            "dtype": self.dtype,
            "settings": {
                "bin_count": self.settings.bin_count,
                "memory_limit": self.settings.memory_limit,
                "missing_as_singleton": recorded_flag(
                    self.settings.missing_as_singleton, "missing_as_singleton"
                ),
                "exclude": list(self.settings.exclude),
                "histogram": self.settings.histogram.to_dict(),
                # Always written (#159): a run that opted out of content hashing says so.
                "verify_content": recorded_flag(self.settings.verify_content, "verify_content"),
            },
            "axis_mapping": {"axes": self.mapping.axes, "roles": list(self.mapping.roles)},
            "labels": [
                dict(zip(_LABEL_KEYS, (folder, *labels), strict=True))
                for folder, labels in self.leaves.items()
            ],
            "files": [file_dict(f) for f in self.files],
            "histogram_table_sha256": self.histogram_table_sha256,
            "histogram_table_content_sha256": self.histogram_table_content_sha256,
            "experiment_design_sha256": self.experiment_design_sha256,
            "image_type": self.image_type,
            "channels_from_rgb_samples": (
                None
                if self.channels_from_rgb_samples is None
                else recorded_flag(self.channels_from_rgb_samples, "channels_from_rgb_samples")
            ),
            "intensity_checks": (
                None if self.intensity_checks is None else self.intensity_checks.to_dict()
            ),
            "channel_identity": settings_entry(self.channel_identity),
            "narrow_histogram_ranges": [entry.to_dict() for entry in self.narrow_ranges],
            "conversion_record_sha256": self.conversion_record_sha256,
            "calibration_sha256": self.calibration_sha256,
            "versions": dict(self.versions),
        }
        optional = {"masks": self.masks, DESCRIPTION_KEY: self.experiment_description}
        optional[PROJECTION_KEY] = self.projection
        optional[LAB_LINKS_KEY] = recorded_lab_links(self.lab_links)
        optional[IGNORED_KEY] = recorded_ignored(self.ignored_masks)
        data.update({key: value for key, value in optional.items() if value is not None})
        data[CONSUMER_KEY] = recorded_consumer_check(self.consumer_check)  # required (ADR 0009)
        data[IMAGE_QC_KEY] = recorded_image_qc(self.image_qc)  # null without a table (VC1)
        data["checks"] = list(recorded_checks(self.checks))
        data["statistics_artifacts"] = self.statistics_artifacts
        data["z_handling"] = self.z_handling
        data["small_copies"] = recorded_small_copies(self.small_copies)
        return data

    def _check_written(self) -> None:
        """Refuse a manifest the writer does not write: the reader would refuse it."""
        if self.manifest_version != MANIFEST_VERSION or self.consumer_check is None:
            raise ValueError(
                f"only a version {MANIFEST_VERSION} manifest with its checks and its "
                f"consumer_check is written; this one is version {self.manifest_version!r}"
            )
        self._agreeing()
        check_version(
            self.manifest_version,
            recorded_flag(self.settings.verify_content, "verify_content"),
            [(f.relative_path, f.content_sha256) for f in self.files],
            self.experiment_description is not None,
        )

    def _agreeing(self) -> RunManifest:
        """Return the manifest, refusing a version 7 one whose images contradict its record."""
        if self.manifest_version != MANIFEST_VERSION:
            return self
        tables = (self.histogram_table_sha256, self.histogram_table_content_sha256, self.image_qc)
        recorded = (self.statistics_artifacts, self.z_handling)
        check_run_record(self.files, recorded, self.projection, tables)
        return self

    def _as_recorded(self, data: dict) -> RunManifest:
        """Return the manifest read from ``data``, refusing a version 7 one that is not closed."""
        if self.manifest_version == MANIFEST_VERSION:
            if problem := closed_problem(data, self.to_dict()):
                raise ManifestFormatError(problem)
        return replace(self, intensity_defaulted=defaulted_limits(data.get("intensity_checks")))

    @classmethod
    def from_dict(cls, data: dict) -> RunManifest:
        """Build a manifest from data written by :meth:`to_dict`.

        Raises
        ------
        ManifestFormatError
            If the data is not a manifest of this version.
        """
        try:
            version = recorded_version(data)
            of_version_7 = _version_7_fields(data, version)
            settings = data["settings"]
            mapping = data["axis_mapping"]
            return cls(
                experiment_root=str(data["experiment_root"]),
                dtype=str(data["dtype"]),
                settings=RunSettings(
                    bin_count=int(settings["bin_count"]),
                    memory_limit=int(settings["memory_limit"]),
                    missing_as_singleton=recorded_flag(settings["missing_as_singleton"]),
                    exclude=tuple(str(p) for p in settings["exclude"]),
                    histogram=HistogramSettings.from_dict(settings["histogram"]),
                    verify_content=recorded_flag(settings["verify_content"], "verify_content"),
                ),
                mapping=AxisMapping(str(mapping["axes"]), tuple(mapping["roles"])),
                files=tuple(file_from_data(f, version) for f in data["files"]),
                **_table_digests(data, version),
                versions={str(k): str(v) for k, v in data.get("versions", {}).items()},
                written_at=str(data.get("written_at", "")),
                experiment_design_sha256=optional_text(data.get("experiment_design_sha256")),
                masks=recorded_masks(data.get("masks")),
                image_type=None if data.get("image_type") is None else str(data["image_type"]),
                channels_from_rgb_samples=(
                    None
                    if data.get("channels_from_rgb_samples") is None
                    else recorded_flag(data["channels_from_rgb_samples"])
                ),
                intensity_checks=(
                    None
                    if data.get("intensity_checks") is None
                    else IntensityCheckSettings.from_dict(data["intensity_checks"])
                ),
                channel_identity=recorded_settings(data.get("channel_identity")),
                narrow_ranges=tuple(
                    NarrowRange.from_dict(entry)
                    for entry in data.get("narrow_histogram_ranges") or ()
                ),
                conversion_record_sha256=optional_text(data.get("conversion_record_sha256")),
                calibration_sha256=optional_text(data.get("calibration_sha256")),
                experiment_description=_recorded_description(data.get(DESCRIPTION_KEY)),
                projection=recorded_projection(data.get(PROJECTION_KEY)),
                lab_links=recorded_lab_links(data.get(LAB_LINKS_KEY)),
                ignored_masks=recorded_ignored(data.get(IGNORED_KEY)),
                **of_version_7,
                schema_version=str(data["schema_version"]),
                manifest_version=str(version),
            )._as_recorded(data)
        except ManifestFormatError:
            raise
        except UnsupportedVersionError as exc:  # a later version's manifest: plainly refused
            raise ManifestVersionError(str(exc), data.get("manifest_version")) from exc
        except KeyError as exc:  # a key every current manifest writes: never defaulted (PP-05)
            raise ManifestFormatError(
                f"The manifest is incomplete: it has no {exc.args[0]!r}, which every version "
                f"{recorded_or_current(data)} manifest records. {RERUN}"
            ) from exc
        except (TypeError, ValueError, AttributeError) as exc:
            raise _malformed(exc) from exc


def _malformed(exc: Exception) -> ManifestFormatError:
    """Return the refusal of manifest data that cannot be read, with the fix."""
    said = str(exc).rstrip(".")
    return ManifestFormatError(f"The manifest is incomplete or malformed: {said}. {RERUN}")


def _table_digests(data: dict, version: str) -> dict[str, str | None]:
    """Return the histogram table's digests a manifest of ``version`` records.

    Versions 7 and 6: ``histogram_table_sha256`` and ``histogram_table_content_sha256``, both
    required, and no ``csv_sha256`` (ADR 0008: a manifest holding it, or missing either digest,
    is a manifest of another version). Version 7: both null when no table was written (VC1).
    Version 5: its ``csv_sha256`` (no content digest).
    """
    keys = TABLE_DIGESTS[version]
    others = {key for held in TABLE_DIGESTS.values() for key in held if key not in keys}
    stray = [key for key in others if key in data]
    if stray:
        raise ManifestFormatError(
            f"The manifest says version {version} but holds {', '.join(stray)}, which a version "
            f"{version} manifest never records: it is a manifest of another version. {RERUN}"
        )
    values = [data[key] for key in keys]  # a missing digest: KeyError, refused as incomplete
    if version == MANIFEST_VERSION and values == [None, None]:
        return dict.fromkeys(keys)
    if any(not isinstance(value, str) or len(value) != 64 for value in values):
        raise ManifestFormatError(
            f"The manifest's {', '.join(keys)} must be SHA-256 digests (64 hexadecimal "
            f"characters). {RERUN}"
        )
    if version != EARLIER_VERSION:
        return {"histogram_table_sha256": values[0], "histogram_table_content_sha256": values[1]}
    return {"histogram_table_sha256": values[0], "histogram_table_content_sha256": None}


VERSION_7_KEYS = (CONSUMER_KEY, "checks", "statistics_artifacts", "z_handling", "small_copies")
"""The keys version 7 requires and versions 6 and 5 never hold (Spec ADR 0009, ADR 0010)."""


def _version_7_fields(data: dict, version: str) -> dict[str, object]:
    """Return :data:`VERSION_7_KEYS` and ``image_qc``: read strictly, never dropped or added.

    Version 7 requires ``image_qc`` too (null without a table); an older manifest may lack it.
    """
    if version != MANIFEST_VERSION:
        stray = [key for key in VERSION_7_KEYS if key in data]
        if stray:
            raise ManifestFormatError(
                f"The manifest says version {version} but holds {', '.join(stray)}, which a "
                f"version {version} manifest never records: it is a manifest of another version. "
                f"{RERUN}"
            )
        return {IMAGE_QC_KEY: recorded_image_qc(data.get(IMAGE_QC_KEY))}
    found = {key: data[key] for key in VERSION_7_KEYS}  # missing: KeyError, incomplete
    try:
        found[CONSUMER_KEY] = recorded_consumer_check(found[CONSUMER_KEY])
    except ConsumerRecordError as exc:
        raise ManifestFormatError(
            f"The manifest's {CONSUMER_KEY} is malformed: {exc}. {RERUN}"
        ) from exc
    found["checks"] = recorded_checks(found["checks"])
    found["small_copies"] = recorded_small_copies(found["small_copies"])
    return {**found, IMAGE_QC_KEY: recorded_image_qc(data[IMAGE_QC_KEY])}


def _recorded_description(value: object) -> dict | None:
    """Return :func:`.description_record.recorded_description`, its coded refusals kept coded."""
    try:
        return recorded_description(value)
    except SectionDigestsError as exc:  # coded: a consumer's cache keys and provenance (#490)
        raise ManifestSectionDigestsError(f"{exc}. {RERUN}") from exc
    except UnitRecordError as exc:  # coded: RunInputs reads the unit identities (#491)
        raise ManifestUnitRecordError(f"{exc}. {RERUN}") from exc


def write_manifest(manifest: RunManifest, path: str | os.PathLike) -> Path:
    """Write a manifest as JSON, replacing the file only once writing succeeded.

    One with keys of another normalization is never written. The check is here and not in
    :meth:`RunManifest.to_dict`, which also compares a manifest read: an update must not make a
    run unreadable.
    """
    if misfit := normalization_misfit():
        raise ManifestFormatError(misfit)
    text = json.dumps(manifest.to_dict(), indent=2, ensure_ascii=False) + "\n"
    return write_text_atomic(path, text)


def read_manifest(path: str | os.PathLike) -> RunManifest:
    """Read a manifest written by :func:`write_manifest`.

    Raises
    ------
    ManifestFormatError
        If the file is not valid JSON or not a manifest of this version, or the path is a
        folder (read as an unreadable manifest, never a raw ``IsADirectoryError``).
    """
    return parse_manifest(manifest_bytes(path), path)


def manifest_bytes(path: str | os.PathLike) -> bytes:
    """Return the bytes of the manifest at ``path``.

    Raises
    ------
    ManifestFormatError
        If the path is no regular file: never a raw OS error, nor a wait on a named pipe (#674).
    """
    if Path(path).exists() and not Path(path).is_file():
        what = "a folder" if Path(path).is_dir() else "not a regular file"
        raise ManifestFormatError(f"{path} is not a valid manifest: it is {what}")
    return Path(path).read_bytes()


def parse_manifest(raw: bytes, path: str | os.PathLike) -> RunManifest:
    """Parse the bytes of a manifest read from ``path`` (named in a refusal).

    The bytes are decoded as strict UTF-8 without universal newlines, and a byte order mark
    is refused (JSON text has none); what is accepted, and its SHA-256, are those of the
    bytes. Only the position in a refusal is reported as before bytes were decoded by
    ``read_text``: a CR LF or lone CR counts as one newline character, so the ``char`` offset
    of a malformed manifest with CR LF line ends is the one of the same text with LF.

    Raises
    ------
    ManifestFormatError
        If the bytes are not valid JSON or not a manifest of this version.
    """
    try:
        text = raw.decode("utf-8")
        repeated: list[str] = []
        try:
            data = json.loads(text, object_pairs_hook=partial(_object, repeated))
        except json.JSONDecodeError as exc:
            raise with_universal_newlines(text, exc) from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManifestFormatError(f"{path} is not a valid manifest: {exc}") from exc
    if not isinstance(data, dict):
        raise ManifestFormatError(f"{path} is not a valid manifest.")
    if repeated and data.get("manifest_version") == MANIFEST_VERSION:  # closed (ADR 0010 VC15)
        raise ManifestFormatError(
            f"The run manifest holds the key {repeated[0]} twice in one object: the file was "
            f"changed. {RERUN}"
        )
    try:
        return RunManifest.from_dict(data)
    except ManifestVersionError as exc:  # Spec ADR 0007 A14: the readers' message, for the path
        refusal = run_folder_version(path, "run manifest", exc.found, READ_VERSIONS_TEXT)
        raise ManifestVersionError(str(refusal), exc.found) from exc


def _object(repeated: list[str], pairs: list[tuple[str, object]]) -> dict:
    """Build one JSON object, adding to ``repeated`` a key it holds twice (the last is kept)."""
    try:
        return unique_object(pairs, KeyError)
    except KeyError as exc:
        repeated.append(str(exc.args[0]))
        return dict(pairs)


def _parent(relative_path: str) -> str:
    return relative_path.rsplit("/", 1)[0] if "/" in relative_path else "."
