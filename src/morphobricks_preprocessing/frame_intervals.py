"""The time between frames of time-lapse images, reported and compared (#749).

The time between frames is read with the header, never guessed (:mod:`.physical_sizes`): OME
``TimeIncrement`` or ImageJ ``finterval`` in a TIFF file, the ``scale`` of the t axis in an
OME-Zarr image. An OME-TIFF's ``Plane`` ``DeltaT`` (the time each frame was taken) tells
whether the frames are regular, and gives the mean time between frames when no step is stated.

For every image with a T role, the report says the time between frames, where it comes from
and whether the frames are regular, or that none is recorded (``frame_intervals`` in
``discovery_report.json``, a line of ``discovery_report.txt`` and a table of *The data* in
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

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .axes import AxisMapping, file_axis_lengths
from .frame_times import SECONDS
from .validation import ValidationIssue, plural, warning

if TYPE_CHECKING:
    from .discovery import LeafFolder
    from .metadata import TiffMetadata
    from .run.preflight import Preflight

CODE = "different_frame_intervals"
MISSING_CODE = "missing_frame_interval"
FRAME_INTERVAL_TOLERANCE = 0.01
"""Two times between frames within this relative difference of the larger are the same."""
REGULARITY_TOLERANCE = 0.05
"""The frames of one image are regular when every step is within this of the mean step."""
FIELD = "frame_intervals"
"""The key of the report's data; left out when no image is read with a T role."""

MEAN_SOURCE = "OME Plane DeltaT (mean)"

ACTION = (
    "No action needed if the images were acquired at different rates on purpose: compare "
    "speeds and other rates in time units, not per frame. Otherwise check the acquisition "
    "settings or the metadata of these images."
)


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
        low, mean, high = self.delta_t
        limit = REGULARITY_TOLERANCE * mean
        return low > 0 and mean - low <= limit and high - mean <= limit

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
    return abs(a - b) <= FRAME_INTERVAL_TOLERANCE * max(a, b)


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
    by_condition = defaultdict(list)
    for image in intervals:
        if image.frames > 1 and image.seconds is not None:
            by_condition[image.labels[0]].append(image)
    found, agreed = [], {}
    for condition, images in sorted(by_condition.items()):
        groups = _groups(images)
        if len(groups) == 1:
            agreed[condition] = images
            continue
        parts = "; ".join(_group_text(group, folders=True) for group in groups)
        found.append(
            warning(
                CODE,
                f"The time between frames differs between the images of "
                f"{_condition_name(condition)}: {parts}{_within()}",
                sorted(image.path for group in groups[1:] for image in group),
                ACTION,
            )
        )
    found.extend(_between(agreed))
    found.extend(_missing(intervals))
    return found


def _missing(intervals: Iterable[ImageInterval]) -> list[ValidationIssue]:
    """Warn when some time series record a time between frames and others do not."""
    series = [i for i in intervals if i.frames > 1]
    unknown = sorted(i.path for i in series if i.seconds is None)
    if not unknown or len(unknown) == len(series):
        return []  # none records a time: the report says so, nothing is flagged
    return [
        warning(
            MISSING_CODE,
            f"The time between frames is recorded for {len(series) - len(unknown)} of "
            f"{plural(len(series), 'time series', 'time series')} but not for "
            f"{plural(len(unknown), 'other')}, so these cannot be compared with the rest.",
            unknown,
            "If you know the time between frames, export these images again with their "
            "metadata (OME TimeIncrement or ImageJ finterval). If not, there is nothing to do; "
            "compare rates in time units only where the time is known.",
        )
    ]


def _condition_name(condition: str) -> str:
    """Return ``"the condition a"``, or the experiment folder for an empty label."""
    return f"the condition {condition}" if condition else "the experiment folder"


def _between(agreed: Mapping[str, Sequence[ImageInterval]]) -> list[ValidationIssue]:
    """Warn when conditions whose images agree have different times between frames."""
    if len(agreed) < 2:
        return []
    mean = {c: sum(i.seconds for i in images) / len(images) for c, images in agreed.items()}
    order = sorted(agreed, key=lambda c: (mean[c], c))
    groups: list[list[str]] = []
    for condition in order:
        if groups and same_time(mean[groups[-1][0]], mean[condition]):
            groups[-1].append(condition)
        else:
            groups.append([condition])
    if len(groups) == 1:
        return []
    groups.sort(key=lambda group: (-len(group), mean[group[0]]))
    parts = "; ".join(
        f"{_time_text([mean[c] for c in group])} in {_names(group, 'condition')}"
        for group in groups
    )
    return [
        warning(
            CODE,
            f"The time between frames differs between conditions: {parts}{_within()}",
            sorted(i.path for group in groups[1:] for c in group for i in agreed[c]),
            ACTION,
        )
    ]


