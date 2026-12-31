"""The time between frames of time-lapse images, reported and compared (#749).

The time between frames is read with the header, never guessed (:mod:`.physical_sizes`): OME
``TimeIncrement`` or ImageJ ``finterval`` in a TIFF file, the ``scale`` of the t axis in an
OME-Zarr image. An OME-TIFF's ``Plane`` ``DeltaT`` (the time each frame was taken) tells
whether the frames are regular, and gives the mean time between frames when no step is stated.

For every image with a T role, the report says the time between frames, where it comes from
and whether the frames are regular, or that none is recorded (``frame_intervals`` in
``discovery_report.json``, a line of ``discovery_report.txt`` and a table of
``report.html``). Images with more than one frame are compared, within
:data:`FRAME_INTERVAL_TOLERANCE` of each other (owner request of 17 December 2026):

- images of one condition whose times differ, naming the folders (biological and technical
  repeats) of each time;
- conditions whose times differ from each other (each condition whose images agree).

Both are the warning ``different_frame_intervals``; the run goes on. A time-lapse where
only some images record a time is the warning ``missing_frame_interval`` (the others cannot be
compared); where none does, the report says so and nothing is flagged. An image with no
recorded time is never compared. Single-frame images have no time between frames.

Two tolerances, both recorded in the report (owner answers of 18 December 2026): images and
conditions are compared within 1 % (a fixed constant, not a setting), and the frames of one
image are regular when every step is within 5 % of the mean step. The mean ``DeltaT`` step
is also compared with a stated step, and a difference beyond 1 % is a line of the report.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ._report_text import texts
from .axes import AxisMapping, file_axis_lengths
from .frame_times import SECONDS
from .step_groups import ImageStep, StepWords, even_steps, range_text, same_step, step_warnings
from .validation import ValidationIssue, told

if TYPE_CHECKING:
    from .discovery import LeafFolder
    from .metadata import TiffMetadata
    from .run.preflight import Preflight

say = texts("steps")

CODE = "different_frame_intervals"
MISSING_CODE = "missing_frame_interval"
FRAME_INTERVAL_TOLERANCE = 0.01
"""Two times between frames within this relative difference of the larger are the same."""
REGULARITY_TOLERANCE = 0.05
"""The frames of one image are regular when every step is within this of the mean step."""
FIELD = "frame_intervals"
"""The key of the report's data; left out when no image is read with a T role."""

MEAN_SOURCE = "OME Plane DeltaT (mean)"


@dataclass(frozen=True)
class ImageInterval:
    """The time between frames of one image with a T role.

    ``seconds`` is None when no time is recorded; ``source`` says where it comes from.
    ``delta_t`` is the shortest, mean and longest time between frames from OME ``DeltaT``.
    """

    path: str
    labels: tuple[str, str, str]
    frames: int
    seconds: float | None = None
    source: str | None = None
    delta_t: tuple[float, float, float] | None = None

    @property
    def regular(self) -> bool | None:
        """True when every ``DeltaT`` step is within 5 % of the mean step; None without them."""
        if self.delta_t is None:
            return None
        return even_steps(self.delta_t, REGULARITY_TOLERANCE)

    @property
    def step_agrees(self) -> bool | None:
        """Whether a stated time step and the mean ``DeltaT`` step agree within 1 %.

        None unless the image states a step and has ``DeltaT`` times.
        """
        if self.delta_t is None or self.seconds is None or self.source == MEAN_SOURCE:
            return None
        return same_time(self.seconds, self.delta_t[1])

    def to_data(self) -> dict:
        """Return the image's entry of the report's data."""
        shortest, mean, longest = self.delta_t or (None, None, None)
        return {
            "frames": self.frames,
            "seconds": self.seconds,
            "source": self.source,
            "delta_t": None
            if self.delta_t is None
            else {"shortest": shortest, "mean": mean, "longest": longest},
            "regular": self.regular,
            "step_agrees": self.step_agrees,
        }


def same_time(a: float, b: float) -> bool:
    """Return True when two times differ by at most :data:`FRAME_INTERVAL_TOLERANCE`."""
    return same_step(a, b, FRAME_INTERVAL_TOLERANCE)


def image_intervals(
    files: Iterable[TiffMetadata],
    leaves: Iterable[LeafFolder],
    mappings: Mapping[str, AxisMapping],
) -> tuple[ImageInterval, ...]:
    """Return the time between frames of every readable image read, sorted; none without T.

    When some image is read with a T role, every readable image with roles is listed: one
    without T (a single frame, as a missing axis of length 1) has one frame.
    """
    if not any("T" in mapping.roles for mapping in mappings.values()):
        return ()
    labels = {image: leaf.labels for leaf in leaves for image in leaf.images}
    found = []
    for meta in files:
        mapping = mappings.get(meta.relative_path)
        if not meta.readable or mapping is None:
            continue
        lengths = (file_axis_lengths(meta, mapping) or {}) if "T" in mapping.roles else {}
        frames = lengths.get(mapping.roles.index("T"), 1) if lengths else 1
        found.append(_interval(meta, labels.get(meta.relative_path, ("", "", "")), frames))
    return tuple(sorted(found, key=lambda i: i.path))


