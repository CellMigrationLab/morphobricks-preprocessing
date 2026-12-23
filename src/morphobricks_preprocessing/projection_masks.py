"""Masks stop a projection when they have depth slices (issue #176, contract §17).

Masks are never projected: a maximum, mean or sum of a label image merges different objects
that lie at the same Y, X, and a sum is not a label. So before anything is written, the
masks folder is scanned for the masks of the images to project, from their headers only
(:func:`.masks.find_masks`, no pixels). A mask with more than one depth slice (Z) is the
warning ``projection_masks_3d``: the images are projected and the mask is not carried (PP2,
owner 20 December 2026; a run pairing it with a copy refuses it). A mask with axes that are
not named although it has more than Y and X (it might be 3-D, and no axis is guessed)
refuses the whole projection. 2-D masks are left where they are.

A scan that could not look at every mask of the images to project is no proof that they
are 2-D (issue #563): the masks folder missing or refused (:data:`UNSCANNED_CODES`), masks
that could not be paired with one image, were not followed or are in a folder that could not
be listed (:data:`UNPAIRED_CODES`), or a
mask of an image to project whose header could not be read (unreadable, or stored with a
lossy codec) refuse the projection too (``projection_masks_unverified``). A mask that could
belong to several images is ignored when all of them are excluded, and refuses the projection
when one of them is in use (owner decision of 15 December 2026). Other mask
problems (a size that differs from the image, missing masks, masks of other images) are
left to the run that uses the masks.
"""

from __future__ import annotations

import os
from collections.abc import Collection, Iterable, Mapping

from .discovery import DiscoveryResult
from .links import LINK_CODES
from .masks import MaskInventory, find_masks
from .masks.stated import SHARED_REMOVED_CODE
from .metadata import TiffMetadata
from .projection_issues import (
    FOLDER_CODES,
    masks_3d_issue,
    masks_axes_unknown_issue,
    masks_unverified_issue,
)
from .validation import ValidationIssue

UNSCANNED_CODES = FOLDER_CODES
"""The masks-folder errors after which no mask of the folder is looked at."""

UNPAIRED_CODES = frozenset({"ambiguous_mask", "masks_folder_unreadable", *LINK_CODES})
"""The errors about mask files that are not paired with one image, not followed, or in a
folder of the masks folder that could not be listed: any of them could be a mask of an
image to project (an ambiguous mask of excluded images only is no
error: :attr:`.masks.MaskInventory.ambiguous_excluded`)."""


STATED_CODES = frozenset({"invalid_mask_axes", "mask_axes_contradict_header", SHARED_REMOVED_CODE})
"""The errors of axes stated for a mask type: wrong, or against the header. Always refused."""


def projection_mask_issues(
    masks_folder: str | os.PathLike | None,
    discovery: DiscoveryResult,
    headers: Iterable[TiffMetadata],
    images: Collection[str],
    mask_axes: Mapping[str, str] | None = None,
) -> list[ValidationIssue]:
    """Return the issues for masks of the projected images that are, or may be, 3-D.

    Parameters
    ----------
    masks_folder
        The masks folder, or None (nothing to scan).
    discovery
        The experiment's folders.
    headers
        The headers of the analysed images.
    images
        The images to be projected (relative paths); the masks of other images are left
        alone.
    mask_axes
        The axes the user states for mask types whose files do not name them
        (``{"Cells": "ZYX"}``), as the run takes them.

    Returns
    -------
    list of ValidationIssue
        ``projection_masks_unverified``, ``projection_masks_3d`` and
        ``projection_masks_axes_unknown``, the errors of ``mask_axes`` (:data:`STATED_CODES`),
        or nothing.
    """
    if masks_folder is None:
        return []
    inventory = find_masks(masks_folder, discovery, headers, mask_axes=mask_axes)
    misstated = [i for i in inventory.issues if i.is_error and i.code in STATED_CODES]
    named = {path for issue in misstated for path in issue.paths}
    unverified = _unverified(inventory, images)
    folder_messages = [
        issue.message
        for issue in inventory.issues
        if issue.is_error and issue.code in UNSCANNED_CODES
    ]
    deep: dict[str, list[str]] = {}
    unknown: list[str] = []
    for mask in inventory.files:
        if mask.image not in images or not mask.shape:
            continue
        if mask.axes and mask.planes["Z"] > 1:
            deep.setdefault(mask.mask_type, []).append(mask.path)
        elif not mask.axes and len(mask.shape) > 2 and mask.path not in named:
            unknown.append(mask.path)
    issues = misstated
    if unverified:
        issues.append(masks_unverified_issue(unverified, folder_messages))
    if deep:
        issues.append(masks_3d_issue(deep))
    if unknown:
        issues.append(masks_axes_unknown_issue(sorted(unknown)))
    return issues


def _unverified(inventory: MaskInventory, images: Collection[str]) -> dict[str, list[str]]:
    """Return why masks of the images to project could not be looked at: paths by code.

    A mask of another image (an excluded one, or one not projected) is not counted, nor one
    that could only belong to one of several excluded images. A mask
    whose header was not read is listed under the inventory's error that names it
    (``unreadable_mask``, ``mask_lossy_codec``).
    """
    unread = {m.path for m in inventory.files if m.image in images and not m.shape}
    found: dict[str, list[str]] = {}
    for issue in inventory.issues:
        if not issue.is_error:
            continue
        if issue.code in UNSCANNED_CODES | UNPAIRED_CODES:
            found.setdefault(issue.code, []).extend(issue.paths)
        elif unread.intersection(issue.paths):
            found.setdefault(issue.code, []).extend(sorted(unread.intersection(issue.paths)))
            unread.difference_update(issue.paths)
    if unread:  # never expected: every header not read has its error
        found.setdefault("mask_header_not_read", []).extend(sorted(unread))
    return found
