"""HTML for the notebook: issues, labels, axis roles, tiles and help lines."""

from __future__ import annotations

import html
from collections.abc import Iterable, Sequence

from morphobricks_normalization.dtypes import MAX_BIN_COUNT, MIN_FLOAT_BIN_COUNT, is_integer

from . import notebook_style as ui
from .axes import AxisMapping
from .dataset import BalanceTable
from .discovery import LeafFolder
from .notebook_options import _SKIPPED_CODES
from .notebook_values import plane_counts, value_range
from .planes import Plane
from .run import Preflight
from .run.recorded import InputChange
from .validation import ValidationIssue, has_errors, plural


def issues_html(issues: Iterable[ValidationIssue]) -> str:
    """Render issues as status cards: errors first, each with its paths and what to do."""
    issues = sorted(issues, key=lambda issue: not issue.is_error)
    if not issues:
        return ui.status("ok", "No problems found.")
    parts = []
    for issue in issues:
        lines = [html.escape(issue.message)]
        if issue.paths:
            lines.append(ui.path_list(issue.paths))
        if issue.action:
            lines.append(f"<b>What to do:</b> {html.escape(issue.action)}")
        kind, label = ("error", "Error") if issue.is_error else ("warn", "Warning")
        parts.append(ui.status(kind, f"{label} · {issue.code.replace('_', ' ')}", lines, raw=True))
    if has_errors(issues):
        parts.insert(
            0,
            ui.status("error", "Processing is blocked until the errors below are resolved."),
        )
    return "".join(parts)


BRIEF_CHARS = 200
"""Characters of an issue's first sentence shown before the rest is folded."""


def issues_brief_html(issues: Iterable[ValidationIssue]) -> str:
    """Render issues as short cards: what is wrong in one sentence, the rest on demand.

    Each card says the issue's first sentence; the whole message, the files and what to do
    are under *Files and what to do*. Nothing is left out: a refusal is still shown, shorter.
    """
    parts = []
    for issue in sorted(issues, key=lambda issue: not issue.is_error):
        first, stop, rest = issue.message.partition(". ")
        if len(first) > BRIEF_CHARS:  # a sentence that lists every file: its start, the rest folded
            first, stop, rest = first[:BRIEF_CHARS] + "…", "", issue.message
        more = [html.escape(rest)] if rest else []
        if issue.paths:
            more.append(ui.path_list(issue.paths, limit=5))
        if issue.action:
            more.append(f"<b>What to do:</b> {html.escape(issue.action)}")
        label = "Error" if issue.is_error else "Warning"
        details = (
            "<details><summary>Files and what to do</summary>"
            + "".join(f"<div>{line}</div>" for line in more)
            + "</details>"
            if more
            else ""
        )
        parts.append(
            f"<div class='mb-status {'mb-error' if issue.is_error else 'mb-warn'}'>"
            f"<b>{label} · {html.escape(issue.code.replace('_', ' '))}:</b> "
            f"{html.escape(first + stop.strip())}{details}</div>"
        )
    return "".join(parts)


def blocked_line(reasons: Sequence[str]) -> str:
    """Return the visible line beside a disabled action saying what blocks it (HTML), or "".

    Every disabled button has one (owner test, 10 November 2026): a tooltip alone is a hidden
    refusal. ``reasons`` are short plain-text phrases; the first is the one to act on.
    """
    if not reasons:
        return ""
    text = "; ".join(html.escape(reason) for reason in reasons)
    return f"<div class='mb-blocker'>🔒 <b>Not available yet:</b> {text}.</div>"


def issue_count_chips(issues: Sequence[ValidationIssue]) -> str:
    """Red error and orange warning counts, shown outside a folded list of issues."""
    errors = [i for i in issues if i.is_error]
    warnings = [i for i in issues if not i.is_error]
    return "".join(
        f"<span class='mb-issue-count mb-{kind}'>{plural(len(items), name)}</span>"
        for kind, items, name in (("error", errors, "error"), ("warn", warnings, "warning"))
        if items
    )


def change_lines(changes: Iterable[InputChange]) -> list[str]:
    """Name each input that differs from the earlier run, with its effect (HTML lines)."""
    return [
        f"<b>{html.escape(change.name)}</b>: {html.escape(change.recorded)} → "
        f"{html.escape(change.given)}. Effect: {html.escape(change.effect)}."
        for change in changes
    ]


