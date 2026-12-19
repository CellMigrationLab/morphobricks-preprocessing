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
- links: a link that leaves the experiment or masks folder, leads back to a folder holding
  it, or is a second path to a file is never passed over: the check raises
  :class:`.links.LinkRefusedError` (issue #81), as the run refuses it; a folder of the masks
  folder that cannot be listed raises :class:`.run_inputs_error.MasksFolderUnreadableError`
  (``masks_folder_unreadable``), never read as one without masks.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from .discovery import DiscoveryResult, discover_experiment
from .ignored_masks import ignored_types
from .links import refuse_links
from .manifest import RunManifest
from .mask_lineage import conversion_outputs
from .masks import FOLDER
from .masks.files import _folder_masks
from .run_inputs_error import MasksFolderUnreadableError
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
    refuse_links(discovery.issues)
    images = set(discovery.images) - recorded - set(manifest.settings.exclude)
    recorded_masks = {m["path"] for m in (manifest.masks or {}).get("files", ())}
    ignored = ignored_types(manifest)  # skipped by the run as ignored_masks.toml lists them
    masks = _folder_mask_paths(masks_root, discovery, recorded, ignored) | _label_paths(
        experiment_root, recorded, ignored
    )
    types = {str(t).casefold() for t in (manifest.masks or {}).get("types", ())}
    masks -= conversion_outputs(masks_root, masks, types)
    return UnrecordedFiles(tuple(sorted(images)), tuple(sorted(masks - recorded_masks)))


def _folder_mask_paths(
    masks_root: Path | None,
    discovery: DiscoveryResult,
    recorded: Collection[str],
    ignored: Collection[str] = (),
) -> set[str]:
    """Return the masks-folder files that pair with a recorded image, by the run's rules."""
    if masks_root is None or not masks_root.is_dir():
        return set()
    found, issues = _folder_masks(masks_root, discovery, recorded)
    refuse_links(issues)
    for issue in issues:  # its masks would be missed: never a folder without unrecorded masks
        if issue.code == "masks_folder_unreadable":
            listed = "".join(f"\n  - {path}" for path in issue.paths)
            raise MasksFolderUnreadableError(
                f"masks_folder_unreadable: {issue.message}{listed}\n{issue.action}"
            )
    return {m.path for m in found if m.source == FOLDER and m.mask_type not in ignored}


def _label_paths(
    experiment_root: Path, recorded: Collection[str], ignored: Collection[str] = ()
) -> set[str]:
    """Return the label images of the recorded OME-Zarr images, as their mask paths.

    Without the ``zarr`` extra, :class:`.zarr_input.ZarrUnavailableError` is raised, and an
    unreadable ``labels`` group is an :class:`.zarr_input.NgffError` naming its image:
    neither is skipped, or a label image added since the run would pass unseen.
    """
    paths = set()
    for image in sorted(recorded):
        if not is_zarr_name(image):
            continue
        try:
            names = ngff_label_names(experiment_root / image)
        except NgffError as exc:
            raise NgffError(f"the label images of {image} cannot be read: {exc}") from exc
        paths.update(f"{image}/labels/{name}" for name in names if name not in ignored)
    return paths
