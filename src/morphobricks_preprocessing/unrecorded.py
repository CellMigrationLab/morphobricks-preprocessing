"""Images and masks in the experiment that a run did not record (design v0.4 §6, PP-8b).

A brick reads files only through a clean run (:class:`.run_inputs.RunInputs`) and never
discovers them itself, so an image added after the run would be left out without a word.
:func:`unrecorded_files` lists them with preprocessing's own rules, without reading a pixel:

- images: what :func:`.discovery.discover_experiment` would analyse, less the images the run
  recorded and those it excluded. Files discovery ignores or refuses (non-image files,
  system files, images outside a leaf folder or too deep) are not listed: a run would not
  analyse them either;
- masks: the masks folder's files paired with a recorded image as
  :func:`.masks.find_masks` pairs them (masks of excluded images and files that pair with
  no image are left out, as the run leaves them out), and the label images of the recorded
  OME-Zarr images, less the masks the run recorded and the outputs of the mask conversion
  helpers of a mask type the run did not record (each with its published line of
  ``mask_lineage.jsonl``, Spec ADR 0005 BM12: a new mask no description of this run declares,
  read only after the run is made again), and the mask types the run skipped
  (``ignored_masks.toml``, recorded in the manifest). Label images are never skipped: without
  the ``zarr`` extra, or with a ``labels`` group that cannot be read, the check raises
  instead of passing (owner, 2 November 2026);
- links: a link that leads back to a folder holding it, or is a second path to a file, is
  never passed over: the check raises :class:`.links.LinkRefusedError` (issue #81), as the
  run refuses it. A link leaving the folder is followed as the run follows it (PP2) when the run's
  report records it; one added since the run is refused (jf-B2); a folder of the masks folder
  that cannot be listed raises
  :class:`.run_inputs_error.MasksFolderUnreadableError`
  (``masks_folder_unreadable``), never read as one without masks, unless it is inside the
  type folder of a mask type the run skipped (#763 item 2); a recorded masks folder that is
  no longer a folder (removed, replaced by a file or a broken link) raises
  :class:`.run_inputs_error.MasksFolderNotFoundError` (``masks_folder_not_found``), never read
  as one without masks (ChatGPT ix S1); a folder of the experiment that cannot be listed
  raises :class:`.run_inputs_error.ExperimentFolderUnreadableError` (``unreadable_folder``,
  the run's own error), never read as one without new images (#763 item 4).
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from .discovery import DiscoveryResult, discover_experiment
from .fingerprint import Fingerprint, current_fingerprint
from .ignored_masks import ignored_types
from .links import mount_issues, refuse_links
from .manifest import RunManifest
from .mask_lineage import conversion_outputs
from .masks import FOLDER, OME_ZARR, MaskFile
from .masks.copied import copied_from, counted_once
from .masks.files import _folder_masks
from .run_inputs_error import (
    ExperimentFolderUnreadableError,
    MasksFolderNotFoundError,
    MasksFolderUnreadableError,
)
from .validation import ValidationIssue
from .zarr_input import NgffError, is_zarr_name, ngff_label_names


@dataclass(frozen=True)
class UnrecordedFiles:
    """Files of the experiment that a run neither recorded nor excluded.

    Attributes
    ----------
    images
        Images, relative to the experiment root, sorted.
    masks
        Masks: masks-folder files relative to the masks folder, label images as
        ``<image>/labels/<name>``, sorted.
    """

    images: tuple[str, ...] = ()
    masks: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        """Return True when any file is unrecorded."""
        return bool(self.images or self.masks)


def unrecorded_files(
    manifest: RunManifest,
    experiment_root: Path,
    masks_root: Path | None,
    output_folder: Path | None = None,
    followed: frozenset[tuple[str, str]] = frozenset(),
) -> UnrecordedFiles:
    """List the images and masks a run did not record and did not exclude.

    Folders are listed and OME-Zarr metadata read; no pixel and no TIFF header is read.

    Parameters
    ----------
    manifest
        The run's manifest.
    experiment_root
        Where the experiment is now.
    masks_root
        Where the masks folder is now, or None (only label images are then checked).
    output_folder
        The run's output folder, never scanned as part of the experiment.
    followed
        The links leaving the folders the run followed, ``(code, path line)``
        (:func:`.run_inputs_stopped.followed_links`); any other is refused, as added since the
        run (jf-B2).

    Returns
    -------
    UnrecordedFiles
        What the run did not record; empty (false) when it recorded everything.

    Raises
    ------
    ZarrUnavailableError
        When the run recorded OME-Zarr images and the ``zarr`` extra is not installed:
        their label images cannot be listed, and are never skipped.
    NgffError
        When the ``labels`` group of a recorded OME-Zarr image cannot be read (the message
        names the image).
    LinkRefusedError
        When the experiment or masks folder holds a link the run refuses (the message names
        each link).
    MasksFolderUnreadableError
        When a folder of the masks folder cannot be listed (``masks_folder_unreadable``): the
        masks in it would be missed (the message names each such folder).
    """
    recorded = {entry.relative_path for entry in manifest.files}
    discovery = discover_experiment(experiment_root, output_folder)
    refuse_links(discovery.issues, recorded=followed)
    refuse_unreadable(discovery.issues)
    images = set(discovery.images) - recorded - set(manifest.settings.exclude)
    # A damaged image the run named and left out; once the file changes, it is a new image.
    for entry in manifest.damaged_images:
        now = current_fingerprint(experiment_root / entry["relative_path"])
        if now == Fingerprint.recorded(entry):
            images.discard(entry["relative_path"])
    files = (manifest.masks or {}).get("files", ())
    recorded_masks = {m["path"] for m in files}
    from_files = {(m["image"], m["type"]) for m in files if m["source"] == FOLDER}
    ignored = ignored_types(manifest)  # skipped by the run as ignored_masks.toml lists them
    # A later run may have copied a file this run read into the image bank: no new mask.
    labels = [
        m
        for m in _label_files(experiment_root, recorded, ignored)
        if (m.image, m.mask_type) not in from_files or not copied_from(experiment_root / m.path)
    ]
    found = _folder_files(masks_root, discovery, recorded, ignored, followed, labels)
    masks = {m.path for m in counted_once([*labels, *found], masks_root, experiment_root)}
    types = {str(t).casefold() for t in (manifest.masks or {}).get("types", ())}
    masks -= conversion_outputs(masks_root, masks, types)
    return UnrecordedFiles(tuple(sorted(images)), tuple(sorted(masks - recorded_masks)))


def _folder_files(
    masks_root: Path | None,
    discovery: DiscoveryResult,
    recorded: Collection[str],
    ignored: Collection[str] = (),
    followed: frozenset[tuple[str, str]] = frozenset(),
    labels: Collection[MaskFile] = (),
) -> list[MaskFile]:
    """Return the masks-folder files that pair with a recorded image, by the run's rules.

    No masks folder (None) has no files; a masks folder that is not a folder (any more) is
    refused, never read as one without masks (ChatGPT ix S1). With masks copied into an image bank
    (among ``labels``) it may be gone: they are all there.
    """
    if masks_root is None:
        return []
    copied = any(copied_from(discovery.root / m.path) is not None for m in labels)
    if copied and not masks_root.exists():
        return []
    if not masks_root.is_dir():
        raise MasksFolderNotFoundError(
            f"masks_folder_not_found: the masks folder {masks_root} is not a folder any more "
            "(removed, moved, replaced by a file, or a link to nothing), so masks added to it "
            "since the run could not be checked. Put the masks folder back, or give "
            "masks_root= the folder that now holds the masks."
        )
    found, issues = _folder_masks(masks_root, discovery, recorded, ignore=ignored)
    refuse_links(issues, recorded=followed)
    refuse_unreadable(issues)
    return [m for m in found if m.source == FOLDER and m.mask_type not in ignored]


def listed_masks(masks_root: Path, discovery: DiscoveryResult, images: Collection[str]) -> list:
    """Return the masks-folder files paired with ``images``, refusing a folder not listed.

    For the conversion helpers' check of an output type's folder (#763 item 1): a folder of
    the experiment or masks folder that cannot be listed could hold another tool's masks of
    the type, so it raises (:func:`refuse_unreadable`), never read as one without them. A
    link the run refuses raises too (:func:`refuse_links`, as the other two listings do), and
    so does a link leaving the masks folder or a mount point in it: it could lead conversion,
    which writes there, out of the masks folder (jf-B2).
    """
    found, issues = _folder_masks(masks_root, discovery, images)
    refuse_links(discovery.issues)
    refuse_links([*issues, *mount_issues(masks_root)], followed=True)
    refuse_unreadable([*discovery.issues, *issues])
    return found


def refuse_unreadable(issues: Collection[ValidationIssue]) -> None:
    """Raise for a folder of the experiment or masks folder that could not be listed.

    The files in it would be missed: never a folder without new images or masks.

    Raises
    ------
    MasksFolderUnreadableError
        For ``masks_folder_unreadable`` (the message names each folder).
    ExperimentFolderUnreadableError
        For the experiment walk's ``unreadable_folder`` (the message names each folder).
    """
    errors = {
        "masks_folder_unreadable": MasksFolderUnreadableError,
        "unreadable_folder": ExperimentFolderUnreadableError,
    }
    for issue in issues:
        if issue.code in errors:
            listed = "".join(f"\n  - {path}" for path in issue.paths)
            raise errors[issue.code](f"{issue.code}: {issue.message}{listed}\n{issue.action}")


def _label_files(
    experiment_root: Path, recorded: Collection[str], ignored: Collection[str] = ()
) -> list[MaskFile]:
    """Return the label images of the recorded OME-Zarr images, as masks.

    Without the ``zarr`` extra, :class:`.zarr_input.ZarrUnavailableError` is raised, and an
    unreadable ``labels`` group is an :class:`.zarr_input.NgffError` naming its image:
    neither is skipped, or a label image added since the run would pass unseen.
    """
    files = []
    for image in sorted(recorded):
        if not is_zarr_name(image):
            continue
        try:
            names = ngff_label_names(experiment_root / image)
        except NgffError as exc:
            raise NgffError(f"the label images of {image} cannot be read: {exc}") from exc
        kept = (name for name in names if name not in ignored)
        files += [MaskFile(image, name, f"{image}/labels/{name}", OME_ZARR) for name in kept]
    return files
