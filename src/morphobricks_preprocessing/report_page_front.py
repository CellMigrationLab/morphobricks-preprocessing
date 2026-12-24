"""The report page's first facts: movies, and what was not checked.

Everything is said from numbers the run or the mask step already recorded; no image is read, no
limit is set and no test is made (design ``html-report.md`` section 3c):

- :func:`quality_gap`: which images had no quality or brightness check, so an empty list of
  things to look at is never read as "all is well";
- :func:`series_facts`: time points, slices and the time between frames;
- :func:`in_named_series`: images whose names say that they are time points of one recording.

Pure: everything comes from :class:`.report_page_model.PageInputs`.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Any

from morphobricks_normalization.issues import IMAGE_INTENSITY_OUTLIER

from .frame_intervals import interval_rows
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import table_html
from .report_page_findings import StandOut, standing_out
from .report_page_model import Action, PageInputs
from .validation import agree, plural

_TIME = re.compile(r"(?<=[_\-. ])t(\d+)(?=[_\-. ]|$)", re.IGNORECASE)
"""A time point in an image's name, such as ``embryo1_t051``."""
KEEP = "Do not leave a time point out only because it is listed: a sample changes with time."
LOOK = f"Look at it beside the time points before and after it. {KEEP}"
"""The advice for one listed time point, in place of the image check's own."""
SERIES = 3
"""Images whose names differ only in the time point, from which they are one recording."""


def _span(values: Sequence[int]) -> str:
    low, high = min(values), max(values)
    return f"{low:,}" if low == high else f"{low:,} to {high:,}"


# Movies and stacks --------------------------------------------------------------------------


def _who(some: Sequence[FileEntry], files: Sequence[FileEntry]) -> str:
    """Return the start of a sentence on ``some`` of the images, up to its verb."""
    if len(some) < len(files):
        return f"{len(some)} of the {len(files)} images {'is' if len(some) == 1 else 'are each'}"
    return "The image is" if len(files) == 1 else "Every image is"


def series_facts(inputs: PageInputs) -> list[str]:
    """Return the time points and slices of the images; empty for single planes."""
    files, found = inputs.manifest.files, []
    movies = [f for f in files if f.t_count > 1]
    stacks = [f for f in files if f.z_count > 1]
    if movies:
        found.append(
            f"{_who(movies, files)} a movie: {_span([f.t_count for f in movies])} time points."
        )
        rows = interval_rows(inputs.run_report or {})
        if lacking := sum(time == "not recorded" for _, _, time, _ in rows):
            found.append(
                "The time between time points is not recorded"
                + (f" in {lacking} of {len(movies)} movies" if len(movies) > 1 else "")
                + ": without it, no speed can be given."
            )
    if stacks:
        found.append(
            f"{_who(stacks, files)} a Z-stack: {_span([f.z_count for f in stacks])} slices."
        )
    if recordings := named_series(inputs):
        found.append(
            f"By their names, {plural(sum(map(len, recordings)), 'image')} are time points of "
            f"{plural(len(recordings), 'recording')}."
        )
    return found


def named_series(inputs: PageInputs) -> list[list[str]]:
    """Return the images of each recording saved as one file per time point, by their names.

    At least :data:`SERIES` images of one folder whose names differ only in the number after
    ``t``. Nothing else about them is known: the run treats each as an image of its own.
    """
    return series_of([f.relative_path for f in inputs.manifest.files])


def series_of(paths: Iterable[str]) -> list[list[str]]:
    """Return the recordings among ``paths`` (:func:`named_series`), each in the order of time."""
    groups: dict[str, set[str]] = defaultdict(set)
    for path in paths:
        folder, _, name = path.rpartition("/")
        if len(_TIME.findall(name)) == 1:
            groups[f"{folder}/{_TIME.sub('t', name)}"].add(path)
    return [
        sorted(those, key=lambda path: (time_of(path), path))
        for _, those in sorted(groups.items())
        if len(those) >= SERIES
    ]


