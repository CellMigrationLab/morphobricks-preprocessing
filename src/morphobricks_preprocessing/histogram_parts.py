"""Read ``plane_histograms.parquet`` in parts of a bounded size (roadmap A3).

Normalization's reader (:func:`morphobricks_normalization.parquet_io.read_with_content_sha256`)
returns every row of the table at once, each channel as a dense histogram (65,536 counts and
their representative values for 16-bit images, about 1 MiB per channel and plane): about
3.6 GiB for 600 three-channel 16-bit images, measured
(``tools/benchmark_histogram_parts.py``). The mask step's page needs every row only once, in
file order, so it reads them here in parts:

- :func:`record_parts` yields the rows as :class:`~morphobricks_normalization.records.PlaneRecord`
  lists of at most :func:`part_rows` rows, each part checked by normalization's own row checks
  with the state of the rows before it (bin count, repeated planes, each image's channels; Spec
  ADR 0008 PQ4), so a part is refused exactly when the whole table is;
- :func:`content_sha256_in_parts` is the table's content digest (PQ6), column by column and part
  by part, the bytes :func:`morphobricks_normalization.content_digest.content_sha256_of` hashes.

Only a table that passes every check is digested. Any error is :class:`PartsUnusable`: the
caller reads the table whole instead, so a refusal names the row and rule normalization's
reader names (the order in which a table breaking several rules is refused depends on its
parts). Nothing is written.

Both functions use normalization's row checks and serialiser (public since v0.12.1), reviewed for
the version :data:`REVIEWED_NORMALIZATION` only: with any other installed version (a new whole-table
rule would be missed here) they raise :class:`PartsUnusable` and the table is read whole. A pin bump
fails ``tests/test_histogram_parts.py`` until this module is reviewed again and the constant moved.
A renamed or changed internal (``AttributeError``, ``TypeError``) is :class:`PartsUnusable` too.
Only modules are imported from normalization here, so a removed name never breaks importing this
module.
"""

from __future__ import annotations

import hashlib
import struct
from collections.abc import Iterator
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from morphobricks_normalization import content_digest, parquet_io, table_format, table_rows

REVIEWED_NORMALIZATION = "0.13.0a1"
"""The morphobricks-normalization version whose row checks, digest serialiser and merging
(``pooling.merge_counts``) this module and :mod:`.histogram_pools` were reviewed against."""

PART_BYTES = 64 * 2**20
"""The dense histograms of one part at most, in bytes: the counts and their representative
values (8 bytes each) of every channel of its rows."""
_BYTES_PER_BIN = 16


class PartsUnusable(Exception):
    """The table cannot be read in parts here: read it whole, which says why if it is refused."""


