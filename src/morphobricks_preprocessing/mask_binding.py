"""Masks bound to their fingerprints for a whole run and for the mask step's scan.

Images are bound to their fingerprints from the moment their headers are read (issue #90,
:mod:`.run.resume`); masks are bound the same way (issue #160). In a run
(:func:`.run.run_experiment`) each mask is fingerprinted before and after its header is read
(:attr:`.masks.MaskFile.bound`; ``mask_changed_during_check`` when the two differ). In a
``verify_content`` run each mask's content SHA-256 is also taken once the header checks pass
(:func:`mask_contents`). Before the commit every mask must still have that fingerprint
(:func:`changed_masks`), and in a ``verify_content`` run that content
(:func:`content_changed_masks`); otherwise the run stops with ``mask_changed_during_run``
and nothing is published. The manifest records the fingerprint bound to the header.

The mask step (:func:`.mask_scan.scan_masks`, issue #165) binds them too: each image's masks
are fingerprinted (and, with ``verify_content``, hashed) before their pixels are read and
again after; a mask whose fingerprint is not the one its header was bound to, or that changes
during its scan, raises :class:`MaskChangedError` (``mask_changed_during_scan``), and no
report is written. A mask whose header was never bound (found without ``bind=True``) raises
:class:`MaskUnboundError` (``mask_header_unbound``, issue #480) before any of its pixels is
read: its header is evidence about a file version nothing identifies, so it may not choose
the planes read.

The identity is the metadata fingerprint (size, modification time, and for an OME-Zarr
label image its inventory digest); the content SHA-256 is opt-in (``verify_content``).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from pathlib import Path

from .fingerprint import Fingerprint
from .manifest import MANIFEST_FILENAME, RunManifest, read_manifest
from .manifest_versions import CONTENT_KEY
from .masks import MaskFile, MaskInventory
from .run_folder_errors import run_folder_stale, run_folder_unrecorded
from .shell_words import by_hand_text, quote_word
from .source_content import current_content
from .validation import ValidationIssue, agree, error, plural

MASK_CHANGED_DURING_RUN = "mask_changed_during_run"
"""The code of a run refused because a mask changed after its header was read."""
MASK_CHANGED_DURING_SCAN = "mask_changed_during_scan"
"""The code of a mask step refused because a mask changed before or while it was read."""
MASK_HEADER_UNBOUND = "mask_header_unbound"
"""The code of a mask scan refused because a mask's header is not bound to a fingerprint."""

CHANGE_TEXTS = {
    "fingerprint": (
        "their size or modification time, or for an OME-Zarr label image its files, changed"
    ),
    "fingerprint or content": "their size, modification time, files or content (SHA-256) changed",
    "content": "their content (SHA-256) changed, even if their size and time did not",
}
"""What changed, by what was compared."""


def mask_fingerprint(mask: MaskFile, folder: Path | None, root: Path) -> Fingerprint | None:
    """Return a mask's fingerprint now, or None when it is gone or cannot be read.

    Parameters
    ----------
    mask
        The mask.
    folder, root
        The masks folder and the experiment folder (:meth:`.masks.MaskFile.location`).

    Returns
    -------
    Fingerprint or None
    """
    try:
        return Fingerprint.of(mask.location(folder, root))
    except OSError:
        return None


def changed_masks(inventory: MaskInventory, root: Path) -> list[str]:
    """Return the masks whose fingerprint now is not the one bound to their header.

    Parameters
    ----------
    inventory
        The masks, found with ``bind=True`` (:func:`.masks.find_masks`).
    root
        The experiment folder.

    Returns
    -------
    list of str
        The changed, missing or unbound masks (a mask never bound is never trusted), sorted.
    """
    return sorted(
        mask.path
        for mask in inventory.files
        if mask.bound is None or mask_fingerprint(mask, inventory.folder, root) != mask.bound
    )


def mask_contents(inventory: MaskInventory, root: Path) -> dict[str, str | None]:
    """Return each mask's content SHA-256 (``verify_content``), None for one not readable.

    Parameters
    ----------
    inventory
        The masks.
    root
        The experiment folder.

    Returns
    -------
    dict
        ``{mask path: SHA-256 or None}``, as :func:`.source_content.source_content_sha256`
        gives it (a TIFF's bytes; a label image's files).
    """
    return {
        mask.path: current_content(mask.location(inventory.folder, root))
        for mask in inventory.files
    }


def content_changed_masks(
    inventory: MaskInventory, root: Path, contents: Mapping[str, str | None]
) -> list[str]:
    """Return the masks whose content SHA-256 now is not the one in ``contents``.

    Parameters
    ----------
    inventory
        The masks.
    root
        The experiment folder.
    contents
        Their SHA-256 as taken earlier (:func:`mask_contents`).

    Returns
    -------
    list of str
        The changed, unreadable or unhashed masks, sorted.
    """
    return sorted(
        mask.path
        for mask in inventory.files
        if contents.get(mask.path) is None
        or current_content(mask.location(inventory.folder, root)) != contents[mask.path]
    )


