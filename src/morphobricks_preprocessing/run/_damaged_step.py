"""Which damaged images a run leaves out, and how it goes on without them (owner, 25 Dec 2026).

An image whose header cannot be read is left out by the folder check
(:func:`without_damaged_headers`). One whose pixels cannot be read is found while the images are
read: the run then starts again without it (:func:`.state._without_damaged`), with the headers and
the rows it already has, so nothing is read twice and every check sees the same images. What the
entries hold: :mod:`.._damaged_images`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from .._damaged_images import DAMAGED_CODE, damaged_paths
from ..fingerprint import Fingerprint, current_fingerprint
from ..metadata import OME_ZARR, TIFF, MetadataReport, TiffMetadata, check_metadata
from ..validation import ValidationIssue
from ..zarr_input import is_zarr_name

if TYPE_CHECKING:
    from .preflight import Preflight


def without_damaged_headers(
    root: Path,
    inspected: MetadataReport,
    bound: Mapping[str, Fingerprint | None],
    *,
    allow_z: bool = False,
) -> tuple[MetadataReport, tuple[dict, ...]]:
    """Return the headers without the damaged images, and an entry for each of these.

    ``bound``: the fingerprint each header was read at, when the check binds them. An image that
    changed while its header was read (None) is not left out, nor is any when no image is good:
    their errors stop the run. ``allow_z``: as :func:`..metadata.check_metadata`.
    """
    found = []
    for meta in inspected.files:
        rel = meta.relative_path
        if not meta._damaged:
            continue
        now = bound[rel] if rel in bound else current_fingerprint(root / rel)
        if now is not None:
            found.append({"relative_path": rel, "reason": _reason(root, meta), **now.to_data()})
    if not found or len(found) == len(inspected.files):
        return inspected, ()
    gone = set(damaged_paths(found))
    files = tuple(meta for meta in inspected.files if meta.relative_path not in gone)
    issues = tuple(check_metadata(files, allow_z=allow_z))
    return MetadataReport(files=files, issues=issues), tuple(found)


def _reason(root: Path, meta: TiffMetadata) -> str:
    """Return why an image cannot be read, without the kind of error, with relative paths."""
    said = str(meta.error).replace(str(root / meta.relative_path), meta.relative_path)
    kind, _, message = said.partition(": ")
    return message if message and kind.isidentifier() else said


def damaged_headers(
    entries: Iterable[Mapping],
) -> dict[str, tuple[Fingerprint, TiffMetadata]]:
    """Return the entries of damaged images as the ``recorded`` headers of a folder check.

    An image found damaged when its pixels were read has a good header: this one stands for it
    while the file keeps its fingerprint, so the check leaves the image out.
    """
    return {
        entry["relative_path"]: (
            Fingerprint.recorded(entry),
            TiffMetadata(
                entry["relative_path"],
                readable=False,
                error=entry["reason"],
                kind=OME_ZARR if is_zarr_name(entry["relative_path"]) else TIFF,
                _damaged=True,
            ),
        )
        for entry in entries
    }


def refused_damaged(pre: Preflight) -> tuple[ValidationIssue, ...]:
    """Return the check's issues with each damaged image an error, for a copy of every image."""
    if not pre._damaged:
        return pre.issues
    errors = check_metadata([meta for _, meta in damaged_headers(pre._damaged).values()])
    return (*(issue for issue in pre.issues if issue.code != DAMAGED_CODE), *errors)


__all__ = [
    "damaged_headers",
    "refused_damaged",
    "without_damaged_headers",
]
