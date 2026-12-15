"""The refusals of a run manifest that cannot be read, moved from :mod:`.manifest`."""

from __future__ import annotations

from .description_record import SectionDigestsError, UnitRecordError


class ManifestFormatError(ValueError):
    """Raised when a file is not a run manifest this version can read."""


class ManifestVersionError(ManifestFormatError):
    """Raised for a manifest of a ``manifest_version`` this package does not read.

    Attributes
    ----------
    found
        The version the manifest records (``RunInputs.open`` refuses it as
        ``RUN_FOLDER_VERSION``, Spec ADR 0007).
    """

    def __init__(self, message: str, found: object) -> None:
        super().__init__(message)
        self.found = found

    def __reduce__(self) -> tuple:
        """Pickle with the version found."""
        return (type(self), (str(self), self.found))

    code: str | None = None
    """The refusal's code when it has one, else None."""


class ManifestSectionDigestsError(ManifestFormatError):
    """The description's ``section_digests`` are not the four sections' SHA-256 (#490).

    Refused when the manifest is read, before any consumer sees them; never filled in.
    """

    code = SectionDigestsError.code


class ManifestUnitRecordError(ManifestFormatError):
    """A description unit record without its fields or of the wrong types (#491).

    Refused when the manifest is read, naming the unit record and the field; never filled in.
    """

    code = UnitRecordError.code