def balance_html(balance: BalanceTable) -> str:
    """Render images per condition and biological repeat; unbalanced or missing cells in amber."""
    if not balance.cells:
        return ""
    header = "".join(
        f"<th>{html.escape(h)}</th>" for h in ("Biological repeat", *balance.conditions)
    )
    rows = []
    for group in balance.repeat_groups:
        cells = [f"<td><b>{html.escape(group)}</b></td>"]
        for condition in balance.conditions:
            cell = balance.cell(group, condition)
            if cell is None:
                cells.append("<td class='mb-cell-warn'>not found</td>")
                continue
            technical = (
                plural(cell.technical_repeat_count, "technical repeat")
                if cell.technical_repeat_count
                else "no technical-repeat folders"
            )
            css = " class='mb-cell-warn'" if cell.unbalanced else ""
            cells.append(
                f"<td{css}><b>{plural(cell.image_count, 'image')}</b>"
                f"<div class='mb-help' style='margin:0'>{technical}</div></td>"
            )
        rows.append(f"<tr>{''.join(cells)}</tr>")
    median = (
        f"<div class='mb-help'>Median: {balance.median:g} images per condition and "
        "biological repeat.</div>"
        if balance.median is not None
        else ""
    )
    if balance.not_counted():
        median += f"<div class='mb-help'>{html.escape(balance.not_counted())}</div>"
    return (
        "<div class='mb-table-wrap'><table class='mb-table mb-labels'>"
        f"<thead><tr>{header}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>" + median
    )


def label_cells(leaf: LeafFolder) -> list[str]:
    """Return a folder's cells of the labels table: its labels, image count and folder (HTML)."""
    cells = [
        "<span class='mb-pill mb-pill-single'>single</span>"
        if label == "single"
        else f"<b>{html.escape(label)}</b>"
        for label in leaf.labels
    ]
    folder = "experiment folder" if leaf.relative_path == "." else leaf.relative_path
    return [*cells, f"{len(leaf.images):,}", f"<b>{html.escape(folder)}</b>"]


