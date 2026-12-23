"""The run manifest version: version 8 is written; versions 8, 7, 6 and 5 are read (contract §9).

A manifest's ``manifest_version`` says what its rows were checked against, so that a reader
that does not know a rule refuses the manifest rather than read it under a weaker one.

- **Version 8** (issue #609; owner, 23 December 2026) is the one written: version 7 with the
  content SHA-256 of each entry of ``masks`` exactly when ``settings.verify_content`` is true,
  as an image's, so that a changed mask can be told touched or of other content.
- **Version 7** (Spec ADR 0009 and ADR 0010, v0.11.0) stays **readable**: version 6 with the
  required ``consumer_check`` record (:mod:`.consumer_record`): the consumer the run was checked
  for, or ``{"consumer": null, "available": [...]}`` when none was named; and with the fields of
  planes and volumes: each image's sizes and ``pixel_sizes`` codec, ``statistics_artifacts`` and
  ``z_handling`` (:mod:`.manifest_volume`), and ``checks`` (:mod:`.manifest_checks`). They are
  read strictly in versions 8 and 7 and refused in versions 6 and 5, which never hold them (nothing
  adds one when they are read). One released version is one schema (ADR 0010 VC15): every field
  comes in the release that first writes version 7.
- **Version 6** (Spec ADR 0008, v0.10.0) stays **readable**: a described run's manifest whose
  table is ``plane_histograms.parquet`` schema version 6. It records the table's two digests,
  ``histogram_table_sha256`` (the file's bytes: integrity) and
  ``histogram_table_content_sha256`` (its content digest: identity, PQ6), both mandatory, and
  no ``csv_sha256``: a version 6 manifest without either digest, or holding ``csv_sha256``, is
  refused as a manifest of another version (ADR 0002 AR11 (7)).
- **Version 5** (Stage 3, S3.3, ADR 0003) stays **readable** (owner decision 10 of
  1 December 2026): a described run whose table is ``plane_histograms.csv`` schema version 5,
  recorded by ``csv_sha256``. Reading it is not using it: the version 5 table is refused where
  it would be read (``RunInputs.open``: ``RUN_FOLDER_VERSION``, run preprocessing again; a new
  run recomputes every row), because no reader of version 5 exists (ADR 0008 PQ7).

In all of them, every file entry records its canonical ``channel_ids``, the narrow-range entries
name a channel by ID, the description entry records the channel coverage of every biological
repeat, and content verification is ``settings.verify_content``, with every file's
``content_sha256`` exactly when it is true.

A manifest of any other version (``"1"`` before v0.4.0, ``"2"`` and ``"3"`` of v0.4.0 and the
undescribed runs of v0.5.0, ``"4"`` of v0.5.1 with its schema version 4 table, or a later
one) is refused with :class:`UnsupportedVersionError`, which names the fix: run preprocessing
again. Nothing is converted. The writer writes version 8 only (:meth:`.manifest.RunManifest.to_dict`
refuses any other), so a written manifest always reads back.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from .description_record import KEY as DESCRIPTION_KEY
from .manifest_errors import ManifestFormatError
from .manifest_fields import recorded_flag

MANIFEST_VERSION = "8"
"""The version of every run manifest this package writes (its table is schema version 6)."""
VOLUMES_VERSION = "7"
"""The earlier version with every key of version 8 but the masks' content SHA-256 (#609)."""
CLOSED_VERSIONS = (MANIFEST_VERSION, VOLUMES_VERSION)
"""The versions with the checks, sizes and closed keys of Spec ADR 0009 and ADR 0010."""
TABLE_VERSION = "6"
"""The earlier version with the same table and digests, without version 7's keys (ADR 0008)."""
EARLIER_VERSION = "5"
"""The earlier version this package still reads (owner decision 10): its table is version 5."""
CONTENT_KEY = "content_sha256"
"""The key of a source's content SHA-256 in a manifest entry (``verify_content`` runs)."""
READ_VERSIONS = (MANIFEST_VERSION, VOLUMES_VERSION, TABLE_VERSION, EARLIER_VERSION)
"""The versions this package reads: the current one, 7, 6 and 5 (owner decision 10; ADR 0009)."""
READ_VERSIONS_TEXT = " or ".join(READ_VERSIONS)
"""The versions read, as a manifest's ``RUN_FOLDER_VERSION`` names them (``"8 or 7 or 6 or 5"``)."""
TABLE_DIGESTS = {
    MANIFEST_VERSION: ("histogram_table_sha256", "histogram_table_content_sha256"),
    VOLUMES_VERSION: ("histogram_table_sha256", "histogram_table_content_sha256"),
    TABLE_VERSION: ("histogram_table_sha256", "histogram_table_content_sha256"),
    EARLIER_VERSION: ("csv_sha256",),
}
"""The keys of the histogram table's digests in a manifest of each version read."""
RERUN = (
    "Run preprocessing again to write a current one. The description (morphobricks.toml) is kept. "
    "Nothing else can be taken from this run, so give again what you gave then: the axes, the "
    "images left out (Exclude), the masks folder and any setting you changed."
)
"""The fix of a manifest that cannot be read. The next run takes its inputs from the manifest of
the run before it (:func:`.run.reuse.read_previous`), which here it cannot read either."""


