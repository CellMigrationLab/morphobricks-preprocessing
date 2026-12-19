"""Find the masks of every image and pair them by name (contract §15).

Moved from ``masks.py`` (PP-5).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Collection, Iterable, Mapping
from pathlib import Path

from ..discovery import (
    DiscoveryResult,
    IdentityError,
    check_identity_text,
    is_system_name,
)
from ..folder_rules import masks_folder_issues
from ..image_names import is_tiff_name, position_id
from ..inspection_inventory import FILE as INSPECTION_FILE
from ..links import LinkGuard
from ..mask_lineage import INSPECTION_FOLDER, is_conversion_file
from ..metadata import TiffMetadata
from ..name_issues import (
    invalid_mask_types_issue,
    is_nfc,
    non_nfc_mask_types_issue,
)
from ..segmentation_record import RECORD_FILENAME
from ..validation import ValidationIssue, agree, error, has_errors, plural, warning
from ..zarr_input import (
    NgffError,
    ZarrUnavailableError,
    ngff_label_names,
)
from ..zarr_missing import label_counts
from .checks import _header_issues
from .model import FOLDER, OME_ZARR, MaskFile, MaskInventory, MissingChunks

logger = logging.getLogger(__name__)


def find_masks(
    masks_folder: str | os.PathLike | None,
    discovery: DiscoveryResult,
    images: Iterable[TiffMetadata],
    *,
    mask_axes: Mapping[str, str] | None = None,
    output_folder: str | os.PathLike | None = None,
    bind: bool = False,
    progress: Callable[[int, int, str], None] | None = None,
    ignore: Collection[str] = (),
) -> MaskInventory:
    """Pair every image with its masks and check them from their headers, without pixels.

    Parameters
    ----------
    masks_folder
        The masks folder (contract §15), or None to use only the OME-Zarr images' own label
        images. The label images of OME-Zarr images are always used (design v0.4 §2).
    discovery
        The experiment's folders, which say where each image is.
    images
        Header information of the analysed images (excluded images left out); their Y and X
        sizes are what each mask must match.
    mask_axes
        The axes the user states for the masks of a mask type, ``{type: roles}``: one role
        (``Y``, ``X``, ``Z`` or ``T``) per axis of the mask's header, length-1 axes other
        than Y and X left out (``"TYX"`` for a plain ``QYX`` stack of time points; ``"YX"`` is
        refused, ``shared_mask_not_supported``). A statement may not contradict
        an axis the metadata names (``mask_axes_contradict_header``). Never a reordering: a
        mask is read as stored.
    output_folder
        The run's output folder: inside the masks folder it is the error
        ``output_inside_masks`` (the run's files would be read as masks). The folder rules
        (:mod:`..folder_rules`) also refuse a masks folder inside the experiment, holding it
        or holding named-axis copies.
    bind
        Fingerprint each mask before and after its header is read and keep the
        fingerprint with it (:attr:`.model.MaskFile.bound`, issue #160), so a run or the
        mask step refuses a mask that is no longer the one its header described; a mask
        that changed while its header was read is the error ``mask_changed_during_check``.
    progress
        Called as ``progress(done, total, mask_path)`` before each mask's header is read, and
        as ``progress(total, total, "")`` after the last. It
        changes nothing about the result.
    ignore
        Mask types (masks-folder types and OME-Zarr label names) the run skips
        (``ignored_masks.toml``, :mod:`..ignored_masks`): left out before any check or
        header read, compared exactly, as declared types are.

    Returns
    -------
    MaskInventory
        The masks found and every issue about them.
    """
    images = {meta.relative_path: meta for meta in images}
    issues: list[ValidationIssue] = []
    files: list[MaskFile] = []
    folder = None
    of_excluded: list[str] = []
    if masks_folder is not None:
        folder = Path(masks_folder).resolve()
        issues.extend(_folder_issues(folder, discovery.root, output_folder))
        if not has_errors(issues):
            found, extra = _folder_masks(folder, discovery, images, of_excluded, ignore)
            files.extend(found)
            issues.extend(extra)
    found, unreadable = _label_masks(discovery.root, images)
    files.extend(found)
    files = [f for f in files if f.mask_type not in ignore]
    issues.extend(_name_issues(files))
    issues.extend(_description_name_issues(files))
    files.sort(key=lambda f: (f.image, f.mask_type))
    issues.extend(_duplicate_issues(files))
    stated = dict(mask_axes or {})
    issues.extend(
        _header_issues(files, images, folder, discovery.root, unreadable, stated, bind, progress)
    )
    types = tuple(sorted({f.mask_type for f in files}))
    issues.extend(_unknown_type_issues(stated, types))
    issues.extend(_missing_issues(types, files, images))
    return MaskInventory(
        folder=folder,
        types=types,
        files=tuple(files),
        issues=tuple(sorted(issues, key=lambda issue: (not issue.is_error, issue.code))),
        ambiguous_excluded=tuple(sorted(of_excluded)),
        missing_chunks=_missing_chunks(discovery.root, files),
    )


def _missing_chunks(root: Path, files: Iterable[MaskFile]) -> tuple[MissingChunks, ...]:
    """Count the chunks with no file of every label image (#739): names listed, none read."""
    labels = [f.path for f in files if f.source == OME_ZARR]
    return tuple(
        MissingChunks(path, count.missing, count.total, count.fill_value)
        for path, count in label_counts(root, labels)
    )


def _folder_issues(
    folder: Path, experiment_root: Path, output_folder: str | os.PathLike | None
) -> list[ValidationIssue]:
    """Refuse a masks folder that is missing, or that holds or is held by the run's folders."""
    if not folder.is_dir():
        return [
            error(
                "masks_folder_not_found",
                f"The masks folder {folder} does not exist or is not a folder.",
                action="Select the folder that holds one subfolder per mask type.",
            )
        ]
    return masks_folder_issues(folder, experiment_root, output_folder)


def _folder_masks(
    folder: Path,
    discovery: DiscoveryResult,
    images: Collection[str],
    ambiguous_excluded: list[str] | None = None,
    ignore: Collection[str] = (),
) -> tuple[list[MaskFile], list[ValidationIssue]]:
    """Pair the TIFF files of the masks folder with the images, in either layout.

    A file is a mask of an image when its path is ``<type>/<image's folders>/<image name>`` (one
    folder per mask type) or ``<image's folders>/<image name>_<type>`` (the type after the
    image name, as segmentation tools often write it). Each file is read the way that matches
    an analysed image; a file matching two images or both layouts is refused, never guessed
    except one that could only be a mask of excluded images, which is reported with them
    (``mask_of_excluded_image``, also kept in ``ambiguous_excluded``; owner decision D58 of 15
    December 2026). A mask matching no image is the warning ``mask_without_image``, and a mask
    of an excluded image the warning ``mask_of_excluded_image``: neither is used (design v0.4 §3
    keeps the severity of every existing check). ``images`` are the analysed images' paths (excluded
    images left out). Links are followed only inside the masks folder (:mod:`..links`). The
    conversion helpers' ``mask_lineage.jsonl`` and temporary files are skipped silently, like
    system files (:func:`..mask_lineage.is_conversion_file`, Spec ADR 0005 BM12), and so is a
    segmentation tool's ``segmentation_record.json`` directly in a type folder (contract
    §15.5); the same name anywhere else is an unpaired file and warns. ``tissue-mask``'s pictures
    (``<type>/inspection/``) are skipped; a TIFF file among them that is not one of them is the
    warning ``mask_in_inspection_folder``.

    A folder that cannot be listed is the error ``masks_folder_unreadable``, except one in the
    type folder of a mask type in ``ignore`` (``ignored_masks.toml``) when no image folder of
    the experiment has that name: it can hold only that type's masks, which the run skips
    (#763 item 2). A type folder that is also an image folder's name may hold masks of the
    other layout, so it is still an error.
    """
    by_key, by_leaf = {}, {}
    for leaf in discovery.leaves:
        prefix = "" if leaf.relative_path == "." else leaf.relative_path + "/"
        for image in leaf.images:
            # Excluded images pair too, so their masks are told apart from unpaired files.
            stem = position_id(image.rsplit("/", 1)[-1])
            by_key[(prefix + stem).casefold()] = image
            by_leaf.setdefault(prefix.casefold(), []).append((stem, image))
    files, unpaired, loose, ambiguous, excluded = [], [], [], [], []
    links = LinkGuard(folder, "masks folder")
    pictures: dict[str, Collection | None] = {}
    hidden: list[str] = []
    for path, real in links.files(folder, _skipped):
        relative = path.relative_to(folder)  # a broken link is kept: its reader names it
        if len(relative.parts) == 2 and relative.name == RECORD_FILENAME:
            continue  # a segmentation tool's provenance, at the type folder's root only (§15.5)
        if _in_inspection_folder(folder, relative, pictures):
            named = pictures[relative.parts[0]]
            if is_tiff_name(path.name) and Path(*relative.parts[2:]).as_posix() not in named:
                hidden.append(relative.as_posix())
            continue  # the pictures of tissue-mask's masks (§15.3), never a mask
        if not is_tiff_name(path.name):
            (loose if len(relative.parts) == 1 else unpaired).append(relative.as_posix())
            continue
        mask_path = links.claim(path, real)
        found = _suffix_matches(relative, by_leaf)
        if len(relative.parts) > 1:
            key = Path(*relative.parts[1:]).with_name(position_id(path.name)).as_posix()
            if key.casefold() in by_key:
                found.append((by_key[key.casefold()], relative.parts[0]))
        if len(found) == 1 and found[0][0] not in images:
            excluded.append(mask_path)
        elif len(found) == 1:
            files.append(MaskFile(found[0][0], found[0][1], mask_path, FOLDER))
        elif found and not any(image in images for image, _ in found):
            excluded.append(mask_path)  # every image it could be of is excluded (D58)
            if ambiguous_excluded is not None:
                ambiguous_excluded.append(mask_path)
        else:
            (ambiguous if found else unpaired).append(mask_path)
    issues = [*links.issues(), *_layout_issues(loose, unpaired), *_excluded_issues(excluded)]
    issues += _hidden_issues(hidden)
    issues += _unreadable_issues(folder, _not_ignored(links.unreadable, discovery, ignore))
    if ambiguous:
        issues.append(
            error(
                "ambiguous_mask",
                f"{plural(len(ambiguous), 'mask')} could belong to more than one image or mask "
                "type (an image name that starts another image's name, or a path that fits both "
                "layouts), so they cannot be paired.",
                ambiguous,
                "Rename the masks (or the images) so that each mask names one image and one type.",
            )
        )
    return files, issues


def _not_ignored(
    unreadable: list[str], discovery: DiscoveryResult, ignore: Collection[str]
) -> list[str]:
    """Return the unlisted folders, less those inside an ignored mask type's own folder."""
    if not ignore:
        return unreadable
    image_folders = {
        leaf.relative_path.split("/", 1)[0].casefold()
        for leaf in discovery.leaves
        if leaf.relative_path != "."
    }
    return [
        path
        for path in unreadable
        if not (
            (top := path.split("/", 1)[0]) in ignore
            and top != "."
            and top.casefold() not in image_folders
        )
    ]


def _unreadable_issues(folder: Path, unreadable: list[str]) -> list[ValidationIssue]:
    """Return ``masks_folder_unreadable`` for the folders of the masks folder not listed.

    A folder that cannot be listed (permissions, an I/O error, a disconnected drive) is never
    taken for an empty one: the masks in it would be missed (ChatGPT fe B1, #563). Paths are
    relative to the masks folder, ``"."`` for the masks folder itself.
    """
    if not unreadable:
        return []
    return [
        error(
            "masks_folder_unreadable",
            f"{plural(len(unreadable), 'folder')} of the masks folder {folder} could not be "
            f'listed ("." is the masks folder itself), so the masks in '
            f"{agree(unreadable, 'it', 'them')} would be missed; "
            f"{agree(unreadable, 'it is', 'they are')} not taken for empty.",
            unreadable,
            "Check the permissions of these folders (and that the drive is connected), then "
            "check again.",
        )
    ]


def _in_inspection_folder(folder: Path, relative: Path, seen: dict[str, Collection | None]) -> bool:
    """Return True for a file in a mask type's inspection folder (§15.3).

    Such a folder is ``<mask type>/inspection`` and holds ``inspection.json`` (written by
    ``tissue-mask``); a folder named so without that file is not skipped. ``seen`` keeps, by mask
    type, the files its ``inspection.json`` names, or None without one.
    """
    if len(relative.parts) < 3 or relative.parts[1] != INSPECTION_FOLDER:
        return False
    kind = relative.parts[0]
    if kind not in seen:
        record = folder / kind / INSPECTION_FOLDER / INSPECTION_FILE
        seen[kind] = _named_pictures(record) if record.is_file() else None
    return seen[kind] is not None


def _named_pictures(record: Path) -> Collection[str]:
    """Return the files an ``inspection.json`` names, none when it cannot be read."""
    try:
        return frozenset(json.loads(record.read_text(encoding="utf-8"))["files"])
    except (OSError, ValueError, KeyError, TypeError):
        return frozenset()


def _hidden_issues(hidden: list[str]) -> list[ValidationIssue]:
    """Warn about TIFF files among the pictures of ``tissue-mask`` that it did not write."""
    if not hidden:
        return []
    return [
        warning(
            "mask_in_inspection_folder",
            f"{plural(len(hidden), 'TIFF file')} in the folder of tissue-mask's pictures "
            f"{agree(hidden, 'is', 'are')} not one of its pictures and will not be used: nothing "
            "in that folder is read as a mask.",
            hidden,
            "Move the masks to their mask type's folders: <type>/<condition>/.../<image>.tif.",
        )
    ]


def _skipped(name: str) -> bool:
    """Return True for system files and the conversion helpers' lineage and temporary files."""
    return is_system_name(name) or is_conversion_file(name)


def _suffix_matches(relative: Path, by_leaf: Mapping[str, list]) -> list[tuple[str, str]]:
    """Return ``(image, mask type)`` for every image whose name, then ``_``, starts the file's."""
    prefix = "" if len(relative.parts) == 1 else relative.parent.as_posix() + "/"
    stem = position_id(relative.name)
    found = []
    for image_stem, image in by_leaf.get(prefix.casefold(), []):
        head = image_stem + "_"
        if len(stem) > len(head) and stem.casefold().startswith(head.casefold()):
            found.append((image, stem[len(head) :]))
    return found


def _layout_issues(loose: list[str], unpaired: list[str]) -> list[ValidationIssue]:
    """Warn about files that are not masks and masks that match no image."""
    issues = []
    if loose:
        issues.append(
            warning(
                "mask_outside_type_folder",
                f"{plural(len(loose), 'file')} in the masks folder "
                f"{agree(loose, 'is', 'are')} not masks "
                "and will not be used.",
                loose,
                "Keep only masks there: Nuclei/<condition>/.../<image>.tif, or "
                "<condition>/.../<image>_Nuclei.tif.",
            )
        )
    if unpaired:
        issues.append(
            warning(
                "mask_without_image",
                f"{plural(len(unpaired), 'file')} in the masks folder "
                f"{agree(unpaired, 'matches', 'match')} no "
                "image of the experiment (same folders and image name) and will not be used.",
                unpaired,
                "Check the folder names and file names against the experiment.",
            )
        )
    return issues


def _excluded_issues(excluded: list[str]) -> list[ValidationIssue]:
    """Report the masks of excluded images apart from unpaired masks: they are not used."""
    if not excluded:
        return []
    return [
        warning(
            "mask_of_excluded_image",
            f"{plural(len(excluded), 'mask')} belong to excluded images (or could belong only to "
            "excluded images) and are not used.",
            excluded,
            "Nothing to do; analyse the images again to use their masks.",
        )
    ]


def _unknown_type_issues(stated: Mapping[str, str], types: tuple[str, ...]) -> list:
    """Refuse axes stated for a mask type that is not found."""
    unknown = sorted(set(stated) - set(types))
    if not unknown:
        return []
    return [
        error(
            "invalid_mask_axes",
            f"Mask axes were stated for {', '.join(unknown)}, which "
            f"{agree(unknown, 'is not a mask type', 'are not mask types')} found "
            f"(found: {', '.join(types) or 'none'}).",
            unknown,
            "State the axes by the mask type's name, as its folder or suffix gives it.",
        )
    ]


def _label_masks(
    root: Path, images: Mapping[str, TiffMetadata]
) -> tuple[list[MaskFile], list[str]]:
    """Return the label images of every OME-Zarr image, as masks.

    Also return the ``<image>/labels`` groups that could not be read: their masks would
    otherwise vanish without a word (and with them the ``mask_missing`` warning), so they
    are reported as ``unreadable_mask``.
    """
    files, unreadable = [], []
    for image, meta in images.items():
        if meta.kind != "ome-zarr" or not meta.readable:
            continue
        try:
            names = ngff_label_names(root / image)
        except ZarrUnavailableError as exc:  # documented: label images need the zarr extra
            logger.info("No label images read from %s: %s", image, exc)
            continue
        except NgffError as exc:
            logger.info("The label images of %s could not be read: %s", image, exc)
            unreadable.append(f"{image}/labels")
            continue
        files.extend(MaskFile(image, name, f"{image}/labels/{name}", OME_ZARR) for name in names)
    return files, unreadable


def _name_issues(files: list[MaskFile]) -> list[ValidationIssue]:
    by_folded: dict[str, set[str]] = {}
    for f in files:
        by_folded.setdefault(f.mask_type.casefold(), set()).add(f.mask_type)
    clashes = sorted(name for names in by_folded.values() if len(names) > 1 for name in names)
    if not clashes:
        return []
    return [
        error(
            "mask_names_differ_in_case",
            "Some mask types have names that differ only in upper and lower case, so they "
            "cannot be told apart: " + ", ".join(clashes) + ".",
            clashes,
            "Give every mask type its own name.",
        )
    ]


def _description_name_issues(files: list[MaskFile]) -> list[ValidationIssue]:
    """Refuse the discovered mask types that cannot be a ``source_type`` of a description."""
    invalid, not_nfc = [], []
    for name in sorted({f.mask_type for f in files}):
        try:
            check_identity_text(name, "mask type")
        except IdentityError:
            invalid.append(name)
        if not is_nfc(name):
            not_nfc.append(name)
    return [*invalid_mask_types_issue(invalid), *non_nfc_mask_types_issue(not_nfc)]


def _duplicate_issues(files: list[MaskFile]) -> list[ValidationIssue]:
    seen: dict[tuple[str, str], MaskFile] = {}
    duplicates = []
    for f in files:
        key = (f.image, f.mask_type.casefold())
        if key in seen:
            duplicates += [seen[key].path, f.path]
        seen[key] = f
    if not duplicates:
        return []
    return [
        error(
            "duplicate_mask",
            "Some images have two masks of the same type (for example a file in the masks "
            "folder and a label image of the same name, or two files with the same name and "
            "different extensions).",
            sorted(set(duplicates)),
            "Keep one mask per image and type.",
        )
    ]


def _missing_issues(
    types: tuple[str, ...], files: list[MaskFile], images: Mapping[str, TiffMetadata]
) -> list[ValidationIssue]:
    """Warn about images without a mask of a type that other images have."""
    have = {(f.image, f.mask_type) for f in files}
    issues = []
    for mask_type in types:
        missing = sorted(image for image in images if (image, mask_type) not in have)
        if missing:
            issues.append(
                warning(
                    "mask_missing",
                    f"{plural(len(missing), 'image')} "
                    f"{agree(missing, 'has', 'have')} no {mask_type} mask; "
                    f"their {mask_type} objects cannot be measured.",
                    missing,
                    f"Add the {mask_type} masks of these images, or exclude the images.",
                )
            )
    return issues
