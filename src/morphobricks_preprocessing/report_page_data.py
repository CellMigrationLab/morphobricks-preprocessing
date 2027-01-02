"""The HTML report's tables of what the run recorded per image (design section 2).

Presentation only: the calibration, the dimensions and the channels each acquisition was read
with, grouped from the run manifest's file entries; nothing is computed but counts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from ._report_text import texts
from .design import DESIGN_FILENAME
from .frame_intervals import (
    FRAME_INTERVAL_TOLERANCE,
    REGULARITY_TOLERANCE,
    interval_lines,
    interval_rows,
)
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .recorded_sizes import PIXELS
from .report_kit import esc, list_html, note_html, table_html
from .report_page_model import PageInputs
from .size_checks import role_size
from .z_steps import EVEN_TOLERANCE, Z_STEP_TOLERANCE, z_step_lines, z_step_rows

say = texts("data")

MICROMETRES = ("um", "µm", "μm", "micron", "microns", "micrometer", "micrometre", "micrometers")
"""How files write micrometres."""
MAX_ROWS = 500
"""Rows of the channels table at most; the manifest records them all."""


def _size(entry: FileEntry, role: str) -> tuple[str, str]:
    """Return a role's recorded pixel size, 4 digits, and its source; ``("not recorded", "")``."""
    for size in entry.pixel_sizes:
        if size.role == role and size.value is not None:
            unit = "µm" if (size.unit or "").lower() in MICROMETRES else size.unit or ""
            return f"{size.value:.4g} {unit}".strip(), size.source or ""
    return say("not_recorded"), ""


def step_tables_html(report: Mapping) -> str:
    """Return the time between frames (#749) and the Z step (#750) of each image that has them.

    From the run's report; empty when it records neither (no T role, no stack along Z).
    """
    times = say(
        "times_note",
        frame_interval_tolerance=FRAME_INTERVAL_TOLERANCE,
        regularity_tolerance=REGULARITY_TOLERANCE,
    )
    steps = say("z_step_note", z_step_tolerance=Z_STEP_TOLERANCE, even_tolerance=EVEN_TOLERANCE)
    parts = (
        (say("time_between_frames"), interval_lines(report), interval_rows(report), times,
         say("times_columns")),
        (say("z_step"), z_step_lines(report), z_step_rows(report), steps,
         say("z_step_columns")),
    )  # fmt: skip
    return "".join(
        list_html([line.strip() for line in lines], title)
        + table_html(headers, rows, numeric=(1,))
        + note_html(note)
        for title, lines, rows, note, headers in parts
        if rows
    )


def calibrated(files: Sequence[FileEntry]) -> int:
    """Return how many images have a recorded pixel size for both X and Y."""
    return sum(1 for f in files if say("not_recorded") not in (_size(f, "X")[0], _size(f, "Y")[0]))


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
        found.append(say("in_pixels", stated=stated, n=len(files)))
    if steps := sum(step_in_pixels(f) and not stated_in_pixels(f) for f in files):
        stacks = sum(f.image_kind == VOLUME for f in files)
        found.append(say("depths_in_pixels", steps=steps, stacks=stacks))
    return " ".join(found)


def _in_pixels(entry: FileEntry) -> str:
    """Return an image's height and width; "not recorded" without a Y or X role."""
    try:
        height, width = role_size(entry.shape, entry.roles)
    except (TypeError, ValueError):
        return say("not_recorded")
    return f"{height:,} × {width:,}"


def calibration_table(files: Sequence[FileEntry]) -> str:
    """Return each size of the images, in pixels and of one pixel, with how many have it."""
    found = Counter((_in_pixels(f), *_size(f, "X"), *_size(f, "Y")) for f in files)
    rows = [(p, x, xs or "-", y, ys or "-", n) for (p, x, xs, y, ys), n in sorted(found.items())]
    return table_html(say("pixel_columns"), rows, numeric=(5,))


def axes_text(axes: str) -> str:
    """Return the stored axes as the page writes them: "Q" stands for one without a name."""
    return say("no_name", axes=axes.replace("Q", "?")) if "Q" in axes else axes


def dimensions_table(files: Sequence[FileEntry]) -> str:
    """Return the stored axes, their roles and the planes per image, with their counts."""
    found = Counter(
        (
            axes_text(f.axes),
            "".join(r or "-" for r in (f.roles or ())),
            f.axes_from or "-",
            f.plane_count,
        )
        for f in files
    )
    rows = [(*key, n) for key, n in sorted(found.items())]
    return table_html(say("axes_columns"), rows, numeric=(3, 4))


def _channels_table(inputs: PageInputs) -> str:
    """Return the channels each technical repeat's images were read with, in stored order.

    One row per technical repeat and distinct assignment (channel IDs and header names), so
    an acquisition whose channels differ from the others' is seen, not pooled away.
    """
    found = Counter(
        (
            *inputs.place(f.labels),
            ", ".join(f.channel_ids),
            ", ".join(name or "-" for name in f.channel_names),
        )
        for f in inputs.manifest.files
    )
    rows = [(*key, n) for key, n in sorted(found.items())]
    headers = say("names_columns")
    return table_html(
        (*headers, "images"),
        rows[:MAX_ROWS],
        numeric=(5,),
        total=len(rows),
        where="run_manifest.json",
    )


def declared_channels_html(inputs: PageInputs) -> str:
    """Return the declared channels with their header names, and the channels of the files."""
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
            (declared[channel].display_name or "none")
            if channel in declared
            else say("not_declared"),
            ", ".join(sorted(names.get(channel, ()))) or say("none_headers"),
        )
        for channel in ids
    ]
    declared_table = table_html(say("channel_columns"), rows)
    return f"{declared_table}<h3>{say('by_acquisition')}</h3>{_channels_table(inputs)}"


def csv_link(inputs: PageInputs, name: str, text: str = "") -> str:
    """Return the link to a table beside the page, when the run wrote it (MorphoCoverage's)."""
    if name not in dict(inputs.records_used):
        return ""
    text = text or say("data_csv")
    return f'<p class="tools"><a class="dl" href="{esc(name)}" download>{text}</a></p>'


def technical_table(inputs: PageInputs, units: Mapping[tuple[str, str, str], int]) -> str:
    """Return the images of each technical repeat; what nobody described is called that."""
    rows = [(*inputs.place(unit), n) for unit, n in sorted(units.items())]
    headers = say("counts_columns")
    return (
        (f"<h3>{say('counts_title')}</h3>")
        + table_html(headers, rows, numeric=(3,))
        + csv_link(inputs, DESIGN_FILENAME)
    )


__all__ = [
    "MAX_ROWS",
    "axes_text",
    "calibrated",
    "calibration_table",
    "csv_link",
    "declared_channels_html",
    "dimensions_table",
    "pixels_line",
    "stated_in_pixels",
    "step_in_pixels",
    "technical_table",
    "unsized",
]