def labels_html(pre: Preflight) -> str:
    """Render the leaf folders and their labels as a table, ``single`` greyed out."""
    rows = []
    for leaf in pre.discovery.leaves:
        *labels, count, folder = label_cells(leaf)
        rows.append(
            "<tr>"
            + "".join(f"<td>{cell}</td>" for cell in labels)
            + f"<td class='mb-num'>{count}</td>"
            + f"<td>{folder}</td></tr>"
        )
    header = "".join(
        f"<th>{h}</th>"
        for h in ("Condition", "Biological repeat", "Technical repeat", "Images", "Folder")
    )
    return (
        "<div class='mb-table-wrap'><table class='mb-table mb-labels'>"
        f"<thead><tr>{header}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def role_effect(role: str | None, low: int, high: int, kept: bool = False) -> str:
    """One plain sentence on what a role means for an axis of this length.

    ``kept``: the images are Z-stacks that the run keeps as 3-D volumes.
    """
    length = f"{low}" if low == high else f"{low} to {high}"
    last = f"{high - 1}"
    if role in ("X", "Y"):
        side = "width" if role == "X" else "height"
        return f"Each plane is {length} pixels in {side}."
    if role in ("Z", "C", "T"):
        noun, letter = {
            "Z": ("depth slices", "z"),
            "C": ("channels", "c"),
            "T": ("time points", "t"),
        }[role]
        if high <= 1:
            return f"A single {noun[:-1]}: {letter} = 0."
        becomes = "each becomes its own plane"
        if kept:
            becomes = "kept together in 3-D" if role == "Z" else "each has its own 3-D stack"
        return f"{length} {noun}, numbered {letter} = 0 to {last}; {becomes}."
    if high > 1:
        return (
            f"<span style='color:#991B1B'>This axis has {length} planes and needs a role: "
            "Z, C or T.</span>"
        )
    return "Length 1 in every image, so no role is needed."


def plane_summary_html(
    mapping: AxisMapping,
    ranges: Sequence[tuple[int, int]],
    counts: tuple[int, int] | None = None,
    kept: bool = False,
) -> str:
    """Say how many planes of which size each image is split into, or keeps (``kept``).

    ``counts`` is the fewest and most planes of one image, each image counted alone
    (:func:`.axes.plane_count_range`, #525); None takes the products of ``ranges``, exact
    only when a single image is described.
    """
    found = plane_counts(mapping, ranges)
    if found is None:
        return ""
    low, high = found if counts is None else counts
    lengths = dict(zip(mapping.roles, ranges, strict=True))
    count = f"{low:,}" if low == high else f"{low:,} to {high:,}"
    (y_low, y_high), (x_low, x_high) = lengths["Y"], lengths["X"]
    size = (
        f"{y_low} × {x_low}"
        if (y_low, x_low) == (y_high, x_high)
        else f"{y_low}–{y_high} × {x_low}–{x_high}"
    )
    if kept:
        text = f"The Z-stacks are kept in 3-D. An image has {count} plane(s) of {size} pixels"
        return ui.status("info", f"{text} (height × width); each is opened to check it.")
    return ui.status(
        "info",
        f"Each image will be split into {count} plane(s) of {size} pixels (height × width).",
    )


def preview_caption(relative_path: str, plane: Plane) -> str:
    """Caption under the preview: which plane, its size and its value range."""
    coords = ", ".join(f"{k} = {v}" for k, v in plane.coordinates.items() if v is not None)
    pixels = plane.pixels
    found = value_range(pixels)
    values = f"values {found[0]:g} to {found[1]:g}" if found else "no finite values"
    height, width = plane.shape
    reduced = ""
    if plane.step > 1:
        # Shown values come from the kept pixels only, so the range may be narrower.
        values = values.replace("values", "shown values", 1)
        reduced = (
            f"<br>This plane is too large for the memory limit, so it is read in blocks and "
            f"shown reduced: 1 pixel in {plane.step} along each side "
            f"({pixels.shape[0]} × {pixels.shape[1]} px shown)."
        )
    return (
        f"<div class='mb-help'><b>{html.escape(relative_path)}</b> · "
        f"{html.escape(coords or 'single plane')} · {height} × {width} px · "
        f"{pixels.dtype.name}, {values}{reduced}</div>"
    )


def _labels_explanation(show_design: bool) -> str:
    """Return what to check before confirming the labels; step 3 is named only with the design."""
    text = (
        "Check that every image folder has the right condition, biological repeat and "
        "technical repeat. If a label is wrong, rename the folder and click <b>Check "
        "folder</b> again."
    )
    return (text + " Step 3 can only run once the labels are confirmed.") if show_design else text


def _folder_tiles(pre: Preflight, issues: Sequence[ValidationIssue]) -> list[tuple[str, str, str]]:
    """Return the headline numbers of a folder check."""
    skipped = sum(len(i.paths) for i in pre.discovery.issues if i.code in _SKIPPED_CODES)
    conditions = {leaf.condition for leaf in pre.discovery.leaves}
    dtype = pre.metadata.dtype
    errors = sum(i.is_error for i in issues)
    warnings = len(issues) - errors
    return [
        ("🖼️", f"{len(pre.metadata.files):,}", "images to analyse"),
        ("📂", f"{len(pre.discovery.leaves):,}", "image folders"),
        ("🧪", f"{len(conditions):,}", "conditions"),
        ("🔢", dtype.name if dtype is not None else "mixed", "pixel type"),
        ("🗂️", f"{sum(f.is_ome_zarr for f in pre.metadata.files):,}", "OME-Zarr images"),
        ("⏭️", f"{skipped:,}", "files or folders skipped"),
        (
            "⛔" if errors else "⚠️" if warnings else "✅",
            f"{errors} / {warnings}",
            "errors / warnings",
        ),
    ]


def _bins_help(dtype) -> str:  # noqa: ANN001
    """Say which bin counts the pixel type allows."""
    if is_integer(dtype):
        top = min(MAX_BIN_COUNT, 2 ** (dtype.itemsize * 8))
        exact = (
            " The default gives an exact histogram (one bin per value)."
            if dtype.itemsize <= 2
            else ""
        )
        return f"For {dtype.name} images: 1 to {top:,} bins.{exact}"
    return (
        f"For {dtype.name} images: {MIN_FLOAT_BIN_COUNT} to {MAX_BIN_COUNT:,} bins. More bins "
        "give more precise percentiles and a larger table."
    )


def _label() -> dict:
    return {"description_width": "140px"}
