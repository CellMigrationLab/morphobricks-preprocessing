"""The masks as the run manifest records them (manifest version 2, contract §9, §15).

Every mask entry adds to what :meth:`.masks.MaskInventory.to_manifest` gives its
fingerprint (``size``, ``mtime_ns``, and ``inventory_sha256`` for an OME-Zarr label image,
issue #86), so a brick can tell a mask changed since the run (the fingerprint bound to the
header the run checked, :attr:`.masks.MaskFile.bound`, issue #160), and
how it is read: ``roles`` (one per axis of ``axes``) and ``axes_from`` (``"header"``: the
mask's metadata names them; ``"stated"``: the user stated them for its mask type). The key
``shared`` of a 2-D mask shared by every plane of its image (v0.4.0 release candidates) is
no longer written, and a manifest recording ``shared: true`` is refused
(:func:`shared_mask_text`, owner decision of 5 November 2026). A label image of an OME-Zarr
image has its own fingerprint, left out of its image's (:func:`.inventory.source_signature`).
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from pathlib import Path

from .fingerprint import Fingerprint
from .manifest_versions import CONTENT_KEY
from .masks import MaskInventory


def mask_manifest(
    inventory: MaskInventory,
    experiment_root: str | os.PathLike,
    content: Mapping[str, str | None] | None = None,
) -> dict:
    """Return the manifest's ``masks`` entry, with each mask's fingerprint and roles.

    Parameters
    ----------
    inventory
        The masks found (:func:`.masks.find_masks`).
    experiment_root
        The experiment folder; the label images of OME-Zarr images are inside it.
    content
        In a ``verify_content`` run, each mask's content SHA-256
        (:func:`.mask_binding.mask_contents`), recorded as ``content_sha256`` (#609);
        empty or None in another run.

    Returns
    -------
    dict
        :meth:`.masks.MaskInventory.to_manifest` with, per file, ``size``, ``mtime_ns``,
        ``roles`` and ``axes_from``. ``axes`` are the mask's axes as stored
        (its header's letters, ``"IYX"`` for a plain stack), ``roles`` what they are read as
        (``"TYX"`` when stated), so a brick reads the mask as stored, never reordered.

    Raises
    ------
    ValueError
        For a mask without roles: its header was refused, so the run has an error and
        records no mask without axes.
    """
    unread = [mask.path for mask in inventory.files if not mask.axes]
    if unread:
        raise ValueError(f"Masks without roles cannot be recorded: {', '.join(unread)}")
    data = inventory.to_manifest()
    by_path = {mask.path: mask for mask in inventory.files}
    for entry in data["files"]:
        mask = by_path[entry["path"]]
        # The fingerprint bound to the header the run checked (issue #160), else as it is now.
        fingerprint = mask.bound or Fingerprint.of(
            mask.location(inventory.folder, Path(experiment_root))
        )
        entry.update(
            axes=mask.header_axes or mask.axes,
            **fingerprint.to_data(),
            roles=mask.axes,
            axes_from=mask.axes_from or "header",
        )
        if content:
            entry[CONTENT_KEY] = content[mask.path]
    return data


def same_masks(before: Mapping | None, now: Mapping | None) -> bool:
    """Return whether two recorded ``masks`` entries are of the same masks.

    A content SHA-256 is compared only where both have it: a run made before version 8, or
    with ``verify_content`` off, records none, which is no change of its masks.
    """
    if before is None or now is None:
        return before is now
    pairs = [(before["files"], now["files"]), (now["files"], before["files"])]
    hashed = all(CONTENT_KEY in entry for files, _ in pairs for entry in files)
    if hashed:
        return before == now
    return without_content(before) == without_content(now)


def without_content(masks: Mapping) -> dict:
    """Return a recorded ``masks`` entry without its content SHA-256s."""
    files = [{k: v for k, v in entry.items() if k != CONTENT_KEY} for entry in masks["files"]]
    return {**masks, "files": files}


def recorded_roles(entry: Mapping) -> str | None:
    """Return what a recorded mask's axes are read as: its ``roles``, else its ``axes``.

    The one reading of a recorded mask's roles for every comparison with a mask found now
    (:attr:`.masks.MaskFile.axes` holds the roles): ``axes`` keeps the header's letters
    (``IYX``), ``roles`` the stated reading (``TYX``); a record older than ``roles`` (v0.5)
    stored the roles in ``axes`` (ChatGPT ix S2).
    """
    return entry.get("roles", entry.get("axes"))


def shared_mask_text(records: Iterable[Mapping]) -> str | None:
    """Say why recorded masks shared by every plane of their image are refused, or None.

    The v0.4.0 release candidates recorded a 2-D mask stated ``YX`` for its type as one
    plane shared by every plane of its image (``shared: true``; main at #148 also without
    a statement). The option was removed (owner decision of 5 November 2026): every mask
    has its image's time points, so such a record is never trusted, stated or not.

    Parameters
    ----------
    records
        The manifest's mask entries (``masks["files"]``).

    Returns
    -------
    str or None
        The refusal, naming the masks, or None.
    """
    shared = [r for r in records if r.get("shared") is True]
    if not shared:
        return None
    paths = ", ".join(str(r.get("path")) for r in shared)
    return (
        "The run recorded 2-D masks as shared by every plane of their image: "
        f"{paths}. That option was removed: MorphoBricks v1 analyses 2-D planes, and a "
        "mask must have the same time points (T) as its image. To use this output folder, "
        "run preprocessing again without the statement (no --mask-axes TYPE=YX): a 2-D "
        "mask of an image with one plane needs none, and for a time-lapse save one mask "
        "plane per time point (TYX) first."
    )