def time_of(path: str) -> int:
    """Return the time point in the name of an image of :func:`series_of`."""
    return int(_TIME.findall(path.rpartition("/")[2])[0])


def over_time(inputs: PageInputs) -> bool:
    """Return True when some images are movies, or time points of one recording by their names."""
    return any(f.t_count > 1 for f in inputs.manifest.files) or bool(named_series(inputs))


def in_named_series(inputs: PageInputs) -> set[str]:
    """Return the images that are time points of a recording by their names."""
    return {path for paths in named_series(inputs) for path in paths}


def listed_time_points(inputs: PageInputs) -> set[str]:
    """Return the images :func:`series_card` lists."""
    moving, intensity = in_named_series(inputs), inputs.findings.intensity
    if not moving or intensity is None:
        return set()
    return {i.path for i in standing_out(intensity) if i.path in moving}


def time_point_advice(issues: Iterable[Any], moving: set[str]) -> list[Any]:
    """Return ``issues`` (recorded ones, or a check's own), time points with advice of their own.

    The check's own advice is to leave a faulty image out, the opposite of :func:`series_card`.
    """
    found = []
    for i in issues:
        recorded = isinstance(i, Mapping)
        code, paths = (i.get("code"), i.get("paths")) if recorded else (i.code, i.items)
        if code == IMAGE_INTENSITY_OUTLIER and paths and moving.issuperset(paths):
            i = {**i, "action": LOOK} if recorded else replace(i, action=LOOK)
        found.append(i)
    return found


def series_card(found: Sequence[StandOut], total: int, unseen: str = "") -> list[Action]:
    """Return the note on time points far from the rest of their repeat; none without any.

    ``unseen`` names their recordings that the card on films has no room for.
    """
    if not found:
        return []
    rows = [
        (
            i.path,
            i.channel,
            "-" if i.ratio is None else f"{i.bound} {i.ratio:.2g}x the others".strip(),
        )
        for i in found
    ]
    return [
        Action(
            "know",
            f"{plural(len(found), 'time point')} {agree(found, 'differs', 'differ')} in brightness "
            "from the rest of the repeat",
            f"{len(found)} of {plural(total, 'image')}. By their names these images are time "
            "points of recordings. A sample changes with time (cells divide, tissue grows), so "
            "they are not listed as images that may be faulty.",
            (
                "Look at brightness along each recording, in the card on films"
                + (f" (no room there for {unseen}: play these yourself)" if unseen else "")
                + ". One time point unlike those before and after it can be a fault; a slow "
                "change can be the sample, the dye or bleaching.",
                KEEP,
            ),
            f"<details><summary>The {plural(len(found), 'time point')}</summary>"
            f"{table_html(('image', 'channel', 'brightness'), rows)}</details>",
            ("images",),
        )
    ]


# What was not checked -----------------------------------------------------------------------


def quality_gap(inputs: PageInputs) -> str:
    """Return which images had no check of quality or brightness; empty when all had."""
    files = inputs.manifest.files
    stacks = sum(f.image_kind == VOLUME for f in files)
    movies = any(f.t_count > 1 for f in files)
    if stacks == len(files):
        why = "these are Z-stacks kept in 3-D" + (" and movies" if movies else "")
        return f"Image quality not checked: {why}. Go through some of them yourself."
    parts = []
    if inputs.findings.intensity is None or inputs.qc_rows is None:
        parts.append("the measures of brightness or of image quality are not available")
    if stacks:
        parts.append(f"{plural(stacks, 'Z-stack')} left out")
    if movies:
        parts.append(
            "each movie was judged as a whole, and over time only its brightness was checked: a "
            "blurred or shifted time point is not seen"
        )
    return f"Image quality not fully checked: {'; '.join(parts)}." if parts else ""


__all__ = [
    "in_named_series",
    "listed_time_points",
    "named_series",
    "over_time",
    "quality_gap",
    "series_card",
    "series_facts",
    "series_of",
    "time_of",
    "time_point_advice",
]
