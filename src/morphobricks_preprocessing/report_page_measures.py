"""The image measures of the report page: each recorded one in numbers, in the details.

Those of sharpness are in the section on focus, the others in the one on images unlike the others
(:data:`.report_page_qc.SHARPNESS`). Every value of every image is in ``image_qc.csv``, which the
page links to. Descriptive only: none is judged here. Pure.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from statistics import median

from ._report_text import texts
from .image_qc import METRICS
from .image_qc_record import IMAGE_QC_FILENAME
from .image_qc_table import QcRow
from .report_kit import folded, list_html, note_html, table_html
from .report_page_data import csv_link
from .report_page_model import PageInputs
from .report_page_qc import SHARPNESS, metric_info
from .stack_sum import summed

say = texts("measures")


def measures_html(inputs: PageInputs, sharpness: bool) -> str:
    """Return the measures of ``sharpness``, or the others: their range, and what each one is."""
    rows = inputs.qc_rows
    if summed(inputs.run_report):  # of sums: not in the table, and no sharpness
        return ""
    if rows is None:
        return note_html(inputs.qc_note) if inputs.qc_note else ""
    if all(getattr(r.qc, m, None) is None for r in rows for m in METRICS):
        return note_html(say("no_measure"))
    more = sorted({m for r in rows for m, _ in r.qc.reasons if m not in METRICS})
    metrics = [m for m in (*METRICS, *more) if (m in SHARPNESS) == sharpness]
    body = list_html([say("intro"), say("where"), *_blanks(rows, metrics)])
    body += csv_link(inputs, IMAGE_QC_FILENAME, say("all"))
    body += table_html(say("columns"), _ranges(rows, metrics), numeric=(2, 3, 4, 5))
    told = [
        (i.name, i.metric, i.definition, i.value_range, i.limits) for i in map(metric_info, metrics)
    ]
    body += table_html(say("definition_columns"), told, fold=say("definitions"))
    return folded(say("title")[sharpness], body)


def _blanks(rows: Sequence[QcRow], metrics: Sequence[str]) -> list[str]:
    """Return the line on blank values with their recorded reasons; none without any."""
    reasons = Counter((m, why) for r in rows for m, why in r.qc.reasons if m in metrics)
    each = [f"{metric_info(m).name}, {why} ({n:,})" for (m, why), n in sorted(reasons.items())]
    return [say("blank", each="; ".join(each))] if each else []


def _ranges(rows: Sequence[QcRow], metrics: Sequence[str]) -> list[tuple[object, ...]]:
    """Return one line for each measure and channel: how many values, and their range."""
    values: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in rows:
        for metric in metrics:
            if (value := getattr(row.qc, metric, None)) is not None:
                values[metric, row.key[1]].append(float(value))
    lines = []
    for metric in metrics:
        for channel in sorted({c for m, c in values if m == metric}):
            own = values[metric, channel]
            numbers = (f"{v:.6g}" for v in (min(own), median(own), max(own)))
            lines.append((metric_info(metric).name, channel, len(own), *numbers))
    return lines


__all__ = ["measures_html"]
