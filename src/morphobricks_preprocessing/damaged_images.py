"""The damaged images a run leaves out, and what it records of them (owner, 25 December 2026).

One damaged image never stops a run: it is left out and named in the run's warnings, on its page
and in its manifest (:data:`KEY`), and the ``run`` command ends with exit code 3. It is not an
excluded image: nobody chose it, the next run tries it again, and a later brick reads that the
image is missing, never that its field was empty.

Only the image's own fault counts (:func:`.plane_errors.image_at_fault`): too little memory, a
missing permission, a disk error or a package that is not installed still stops the run. So does
an image that changed after the run first read it, and an experiment without one good image.

An entry holds ``relative_path``, ``reason`` and the fingerprint of the file that could not be
read (``size``, ``mtime_ns``, and ``inventory_sha256`` for an OME-Zarr folder).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .validation import ValidationIssue, plural, warning

KEY = "damaged_images"
"""The key of the run manifest and of the run report; left out when there is none."""

DAMAGED_CODE = "damaged_images_left_out"
"""The warning that names the images left out."""

SHOWN = 5
"""The most images whose reason the warning gives; it lists every path, the manifest each reason."""

_FIELDS = {"relative_path": str, "reason": str, "size": int, "mtime_ns": int}
_INVENTORY = "inventory_sha256"


def recorded_damaged(value: object) -> tuple[dict, ...]:
    """Return a manifest's entries, sorted by path; ``()`` for None.

    Raises
    ------
    ValueError
        When an entry has other fields than the writer's, or an image is listed twice.
    """
    if value is None:
        return ()
    entries = [dict(entry) for entry in value]
    for entry in entries:
        kinds = {**_FIELDS, **({_INVENTORY: str} if _INVENTORY in entry else {})}
        if set(entry) != set(kinds) or any(type(entry[k]) is not kinds[k] for k in kinds):
            raise ValueError(f"an entry of {KEY} is not one this package writes: {entry}")
    paths = [entry["relative_path"] for entry in entries]
    if len(set(paths)) != len(paths):
        raise ValueError(f"{KEY} lists an image twice")
    return tuple(sorted(entries, key=lambda entry: entry["relative_path"]))


def damaged_paths(entries: Sequence[Mapping]) -> tuple[str, ...]:
    """Return the images of the entries, in order."""
    return tuple(str(entry["relative_path"]) for entry in entries)


def damaged_text(entry: Mapping) -> str:
    """Return ``"day1/A01/f1.tif: <reason>"``."""
    path, reason = str(entry["relative_path"]), str(entry["reason"])
    return reason if reason.startswith(path) else f"{path}: {reason}"


def damaged_issues(entries: Sequence[Mapping]) -> tuple[ValidationIssue, ...]:
    """Return the warning naming the damaged images; ``()`` without any."""
    if not entries:
        return ()
    one, more = len(entries) == 1, len(entries) - SHOWN
    texts = "; ".join(damaged_text(entry).rstrip(".") for entry in entries[:SHOWN])
    issue = warning(
        DAMAGED_CODE,
        f"{plural(len(entries), 'image')} cannot be read and {'was' if one else 'were'} left "
        f"out: {texts}{f'; and {more} more' if more > 0 else ''}. The file may be damaged or "
        "incomplete. Such an image is missing from every result. It is never counted as a field "
        "without objects.",
        damaged_paths(entries),
        "Copy or export the damaged images again, then run again: the next run reads them.",
    )
    return (issue,)


__all__ = [
    "DAMAGED_CODE",
    "KEY",
    "damaged_issues",
    "damaged_paths",
    "damaged_text",
    "recorded_damaged",
]
