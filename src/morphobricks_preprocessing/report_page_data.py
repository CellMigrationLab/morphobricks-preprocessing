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
from .manifest_volume import VOLUME
from .recorded_sizes import PIXELS
from .report_kit import esc, table_html
from .report_page_model import PageInputs
from .validation import agree, plural
from .z_steps import EVEN_TOLERANCE, Z_STEP_TOLERANCE, z_step_lines, z_step_rows

MAX_ROWS = 500
"""Rows of the channels table at most; the manifest records them all."""


def _size(entry: FileEntry, role: str) -> tuple[str, str]:
    """Return a role's recorded pixel size and its source, or ``("not recorded", "")``."""
    for size in entry.pixel_sizes:
        if size.role == role and size.value is not None:
            return f"{size.value:g} {size.unit or ''}".strip(), size.source or ""
    return "not recorded", ""


def step_tables_html(report: Mapping) -> str:
    """Return the time between frames (#749) and the Z step (#750) of each image that has them.

    From the run's report; empty when it records neither (no T role, no stack along Z).
    """
    times = (
        "Read from the image metadata, never guessed. Times within "
        f"{FRAME_INTERVAL_TOLERANCE:.0%} of each other count as the same; images and conditions "
        "with different times are the warning different_frame_intervals (the run goes on). "
        "An image without a recorded time is not compared; a time-lapse where only some images "
        "record one is the warning missing_frame_interval. Frames are regular when every step is "
        f"within {REGULARITY_TOLERANCE:.0%} of the mean step."
    )
    steps = (
        "The Z step is read from the image metadata or stated by you, never guessed. Steps within "
        f"{Z_STEP_TOLERANCE:.0%} of each other count as the same; images and conditions with "
        "different steps are the warning different_z_steps (the run goes on). The plane positions "
        "(OME PositionZ) only tell whether the planes are evenly spaced: every distance within "
        f"{EVEN_TOLERANCE:.0%} of the mean."
    )
    parts = (
        ("Time between frames", interval_lines(report), interval_rows(report), times,
         ("image", "frames", "time between frames", "from")),
        ("Z step", z_step_lines(report), z_step_rows(report), steps,
         ("image", "planes", "Z step", "from", "spacing")),
    )  # fmt: skip
    return "".join(
        f"<h3>{title}</h3><ul>{''.join(f'<li>{esc(line.strip())}</li>' for line in lines)}</ul>"
        + table_html(headers, rows, numeric=(1,))
        + f'<p class="note">{esc(note)}</p>'
        for title, lines, rows, note, headers in parts
        if rows
    )


def calibrated(files: Sequence[FileEntry]) -> int:
    """Return how many images have a recorded pixel size for both X and Y."""
    return sum(1 for f in files if "not recorded" not in (_size(f, "X")[0], _size(f, "Y")[0]))


def stated_in_pixels(entry: FileEntry) -> bool:
    """Return True for an image whose X and Y the user stated as measured in pixels."""
    return {s.role for s in entry.pixel_sizes if s.source == PIXELS} >= {"X", "Y"}


def unsized(files: Sequence[FileEntry]) -> int:
    """Return how many images lack a pixel size nobody stated: neither a size nor "pixels"."""
    return len(files) - calibrated(files) - sum(map(stated_in_pixels, files))


def step_in_pixels(entry: FileEntry) -> bool:
    """Return True for a Z-stack whose Z step the user stated as measured in pixels."""
    return entry.image_kind == VOLUME and any(
        s.role == "Z" and s.source == PIXELS for s in entry.pixel_sizes
    )


def pixels_line(files: Sequence[FileEntry]) -> str:
    """Return the line on what the user stated as measured in pixels; empty without any.

    Images stated so in X and Y are one sentence; Z-stacks stated so along Z only are another,
    because their lengths in X and Y can still be in micrometres.
    """
    found = []
    if stated := sum(map(stated_in_pixels, files)):
        found.append(
            f"{stated} of {plural(len(files), 'image')} {agree(range(stated), 'is', 'are')} "
            "measured in pixels, as you stated; lengths cannot be compared in micrometres."
        )
    if steps := sum(step_in_pixels(f) and not stated_in_pixels(f) for f in files):
        stacks = sum(f.image_kind == VOLUME for f in files)
        found.append(
            f"{steps} of {plural(stacks, 'Z-stack')} "
            f"{agree(range(steps), 'has its Z step', 'have their Z step')} in pixels, as you "
            "stated; depths cannot be compared in micrometres."
        )
    return " ".join(found)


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


def channels_table(inputs: PageInputs) -> str:
    """Return the channels each technical repeat's images were read with, in stored order.

    One row per technical repeat and distinct assignment (channel IDs and header names), so
    an acquisition whose channels differ from the others' is seen, not pooled away.
    """
    found = Counter(
        (
            *inputs.place(f.labels),
            ", ".join(f.channel_ids),
            ", ".join(name or "-" for name in f.channel_names) or "-",
        )
        for f in inputs.manifest.files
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


def technical_table(inputs: PageInputs, units: Mapping[tuple[str, str, str], int]) -> str:
    """Return the images of each technical repeat; what nobody described is called that."""
    rows = [(*inputs.place(unit), n) for unit, n in sorted(units.items())]
    headers = ("condition", "biological repeat", "technical repeat", "images")
    return "<h3>Images per technical repeat</h3>" + table_html(headers, rows, numeric=(3,))


__all__ = [
    "MAX_ROWS",
    "calibrated",
    "calibration_table",
    "channels_table",
    "declared_channels_html",
    "dimensions_table",
    "pixels_line",
    "stated_in_pixels",
    "step_in_pixels",
    "technical_table",
    "unsized",
]