def mask_changed_issue(
    paths: Iterable[str], compared: str = "fingerprint", *, scan: bool = False
) -> ValidationIssue:
    """Return the error naming the masks that changed while a run or the mask step used them.

    Parameters
    ----------
    paths
        The masks, sorted.
    compared
        What was compared, a key of :data:`CHANGE_TEXTS`.
    scan
        The mask step's scan (``mask_changed_during_scan``) rather than a run
        (``mask_changed_during_run``).

    Returns
    -------
    ValidationIssue
    """
    paths = sorted(paths)
    count = plural(len(paths), "mask")
    if scan:
        return error(
            MASK_CHANGED_DURING_SCAN,
            f"{count} changed or went missing before or while the mask step read them "
            f"({CHANGE_TEXTS[compared]}), so a relationship report could mix versions of "
            "them. No report was written; an earlier mask_relationships.json is left as it "
            "was and describes the masks as they were when it was written.",
            paths,
            "Wait until nothing is writing to these masks (a segmentation or a copy still "
            "running), then describe the masks again.",
        )
    return error(
        MASK_CHANGED_DURING_RUN,
        f"{count} changed or went missing while the run was using them "
        f"({CHANGE_TEXTS[compared]}), so the run's record of them would not describe them. "
        "Nothing was published.",
        paths,
        "Wait until nothing is writing to these masks (a segmentation or a copy still "
        "running), then run again: the images already read resume from their staged rows.",
    )


def recorded_mask_issues(
    masks: MaskInventory, manifest: RunManifest, images: Collection[str], output: Path
) -> tuple[ValidationIssue, ...]:
    """Return the errors for the run's masks edited, removed or added since the run.

    Opening the run would refuse them, and only a new run records them, so the mask step must not
    say that they can be used. They are compared by the fingerprints taken with their headers: no
    file is read. The codes and texts are the opening's. A mask whose header has its own error is
    left to that one.

    Parameters
    ----------
    masks
        The masks found now, in the masks folder the run recorded, with their headers bound.
    manifest
        The run's manifest.
    images
        The images of the step: the masks of an image left out are not missed.
    output
        The run's output folder, for the commands.
    """
    known, types = {m["path"]: m for m in _recorded_files(manifest) if m["image"] in images}, set()
    types.update((manifest.masks or {}).get("types", ()))
    now = {mask.path: mask for mask in masks.files}
    named = {path for issue in masks.issues if issue.is_error for path in issue.paths}
    changed = [
        path
        for path, entry in known.items()
        if path not in named
        and (path not in now or now[path].bound not in (None, Fingerprint.recorded(entry)))
    ]
    ran = {entry.relative_path for entry in manifest.files}
    added = [
        path
        for path, mask in now.items()
        if path not in known and mask.mask_type in types and mask.image in ran
    ]
    refusals = [run_folder_stale(sorted(changed), "fingerprint")] if changed else []
    refusals += [run_folder_unrecorded(sorted(added))] if added else []
    return tuple(error(r.code, str(r), r.paths, _run_first(output)) for r in refusals)


def refuse_other_contents(contents: Mapping[tuple[str, str], str | None], output: Path) -> None:
    """Refuse masks whose content, as the scan just hashed it, is not the one the run recorded.

    A mask edited with its size and time kept, which :func:`recorded_mask_issues` cannot see.
    ``contents`` holds the SHA-256 by image and mask path, None where none was taken.
    """
    try:
        recorded = _recorded_files(read_manifest(output / MANIFEST_FILENAME))
    except (OSError, ValueError):
        return
    pairs = {(m["image"], m["path"]): m[CONTENT_KEY] for m in recorded if CONTENT_KEY in m}
    changed = sorted(p[1] for p, sha in contents.items() if sha and pairs.get(p, sha) != sha)
    if changed:
        raise run_folder_stale(changed, "content", at_end=True, note=_run_first(output))


def _recorded_files(manifest: RunManifest) -> Sequence[Mapping]:
    """Return the manifest's mask entries."""
    return (manifest.masks or {}).get("files", ())


def _run_first(output: Path) -> str:
    """Return what to do about masks the run did not record as they are: run, then the mask step."""
    folder = quote_word(str(output))
    return (
        "Only a run records the masks: first run preprocessing again (morphobricks-preprocessing "
        f"run --output {folder}), then check the masks again (morphobricks-preprocessing masks "
        f"--output {folder}). In the notebook: run again, then Describe the masks."
        + by_hand_text(str(output))
    )


