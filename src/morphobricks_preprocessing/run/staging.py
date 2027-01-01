"""Per-file staging of a run's rows, so an interrupted run resumes (design v0.4 §1).

As soon as a run has read one file, its rows are staged in the output folder's staging
folder ``.staging``: the rows as a small ``<stem>.parquet``, a ``plane_histograms.parquet``
table of that file's rows written with the normalization brick's writer (the same writer and
reader as the published table, Spec ADR 0008, so a resumed row is the row the run would
compute and passes every check of the table; owner decision of 1 December 2026, after the
staging measurement on JUMP Target2 and a 2,000-file tree), and its image QC rows as a small
``image_qc.csv`` (contract §19); then a JSON record naming the file, its row key
(:class:`.fingerprint.RowKey`: fingerprint, labels, axes, roles, ``axes_from``, read path,
bins and histogram settings, and in a ``verify_content`` run the content SHA-256), the
pixel type, the table's schema version, the versions of the two packages that compute
rows and the version of the QC metrics, the planes whose range check failed, the image's
small copies of its channels (:mod:`..small_copy`), and the SHA-256
of the two rows files (integrity of the staged files). The record is written last, so a
staged entry without one is incomplete and never used.

The next run (after a crash, a kill or a lost Colab session) reuses a staged file's rows
only when everything its record names is what that run would read now; anything else is
discarded and reported, never reused (a staging version 2 record, with CSV rows, included).
The staging folder is removed once a run publishes; a run that stops keeps it, so the next
one resumes. Publication itself stays atomic (:mod:`.generation`), and a ``full`` run reuses
no staged row. The published table is written once, at publication, from every file's rows.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from morphobricks_normalization.parquet_io import read_plane_histograms, write_plane_histograms
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.table_format import SCHEMA_VERSION, PlaneHistogramsError

from .._io import write_text_atomic
from ..fingerprint import RowKey
from ..image_qc import QC_VERSION
from ..image_qc_table import QcRow, read_image_qc, write_image_qc
from ..manifest import NarrowRange, file_sha256
from ..small_copy import SmallCopy, packed, unpacked
from ..versions import row_versions
from .reuse import compact_row

logger = logging.getLogger(__name__)

STAGING_FOLDER = ".staging"
"""The staging folder in the output folder (removed once a run publishes)."""
STAGING_VERSION = "5"
"""Version 5 added how far a film moves; version 4 added the bright spots to the small copies;
version 3 stages the rows as Parquet
(``<stem>.parquet``, schema version 6); version 2 added the image QC rows. A record of another
version is discarded (rows read again)."""
ROWS_SUFFIX = ".parquet"
"""The suffix of a staged rows file."""
QC_SUFFIX = ".qc.csv"
"""The suffix of a staged image QC rows file."""
_EARLIER_ROWS_SUFFIX = ".csv"
"""The rows files of staging version 1 and 2 (``plane_histograms.csv`` rows), removed."""


@dataclass(frozen=True)
class StagedFile:
    """One file's staged rows.

    Attributes
    ----------
    relative_path
        The image, relative to the experiment folder.
    key
        What the rows depend on (:func:`staging_key`), as JSON data.
    records
        Its rows, one per XYC plane.
    narrow
        Its channel planes whose range check found the central range too narrow.
    qc
        Its image QC rows (contract §19).
    light
        The small copies of its channels (:func:`..small_copy.packed`).
    """

    relative_path: str
    key: dict
    records: tuple[PlaneRecord, ...]
    narrow: tuple[NarrowRange, ...]
    qc: tuple[QcRow, ...] = ()
    light: Mapping[str, SmallCopy] = field(default_factory=dict)


def staging_key(key: RowKey, dtype: str) -> dict:
    """Return everything a file's staged rows depend on, as JSON data.

    Parameters
    ----------
    key
        The file's row key with the run's settings.
    dtype
        The experiment's pixel type.

    Returns
    -------
    dict
        The row key (with the content SHA-256 only in a ``verify_content`` run), the pixel
        type, the table's schema version, the version of the QC metrics and the versions of
        the packages that compute rows, normalised through JSON so it compares with a record.
    """
    row = asdict(key)
    for name in ("content_sha256", "block_limit"):
        if row[name] is None:  # not a verify_content run, or read whole: the key as before
            del row[name]
    data = {
        "row_key": row,
        "dtype": dtype,
        "schema_version": str(SCHEMA_VERSION),
        "qc_version": QC_VERSION,
        "versions": row_versions(),
    }
    return json.loads(json.dumps(data, sort_keys=True))


def stage_file(
    output: Path,
    key: dict,
    records: Sequence[PlaneRecord],
    narrow: Sequence[NarrowRange],
    qc: Sequence[QcRow],
    light: Mapping[str, SmallCopy],
) -> None:
    """Stage one file's rows: its rows files first, then the record naming them.

    Parameters
    ----------
    output
        The output folder (its lock held).
    key
        :func:`staging_key` of the file as it was read.
    records, narrow, qc, light
        Its rows, its narrow-range checks, its image QC rows and its small copies.
    """
    folder = output / STAGING_FOLDER
    folder.mkdir(exist_ok=True)
    relative = records[0].source_relative_path
    stem = _stem(relative)
    # The file's own channel IDs: a staged file is read back on its own, never merged as bytes.
    ids = sorted({channel for record in records for channel in record.channels})
    rows = write_plane_histograms(list(records), folder / f"{stem}{ROWS_SUFFIX}", channel_ids=ids)
    qc_rows = write_image_qc(qc, folder / f"{stem}{QC_SUFFIX}")
    record = {
        "staging_version": STAGING_VERSION,
        "relative_path": relative,
        "key": key,
        "rows_sha256": file_sha256(rows),
        "qc_sha256": file_sha256(qc_rows),
        "narrow_histogram_ranges": [entry.to_dict() for entry in narrow],
        "light": packed(light),
    }
    write_text_atomic(folder / f"{stem}.json", json.dumps(record, sort_keys=True) + "\n")


def load_staged(output: Path) -> tuple[dict[str, StagedFile], dict[str, str]]:
    """Read every staged file of an earlier, interrupted run.

    Parameters
    ----------
    output
        The output folder.

    Returns
    -------
    tuple
        ``({relative path: StagedFile}, {image: why it was discarded})`` (the record's
        file name when it does not name its image). A record that
        cannot be read, or whose rows file is missing or not the one it names, is
        discarded (and removed); a rows file without its record (a run killed between the
        two writes) is removed without a report: it was never staged.
    """
    folder = output / STAGING_FOLDER
    staged: dict[str, StagedFile] = {}
    discarded: dict[str, str] = {}
    if not folder.is_dir():
        return staged, discarded
    for path in sorted(folder.glob("*.json")):
        try:
            found = _read_staged(path)
        except (OSError, ValueError, KeyError, TypeError, PlaneHistogramsError) as exc:
            logger.warning("Cannot read the staged rows %s", path, exc_info=True)
            discarded[_staged_name(path)] = f"its staged rows could not be read ({exc})"
            _remove(path)
            continue
        staged[found.relative_path] = found
    named = {_stem(rel) for rel in staged}
    for rows in [*folder.glob(f"*{ROWS_SUFFIX}"), *folder.glob("*.csv")]:
        stem = rows.name.split(".", 1)[0]  # <stem>.parquet, <stem>.qc.csv (and a v2 <stem>.csv)
        if stem not in named:
            _remove(folder / f"{stem}.json")
    return staged, discarded


def discard_staged(output: Path, relative_path: str) -> None:
    """Remove one file's staged rows (record first, so nothing half-staged is left).

    Parameters
    ----------
    output
        The output folder.
    relative_path
        The image.
    """
    _remove(output / STAGING_FOLDER / f"{_stem(relative_path)}.json")


def clear_staging(output: Path) -> None:
    """Remove the staging folder, once a run has published.

    Parameters
    ----------
    output
        The output folder.
    """
    folder = output / STAGING_FOLDER
    if not folder.exists():
        return
    try:
        shutil.rmtree(folder)
    except OSError:
        # Its rows are in the published table; the next run discards what is left.
        logger.warning("Cannot remove the staging folder %s", folder, exc_info=True)


def _read_staged(path: Path) -> StagedFile:
    """Read one staged record and its rows, checking the rows are the ones it names."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["staging_version"] != STAGING_VERSION:
        raise ValueError(f"staging version {data['staging_version']!r}")
    relative = str(data["relative_path"])
    rows = path.with_suffix(ROWS_SUFFIX)
    if path.stem != _stem(relative) or file_sha256(rows) != data["rows_sha256"]:
        raise ValueError("its rows file is not the one it names")
    records = tuple(map(compact_row, read_plane_histograms(rows)))  # held until publication (#77)
    if not records or any(r.source_relative_path != relative for r in records):
        raise ValueError("its rows are not the file's")
    qc_rows = path.with_suffix(QC_SUFFIX)
    if file_sha256(qc_rows) != data["qc_sha256"]:
        raise ValueError("its image QC rows file is not the one it names")
    qc = tuple(read_image_qc(qc_rows))
    keys = {(r.plane_id, channel) for r in records for channel in r.channels}
    if sorted(row.key for row in qc) != sorted(keys):
        raise ValueError("its image QC rows are not its rows'")
    narrow = tuple(NarrowRange.from_dict(e) for e in data["narrow_histogram_ranges"])
    light = unpacked(data["light"])
    if set(light) != {channel for _, channel in keys}:
        raise ValueError("its small copies are not its rows'")
    return StagedFile(relative, dict(data["key"]), records, narrow, qc, light)


def _staged_name(record: Path) -> str:
    """Return the image a staged record names, or the record's file name when unreadable."""
    try:
        relative = json.loads(record.read_text(encoding="utf-8"))["relative_path"]
    except (OSError, ValueError, KeyError, TypeError):
        return record.name
    if isinstance(relative, str) and record.stem == _stem(relative):
        return relative
    return record.name


def _remove(record: Path) -> None:
    """Remove a staged record (first) and its rows files, of this staging version or earlier."""
    record.unlink(missing_ok=True)
    for suffix in (ROWS_SUFFIX, QC_SUFFIX, _EARLIER_ROWS_SUFFIX):
        record.with_suffix(suffix).unlink(missing_ok=True)


def _stem(relative_path: str) -> str:
    """Return the file name of a staged file (its path may hold folders and any letters)."""
    return hashlib.sha256(relative_path.encode("utf-8")).hexdigest()[:32]
