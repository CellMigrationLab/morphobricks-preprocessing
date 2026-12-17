"""What the reports say of OME-Zarr chunks that are not stored (#739); pure, nothing is read.

:mod:`.zarr_missing` counts them from the store's listing. Writers usually leave out empty
regions (zarr reads them as the fill value), and a bad copy loses chunks too. For an image with
pyramid levels, a chunk whose region the next level stores data for may be lost (the image's
warning); one for which the next level gives no sign of data was probably left out as empty (a
report line, as for a mask).
"""

from __future__ import annotations

from typing import NamedTuple


def read_as(fill_value: object) -> str:
    """Return what zarr reads a chunk that is not stored as: ``"0"``, or undefined values."""
    if fill_value is None:  # zarr 2, an array without a fill value
        return "undefined values (the array has no fill value)"
    return str(fill_value)


def are(count: int) -> str:
    """Return ``"is"`` for one, ``"are"`` otherwise."""
    return "is" if count == 1 else "are"


class MissingChunks(NamedTuple):
    """An array with chunks that are not stored: how many, of how many, and the fill value."""

    path: str
    missing: int
    total: int
    fill_value: int | float | str | None

    def text(self) -> str:
        """Return a mask's report line: ``"<path>: 2 of 16 chunks are not stored, ..."``."""
        return (
            f"{self.path}: {self.missing:,} of {self.total:,} chunks {are(self.missing)} not "
            f"stored, read as {read_as(self.fill_value)} (writers usually leave out empty regions)"
        )

    def left_out_text(self) -> str:
        """Return an image's report line: chunks the next pyramid level is empty for too."""
        return (
            f"{self.path}: {self.missing:,} of {self.total:,} chunks {are(self.missing)} not "
            f"stored, read as {read_as(self.fill_value)}; the next pyramid level gives no sign of "
            "data there, so they were probably left out as empty"
        )

    def to_data(self) -> dict:
        """Return the counts as the report's JSON data (``missing``, ``chunks``, ``fill_value``)."""
        return {"missing": self.missing, "chunks": self.total, "fill_value": self.fill_value}

    @classmethod
    def from_data(cls, path: str, data: dict) -> MissingChunks:
        """Return the counts the report's JSON data gives for ``path``."""
        return cls(path, data["missing"], data["chunks"], data["fill_value"])