def part_rows(channels: int, bin_count: int, budget: int) -> int:
    """Return the rows of one part: as many as fit ``budget``, at least one."""
    per_row = max(1, channels) * max(1, bin_count) * _BYTES_PER_BIN
    return max(1, budget // per_row)


def check_reviewed() -> None:
    """Raise :class:`PartsUnusable` unless the installed normalization is the reviewed one."""
    try:
        found = version("morphobricks-normalization")
    except PackageNotFoundError:
        found = "not installed as a distribution"
    if found != REVIEWED_NORMALIZATION:
        raise PartsUnusable(
            f"morphobricks-normalization {found} is not the version this reader was reviewed "
            f"against ({REVIEWED_NORMALIZATION})"
        )


def record_parts(
    path: str | Path, budget: int | None = None
) -> Iterator[tuple[tuple[str, ...], list[object]]]:
    """Yield the header's channel IDs and the checked rows of each part, in file order.

    ``budget`` bounds the dense histograms of one part, in bytes (None: :data:`PART_BYTES`).

    Raises
    ------
    PartsUnusable
        For a file that is not Parquet, cannot be read, or breaks a rule of the table: no
        row after the part that breaks it is yielded.
    """
    check_reviewed()
    file = _open(path)
    try:
        first = next(file.iter_batches(batch_size=1), None)
        pa, _ = parquet_io.pyarrow_modules()
        head = pa.Table.from_batches([first] if first is not None else [], schema=file.schema_arrow)
        ids, _ = table_rows.check_table(head, path)  # the header, and the first row's version
        bins = int(head.column("bin_count")[0].as_py())
        rows = part_rows(len(ids), bins, PART_BYTES if budget is None else budget)
        state, start = table_rows.TableCheckState(), 0
        for batch in file.iter_batches(batch_size=rows):
            records = table_rows.check_batch_records(batch, ids, path, start, state)
            start += batch.num_rows
            yield ids, records
    except (table_format.PlaneHistogramsError, *_errors()) as exc:
        raise PartsUnusable(f"{type(exc).__name__}: {exc}") from exc
    finally:
        file.close()


def checked_content_sha256(path: str | Path) -> str:
    """Return ``parquet_io.content_sha256`` of a table: every row checked, then its digest (#77).

    Both are done part by part, so the memory does not grow with the number of images. A table
    that cannot be read so (:class:`PartsUnusable`) is read whole, which says why it is refused.
    """
    rows = 1
    try:
        for _, records in record_parts(path):
            rows = max(rows, len(records))
        return content_sha256_in_parts(path, rows)
    except PartsUnusable:
        return parquet_io.content_sha256(path)


def content_sha256_in_parts(path: str | Path, rows: int) -> str:
    """Return the content digest of a checked table (ADR 0008 PQ6), reading ``rows`` at a time.

    The bytes hashed are those of :func:`morphobricks_normalization.content_digest.
    content_sha256_of`: the preamble, the row and column counts, then every column in file order
    (its name, its type code and every row's value), here one part of one column at a time.

    Raises
    ------
    PartsUnusable
        For a file that cannot be read.
    """
    check_reviewed()
    file = _open(path)
    try:
        schema = file.schema_arrow
        digest = hashlib.sha256(content_digest.CONTENT_PREAMBLE)
        digest.update(struct.pack("<QQ", file.metadata.num_rows, len(schema.names)))
        for column in schema:
            kind = table_rows.type_name(column.type)
            name = column.name.encode("utf-8")
            code = content_digest.TYPE_CODES[kind]
            digest.update(struct.pack("<Q", len(name)) + name + struct.pack("<B", code))
            for batch in file.iter_batches(batch_size=max(1, rows), columns=[column.name]):
                digest.update(_column_bytes(batch.column(0), kind))
    except (KeyError, *_errors()) as exc:
        raise PartsUnusable(f"{type(exc).__name__}: {exc}") from exc
    finally:
        file.close()
    return digest.hexdigest()


def _column_bytes(chunk: object, kind: str) -> bytes:
    """Return one part of a column as :func:`content_digest.content_sha256_of` serialises it."""
    return content_digest.column_chunk_bytes(chunk, kind)


def _open(path: str | Path) -> object:
    """Return the file as a ``pyarrow.parquet.ParquetFile``; refuse one that is not Parquet."""
    try:
        with open(path, "rb") as handle:
            if handle.read(len(parquet_io.PARQUET_MAGIC)) != parquet_io.PARQUET_MAGIC:
                raise PartsUnusable(f"{path} is not a Parquet file")
        _, pq = parquet_io.pyarrow_modules()
        return pq.ParquetFile(path)
    except _errors() as exc:
        raise PartsUnusable(f"{type(exc).__name__}: {exc}") from exc


def _errors() -> tuple[type[BaseException], ...]:
    """Return the errors that send the table to the whole read.

    Those a damaged Parquet file raises while it is read (as normalization's reader), and those
    of a normalization internal renamed or changed since it was reviewed.
    """
    pa, _ = parquet_io.pyarrow_modules()
    return (pa.ArrowException, OSError, ValueError, AttributeError, TypeError, ImportError)


__all__ = [
    "PART_BYTES",
    "REVIEWED_NORMALIZATION",
    "PartsUnusable",
    "check_reviewed",
    "checked_content_sha256",
    "content_sha256_in_parts",
    "part_rows",
    "record_parts",
]
