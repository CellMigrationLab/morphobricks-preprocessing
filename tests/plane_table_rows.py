"""Test helper: the rows of a ``plane_histograms.parquet`` (schema version 6) as text cells.

Tests that compare a table's values with text goldens read it through :func:`text_rows`: every
plane and channel column as the text version 5 wrote (integers in decimal, the limits as
stored, null as ``""``), and each listed channel's dense counts as the version 5 per-bin
columns ``Histogram_Count_<ID>_<NNNNN>`` (absent channels have none). Only a view for tests:
the table itself has no per-bin columns (Spec ADR 0008 PQ2).
"""

import pyarrow.parquet as pq
from morphobricks_normalization.table_format import header_channels


def _text(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return repr(value + 0.0)
    return str(value)


def text_rows(path):
    """Return one ``{column: text}`` per row, with the dense per-bin columns of each channel."""
    table = pq.read_table(path)
    ids = header_channels(table.column_names)
    rows = []
    for row in table.to_pylist():
        out = {
            name: _text(value)
            for name, value in row.items()
            if not name.startswith(("Histogram_Bins_", "Histogram_Counts_"))
        }
        for channel in ids:
            bins, counts = row[f"Histogram_Bins_{channel}"], row[f"Histogram_Counts_{channel}"]
            if bins is None:
                continue
            dense = [0] * row["bin_count"]
            for index, count in zip(bins, counts, strict=True):
                dense[index] = count
            out.update({f"Histogram_Count_{channel}_{i:05d}": str(n) for i, n in enumerate(dense)})
        rows.append(out)
    return rows


def edit_table(path, change):
    """Rewrite a table in place: ``change(columns)`` edits ``{name: [values]}`` (no checks)."""
    import pyarrow as pa

    table = pq.read_table(path)
    columns = {name: table.column(name).to_pylist() for name in table.column_names}
    change(columns)
    arrays = [pa.array(columns[f.name], type=f.type) for f in table.schema]
    pq.write_table(pa.Table.from_arrays(arrays, schema=table.schema), path)
    return path
