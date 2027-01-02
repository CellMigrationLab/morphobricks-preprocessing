"""The image measures of the report page: every recorded one, in the details of two sections.

Those of sharpness are in the section on focus, the others in the one on images unlike the others
(:data:`.report_page_qc.SHARPNESS`). Descriptive only: none is judged here. Pure.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from statistics import median

from ._report_text import texts
from .image_qc import METRICS
from .image_qc_record import IMAGE_QC_FILENAME
from .image_qc_table import IDENTITY, QcRow
from .report_kit import esc, folded, note_html, table_html, tabs_html
from .report_page_data import csv_link
from .report_page_legends import kind_of, planes, plot_legend, points
from .report_page_model import PageInputs
from .report_page_plots import Cluster, Figures, Point, cluster_sizes, drawn_note, figure_block
from .report_page_qc import SHARPNESS, metric_info
from .stack_sum import summed

say = texts("measures")

_CONDITION = IDENTITY.index("condition")
_REPEAT = IDENTITY.index("biological_repeat")
_Z, _T = IDENTITY.index("z"), IDENTITY.index("t")


def measures_html(inputs: PageInputs, figures: Figures, sharpness: bool) -> str:
    """Return the measures of ``sharpness``, or the others: one tab each, one figure a channel."""
    rows = inputs.qc_rows
    if summed(inputs.run_report):  # of sums: not in the table, and no sharpness
        return ""
    if rows is None:
        return note_html(inputs.qc_note) if inputs.qc_note else ""
    if all(getattr(r.qc, m, None) is None for r in rows for m in METRICS):
        return note_html(say("no_measure"))
    metrics = list(METRICS) + sorted({m for r in rows for m, _ in r.qc.reasons if m not in METRICS})
    noted = list(zip(rows, _notes(rows), strict=True))
    panels = [
        (metric_info(m).name, _metric_panel(m, noted, figures, inputs))
        for m in metrics
        if (m in SHARPNESS) == sharpness
    ]
    body = note_html(say("intro"))
    body += note_html(say("blocks")) if any(r.read_in_blocks for r in rows) else ""
    tabs = tabs_html(f"qc-{'sharp' if sharpness else 'other'}", panels, "Measures")
    return folded(say("title")[sharpness], body + tabs)


def _notes(rows: Sequence[QcRow]) -> list[str]:
    """Return what the point of each row says of its plane, made once for all metrics."""
    deep = any((r.identity[_Z], r.identity[_T]) != ("0", "0") for r in rows)  # films or Z-stacks
    in_blocks, notes = say("read_blocks"), []
    for row in rows:
        z, t = int(row.identity[_Z]) + 1, int(row.identity[_T]) + 1
        note = [say("plane_place", z=z, t=t)] if deep else []
        notes.append(", ".join(note + [in_blocks] * row.read_in_blocks))
    return notes


def _metric_panel(
    metric: str, noted: Sequence[tuple[QcRow, str]], figures: Figures, inputs: PageInputs
) -> str:
    """Return one metric's panel: what it is, its blanks, one figure per channel.

    ``noted`` are the rows, each with what its point says of the plane (:func:`_notes`).
    """
    info = metric_info(metric)
    head = (
        f"<p><strong>{esc(info.name)}</strong> (<code>{esc(metric)}</code>, "
        f"{esc(info.value_range)}): {esc(info.definition)}</p>"
        f'<p class="note">{esc(info.limits)}</p>'
    )
    reasons = Counter(why for r, _ in noted for m, why in r.qc.reasons if m == metric)
    if reasons:
        head += note_html(
            say("blank_recorded_reasons")
            + ", ".join(f"{why} ({n})" for why, n in sorted(reasons.items()))
            + "."
        )
    by_channel: dict[str, dict[tuple[str, str], list[Point]]] = defaultdict(dict)
    for row, note in noted:
        value = getattr(row.qc, metric, None)
        if value is None:
            continue
        key = (row.identity[_CONDITION], row.identity[_REPEAT])
        point = Point(
            float(value), figures.name(row.relative_path), note, in_blocks=row.read_in_blocks
        )
        by_channel[row.key[1]].setdefault(key, []).append(point)
    if not by_channel:
        return head + note_html(say("no_plane_value"))
    tabs = []
    for channel in sorted(by_channel):
        found = by_channel[channel]
        clusters = [
            Cluster(inputs.condition(c), inputs.repeat(c, r), tuple(found[(c, r)]))
            for c, r in sorted(found, key=lambda key: inputs.repeat_order(*key))
        ]
        figure_id = f"qc-{len(figures.specs)}"
        drawn, total, left_out = figures.add(
            figure_id, f"{info.name}, {channel}", clusters, info.log_scale
        )
        how = say("qc_plot") + (say("qc_plot_log") if info.log_scale else "")
        if parts := any(p.in_blocks for k in clusters for p in k.points):
            how += say("qc_plot_squares")
        how += drawn_note(drawn, total, left_out, "planes") + say("qc_plot_file")
        marks = [m for m, seen in (("blocks", parts), ("log", info.log_scale)) if seen]
        figure = points(
            f"{info.name}, {channel}",
            cluster_sizes(clusters, info.log_scale),
            marks,
            (kind if (kind := kind_of(inputs)) == "field" else "plane", ""),
            drawn < total,
        )
        named = {p.name for k in clusters for p in k.points}
        figure += planes(len(named), sum(len(k.points) for k in clusters))
        block = figure_block(figure_id, plot_legend(how, figure)) if total > 1 else ""
        tabs.append((channel, block + _qc_table(clusters)))
    link = csv_link(inputs, IMAGE_QC_FILENAME, say("qc_all"))
    return head + tabs_html(f"qc-{metric}", tabs, "Channels") + link


def _qc_table(clusters: Sequence[Cluster]) -> str:
    """Return the figure's numbers per condition and biological repeat: count, median, range."""
    rows = []
    for cluster in clusters:
        values = sorted(p.value for p in cluster.points)
        rows.append(
            (
                cluster.condition,
                cluster.repeat,
                len(values),
                sum(1 for p in cluster.points if p.in_blocks),
                f"{median(values):.6g}",
                f"{values[0]:.6g}",
                f"{values[-1]:.6g}",
            )
        )
    headers = say("qc_columns")
    return table_html((*headers, "highest"), rows, numeric=(2, 3, 4, 5, 6), where="image_qc.csv")


__all__ = ["measures_html"]
