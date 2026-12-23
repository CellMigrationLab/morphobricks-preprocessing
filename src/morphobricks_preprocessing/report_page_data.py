"""The HTML report's tables of what the run recorded per image (design section 2, "The data").

Presentation only: the calibration, the dimensions and the channels each acquisition was read
with, grouped from the run manifest's file entries; nothing is computed but counts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from .frame_intervals import (
    FRAME_INTERVAL_TOLERANCE,
    REGULARITY_TOLERANCE,
    interval_lines,
    interval_rows,
)
from .manifest_files import FileEntry
from .report_kit import esc, table_html
from .report_page_model import PageInputs

MAX_ROWS = 500
"""Rows of the channels table at most; the manifest records them all."""


def _size(entry: FileEntry, role: str) -> tuple[str, str]:
    """Return a role's recorded pixel size and its source, or ``("not recorded", "")``."""
    for size in entry.pixel_sizes:
        if size.role == role and size.value is not None:
            return f"{size.value:g} {size.unit or ''}".strip(), size.source or ""
    return "not recorded", ""


def frame_interval_html(report: Mapping) -> str:
    """Return the time between frames of each image with a T role, from the run's report (#749).

    Empty when the report records none (no image has a T role).
    """
    rows = interval_rows(report)
    if not rows:
        return ""
    lines = "".join(f"<li>{esc(line.strip())}</li>" for line in interval_lines(report))
    note = (
        "Read from the image metadata, never guessed. Times within "
        f"{FRAME_INTERVAL_TOLERANCE:.0%} of each other count as the same; images and conditions "
        "with different times are the warning different_frame_intervals (the run goes on). "
        "An image without a recorded time is not compared; a time-lapse where only some images "
        "record one is the warning missing_frame_interval. Frames are regular when every step is "
        f"within {REGULARITY_TOLERANCE:.0%} of the mean step."
    )
    return (
        f"<h3>Time between frames</h3><ul>{lines}</ul>"
        + table_html(("image", "frames", "time between frames", "from"), rows, numeric=(1,))
        + f'<p class="note">{esc(note)}</p>'
    )


def calibrated(files: Sequence[FileEntry]) -> int:
    """Return how many images have a recorded pixel size for both X and Y."""
    return sum(1 for f in files if "not recorded" not in (_size(f, "X")[0], _size(f, "Y")[0]))


def calibration_table(files: Sequence[FileEntry]) -> str:
    """Return the recorded pixel sizes and their sources, with how many images have each."""
    found = Counter((*_size(f, "X"), *_size(f, "Y")) for f in files)
    rows = [(x, xs or "-", y, ys or "-", n) for (x, xs, y, ys), n in sorted(found.items())]
    return table_html(("X", "X from", "Y", "Y from", "images"), rows, numeric=(4,))


def dimensions_table(files: Sequence[FileEntry]) -> str:
    """Return the stored axes, their roles and the planes per image, with their counts."""
    found = Counter(
        (f.axes, "".join(r or "-" for r in (f.roles or ())), f.axes_from or "-", f.plane_count)
        for f in files
    )
    rows = [(*key, n) for key, n in sorted(found.items())]
    return table_html(
        ("stored axes", "roles", "roles from", "planes per image", "images"), rows, numeric=(3, 4)
    )


def channels_table(files: Sequence[FileEntry]) -> str:
    """Return the channels each technical repeat's images were read with, in stored order.

    One row per technical repeat and distinct assignment (channel IDs and header names), so
    an acquisition whose channels differ from the others' is seen, not pooled away.
    """
    found = Counter(
        (
            *f.labels,
            ", ".join(f.channel_ids),
            ", ".join(name or "-" for name in f.channel_names) or "-",
        )
        for f in files
    )
    rows = [(*key, n) for key, n in sorted(found.items())]
    headers = ("condition", "biological repeat", "technical repeat", "channel IDs", "header names")
    return table_html(
        (*headers, "images"),
        rows[:MAX_ROWS],
        numeric=(5,),
        total=len(rows),
        where="run_manifest.json",
    )


def declared_channels_html(inputs: PageInputs) -> str:
    """Return the declared channels and the header names recorded for them."""
    names: dict[str, set[str]] = {}
    for f in inputs.manifest.files:
        for i, channel in enumerate(f.channel_ids):
            if i < len(f.channel_names) and f.channel_names[i]:
                names.setdefault(channel, set()).add(f.channel_names[i])
    declared = inputs.description.channels if inputs.description is not None else {}
    ids = sorted(set(declared) | {c for f in inputs.manifest.files for c in f.channel_ids})
    rows = [
        (
            channel,
            (declared[channel].display_name or "") if channel in declared else "not declared",
            ", ".join(sorted(names.get(channel, ()))) or "none in the headers",
        )
        for channel in ids
    ]
    return table_html(("channel ID", "declared name", "names in the image headers"), rows)


__all__ = [
    "MAX_ROWS",
    "calibrated",
    "calibration_table",
    "channels_table",
    "declared_channels_html",
    "dimensions_table",
]
