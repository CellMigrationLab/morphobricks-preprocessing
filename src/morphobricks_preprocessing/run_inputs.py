"""What a clean preprocessing run gives the other bricks: :class:`RunInputs` (design v0.4 §6).

A brick that works on files reads them only through a clean run: the images, their axis
roles, pixel sizes, masks, histograms and each unit's declared image type
(``Fov.image_type``), all as the run recorded them. Nothing is parsed from names, guessed or
transposed, and no file is read once it changed:

- :meth:`RunInputs.open` refuses an output folder without a published description
  (``A_DESCRIPTION_REQUIRED``), a manifest of an older version (run preprocessing again), a table,
  design or ``calibration.csv`` whose SHA-256 is not the manifest's (also a
  ``calibration.csv`` added since the run), a conversion record changed or gone since a
  run on named-axis copies (``conversion_record_sha256``) or one of its copies changed since
  it was written (the copies' SHA-256, read whole once at open), an image or mask changed or gone
  since the run, a mask recorded without axes (a v0.4.0rc1 run of a mask whose header puts X before
  Y), and an image or mask in the experiment the run neither recorded nor excluded
  (:class:`UnrecordedFilesError`, from :func:`.unrecorded.unrecorded_files`: folders are
  listed, no pixel is read). OME-Zarr label images are never skipped: a run holding
  OME-Zarr images is refused without the ``zarr`` extra, and so is a recorded image whose
  ``labels`` group cannot be read;
- every read checks the file's fingerprint again (:class:`.fingerprint.Fingerprint`); for a
  run that verified content (``verify_content``), :meth:`RunInputs.open` also checks every
  image's content SHA-256 once (:func:`.source_content.content_changed`), and refuses one
  whose content changed even with its fingerprint kept (``open(..., verify_content=)`` turns
  this on or off); an image only touched is refused with reason ``touched`` (1 Dec 2026);
- masks are read by the recorded pairing only, with preprocessing's reader and its label
  check (:func:`.masks.check_labels`); a run that recorded a 2-D mask shared by every
  plane (``shared: true``, v0.4.0 release candidates) is refused.

A :class:`RunInputs` is picklable: it holds paths and the records read when it opened (its
snapshot of the table), and opens files only to read them.

The derived ``experiment_design.csv`` is an output only (Spec ADR 0002 AR11 (3)): its SHA-256
is checked at open with the other outputs, but it is not read back. A brick takes the repeat
groups from the published description (``Fov.repeat_group``, :meth:`RunInputs.resolve_request`);
``RunInputs.design()`` was removed in v0.5.1 (SWEEP-PP).
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.table_format import OUTPUT_FILENAME

from .calibration import CALIBRATION_FILENAME
from .description import Description
from .design import DESIGN_FILENAME
from .fingerprint import Fingerprint
from .folder_rules import masks_folder_issues
from .ignored_masks import IGNORED_FILENAME, ignored_sha256
from .links import LinkRefusedError
from .manifest import (
    MANIFEST_FILENAME,
    READ_VERSIONS_TEXT,
    FileEntry,
    ManifestVersionError,
    RunManifest,
    parse_manifest,
)
from .mask_conversion import ConversionInputs
from .mask_record import shared_mask_text
from .masks import FOLDER
from .open_checks import RELATIVE, Checking, counted, quiet
from .plane_channels import read_xyc_plane
from .planes import DEFAULT_MEMORY_LIMIT
from .recorded_sizes import RecordedSize
from .required_description import FIX, is_published, required_message
from .run.generation import published_path, read_stable
from .run_folder_errors import (
    RunFolderError,
    run_folder_busy,
    run_folder_layout,
    run_folder_not_a_run,
    run_folder_stale,
    run_folder_version,
    unrecorded_message,
)
from .run_inputs_checks import (
    check_calibration,
    check_conversion,
    check_image_qc,
    check_sha,
    check_table_version,
    read_records,
    recorded_extent,
    refuse_moved,
    refuse_stale_images,
    refuse_volumes,
    verifying,
)
from .run_inputs_consumer import ConsumerInputs
from .run_inputs_error import DescriptionRequiredError, ZarrNotInstalledError
from .run_inputs_error import RunInputsError as RunInputsError  # re-exported (moved)
from .run_inputs_groups import GroupInputs
from .run_inputs_image import LazyImage as LazyImage  # re-exported (moved)
from .run_inputs_mask import MaskInputs, given_masks_root
from .run_inputs_projection import ProjectionInputs
from .run_inputs_resolve import ResolvingInputs
from .run_inputs_semantic import (
    SemanticInputs,
    check_channel_coverage,
    check_description,
    check_recorded_checks,
    check_section_digests,
    with_identity,
)
from .run_inputs_stopped import stopped_run_refusal
from .run_inputs_text import _ZARR_MISSING, _labels_unreadable_text, _without_axes_text
from .run_inputs_tissue import TissueMaskInputs
from .run_inputs_window import WindowInputs, _check_planes, _coordinate, _mapping
from .source_content import ContentMemo, content_changed
from .unrecorded import UnrecordedFiles, unrecorded_files
from .zarr_input import NgffError, ZarrUnavailableError


class UnrecordedFilesError(RunFolderError):
    """``RUN_FOLDER_UNRECORDED``: images or masks the run neither recorded nor excluded.

    A brick never discovers files itself and never leaves them out without a word: run
    preprocessing again on the experiment as it is, or exclude the images. The text is
    :func:`.run_folder_errors.run_folder_unrecorded`'s (Spec ADR 0007).

    Attributes
    ----------
    files
        The unrecorded images and masks (:class:`.unrecorded.UnrecordedFiles`).
    paths
        The images, then the masks, each sorted.
    """

    def __init__(self, files: UnrecordedFiles) -> None:
        paths = (*sorted(files.images), *sorted(files.masks))
        super().__init__("RUN_FOLDER_UNRECORDED", unrecorded_message(paths), paths)
        self.files = files

    def __reduce__(self) -> tuple:
        """Pickle with the files, so a worker process can raise it to its parent."""
        return (type(self), (self.files,))


@dataclass(frozen=True)
class Fov:
    """One position (field of view) of a clean run, as the manifest and the table record it.

    Attributes
    ----------
    key
        ``(condition, biological_repeat, technical_repeat, position_id)``
        (:data:`.discovery.FOV_KEY`).
    relative_path
        The image, relative to the experiment root.
    plane_ids
        The ``plane_id`` of each of its rows in the table, in table order.
    axes, roles
        The image's axes and the role of each (``None`` for a length-1 axis without one).
    axes_from
        ``"header"`` or ``"confirmed"`` (a plain stack whose roles the user confirmed).
    channel_names
        The channel names from the metadata; empty when not given.
    dtype
        The experiment's pixel type.
    significant_bits
        Significant bits from the metadata, or None.
    z_count, t_count, c_count
        Depth slices, time points and channels, as the manifest records them.
    repeat_group, condition_id, technical_repeat_id
        The canonical repeat, condition and technical repeat IDs of the position, added
        beside the unchanged ``key`` (experiment-v1 §3.4), from the run's published
        description. None only in a ``Fov`` built by hand.
    channel_ids
        The canonical channel ID of each C index, in order (None only in a ``Fov`` built by
        hand).
    image_type
        The unit's declared image type, ``"rgb"`` or ``"channels"`` (an ordinary channel
        image), from the published description only (experiment-v1 §4.4b): never read from a
        header. Each position carries its own unit's type; there is no run-wide value. None
        only in a ``Fov`` built by hand.
    """

    key: tuple[str, str, str, str]
    relative_path: str
    plane_ids: tuple[str, ...]
    axes: str
    roles: tuple[str | None, ...]
    axes_from: str
    channel_names: tuple[str | None, ...]
    dtype: str
    significant_bits: int | None
    z_count: int
    t_count: int
    c_count: int
    repeat_group: str | None = None
    condition_id: str | None = None
    technical_repeat_id: str | None = None
    channel_ids: tuple[str, ...] | None = None
    image_type: str | None = None


@dataclass(frozen=True)
class RunInputs(
    SemanticInputs,
    ConsumerInputs,
    GroupInputs,
    ProjectionInputs,
    ResolvingInputs,
    WindowInputs,
    MaskInputs,
    ConversionInputs,
    TissueMaskInputs,
):
    """The inputs of a clean preprocessing run, read as the run recorded them.

    Use :meth:`open`; the attributes are the snapshot taken then.

    Attributes
    ----------
    output_folder
        The run's output folder.
    experiment_root
        Where the images are read from.
    masks_root
        Where the masks folder's masks are read from, or None.
    manifest
        The run manifest.
    records
        The table's rows, as read when opened.
    manifest_sha256
        The SHA-256 of the exact ``run_manifest.json`` bytes ``manifest`` was parsed from, taken
        when opened (never the file's later): a brick names the run it read by it and refuses a
        run published again since (review ar, B2). None only in a ``RunInputs`` built by hand.
    """

    output_folder: Path
    experiment_root: Path
    masks_root: Path | None
    manifest: RunManifest
    records: tuple[PlaneRecord, ...]
    manifest_sha256: str | None = field(default=None, compare=False)

    @classmethod
    def open(
        cls,
        output_folder: str | os.PathLike,
        experiment_root: str | os.PathLike | None = None,
        masks_root: str | os.PathLike | None = None,
        *,
        verify_content: bool | None = None,
    ) -> RunInputs:
        """Open a clean run, checking its table, design and images against its manifest.

        Parameters
        ----------
        output_folder
            The run's output folder (``run_manifest.json``, ``plane_histograms.parquet``).
        experiment_root
            Where the experiment is now; by default where the run read it.
        masks_root
            Where the masks folder is now; by default where the run read it. A folder given
            must exist and be listable, else ``MasksFolderNotFoundError`` or
            ``MasksFolderUnreadableError`` (#487), before any image or mask is checked.
        verify_content
            Compare each image's content SHA-256 with the run's: None (default) as the run
            recorded, False never, True always (:func:`.run_inputs_checks.verifying`); the
            stale reasons: :func:`.run_inputs_checks.refuse_stale_images`.

        Raises
        ------
        RunInputsError
            For a run before v0.4.0, an experiment, named-axis copies or an output folder
            inside the masks folder or a masks folder inside the experiment
            (:mod:`.folder_rules`), a table, design, calibration or conversion record (of a
            run on named-axis copies) changed or gone since the run, a named-axis copy whose
            SHA-256 is not its record's (or a record of another version than 3),
            an image or mask changed or gone, a mask recorded without axes, OME-Zarr images
            without the ``zarr`` extra (``morphobricks-preprocessing[zarr]``), or an OME-Zarr
            image whose ``labels`` group cannot be read.
        UnrecordedFilesError
            For images or masks in the experiment that the run neither recorded nor
            excluded (added since the run): it names them.
        RunStoppedError
            ``RUN_FOLDER_STOPPED``: the folder holds no manifest because preprocessing stopped
            the run; ``issues`` holds that run's error issues exactly as its report records
            them (issue #322). Raised before any image or mask is read.
        RunReportUnreadableError
            ``RUN_FOLDER_REPORT_UNREADABLE``: the folder holds no manifest and its report
            cannot be read; it names the file (another version: ``RUN_FOLDER_VERSION``).
        """
        return open_checked(
            output_folder, experiment_root, masks_root, verify_content=verify_content
        )

    @classmethod
    def _read(
        cls,
        output: Path,
        experiment_root: str | os.PathLike | None,
        masks_root: str | os.PathLike | None,
        reader: Callable[[Path, RunManifest], tuple[PlaneRecord, ...]] = read_records,
    ) -> RunInputs:
        """Read the manifest and the files it names, checking their SHA-256 (the table last)."""
        manifest, digest = _manifest(output)
        refuse_volumes(manifest)  # recorded, not handed to a brick yet (Spec ADR 0010)
        check_table_version(output, manifest)  # a version 5 run: refused with the fix
        table = published_path(output, OUTPUT_FILENAME, manifest.histogram_table_sha256)
        check_sha(table, manifest.histogram_table_sha256)
        if manifest.experiment_design_sha256 is not None:
            design = published_path(output, DESIGN_FILENAME, manifest.experiment_design_sha256)
            check_sha(design, manifest.experiment_design_sha256)
        check_calibration(output / CALIBRATION_FILENAME, manifest.calibration_sha256)
        # The list of skipped mask types, as the run read it (changed, added or removed: stale).
        check_calibration(output / IGNORED_FILENAME, ignored_sha256(manifest))
        description = check_description(output, manifest)  # A_DRAFT_REFUSED, or changed
        check_section_digests(manifest, description)  # the digests a consumer keys on (#490)
        check_channel_coverage(manifest, description)  # recorded as the description's (#490)
        check_recorded_checks(manifest, description)  # derived from the entries (ADR 0010 VC5)
        root = Path(experiment_root or manifest.experiment_root).resolve()
        check_conversion(root, manifest)
        # A masks folder given is used as given, never replaced by the recorded one (#487).
        masks = (
            (manifest.masks or {}).get("folder")
            if masks_root is None
            else given_masks_root(masks_root)
        )
        refused = [] if masks is None else masks_folder_issues(masks, root, output)
        if refused:
            # A run recorded before these folder rules (audit B1) is refused as a new one is.
            raise run_folder_layout(refused[0].message, refused[0].paths)
        return cls(
            output_folder=output,
            experiment_root=root,
            masks_root=None if masks is None else Path(masks).resolve(),
            manifest=manifest,
            records=reader(table, manifest),
            manifest_sha256=digest,
        )

    def fovs(self) -> tuple[Fov, ...]:
        """Return every position of the run, sorted by image path."""
        rows: dict[str, list[PlaneRecord]] = {}
        for record in self.records:
            rows.setdefault(record.source_relative_path, []).append(record)
        described = self.description()
        return tuple(
            _fov(e, rows.get(e.relative_path, []), self.manifest, described) for e in self.files
        )

    @property
    def files(self) -> tuple[FileEntry, ...]:
        """The manifest entry of every image, sorted by path."""
        return tuple(sorted(self.manifest.files, key=lambda e: e.relative_path))

    def pixel_sizes(self, fov: Fov | str) -> dict[str, RecordedSize]:
        """Return the recorded size of one step along X, Y, Z and T, by role.

        Each has its value, unit and source: ``"header"`` (the image's metadata),
        ``"stated"`` (``calibration.csv``) or ``"pixels"`` (stated as deliberately
        uncalibrated, no value). A size nothing gives has no value and the source ``"unknown"``;
        ``reason`` is ``"W_AXIS_UNCALIBRATED"`` for an X or Y without a length (Spec ADR 0010
        VC4). A version 6 run is given as written: None for both. Nothing is guessed.
        """
        return self._entry(fov).sizes_by_role()

    def read_plane(
        self, fov: Fov | str, z: int = 0, t: int = 0, *, memory_limit: int = DEFAULT_MEMORY_LIMIT
    ) -> np.ndarray:
        """Read one plane, every channel, as a ``(C, Y, X)`` array of the stored values.

        Raises
        ------
        TypeError
            If ``z`` or ``t`` is not a whole number (a ``plane_id`` is not a coordinate).
        RunInputsError
            If the image changed since the run.
        IndexError
            If ``z`` or ``t`` is outside the image.
        PlaneMemoryError
            If reading the plane whole, every channel, needs more working memory than
            ``memory_limit``: the decoded page, its encoded bytes and the ``(C, Y, X)``
            result (for OME-Zarr, also the plane zarr returns). Nothing is decoded then.
        """
        z, t = (_coordinate(v, k, "read_plane(fov, z, t)") for k, v in (("z", z), ("t", t)))
        entry = self._checked(fov)
        _check_planes(entry.relative_path, self._fov(entry), z, t)
        mapping = _mapping(entry)
        path = self.experiment_root / entry.relative_path
        coordinates = {}
        for role, index in (("Z", z), ("T", t)):
            if mapping.index_of(role) is None:
                if index != 0:
                    raise IndexError(f"{entry.relative_path} has no {role} {index}")
                continue
            coordinates[role.lower()] = index
        has_c = mapping.index_of("C") is not None
        channels = self._fov(entry).c_count if has_c else 1
        # One (C, Y, X) array filled from each page decoded once, its whole memory checked
        # before any pixel is read (issue #344).
        return read_xyc_plane(
            path, mapping, channel_count=channels, memory_limit=memory_limit, **coordinates
        )

    def read_image(self, fov: Fov | str) -> LazyImage:
        """Return the image as a lazy ``(T, Z, C, Y, X)`` array: planes are read when indexed."""
        entry = self._checked(fov)
        first = self.read_plane(fov)
        found = self._fov(entry)
        shape = (found.t_count, found.z_count, *first.shape)
        return LazyImage(self, entry.relative_path, shape, first.dtype)

    def histograms(self) -> tuple[PlaneRecord, ...]:
        """Return the table's rows, as read when the run was opened."""
        return self.records

    def _check_files(
        self, checking: Checking = quiet, memo: ContentMemo | None = None, verify: object = None
    ) -> None:
        """Refuse changed or gone files, masks without axes or shared, unrecorded files."""
        verify = verifying(self.manifest, self.output_folder, verify)
        images = counted(checking, "images", self.manifest.files, RELATIVE)
        changed = [e for e in images if not self._unchanged(e)]
        if changed:
            refuse_moved(self.experiment_root, [e.relative_path for e in self.files], "images")
            refuse_stale_images(changed, self.experiment_root, memo, verify)
        if verify:
            entries = counted(checking, "contents", self.manifest.files, RELATIVE)
            changed = content_changed(entries, self.experiment_root, memo)
            if changed:
                raise run_folder_stale(sorted(changed), "content")
        recorded = (self.manifest.masks or {}).get("files", ())
        masks = counted(checking, "masks", recorded, lambda m: m["path"])
        changed = [m["path"] for m in masks if not self._mask_unchanged(m)]
        if changed:
            in_folder = [m["path"] for m in recorded if m["source"] == FOLDER]
            if self.masks_root is not None and len(in_folder) == len(recorded):
                refuse_moved(self.masks_root, in_folder, "masks")
            raise run_folder_stale(sorted(changed), "fingerprint")
        without_axes = [m["path"] for m in recorded if not m.get("axes") or not m.get("roles")]
        if without_axes:
            raise RunInputsError(_without_axes_text(without_axes))
        shared = shared_mask_text(recorded)
        if shared:
            raise RunInputsError(shared)
        checking("unrecorded", 0, 0, "")
        try:
            unrecorded = unrecorded_files(
                self.manifest, self.experiment_root, self.masks_root, self.output_folder
            )
        except ZarrUnavailableError as exc:
            raise ZarrNotInstalledError(_ZARR_MISSING) from exc
        except NgffError as exc:
            raise RunInputsError(_labels_unreadable_text(exc)) from exc
        except LinkRefusedError as exc:  # the link rules of the folders walked (#81)
            raise run_folder_layout(f"The run cannot be checked:\n{exc}") from exc
        if unrecorded:
            raise UnrecordedFilesError(unrecorded)

    def _fov(self, entry: FileEntry) -> Fov:
        """Describe one position from its entry and its rows of the snapshot."""
        rows = [r for r in self.records if r.source_relative_path == entry.relative_path]
        return _fov(entry, rows, self.manifest)

    def _entry(self, fov: Fov | str) -> FileEntry:
        """Return the manifest entry of a position, given as a :class:`Fov` or its image path."""
        relative = fov.relative_path if isinstance(fov, Fov) else str(fov)
        entry = self.manifest.file(relative)
        if entry is None:
            raise RunInputsError(f"{relative} is not an image of this run.")
        return entry

    def _checked(self, fov: Fov | str) -> FileEntry:
        """Return a position's entry after checking its image is unchanged since the run."""
        entry = self._entry(fov)
        if not self._unchanged(entry):
            raise run_folder_stale([entry.relative_path], "fingerprint", at_read=True)
        return entry

    def _unchanged(self, entry: FileEntry) -> bool:
        """Return True when an image's fingerprint is the one the run recorded."""
        try:
            now = Fingerprint.of(self.experiment_root / entry.relative_path)
        except FileNotFoundError:
            return False
        return now == Fingerprint.recorded(entry)

    def _mask_unchanged(self, recorded: Mapping) -> bool:
        """Return True when a mask's fingerprint is the one the run recorded."""
        return mask_unchanged(recorded, self.experiment_root, self.masks_root)


def mask_unchanged(recorded: Mapping, experiment_root: Path, masks_root: Path | None) -> bool:
    """Return True when a recorded mask still has the fingerprint the run recorded.

    A masks-folder file is found under ``masks_root``; an embedded label or a suffix mask under
    ``experiment_root``, with its own fingerprint (not its image's).
    """
    if recorded["source"] == FOLDER:
        if masks_root is None:
            return False
        where = masks_root / recorded["path"]
    else:
        where = experiment_root / recorded["path"]
    try:
        return Fingerprint.of(where) == Fingerprint.recorded(recorded)
    except FileNotFoundError:
        return False


def open_checked(
    output_folder: str | os.PathLike,
    experiment_root: str | os.PathLike | None = None,
    masks_root: str | os.PathLike | None = None,
    *,
    checking: Checking = quiet,
    memo: ContentMemo | None = None,
    verify_content: bool | None = None,
) -> RunInputs:
    """Open a run as :meth:`RunInputs.open` does, with ``checking`` and ``memo`` (one press)."""
    output = Path(output_folder).resolve()
    if not output.is_dir():  # nothing to read: not a run folder (Spec ADR 0007)
        raise run_folder_not_a_run(output)
    checking("run", 0, 0, "")
    # One generation of the outputs (contract §9): read again if a run published meanwhile.
    inputs = read_stable(
        output, lambda: check_image_qc(RunInputs._read(output, experiment_root, masks_root))
    )
    if inputs is None:
        raise run_folder_busy(output)
    inputs._check_files(checking, memo, verify_content)
    return inputs


def _manifest(output: Path) -> tuple[RunManifest, str]:
    """Read an output folder's manifest and the SHA-256 of the bytes it was parsed from.

    An older version is refused (re-run preprocessing). The bytes are read once: the SHA-256
    and the manifest are of the same file whatever is published meanwhile.

    Raises
    ------
    DescriptionRequiredError
        ``A_DESCRIPTION_REQUIRED``: the output folder holds no published description.
    RunStoppedError
        ``RUN_FOLDER_STOPPED``: there is no manifest because preprocessing stopped the run
        (issue #322); it carries that run's error issues.
    RunReportUnreadableError
        ``RUN_FOLDER_REPORT_UNREADABLE``: there is no manifest, and the report cannot be read.
    RunFolderError
        ``RUN_FOLDER_NOT_A_RUN`` when there is no folder, or no manifest and no report of a
        stopped run; ``RUN_FOLDER_VERSION`` for a manifest of another version.
    ManifestFormatError
        When the manifest cannot be read.
    """
    path = output / MANIFEST_FILENAME
    if not output.is_dir():
        raise run_folder_not_a_run(output)
    if not path.exists():
        stopped = stopped_run_refusal(output)  # the one reader of the report (issue #322)
        if stopped is not None:
            raise stopped
        raise run_folder_not_a_run(output)
    if not is_published(output):
        raise DescriptionRequiredError(f"{required_message(output)} {FIX}")
    raw = path.read_bytes()
    try:
        return parse_manifest(raw, path), hashlib.sha256(raw).hexdigest()
    except ManifestVersionError as exc:
        raise run_folder_version(path, "run manifest", exc.found, READ_VERSIONS_TEXT) from exc


def _fov(
    entry: FileEntry,
    rows: list[PlaneRecord],
    manifest: RunManifest,
    description: Description | None = None,
) -> Fov:
    """Describe one position from its manifest entry and its table rows.

    The rows give ``plane_ids`` only, never a size. With the published ``description`` the
    canonical identity is added beside the key; the unit's channels must be the image's.
    """
    if entry.position_id is None:  # never an empty name in the key (round-2 audit A-m5)
        raise RunInputsError(f"The run records no position_id for {entry.relative_path}.")
    fov = Fov(
        key=(*entry.labels, entry.position_id),
        relative_path=entry.relative_path,
        plane_ids=tuple(r.plane_id for r in rows),
        axes=entry.axes,
        roles=tuple(entry.roles or ()),
        axes_from=entry.axes_from or "",
        channel_names=entry.channel_names,
        dtype=manifest.dtype,
        significant_bits=entry.significant_bits,
        **recorded_extent(entry),
    )
    # Without one, only the shape (internal reads); fovs() always gives the identity.
    return fov if description is None else with_identity(fov, entry, description)