def recorded_or_current(data: dict) -> str:
    """Return the manifest data's version when it is one this package reads, else the current."""
    version = data.get("manifest_version")
    return version if version in TABLE_DIGESTS else MANIFEST_VERSION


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
            f"wrote it; this one reads versions {', '.join(map(repr, READ_VERSIONS))} only. Update "
            "morphobricks-preprocessing first. Do not run this version again into the same output "
            "folder: it would replace the newer run."
        )
    if version not in READ_VERSIONS:
        raise UnsupportedVersionError(
            f"Manifest version {version!r} is not supported: this version of preprocessing "
            f"reads versions {', '.join(map(repr, READ_VERSIONS))} only (older runs are "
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


def check_mask_content(masks: Mapping | None, version: str, verify_content: bool) -> None:
    """Refuse a manifest whose masks hold a content SHA-256 other than as its version says.

    Version 8: each exactly when ``verify_content`` is true; an earlier version: never.
    """
    hashed = verify_content and version == MANIFEST_VERSION
    files = (masks or {}).get("files", ())
    stray = [entry.get("path") for entry in files if (CONTENT_KEY in entry) != hashed]
    if stray:
        raise ValueError(
            f"a version {version} manifest holds a content_sha256 in "
            + ("every" if hashed else "no")
            + f" mask entry when verify_content is {str(verify_content).lower()}; the entry of "
            f"{stray[0]!r} does not agree"
        )


def is_later(version: object, known: str) -> bool:
    """Return whether a recorded version is a later one than ``known``, the one written here."""
    whole = isinstance(version, str) and version.isascii() and version.isdigit()
    return whole and int(version) > int(known)


def recorded_version(data: dict) -> str:
    """Return the version of manifest data, checked against its content verification.

    Parameters
    ----------
    data
        The manifest's JSON data.

    Returns
    -------
    str
        Its ``manifest_version``.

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
    if data["manifest_version"] not in READ_VERSIONS:  # before any other key is read
        check_version(data["manifest_version"], False, ())
    files = data["files"]
    check_version(
        data["manifest_version"],
        recorded_flag(data["settings"]["verify_content"], "verify_content"),
        [(entry.get("relative_path"), entry.get(CONTENT_KEY)) for entry in files],
        data.get(DESCRIPTION_KEY) is not None,
    )
    return data["manifest_version"]


def table_digests(data: dict, version: str) -> dict[str, str | None]:
    """Return the histogram table's digests a manifest of ``version`` records.

    Versions 8, 7 and 6: ``histogram_table_sha256`` and ``histogram_table_content_sha256``, both
    required, and no ``csv_sha256`` (ADR 0008: a manifest holding it, or missing either digest,
    is a manifest of another version). Versions 8 and 7: both null when no table was written (VC1).
    Version 5: its ``csv_sha256`` (no content digest).
    """
    keys = TABLE_DIGESTS[version]
    others = {key for held in TABLE_DIGESTS.values() for key in held if key not in keys}
    stray = [key for key in others if key in data]
    if stray:
        raise ManifestFormatError(
            f"The manifest says version {version} but holds {', '.join(stray)}, which a version "
            f"{version} manifest never records: it is a manifest of another version. {RERUN}"
        )
    values = [data[key] for key in keys]  # a missing digest: KeyError, refused as incomplete
    if version in CLOSED_VERSIONS and values == [None, None]:
        return dict.fromkeys(keys)
    if any(not isinstance(value, str) or len(value) != 64 for value in values):
        raise ManifestFormatError(
            f"The manifest's {', '.join(keys)} must be SHA-256 digests (64 hexadecimal "
            f"characters). {RERUN}"
        )
    if version != EARLIER_VERSION:
        return {"histogram_table_sha256": values[0], "histogram_table_content_sha256": values[1]}
    return {"histogram_table_sha256": values[0], "histogram_table_content_sha256": None}
