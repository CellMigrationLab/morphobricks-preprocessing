"""Copy the finished files of one new image (:mod:`.dataset_field`), and say why it is refused.

A file is finished when its size and modification time stay the same for a while, during the copy
and until its small run is written; what is cut off is found when it is read.
"""

from __future__ import annotations

import shutil
import time
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path

from .conversion_record import ConversionRecordError, read_record, write_record
from .validation import ValidationIssue


class FieldRefused(ValueError):
    """The image was not registered, and nothing of it was kept.

    ``code`` is stable, ``message`` says why and ``action`` what to do; ``issues`` are the
    refusals of the description or of the run, when one of them refused.
    """

    def __init__(
        self, code: str, message: str, action: str, issues: Iterable[ValidationIssue] = ()
    ) -> None:
        self.code, self.message, self.action = code, message, action
        self.issues = tuple(issues)
        super().__init__(f"{code}: {message} {action}")


def look(image: Path) -> tuple[int, int]:
    """Return the image's size and modification time."""
    try:
        found = image.stat()
    except FileNotFoundError:
        raise FieldRefused(
            "field_missing", f"{image} does not exist.", "Check the path of the image."
        ) from None
    if not image.is_file():
        raise FieldRefused(
            "field_not_a_file",
            f"{image} is a folder.",
            "Register OME-Zarr images with the whole experiment; one field is one TIFF file.",
        )
    return found.st_size, found.st_mtime_ns


def still_written(image: Path) -> FieldRefused:
    """Return the refusal of an image that changed between two looks."""
    return FieldRefused(
        "field_still_written",
        f"{image} is still changing: its size or modification time moved while it was read.",
        "Register it again once the microscope has finished saving it.",
    )


def place(files: Mapping[Path, Path], settle_seconds: float) -> dict[Path, tuple[int, int]]:
    """Copy finished files; refuse if one changes within ``settle_seconds`` or meanwhile."""
    before = {file: look(file) for file in files}
    if settle_seconds:
        time.sleep(settle_seconds)
    unchanged(before)
    for file, target in files.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, target)
        if look(file) != before[file] or target.stat().st_size != before[file][0]:
            raise still_written(file)
    return before


def keep_projection(experiment: Path, image: str, copy: Path) -> None:
    """Write the conversion record of one projected copy beside it, in the folder ``copy``.

    ``convert --project`` records how its copies were made at the root of their folder, and such a
    copy is refused without its record. Only this image's entry is kept, as it is. Any other image
    has none here; nor has one whose record cannot be read: the check of the copy refuses it.
    """
    try:
        found = read_record(experiment)
    except ConversionRecordError:
        return
    entry = None if found is None else found[0].entry(image)
    if entry is not None and entry.projection is not None:
        write_record(replace(found[0], files=(entry,)), copy)


def unchanged(seen: Mapping[Path, tuple[int, int]]) -> None:
    """Refuse a file that is no longer as it was seen."""
    for file, found in seen.items():
        if look(file) != found:
            raise still_written(file)


def stated(seen: tuple[int, int]) -> dict[str, int]:
    """Return a file's size and modification time as the record holds them."""
    return {"size": seen[0], "mtime_ns": seen[1]}


__all__ = [
    "FieldRefused",
    "keep_projection",
    "look",
    "place",
    "stated",
    "still_written",
    "unchanged",
]
