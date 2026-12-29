"""The report page's first facts: movies, and what was not checked.

Everything is said from numbers the run or the mask step already recorded; no image is read, no
limit is set and no test is made (design ``html-report.md`` section 3c):

- :func:`quality_gap`: which images had no quality or brightness check, so an empty list of
  things to look at is never read as "all is well"; :func:`not_looked_at` lists it in short;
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

from ._report_text import texts
from .frame_intervals import interval_rows
from .image_type import RGB
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import table_html
from .report_page_findings import StandOut, standing_out
from .report_page_model import Action, PageInputs
from .validation import plural

say = texts("front")

_TIME = re.compile(r"(?<=[_\-. ])t(\d+)(?=[_\-. ]|$)", re.IGNORECASE)
"""A time point in an image's name, such as ``embryo1_t051``."""
_SLICE = re.compile(r"(?<=[_\-. ])z(\d+)(?=[_\-. ]|$)", re.IGNORECASE)
"""A slice in an image's name, such as ``embryo1_z07``."""
LOOK = say("look")
"""The advice for one listed time point, in place of the image check's own."""
SERIES = 3
"""Images whose names differ only in the time point (or slice), from which they are one recording
(or Z-stack)."""


def _span(values: Sequence[int]) -> str:
    low, high = min(values), max(values)
    return f"{low:,}" if low == high else f"{low:,} to {high:,}"


# Movies and stacks --------------------------------------------------------------------------


def _who(some: Sequence[FileEntry], files: Sequence[FileEntry]) -> str:
    """Return the start of a sentence on ``some`` of the images, up to its verb."""
    if len(some) < len(files):
        return say("some_images", n=len(some), files=len(files))
    return say("the_image_is") if len(files) == 1 else say("every_image_is")


def series_facts(inputs: PageInputs) -> list[str]:
    """Return the time points and slices of the images; empty for single planes."""
    files, found = inputs.manifest.files, []
    movies = [f for f in files if f.t_count > 1]
    stacks = [f for f in files if f.z_count > 1]
    if movies:
        found.append(
            say("movies", movies=_who(movies, files), t_count=_span([f.t_count for f in movies]))
        )
        rows = interval_rows(inputs.run_report or {})
        if lacking := sum(time == say("not_recorded") for _, _, time, _ in rows):
            found.append(
                say("interval_not_known")
                + (say("in_some_movies", lacking=lacking, n=len(movies)) if len(movies) > 1 else "")
                + say("no_speed")
            )
    if stacks:
        found.append(
            say("stacks", stacks=_who(stacks, files), z_count=_span([f.z_count for f in stacks]))
        )
    if recordings := named_series(inputs):
        found.append(say("series_by_name", n=sum(map(len, recordings)), recordings=len(recordings)))
    if note := slices_note(f.relative_path for f in files):
        found.append(note)
    return found


def slices_note(paths: Iterable[str]) -> str | None:
    """Return the sentence on images whose names look like slices of stacks, or None.

    The report page and the terminal of ``check`` and ``run`` say the same one.
    """
    apart = series_of(paths, _SLICE)
    if not apart:
        return None
    return say("slices_by_name", n=sum(map(len, apart)), apart=len(apart))


def named_series(inputs: PageInputs) -> list[list[str]]:
    """Return the images of each recording saved as one file per time point, by their names.

    At least :data:`SERIES` images of one folder whose names differ only in the number after
    ``t``. Nothing else about them is known: the run treats each as an image of its own.
    """
    return series_of([f.relative_path for f in inputs.manifest.files])


def series_of(paths: Iterable[str], token: re.Pattern[str] = _TIME) -> list[list[str]]:
    """Return the recordings among ``paths`` (:func:`named_series`), each in the order of time.

    With :data:`_SLICE`, the Z-stacks saved as one file per slice, each in the order of depth.
    """
    groups: dict[str, set[str]] = defaultdict(set)
    for path in paths:
        folder, _, name = path.rpartition("/")
        if len(token.findall(name)) == 1:
            groups[f"{folder}/{token.sub('#', name)}"].add(path)
    return [
        sorted(those, key=lambda path: (_number(path, token), path))
        for _, those in sorted(groups.items())
        if len(those) >= SERIES
    ]


def time_of(path: str) -> int:
    """Return the time point in the name of an image of :func:`series_of`."""
    return _number(path, _TIME)


