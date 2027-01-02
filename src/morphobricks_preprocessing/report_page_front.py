"""Films and Z-stacks of the report page: what is one, also by the names of the files.

- :func:`series_facts`: time points, slices and the time between frames, in words;
- :func:`in_named_series`: images whose names say that they are time points of one recording;
- :func:`split_files`: the findings on recordings and Z-stacks saved as one file per time point
  or slice; :func:`series_card`: the note on their time points unlike the others.

Everything is said from what the run recorded. Pure.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence

from ._report_text import texts
from .frame_intervals import MISSING_CODE, interval_rows
from .image_type import RGB
from .manifest_files import FileEntry
from .report_kit import table_html
from .report_page_design import planes_projected
from .report_page_findings import StandOut, standing_out
from .report_page_legends import span
from .report_page_model import About, Action, PageInputs
from .z_steps import TIMES

say = texts("front")

_TIME = re.compile(r"(?<![^\W_])(?:frame|time|t)[_\-. ]?(\d+)(?![^\W_])", re.IGNORECASE)
"""A time point in an image's name, such as ``embryo1_t051``, ``frame07`` or ``time 3``."""
_SLICE = re.compile(r"(?<=[_\-. ])z(\d+)(?=[_\-. ]|$)", re.IGNORECASE)
"""A slice in an image's name, such as ``embryo1_z07``."""
BLUR_IN_PART = say("blur_in_part")
"""What the section on the focus says itself, when the page has it."""
SERIES = 3
"""Images whose names differ only in the time point (or slice), from which they are one recording
(or Z-stack)."""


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
            say("films", films=_who(movies, files), t_count=span([f.t_count for f in movies]))
        )
    if stacks:
        found.append(
            say("stacks", stacks=_who(stacks, files), z_count=span([f.z_count for f in stacks]))
        )
    return found


def together_text(inputs: PageInputs) -> str:
    """Return how to count the time points of films; empty without a film."""
    films = any(f.t_count > 1 for f in inputs.manifest.files) or named_series(inputs)
    return say("together") if films else ""


def split_files(inputs: PageInputs) -> list[Action]:
    """Return the findings on films and Z-stacks saved as one file per time point or slice."""
    paths = [f.relative_path for f in inputs.manifest.files]
    found = []
    for key, token in (("one_file_per_time_point", _TIME), ("one_file_per_slice", _SLICE)):
        if apart := series_of(paths, token):
            images = tuple(path for those in apart for path in those)
            whole = len(images) == len(paths)
            which = say("every_one") if whole else say("so_many", n=len(images))
            found.append(
                Action(
                    **say(key, which=which, apart=len(apart)),
                    about=About(key, images=images),
                    compare=False,
                )
            )
    return found


def no_interval_card(inputs: PageInputs) -> list[Action]:
    """Return the finding on films of which none records the time between time points.

    Where only some record it, the run has its own warning.
    """
    rows = interval_rows(inputs.run_report or {})
    if not rows or any(time != say("not_recorded") for _, _, time, _ in rows):
        return []
    about = About(MISSING_CODE, paths=tuple(path for path, *_ in rows))
    return [Action(**say("no_interval", n=len(rows)), about=about, compare=False)]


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
    ``t``, ``time`` or ``frame``. Nothing else about them is known: the run treats each as an image
    of its own.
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


def in_named_series(inputs: PageInputs) -> set[str]:
    """Return the images that are time points of a recording by their names."""
    return {path for paths in named_series(inputs) for path in paths}


def unseen(inputs: PageInputs) -> list[str]:
    """Return what no check looks at in the images of this run."""
    found = [BLUR_IN_PART]
    if any(f.t_count > 1 for f in inputs.manifest.files):
        found.append(say("blurred_times"))
    if is_projection(inputs):
        found.append(say("lost_slices"))
    if not (inputs.run_report or {}).get(TIMES):
        found.append(say("no_times"))
    if inputs.manifest.image_type == RGB:
        found.append(say("colour_zero"))
    return found


def listed_time_points(inputs: PageInputs) -> set[str]:
    """Return the images :func:`series_card` lists."""
    moving, intensity = in_named_series(inputs), inputs.findings.intensity
    if not moving or intensity is None:
        return set()
    return {i.path for i in standing_out(intensity) if i.path in moving}


def series_card(
    found: Sequence[StandOut], total: int, unseen: str = "", drawn: bool = True
) -> list[Action]:
    """Return the note on time points far from the rest of their repeat; none without any.

    ``unseen`` names their recordings that the card on films has no room for; ``drawn``: the
    section has graphs of them, which films of Z-stacks do not.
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
            **say("time_points", n=len(found), total=total),
            steps=(
                (say("see_films") if drawn else say("open_films"))
                + (say("no_room", unseen=unseen) if unseen else "")
                + say("one_unlike"),
                say("keep"),
            ),
            about=About("time_point_unlike_others", images=tuple(i.path for i in found)),
            body=table_html(
                ("image", "channel", "brightness"),
                rows,
                fold=say("time_points_all", n=len(found)),
            ),
            compare=False,
        )
    ]


def is_projection(inputs: PageInputs) -> bool:
    """Return True when an image was made from several slices before this run."""
    return any(n > 1 for n in planes_projected(inputs))


__all__ = [
    "in_named_series",
    "is_projection",
    "listed_time_points",
    "named_series",
    "no_interval_card",
    "series_card",
    "series_facts",
    "together_text",
    "series_of",
    "slices_note",
    "split_files",
    "time_of",
    "unseen",
]
