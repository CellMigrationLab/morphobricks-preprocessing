"""Pass 1: discover the experiment and read its headers, without pixels (contract §1, §2).

:func:`preflight` walks the folder, inspects every header, resolves each image's pixel
sizes with the output folder's ``calibration.csv`` (design v0.4 §3) and suggests an axis
mapping; :func:`sample_planes` reads the preview planes. Moved from ``run.py`` (PP-3).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import MappingProxyType
from typing import TypedDict, Unpack

from .._damaged_images import damaged_issues, damaged_paths
from ..axes import (
    AxisMapping,
    AxisReview,
    file_mapping_for,
    prefill_experiment_mapping,
)
from ..calibration import CalibrationReview, fit_to_roles, review_calibration
from ..calibration_io import load_calibration
from ..conversion_record import ConversionReview, review_conversion
from ..dataset import DatasetReport, check_dataset
from ..discovery import DiscoveryResult, default_output_folder, discover_experiment
from ..fingerprint import Fingerprint, current_fingerprint
from ..ignored_masks import (
    IGNORED_FILENAME,
    IgnoredMasks,
    IgnoredMasksError,
    read_ignored,
    unreadable_fix,
)
from ..mask_names import MASK_NAME_CODES, mask_name_issues
from ..masks import MaskFile, MaskInventory, find_masks
from ..masks.files import _folder_issues
from ..metadata import (
    MetadataReport,
    TiffMetadata,
    check_metadata,
    inspect_image,
    inspect_images,
)
from ..name_issues import non_nfc_folders_issue
from ..pixel_size_checks import PIXEL_SIZE_CODES, pixel_size_issues
from ..planes import (
    DEFAULT_MEMORY_LIMIT,
    Plane,
    PlaneReadError,
    read_sample_plane,
)
from ..projection_run import MASKS_WARNING, masks_issue, with_masks
from ..validation import ValidationIssue, error, has_errors
from ._damaged_step import without_damaged_headers
from .exclusions import exclusion_issues
from .newer_run import older_run_issues
from .output_guard import recorded_masks_of
from .recorded import normalise_relative_path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Preflight:
    """Pass 1: what was found in the experiment, before any pixel is read.

    Attributes
    ----------
    discovery
        Folder structure and labels.
    metadata
        Image headers of the images to analyse (excluded images left out).
    excluded
        Images left out, sorted: those the user excluded and the damaged ones.
    exclusion_issues
        Warnings about excluded images and damaged ones, and an error if nothing is left.
    suggested_mapping
        Axis mapping prefilled from the headers, or None if the images'
        dimensions conflict.
    dataset
        Images per condition and biological repeat, and the warnings about
        their balance.
    masks
        The masks of the images (contract §15), found from their headers, when
        masks were asked for; None otherwise.
    calibration
        Each analysed image's pixel sizes from its header and ``calibration.csv``
        (:mod:`.calibration`). Its issues, and the pixel-size checks on these sizes,
        are among the metadata's issues.
    conversion
        The conversion record of a tree of named-axis copies (design v0.4 §5), checked
        against the sources and copies; None for an ordinary experiment.
    header_fingerprints
        With ``bind_headers``: each inspected image's fingerprint, taken before and after
        its header was read, or None when the two differ (or it went missing): the
        header read is then not known to describe the file as fingerprinted. Empty
        otherwise.
    headers_reused
        The images whose header was taken from a recorded check (``recorded`` of
        :func:`preflight`) instead of being read again, sorted; empty otherwise.
    ignored
        The mask types and label images the output folder's ``ignored_masks.toml`` lists
        (:mod:`..ignored_masks`), left out of :attr:`masks`; empty without the file.
    ignored_issues
        The error ``ignored_masks_invalid`` when that file cannot be read as written.
    """

    discovery: DiscoveryResult
    metadata: MetadataReport
    excluded: tuple[str, ...] = ()
    exclusion_issues: tuple[ValidationIssue, ...] = ()
    suggested_mapping: AxisMapping | None = None
    dataset: DatasetReport = field(default_factory=DatasetReport)
    masks: MaskInventory | None = None
    calibration: CalibrationReview = field(default_factory=CalibrationReview)
    conversion: ConversionReview | None = None
    header_fingerprints: Mapping[str, Fingerprint | None] = field(default_factory=dict)
    headers_reused: tuple[str, ...] = ()
    ignored: IgnoredMasks = field(default_factory=IgnoredMasks)
    ignored_issues: tuple[ValidationIssue, ...] = ()
    _damaged: tuple[dict, ...] = ()
    """The damaged images left out, as the manifest records them (:mod:`.._damaged_images`)."""

    @property
    def _chosen_exclusions(self) -> tuple[str, ...]:
        """The images the user excluded: :attr:`excluded` without the damaged ones."""
        damaged = set(damaged_paths(self._damaged))
        return tuple(path for path in self.excluded if path not in damaged)

    @property
    def issues(self) -> tuple[ValidationIssue, ...]:
        """All issues found so far, errors first."""
        merged = [
            *self.discovery.issues,
            *self.exclusion_issues,
            *self.metadata.issues,
            *self.dataset.issues,
            *(self.masks.issues if self.masks is not None else ()),
            *(self.conversion.issues if self.conversion is not None else ()),
            *self.ignored_issues,
        ]
        return tuple(sorted(merged, key=lambda issue: not issue.is_error))

    @property
    def ok(self) -> bool:
        """True if no issue blocks processing."""
        return not has_errors(self.issues)


@dataclass(frozen=True)
class SamplePlane:
    """A plane shown in the axis preview.

    Attributes
    ----------
    relative_path
        The file the plane comes from.
    axes
        The file's axis labels; one sample is taken per arrangement of axes.
    plane
        The plane, or None if it could not be read.
    error
        Why the plane could not be read, in plain language.
    """

    relative_path: str
    axes: str
    plane: Plane | None = None
    error: str | None = None


def sample_planes(
    pre: Preflight,
    mapping: AxisMapping,
    *,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> list[SamplePlane]:
    """Read one preview plane per format and arrangement of axes, from the first image.

    Images lacking some of the mapping's axes are previewed with those axes as
    length 1, so the user can see them before confirming that this is right.
    """
    samples = []
    seen: set[tuple[str, str]] = set()
    for f in pre.metadata.files:
        if not f.readable or (f.kind, f.axes) in seen:
            continue
        seen.add((f.kind, f.axes))
        file_mapping = file_mapping_for(f, mapping)
        if file_mapping is None:
            samples.append(
                SamplePlane(f.relative_path, f.axes, error="The axis mapping does not fit it.")
            )
            continue
        try:
            plane = read_sample_plane(
                pre.discovery.root / f.relative_path, file_mapping, memory_limit=memory_limit
            )
        except PlaneReadError as exc:
            logger.debug("Cannot preview %s", f.relative_path, exc_info=True)
            samples.append(SamplePlane(f.relative_path, f.axes, error=str(exc)))
            continue
        samples.append(SamplePlane(f.relative_path, f.axes, plane))
    return samples


class FolderLevels(TypedDict, total=False):
    """How the folders are read (:func:`.discovery.discover_experiment`)."""

    folder_order: str | None


def preflight(
    experiment_root: str | os.PathLike,
    output_folder: str | os.PathLike | None = None,
    *,
    exclude: Iterable[str] = (),
    masks_folder: str | os.PathLike | None = None,
    mask_axes: Mapping[str, str] | None = None,
    bind_headers: bool = False,
    progress: Callable[[str, int, int, str], None] | None = None,
    recorded: Mapping[str, tuple[Fingerprint, TiffMetadata]] | None = None,
    **levels: Unpack[FolderLevels],
) -> Preflight:
    """Pass 1: check the folder and the image headers without reading pixels.

    Parameters
    ----------
    experiment_root
        The experiment folder.
    output_folder
        The output folder; defaults to :func:`default_output_folder`.
    exclude
        Relative paths of images to leave out (``/`` or backslash separators),
        for example damaged files.
    masks_folder
        The masks folder (contract §15): one subfolder per mask type, each
        mirroring the experiment's folders. The masks are paired with the images
        and checked from their headers. The label images of OME-Zarr images are
        always used as masks, also without a masks folder (design v0.4 §2).
    mask_axes
        The axes stated per mask type, ``{type: roles}`` (:func:`.masks.find_masks`).
    bind_headers
        Fingerprint each image before and after its header is read
        (:attr:`Preflight.header_fingerprints`), so a caller that writes from the headers
        (:func:`.conversion_plan.plan_conversion`) never mixes a header with a later file.
        Each mask is bound the same way (:attr:`.masks.MaskFile.bound`, issue #160).
    progress
        Called as ``progress(phase, done, total, path)`` while the check runs, with a phase of
        :data:`.phases.PHASES` (``folders``, ``headers``, ``masks``, ``acquisitions``): a phase
        is announced as ``(phase, 0, total, "")`` and ends with ``(phase, total, total, "")``;
        the headers phase also reports ``(phase, done, total, path)`` before each image, the
        masks phase ``("masks", done, total, mask_path)`` before each mask's header and
        ``("masks", total, total, "")`` after the last, and the
        folders phase ``("folders", 0, 1, folder)`` before each folder is listed.
        It changes nothing about the result.
    recorded
        Headers a recorded check read, ``{relative path: (fingerprint, header)}``
        (:mod:`.check_record`), already checked to be of this experiment and this code. An
        image whose fingerprint now equals the recorded one keeps its recorded header and is
        not opened (:attr:`Preflight.headers_reused`); every other image is read. Implies
        ``bind_headers``. An image recorded as damaged (:func:`._damaged_step.damaged_headers`)
        is left out the same way.
    **levels
        ``folder_order``: the order of the folders, before the experiment is described
        (:func:`.discovery.discover_experiment`).

    Returns
    -------
    Preflight
    """
    report = progress or _no_progress
    root = Path(experiment_root).resolve()
    output = default_output_folder(root) if output_folder is None else Path(output_folder)
    report("folders", 0, 1, "")
    discovery = discover_experiment(
        root, output, progress=lambda folder: report("folders", 0, 1, folder), **levels
    )
    # Every run is described: a folder label that is not NFC cannot be a source folder.
    more = (*non_nfc_folders_issue(discovery.leaves), *older_run_issues(output))
    discovery = replace(discovery, issues=(*discovery.issues, *more))
    report("folders", 1, 1, "")
    excluded = tuple(sorted({normalise_relative_path(path) for path in exclude}))
    images = [path for path in discovery.images if path not in excluded]
    bind_headers = bind_headers or recorded is not None
    inspected, bound, reused = _inspected(root, images, bind_headers, progress, recorded or {})
    left_out = exclusion_issues(discovery, excluded)
    inspected, broken = without_damaged_headers(root, inspected, bound)
    excluded = tuple(sorted({*excluded, *damaged_paths(broken)}))
    discovery = _without_excluded_masks(discovery, excluded)
    metadata, calibration = _calibrated(inspected, discovery.images, output)
    report("masks", 0, 1, "")
    ignored, ignored_issues = _ignored(output)
    masks = _masks(
        discovery,
        metadata,
        masks_folder,
        mask_axes,
        output,
        bind_headers,
        lambda done, total, path: report("masks", done, total, path),
        ignored.types,
    )
    report("masks", 1, 1, "")
    # Each part of the comparison is reported, n of N (#579: the line seemed stuck).
    total = len(ACQUISITION_PARTS)
    report("acquisitions", 0, total, ACQUISITION_PARTS[0])
    suggested = prefill_experiment_mapping(metadata)
    report("acquisitions", 1, total, ACQUISITION_PARTS[1])
    dataset = check_dataset(discovery, excluded=excluded)
    report("acquisitions", 2, total, ACQUISITION_PARTS[2])
    images = [meta.relative_path for meta in metadata.files]  # without the damaged ones
    conversion = review_conversion(
        root, discovery.images, images, [(m.image, m.path) for m in _mask_files(masks)]
    )
    result = Preflight(
        discovery=discovery,
        metadata=metadata,
        excluded=excluded,
        exclusion_issues=(*left_out, *damaged_issues(broken)),
        suggested_mapping=suggested,
        dataset=dataset,
        masks=masks,
        calibration=calibration,
        conversion=conversion,
        header_fingerprints=bound,
        headers_reused=reused,
        ignored=ignored,
        ignored_issues=ignored_issues,
        _damaged=broken,
    )
    report("acquisitions", total, total, "")
    return result


def _ignored(output: Path) -> tuple[IgnoredMasks, tuple[ValidationIssue, ...]]:
    """Return the output folder's ignored mask types, or the error of a file that is invalid."""
    try:
        return read_ignored(output), ()
    except (IgnoredMasksError, OSError) as exc:
        return IgnoredMasks(), (
            error(
                "ignored_masks_invalid",
                f"The ignored-mask list cannot be read: {exc}",
                [IGNORED_FILENAME],
                unreadable_fix(output),
            ),
        )


ACQUISITION_PARTS = (
    "the axes every header suggests",
    "the images per condition and repeat",
    "the named-axis copies and their record",
)
"""The parts of the phase ``acquisitions``, reported as n of N with their names (#579)."""


def _mask_files(masks: MaskInventory | None) -> tuple[MaskFile, ...]:
    """Return the masks found for the analysed images (none when masks were not asked for)."""
    return () if masks is None else masks.files


def _no_progress(phase: str, done: int, total: int, path: str) -> None:
    """Report nothing (the default of :func:`preflight`'s ``progress``)."""


def _alone(header: TiffMetadata) -> bool:
    """Return whether a header depends on its own file only, so that it can be reused.

    An image stored over several files does not, nor one that other files could join, nor one that
    did not open: what it needs may be there now (#733). A damaged one is kept, so that a run that
    starts again without it does not try it again.
    """
    if header._damaged:
        return True
    return header.readable and not header.stored_in and not header.read_with_others


def _inspected(
    root: Path,
    images: list[str],
    bind: bool,
    progress: Callable[[str, int, int, str], None] | None = None,
    recorded: Mapping[str, tuple[Fingerprint, TiffMetadata]] = MappingProxyType({}),
) -> tuple[MetadataReport, dict[str, Fingerprint | None], tuple[str, ...]]:
    """Inspect the headers; with ``bind``, fingerprint each image before and after.

    With ``progress``, each image is reported before its header is read (phase ``headers``).
    An image whose fingerprint equals its ``recorded`` one keeps the recorded header.
    """
    if not bind and progress is None:
        return inspect_images(root, images), {}, ()
    report = progress or _no_progress
    files, bound, reused = [], {}, []
    ordered = sorted(images)
    report("headers", 0, len(ordered), "")
    for done, rel in enumerate(ordered):
        report("headers", done, len(ordered), rel)
        before = current_fingerprint(root / rel) if bind else None
        kept = recorded.get(rel)
        if before and kept and kept[0] == before and _alone(kept[1]):
            files.append(kept[1])  # the header read at this very fingerprint
            bound[rel] = before
            reused.append(rel)
            continue
        files.append(inspect_image(root / rel, rel))
        if bind:
            after = current_fingerprint(root / rel)
            bound[rel] = before if before is not None and before == after else None
    report("headers", len(ordered), len(ordered), "")
    return (
        MetadataReport(files=tuple(files), issues=tuple(check_metadata(files))),
        bound,
        tuple(reused),
    )


def remasked(
    pre: Preflight,
    masks_folder: str | os.PathLike | None,
    mask_axes: Mapping[str, str] | None,
    output_folder: str | os.PathLike,
    progress: Callable[[int, int, str], None] | None = None,
) -> Preflight:
    """Return the preflight with its masks paired again, as :func:`preflight` pairs them.

    The notebook calls it when the user changes the masks folder or states the axes of a
    mask type, so the masks follow without checking the folder again (the answers given
    so far are kept). Only the masks' headers are read. A preflight whose headers were bound
    (``bind_headers``: :attr:`Preflight.header_fingerprints` is not empty) binds the masks
    paired again the same way (:attr:`.masks.MaskFile.bound`), so their evidence is of the
    masks as this pairing read them.

    Parameters
    ----------
    pre
        The preflight.
    masks_folder, mask_axes
        As :func:`preflight`.
    output_folder
        The output folder (it may not be inside the masks folder).
    progress
        Called as ``progress(done, total, mask_path)`` before each mask's header is read, and
        as ``progress(total, total, "")`` after the last.

    Returns
    -------
    Preflight
        With :attr:`Preflight.masks` replaced.
    """
    masks = _masks(
        pre.discovery,
        pre.metadata,
        masks_folder,
        mask_axes,
        Path(output_folder),
        bind=bool(pre.header_fingerprints),
        progress=progress,
    )
    conversion = pre.conversion
    if conversion is not None and conversion.projection is not None:  # #560
        # The projection's masks and its warning follow the masks found now; the rest of the
        # review, of the same validated record, is kept (no copy is read again).
        pairs = [(m.image, m.path) for m in _mask_files(masks)]
        projection = with_masks(conversion.projection, pairs)
        kept = [i for i in conversion.issues if i.code != MASKS_WARNING]
        issues = (*kept, *masks_issue(projection))
        conversion = replace(conversion, projection=projection, issues=issues)
    return replace(pre, masks=masks, conversion=conversion)


def _masks(
    discovery: DiscoveryResult,
    metadata: MetadataReport,
    masks_folder: str | os.PathLike | None,
    mask_axes: Mapping[str, str] | None,
    output: Path,
    bind: bool = False,
    progress: Callable[[int, int, str], None] | None = None,
    ignore: tuple[str, ...] = (),
) -> MaskInventory | None:
    """Pair the analysed images with their masks; None without masks folder or label image.

    The types in ``ignore`` (``ignored_masks.toml``) are left out before any header is read.
    """
    masks = find_masks(
        masks_folder,
        discovery,
        metadata.files,
        mask_axes=mask_axes,
        output_folder=output,
        bind=bind,
        progress=progress,
        ignore=ignore,
    )
    if masks.folder not in (None, recorded_masks_of(output)) and not masks.folder.exists():
        # Only the folder of the earlier run may be gone, its masks being in the image bank.
        gone = [i for i in masks.issues if i.code != "outlines_only_in_bank"]
        if not has_errors(gone):
            gone += _folder_issues(masks.folder, discovery.root, output)
        masks = replace(masks, issues=tuple(gone))
    if masks_folder is None and not masks.files and not masks.issues:
        return None  # no masks folder and no label images: the run has no masks
    return masks


def _calibrated(
    metadata: MetadataReport, images: tuple[str, ...], output: Path
) -> tuple[MetadataReport, CalibrationReview]:
    """Resolve the pixel sizes with ``calibration.csv``; check them instead of the headers'.

    The pixel-size checks (contract §11) run on the sizes each image is recorded with, and
    the calibration's own issues join the metadata's.
    """
    calibration, sha256, refusal = load_calibration(output)
    readable = [f for f in metadata.files if f.readable]
    review = review_calibration(readable, images, calibration, sha256=sha256, refusal=refusal)
    kept = [issue for issue in metadata.issues if issue.code not in PIXEL_SIZE_CODES]
    checked = pixel_size_issues(readable, review.sizes)
    return replace(metadata, issues=(*kept, *checked, *review.issues)), review


def recalibrated(pre: Preflight, output_folder: str | os.PathLike) -> Preflight:
    """Return the preflight with the output folder's ``calibration.csv`` read again.

    The notebook calls it after the user states a size, so the sizes, their sources and the
    calibration and pixel-size issues follow the file without checking the folder again (the
    answers given so far are kept). Nothing else is read.

    Parameters
    ----------
    pre
        The preflight, as :func:`preflight` returned it (before :func:`fit_calibration`).
    output_folder
        The output folder holding ``calibration.csv``.

    Returns
    -------
    Preflight
        With the sizes resolved again, and the calibration and pixel-size issues replaced.
    """
    earlier = pre.calibration.issues
    kept = tuple(issue for issue in pre.metadata.issues if issue not in earlier)
    metadata, calibration = _calibrated(
        replace(pre.metadata, issues=kept), pre.discovery.images, Path(output_folder)
    )
    return replace(pre, metadata=metadata, calibration=calibration)


def fit_calibration(
    pre: Preflight, review: AxisReview
) -> tuple[Preflight, tuple[ValidationIssue, ...]]:
    """Record a Z or T size only for the images that have that role (design v0.4 §3).

    Parameters
    ----------
    pre
        The preflight, its sizes resolved from the headers and ``calibration.csv``.
    review
        The axis review of the roles the images are read with.

    Returns
    -------
    tuple
        The preflight with those sizes removed and ``calibration_axis_absent`` among its
        issues, and the new issues alone (:func:`.calibration.fit_to_roles`).
    """
    roles = {path: mapping.roles for path, mapping in review.file_mappings.items()}
    fitted, issues = fit_to_roles(pre.calibration, roles)
    metadata = replace(pre.metadata, issues=(*pre.metadata.issues, *issues))
    return replace(pre, metadata=metadata, calibration=fitted), issues


def calibration_now(
    pre: Preflight, output_folder: str | os.PathLike, review: AxisReview
) -> Preflight:
    """Return the preflight with ``calibration.csv`` as it is now, fitted to the same roles.

    For the pinned re-check of a consumer just before publication (Spec ADR 0009 P115): a file
    edited after the check must not be published under it.
    """
    return fit_calibration(recalibrated(pre, output_folder), review)[0]


def _without_excluded_masks(
    discovery: DiscoveryResult, excluded: tuple[str, ...]
) -> DiscoveryResult:
    """Screen the mask names again, leaving out excluded images: excluding one clears it."""
    if not excluded:
        return discovery
    kept = [issue for issue in discovery.issues if issue.code not in MASK_NAME_CODES]
    names = mask_name_issues(discovery.leaves, excluded=excluded)
    return replace(discovery, issues=(*kept, *names))
