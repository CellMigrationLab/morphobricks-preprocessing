"""Read ``plane_histograms.parquet`` in parts of a bounded size (roadmap A3).

Normalization's reader (:func:`morphobricks_normalization.parquet_io.read_with_content_sha256`)
returns every row of the table at once, each channel as a dense histogram (65,536 counts and
their representative values for 16-bit images, about 1 MiB per channel and plane): about
2.5 GiB for 600 three-channel images. The mask step's page needs every row only once, in file
order, so it reads them here in parts:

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
"""

from __future__ import annotations

import hashlib
import struct
from collections.abc import Iterator
from pathlib import Path

from morphobricks_normalization import content_digest, table_rows
from morphobricks_normalization.parquet_io import PARQUET_MAGIC, pyarrow_modules
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.table_format import PlaneHistogramsError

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


def record_parts(
    path: str | Path, budget: int | None = None
) -> Iterator[tuple[tuple[str, ...], list[PlaneRecord]]]:
    """Yield the header's channel IDs and the checked rows of each part, in file order.

    ``budget`` bounds the dense histograms of one part, in bytes (None: :data:`PART_BYTES`).

    Raises
    ------
    PartsUnusable
        For a file that is not Parquet, cannot be read, or breaks a rule of the table: no
        row after the part that breaks it is yielded.
    """
    file = _open(path)
    try:
        first = next(file.iter_batches(batch_size=1), None)
        pa, _ = pyarrow_modules()
        head = pa.Table.from_batches([first] if first is not None else [], schema=file.schema_arrow)
        ids, _ = table_rows.check_table(head, path)  # the header, and the first row's version
        bins = int(head.column("bin_count")[0].as_py())
        rows = part_rows(len(ids), bins, PART_BYTES if budget is None else budget)
        state, start = table_rows._TableState(), 0
        for batch in file.iter_batches(batch_size=rows):
            records = table_rows._batch_records(batch, ids, path, start, state)
            start += batch.num_rows
            yield ids, records
    except (PlaneHistogramsError, *_arrow_errors()) as exc:
        raise PartsUnusable(str(exc)) from exc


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
    file = _open(path)
    schema = file.schema_arrow
    digest = hashlib.sha256(content_digest.CONTENT_PREAMBLE)
    digest.update(struct.pack("<QQ", file.metadata.num_rows, len(schema.names)))
    try:
        for column in schema:
            kind = table_rows.type_name(column.type)
            name = column.name.encode("utf-8")
            code = content_digest.TYPE_CODES[kind]
            digest.update(struct.pack("<Q", len(name)) + name + struct.pack("<B", code))
            for batch in file.iter_batches(batch_size=max(1, rows), columns=[column.name]):
                digest.update(_column_bytes(batch.column(0), kind))
    except _arrow_errors() as exc:
        raise PartsUnusable(str(exc)) from exc
    return digest.hexdigest()


def _column_bytes(chunk: object, kind: str) -> bytes:
    """Return one part of a column as :func:`content_digest.content_sha256_of` serialises it."""
    if kind in content_digest._NUMBERS:
        return content_digest._number_bytes(chunk, content_digest._NUMBERS[kind])
    if kind == content_digest.STRING:
        return content_digest._string_bytes(chunk.to_pylist())
    return content_digest._list_bytes(chunk, content_digest._ELEMENTS[kind])


def _open(path: str | Path) -> object:
    """Return the file as a ``pyarrow.parquet.ParquetFile``; refuse one that is not Parquet."""
    try:
        with open(path, "rb") as handle:
            if handle.read(len(PARQUET_MAGIC)) != PARQUET_MAGIC:
                raise PartsUnusable(f"{path} is not a Parquet file")
        _, pq = pyarrow_modules()
        return pq.ParquetFile(path)
    except (OSError, *_arrow_errors()) as exc:
        raise PartsUnusable(str(exc)) from exc


def _arrow_errors() -> tuple[type[BaseException], ...]:
    """Return the errors a damaged Parquet file raises while it is read (as normalization's)."""
    pa, _ = pyarrow_modules()
    return (pa.ArrowException, OSError, ValueError)


__all__ = ["PART_BYTES", "PartsUnusable", "content_sha256_in_parts", "part_rows", "record_parts"]
