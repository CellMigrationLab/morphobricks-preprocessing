"""The run manifest version: version 7 is written; versions 7, 6 and 5 are read (contract §9).

A manifest's ``manifest_version`` says what its rows were checked against, so that a reader
that does not know a rule refuses the manifest rather than read it under a weaker one.

- **Version 7** (Spec ADR 0010, after v0.10.0) is the one written: version 6 with volumes. Every
  file entry records ``shape``, ``z_count``, ``t_count``, ``c_count``, ``image_kind``,
  ``plane_statistics``, ``plane_count`` (physical planes) and ``statistics_rows``, and its
  ``pixel_sizes`` with an ``unknown`` source and the derived ``reason``; the manifest records
  ``checks`` and ``statistics_artifacts`` (:mod:`.manifest_volume`). A run whose images are all
  volumes writes no histogram or QC table: both digests and ``image_qc`` are present and null
  (VC1). Only version 7 is used by ``RunInputs``: an older run is refused with
  ``RUN_FOLDER_VERSION`` (run preprocessing again), so no reader infers a Z extent from
  histogram rows again. Versions 6 and 5 are still **read** for the inputs a new run takes from
  the earlier one (its axis roles, settings and rows), never handed to a brick.
- **Version 6** (Spec ADR 0008, v0.10.0): a described run's manifest whose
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

In both, every file entry records its canonical ``channel_ids``, the narrow-range entries name
a channel by ID, the description entry records the channel coverage of every biological
repeat, and content verification is ``settings.verify_content``, with every file's
``content_sha256`` exactly when it is true.

A manifest of any other version (``"1"`` before v0.4.0, ``"2"`` and ``"3"`` of v0.4.0 and the
undescribed runs of v0.5.0, ``"4"`` of v0.5.1 with its schema version 4 table, or a later
one) is refused with :class:`UnsupportedVersionError`, which names the fix: run preprocessing
again. Nothing is converted. The writer writes version 6 only (:meth:`.manifest.RunManifest.to_dict`
refuses any other), so a written manifest always reads back.
"""

from __future__ import annotations

from collections.abc import Iterable

from .description_record import KEY as DESCRIPTION_KEY
from .manifest_fields import recorded_flag

MANIFEST_VERSION = "7"
"""The version of every run manifest this package writes (Spec ADR 0010: volumes)."""
PARQUET_VERSION = "6"
"""The version written by v0.10.0 (Spec ADR 0008): read for a new run's inputs, refused by
``RunInputs`` (it records no acquisition sizes, so a volume would read as one plane)."""
EARLIER_VERSION = "5"
"""The earlier version this package still reads (owner decision 10): its table is version 5."""
CONTENT_KEY = "content_sha256"
"""The key of a source's content SHA-256 in a manifest entry (``verify_content`` runs)."""
READ_VERSIONS = (MANIFEST_VERSION, PARQUET_VERSION, EARLIER_VERSION)
"""The versions this package reads: the current one, 6 and 5 (owner decision 10)."""
TABLE_DIGESTS = {
    MANIFEST_VERSION: ("histogram_table_sha256", "histogram_table_content_sha256"),
    PARQUET_VERSION: ("histogram_table_sha256", "histogram_table_content_sha256"),
    EARLIER_VERSION: ("csv_sha256",),
}
"""The keys of the histogram table's digests in a manifest of each version read."""
RERUN = "Run preprocessing again on the experiment (after describing it) to write a current one."
"""The fix an old manifest's refusal names."""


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
        the message says to run preprocessing again.
    ValueError
        If the manifest carries no ``experiment_description`` (every run is described), or if
        its entries hold a ``content_sha256`` other than exactly when ``verify_content`` is true.
    """
    if version not in READ_VERSIONS:
        raise UnsupportedVersionError(
            f"Manifest version {version!r} is not supported: this version of preprocessing "
            f"reads versions {MANIFEST_VERSION!r}, {PARQUET_VERSION!r} and {EARLIER_VERSION!r} "
            f"only (older runs are not converted). {RERUN}"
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
