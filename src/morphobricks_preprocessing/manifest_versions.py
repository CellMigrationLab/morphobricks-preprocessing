"""The run manifest version: only version 8 is written and read (contract §9).

A manifest's ``manifest_version`` says what its rows were checked against, so that a reader
that does not know a rule refuses the manifest rather than read it under a weaker one. One
released version is one schema (Spec ADR 0010 VC15): a new field comes with a new version. Every
manifest records its canonical ``channel_ids``, the narrow-range entries of every biological
repeat, and content verification as ``settings.verify_content``, with the ``content_sha256`` of
every file and mask exactly when it is true (issue #609).

A manifest of any other version, older (owner, 24 December 2026) or later, is refused with
:class:`UnsupportedVersionError`, which names the fix. Nothing is converted.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from .description_record import KEY as DESCRIPTION_KEY
from .manifest_errors import ManifestFormatError
from .manifest_fields import recorded_flag

MANIFEST_VERSION = "8"
"""The version of every run manifest this package writes (its table is schema version 6)."""
CONTENT_KEY = "content_sha256"
"""The key of a source's content SHA-256 in a manifest entry (``verify_content`` runs)."""
TABLE_DIGESTS = ("histogram_table_sha256", "histogram_table_content_sha256")
"""The keys of the histogram table's digests in every manifest read."""
RERUN = (
    "Run preprocessing again to write a current one. The description (morphobricks.toml) is kept. "
    "Nothing else can be taken from this run, so give again what you gave then: the axes, the "
    "images left out (Exclude), the masks folder and any setting you changed."
)
"""The fix of a manifest that cannot be read. The next run takes its inputs from the manifest of
the run before it (:func:`.run.reuse.read_previous`), which here it cannot read either."""


class UnsupportedVersionError(ValueError):
    """Raised for a ``manifest_version`` this package does not read: re-run preprocessing."""


def check_version(
    version: object,
    verify_content: bool,
    content: Iterable[tuple[str, str | None]],
    described: bool = True,
) -> None:
    """Refuse a manifest that is not a current one, or whose content hashes do not match.

    Parameters
    ----------
    version
        The manifest's ``manifest_version``.
    verify_content
        Its ``settings.verify_content``.
    content
        ``(relative path, content_sha256 or None)`` of each file entry.
    described
        Whether the manifest carries an ``experiment_description``.

    Raises
    ------
    UnsupportedVersionError
        If the version is not :data:`MANIFEST_VERSION` (an older run, or a later package's):
        the message says to run preprocessing again, or for a later one to update it first.
    ValueError
        If the manifest carries no ``experiment_description`` (every run is described), or if
        its entries hold a ``content_sha256`` other than exactly when ``verify_content`` is true.
    """
    if is_later(version, MANIFEST_VERSION):
        raise UnsupportedVersionError(
            f"Manifest version {version!r} is not supported: a newer version of preprocessing "
            f"wrote it; this one reads version {MANIFEST_VERSION!r} only. Update "
            "morphobricks-preprocessing first. Do not run this version again into the same output "
            "folder: it would replace the newer run."
        )
    if version != MANIFEST_VERSION:
        raise UnsupportedVersionError(
            f"Manifest version {version!r} is not supported: this version of preprocessing "
            f"reads version {MANIFEST_VERSION!r} only (older runs are "
            f"not converted). {RERUN}"
        )
    if not described:
        raise ValueError(
            f"a version {version} manifest carries the run's experiment_description; this one "
            "lacks it"
        )
    content = list(content)
    stray = [path for path, sha in content if (sha is None) == bool(verify_content)]
    if stray:
        raise ValueError(
            f"a version {version} manifest holds a content_sha256 in every entry exactly "
            f"when verify_content is true; the entry of {stray[0]!r} does not"
        )


def check_mask_content(masks: Mapping | None, hashed: bool) -> None:
    """Refuse masks holding a content SHA-256 other than exactly when ``verify_content`` is true."""
    files = (masks or {}).get("files", ())
    stray = [entry.get("path") for entry in files if (CONTENT_KEY in entry) != hashed]
    if stray:
        raise ValueError(
            f"a version {MANIFEST_VERSION} manifest holds a content_sha256 in "
            + ("every" if hashed else "no")
            + f" mask entry when verify_content is {str(hashed).lower()}; the entry of "
            f"{stray[0]!r} does not agree"
        )


def is_later(version: object, known: str) -> bool:
    """Return whether a recorded version is a later one than ``known``, the one written here."""
    whole = isinstance(version, str) and version.isascii() and version.isdigit()
    return whole and int(version) > int(known)


def check_recorded_version(data: dict) -> None:
    """Refuse manifest data of another version, or not agreeing with its content verification.

    Parameters
    ----------
    data
        The manifest's JSON data.

    Raises
    ------
    UnsupportedVersionError
        If the version is not the current one (checked first, before any other key is read);
        :meth:`.manifest.RunManifest.from_dict` reports it as a ``ManifestFormatError`` with
        the same message.
    KeyError, TypeError, ValueError, AttributeError
        If a key is missing or malformed, or :func:`check_version` refuses it;
        :meth:`.manifest.RunManifest.from_dict` reports each as a ``ManifestFormatError``.
    """
    if data["manifest_version"] != MANIFEST_VERSION:  # before any other key is read
        check_version(data["manifest_version"], False, ())
    files = data["files"]
    check_version(
        data["manifest_version"],
        recorded_flag(data["settings"]["verify_content"], "verify_content"),
        [(entry.get("relative_path"), entry.get(CONTENT_KEY)) for entry in files],
        data.get(DESCRIPTION_KEY) is not None,
    )


def table_digests(data: dict) -> dict[str, str | None]:
    """Return the two digests of the histogram table, both null when no table was written (VC1)."""
    values = [data[key] for key in TABLE_DIGESTS]  # missing: KeyError, refused as incomplete
    if values == [None, None]:
        return dict.fromkeys(TABLE_DIGESTS)
    if any(not isinstance(value, str) or len(value) != 64 for value in values):
        raise ManifestFormatError(
            f"The manifest's {', '.join(TABLE_DIGESTS)} must be SHA-256 digests (64 hexadecimal "
            f"characters). {RERUN}"
        )
    return dict(zip(TABLE_DIGESTS, values, strict=True))