def scan_fingerprints(
    masks: Iterable[MaskFile], folder: Path | None, root: Path, verify_content: bool
) -> dict[str, tuple]:
    """Return each mask's fingerprint (and content) before the scan reads it (issue #165).

    A mask found with ``bind=True`` must still have the fingerprint taken with its header:
    its header (planes, axes) describes it only as it was then.

    Parameters
    ----------
    masks
        The masks of one image.
    folder, root
        The masks folder and the experiment folder.
    verify_content
        Also take each mask's content SHA-256.

    Returns
    -------
    dict
        ``{mask path: (fingerprint, SHA-256 or None)}``, for :func:`check_scanned`.

    Raises
    ------
    MaskUnboundError
        For masks whose header was not bound to a fingerprint (issue #480), before any is
        fingerprinted.
    MaskChangedError
        For masks gone, unreadable, or no longer with the fingerprint bound to their header.
    """
    masks = list(masks)
    refuse_unbound(masks)
    found = {
        mask.path: (
            mask_fingerprint(mask, folder, root),
            current_content(mask.location(folder, root)) if verify_content else None,
        )
        for mask in masks
    }
    changed = [
        mask.path
        for mask in masks
        if found[mask.path][0] is None
        or found[mask.path][0] != mask.bound
        or (verify_content and found[mask.path][1] is None)
    ]
    if changed:
        raise MaskChangedError(
            changed, "fingerprint or content" if verify_content else "fingerprint"
        )
    return found


def refuse_unbound(masks: Iterable[MaskFile]) -> None:
    """Raise :class:`MaskUnboundError` for the masks whose header is not bound (issue #480).

    A header (axes, planes, shape) describes one version of a mask file; without the
    fingerprint taken with it (``find_masks(bind=True)``) nothing ties it to the file read
    now, so it may never choose the planes to read.

    Raises
    ------
    MaskUnboundError
        For the masks found without ``bind=True`` (:attr:`.masks.MaskFile.bound` is None).
    """
    unbound = [mask.path for mask in masks if mask.bound is None]
    if unbound:
        raise MaskUnboundError(unbound)


def check_scanned(
    masks: Iterable[MaskFile],
    folder: Path | None,
    root: Path,
    before: Mapping[str, tuple],
    hashed: bool,
) -> None:
    """Raise :class:`MaskChangedError` for the masks that changed while the scan read them.

    Parameters
    ----------
    masks
        The masks of one image, as given to :func:`scan_fingerprints`.
    folder, root
        The masks folder and the experiment folder.
    before
        :func:`scan_fingerprints`'s answer.
    hashed
        Compare the content SHA-256 too (``verify_content``).

    Raises
    ------
    MaskChangedError
        For the masks whose fingerprint (or content) is not the one taken before.
    """
    changed = [
        mask.path
        for mask in masks
        if mask_fingerprint(mask, folder, root) != before[mask.path][0]
        or (hashed and current_content(mask.location(folder, root)) != before[mask.path][1])
    ]
    if changed:
        raise MaskChangedError(changed, "fingerprint or content" if hashed else "fingerprint")


class MaskChangedError(ValueError):
    """Raised when masks changed before or while the mask step read them (issue #165).

    A ``ValueError``, as every other mask that cannot be used in the scan.

    Attributes
    ----------
    paths
        The masks, sorted.
    compared
        What was compared, a key of :data:`CHANGE_TEXTS`.
    issue
        The error ``mask_changed_during_scan``.
    """

    def __init__(self, paths: Iterable[str], compared: str = "fingerprint") -> None:
        self.paths = sorted(paths)
        self.compared = compared
        self.issue = mask_changed_issue(self.paths, compared, scan=True)
        super().__init__(
            f"{self.issue.message} ({MASK_CHANGED_DURING_SCAN}: {', '.join(self.paths)})"
        )


class MaskUnboundError(ValueError):
    """Raised when the mask scan is given masks whose headers are not bound (issue #480).

    A ``ValueError``, as every other mask that cannot be used in the scan.

    Attributes
    ----------
    paths
        The masks, sorted.
    issue
        The error ``mask_header_unbound``.
    """

    def __init__(self, paths: Iterable[str]) -> None:
        self.paths = sorted(paths)
        count = plural(len(self.paths), "mask")
        self.issue = error(
            MASK_HEADER_UNBOUND,
            f"{count} {agree(self.paths, 'was', 'were')} found without a header bound to the "
            "file's fingerprint, so nothing shows that the file read now is the one the header "
            "(axes, depth slices, time points) describes. No mask was read and no report was "
            "made.",
            self.paths,
            "Find the masks with their headers bound: find_masks(..., bind=True) or "
            "preflight(..., bind_headers=True), as the masks command and the notebook do.",
        )
        super().__init__(f"{self.issue.message} ({MASK_HEADER_UNBOUND}: {', '.join(self.paths)})")