def _number(path: str, token: re.Pattern[str]) -> int:
    """Return the number after the ``token`` in an image's name."""
    return int(token.findall(path.rpartition("/")[2])[0])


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
            "-"
            if i.ratio is None
            else say("times_the_others", bound=i.bound, ratio=i.ratio).strip(),
        )
        for i in found
    ]
    return [
        Action(
            "know",
            **say("time_points", n=len(found), total=total),
            steps=(
                say("see_films_card")
                + (say("no_room", unseen=unseen) if unseen else "")
                + say("one_unlike"),
                say("keep"),
            ),
            body=f"<details><summary>The {plural(len(found), say('time_point'))}</summary>"
            f"{table_html(('image', 'channel', 'brightness'), rows)}</details>",
            sections=("images",),
        )
    ]


# What was not checked -----------------------------------------------------------------------


def is_projection(inputs: PageInputs) -> bool:
    """Return True when an image was made from several slices before this run."""
    images = (inputs.manifest.projection or {}).get("images", ())
    return any(image["z_range"][1] - image["z_range"][0] > 1 for image in images)


def _unread_in_stacks(files: Sequence[FileEntry]) -> str:
    """Return what no check looks at in the kept Z-stacks of ``files``."""
    movies = any(f.t_count > 1 for f in files if f.image_kind == VOLUME)
    return say("stack_checks") + (say("and_time_points") if movies else "")


def _project_first(files: Sequence[FileEntry]) -> str:
    """Return how to have kept Z-stacks checked: a run on their maximum projection."""
    zarr = any(f.relative_path.endswith(".zarr") for f in files if f.image_kind == VOLUME)
    return say("project") + (say("project_zarr") if zarr else "") + say("project_then")


def not_looked_at(inputs: PageInputs) -> str:
    """Return what no check of this run looked at, as a list in one line; empty when nothing.

    Only what the page otherwise checks, so that "nothing found" is not read as an answer to it;
    what it never checks (focus, debris) is said for every run in "What was checked".
    """
    files, intensity = inputs.manifest.files, inputs.findings.intensity
    stacks = [f for f in files if f.image_kind == VOLUME]
    if stacks:
        within = say("z_stacks") if len(stacks) < len(files) else ""
        found = [_unread_in_stacks(files) + within]
    else:
        found = [say("brightness_saturation")] if intensity is None else []
    if len(stacks) < len(files):
        if intensity is not None and inputs.manifest.image_type == RGB:
            found.append(say("colour_checks"))
        if intensity is not None and intensity.not_compared()[0]:
            few = say("few_images", min_images=intensity.settings.min_images)
            found.append(say("between_images", few=few))
        if any(f.t_count > 1 for f in files):
            found.append(say("blurred_times"))
        if is_projection(inputs):
            found.append(say("lost_slices"))
    if inputs.masks.files:
        found.append(say("outlines_fit"))
    return "; ".join(found)


def not_looked_text(inputs: PageInputs) -> str:
    """Return :func:`not_looked_at` as the page's sentence; empty when there is nothing."""
    gap = not_looked_at(inputs)
    return say("not_looked", gap=gap) if gap else ""


def not_checked(inputs: PageInputs) -> tuple[str, ...]:
    """Return the page's texts on what was not checked, for the record beside it."""
    return tuple(text for text in (quality_gap(inputs), not_looked_text(inputs)) if text)


def quality_gap(inputs: PageInputs) -> str:
    """Return which images had no check of quality or brightness; empty when all had."""
    files = inputs.manifest.files
    stacks = sum(f.image_kind == VOLUME for f in files)
    movies = any(f.t_count > 1 for f in files)
    if stacks == len(files):
        why = say("why_stacks") + (say("and_movies") if movies else "")
        return say(
            "quality_not_checked",
            why=why,
            files=_unread_in_stacks(files),
            project=_project_first(files),
        )
    parts = []
    if inputs.findings.intensity is None or inputs.qc_rows is None:
        parts.append(say("no_measures"))
    if stacks:
        parts.append(say("not_checked", files=_unread_in_stacks(files), stacks=stacks))
    if movies:
        parts.append(say("movies_as_a_whole"))
    if is_projection(inputs):
        parts.append(say("projections"))
    if not parts:
        return ""
    text = say("quality_partly_checked", parts="; ".join(parts))
    return f"{text} {_project_first(files)}" if stacks else text


__all__ = [
    "in_named_series",
    "is_projection",
    "listed_time_points",
    "named_series",
    "not_checked",
    "not_looked_at",
    "not_looked_text",
    "over_time",
    "quality_gap",
    "series_card",
    "series_facts",
    "series_of",
    "slices_note",
    "time_of",
    "time_point_advice",
]