def _within() -> str:
    """Return the end of a warning: the tolerance and why it matters."""
    return (
        f" (times within {FRAME_INTERVAL_TOLERANCE:.0%} of each other count as the same). "
        "Anything measured per frame, such as a speed or a rate, then means something different "
        "in these images."
    )


def _groups(images: Sequence[ImageInterval]) -> list[list[ImageInterval]]:
    """Group images by time between frames, the largest group first (then the shortest time).

    Sorted by time, an image joins the group whose shortest time it is the same as.
    """
    groups: list[list[ImageInterval]] = []
    for image in sorted(images, key=lambda i: (i.seconds, i.path)):
        if groups and same_time(groups[-1][0].seconds, image.seconds):
            groups[-1].append(image)
        else:
            groups.append([image])
    return sorted(groups, key=lambda group: (-len(group), group[0].seconds))


def _group_text(group: Sequence[ImageInterval], *, folders: bool = False) -> str:
    """Return a group's time and image count, with its folders below the condition."""
    text = f"{_time_text([i.seconds for i in group])} ({plural(len(group), 'image')}"
    if folders:
        names = sorted({"/".join(filter(None, image.labels[1:])) for image in group} - {""})
        text += f" in {', '.join(names)}" if names else ""
    return text + ")"


def _names(names: Sequence[str], noun: str) -> str:
    """Return ``"the condition a"`` or ``"the conditions a, b"``."""
    return f"the {noun}{'' if len(names) == 1 else 's'} {', '.join(names)}"


def time_text(seconds: float) -> str:
    """Return a time in its most readable unit, to four significant figures."""
    for limit, factor, unit in ((1, 1e-3, "ms"), (120, 1, "s"), (7200, 60, "min")):
        if seconds < limit:
            return f"{seconds / factor:.4g} {unit}"
    return f"{seconds / 3600:.4g} h"


def _time_text(values: Sequence[float]) -> str:
    """Return one time, or the range of a group's times."""
    low, high = min(values), max(values)
    return time_text(low) if low == high else f"{time_text(low)} to {time_text(high)}"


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
        return "single frame", ""
    if entry["seconds"] is None:
        return "not recorded", "no time step in the image metadata"
    source = entry["source"] or ""
    found = entry["delta_t"]
    if found is not None:
        times = f"{time_text(found['shortest'])} to {time_text(found['longest'])}"
        state = "regular" if entry["regular"] else "not regular"
        source += f"; frame times (OME DeltaT) {state}, {times} apart"
        if entry.get("step_agrees") is False:
            source += f"; the stated step differs from the mean DeltaT, {time_text(found['mean'])}"
    return time_text(entry["seconds"]), source


def interval_lines(data: Mapping) -> list[str]:
    """Return the report's text lines: how many images have a time, and the irregular ones."""
    images = (data.get(FIELD) or {}).get("images", {})
    if not images:
        return []
    series = {p: e for p, e in images.items() if e["frames"] > 1}
    timed = [e for e in series.values() if e["seconds"] is not None]
    line = (
        f"Time between frames: {len(timed)} of {plural(len(series), 'time series', 'time series')}"
        " recorded"
    )
    if timed:
        line += f" ({_time_text([e['seconds'] for e in timed])})"
    if len(images) > len(series):
        line += f"; {plural(len(images) - len(series), 'single-frame image')}"
    line += (
        f". Images and conditions are compared within {FRAME_INTERVAL_TOLERANCE:.0%}; frames "
        f"are regular when every step is within {REGULARITY_TOLERANCE:.0%} of the mean step"
    )
    lines = [line]
    lines.extend(
        f"  {path}: frames not regular ({_entry_texts(entry)[1]})"
        for path, entry in sorted(series.items())
        if entry["regular"] is False
    )
    lines.extend(
        f"  {path}: the stated time step ({time_text(entry['seconds'])}) and the mean DeltaT "
        f"({time_text(entry['delta_t']['mean'])}) differ by more than "
        f"{FRAME_INTERVAL_TOLERANCE:.0%}"
        for path, entry in sorted(series.items())
        if entry.get("step_agrees") is False
    )
    lines.extend(
        f"  {path}: no time between frames recorded"
        for path, entry in sorted(series.items())
        if entry["seconds"] is None
    )
    return lines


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