def _interval(meta: TiffMetadata, labels: tuple[str, str, str], frames: int) -> ImageInterval:
    """Return one image's time between frames: the stated step, else the mean ``DeltaT``."""
    sizes = meta.physical_sizes
    factor = SECONDS.get(sizes.time_unit or "")
    delta_t = sizes.delta_t
    path = meta.relative_path
    if sizes.known("T") and factor is not None:
        return ImageInterval(path, labels, frames, sizes.t * factor, sizes.time_from, delta_t)
    if delta_t is not None and delta_t[1] > 0:
        return ImageInterval(path, labels, frames, delta_t[1], MEAN_SOURCE, delta_t)
    return ImageInterval(path, labels, frames, None, None, delta_t)


def interval_warnings(intervals: Iterable[ImageInterval]) -> list[ValidationIssue]:
    """Return the ``different_frame_intervals`` warnings: within, then between, conditions."""
    steps = [
        ImageStep(i.path, i.labels, i.seconds)
        for i in intervals
        if i.frames > 1 and i.seconds is not None
    ]
    return [*step_warnings(steps, WORDS), *_missing(intervals)]


def _missing(intervals: Iterable[ImageInterval]) -> list[ValidationIssue]:
    """Warn when some time series record a time between frames and others do not."""
    series = [i for i in intervals if i.frames > 1]
    unknown = sorted(i.path for i in series if i.seconds is None)
    if not unknown or len(unknown) == len(series):
        return []  # none records a time: the report says so, nothing is flagged
    return [
        told(
            MISSING_CODE,
            unknown,
            known=len(series) - len(unknown),
            total=len(series),
            n=len(unknown),
        )
    ]


def time_text(seconds: float) -> str:
    """Return a time in its most readable unit, to four significant figures."""
    for limit, factor, unit in ((1, 1e-3, "ms"), (120, 1, "s"), (7200, 60, "min")):
        if seconds < limit:
            return f"{seconds / factor:.4g} {unit}"
    return f"{seconds / 3600:.4g} h"


WORDS = StepWords(CODE, FRAME_INTERVAL_TOLERANCE, time_text)
"""How the warnings name and compare the time between frames (:mod:`.step_groups`)."""


def interval_data(pre: Preflight, mappings: Mapping[str, AxisMapping]) -> dict | None:
    """Return the report's ``frame_intervals``: the tolerance and each image; None for none.

    Every readable image read with a T role (``mappings``, the axis review's) is listed.
    """
    intervals = image_intervals(pre.metadata.files, pre.discovery.leaves, mappings)
    if not intervals:
        return None
    return {
        "tolerance": FRAME_INTERVAL_TOLERANCE,
        "regularity_tolerance": REGULARITY_TOLERANCE,
        "images": {image.path: image.to_data() for image in intervals},
    }


def interval_rows(data: Mapping) -> list[tuple[str, str, str, str]]:
    """Return one row per image of the report's data: image, frames, time and its source."""
    rows = []
    for path, entry in sorted((data.get(FIELD) or {}).get("images", {}).items()):
        rows.append((path, str(entry["frames"]), *_entry_texts(entry)))
    return rows


def _entry_texts(entry: Mapping) -> tuple[str, str]:
    """Return an image's time between frames and where it comes from, in words."""
    if entry["frames"] < 2:
        return say("single_frame"), ""
    if entry["seconds"] is None:
        return say("not_recorded"), say("no_time_step")
    source = entry["source"] or ""
    found = entry["delta_t"]
    if found is not None:
        times = say("range", low=time_text(found["shortest"]), high=time_text(found["longest"]))
        state = "regular" if entry["regular"] else "irregular"
        source = say("frame_times", source=source, times=times)[state]
        if entry.get("step_agrees") is False:
            source = say("stated_time_differs", source=source, mean=time_text(found["mean"]))
    return time_text(entry["seconds"]), source


def interval_lines(data: Mapping) -> list[str]:
    """Return the report's text lines: how many images have a time, and the irregular ones."""
    images = (data.get(FIELD) or {}).get("images", {})
    if not images:
        return []
    series = {p: e for p, e in images.items() if e["frames"] > 1}
    timed = [e["seconds"] for e in series.values() if e["seconds"] is not None]
    single = len(images) - len(series)
    first = say(
        "time_between_frames",
        timed=len(timed),
        series=len(series),
        values=say("values", steps=range_text(timed, time_text)) if timed else "",
        single=say("single_frames", n=single) if single else "",
        tolerance=FRAME_INTERVAL_TOLERANCE,
        even=REGULARITY_TOLERANCE,
    )
    irregular, differ, unknown = [], [], []
    for path, entry in sorted(series.items()):
        if entry["regular"] is False:
            source = _entry_texts(entry)[1]
            irregular.append(say("frames_not_regular", image=path, source=source))
        if entry.get("step_agrees") is False:
            stated, mean = time_text(entry["seconds"]), time_text(entry["delta_t"]["mean"])
            differ.append(
                say(
                    "image_times_differ",
                    image=path,
                    stated=stated,
                    mean=mean,
                    tolerance=FRAME_INTERVAL_TOLERANCE,
                )
            )
        if entry["seconds"] is None:
            unknown.append(say("no_time_recorded", image=path))
    return [first, *(f"  {line}" for line in (*irregular, *differ, *unknown))]


__all__ = [
    "CODE",
    "FIELD",
    "FRAME_INTERVAL_TOLERANCE",
    "MISSING_CODE",
    "REGULARITY_TOLERANCE",
    "ImageInterval",
    "image_intervals",
    "interval_data",
    "interval_lines",
    "interval_rows",
    "interval_warnings",
    "same_time",
    "time_text",
]
