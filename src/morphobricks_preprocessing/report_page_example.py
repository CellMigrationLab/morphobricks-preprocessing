"""Which image stands for a condition: the representative image of the report's example pictures.

An image is representative when its quality measures (``image_qc.csv``), in all its channels, lie
nearest to the median of its condition. :func:`nearest_first` is the one home of that choice. It
reads what the run measured and no image. Pure.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from statistics import mean, median

from .image_checks import set_apart
from .image_groups import measured
from .image_qc import METRICS
from .manifest_files import FileEntry
from .report_page_image_checks import zero_images
from .report_page_model import PageInputs
from .report_page_saturation import saturated
from .report_page_slices import over_limit

KEPT = "example"
REPRESENTATIVE, NOT_MEASURED, ONLY = range(3)
"""Why an image is the example, by its place in the texts ``example_how`` and ``example_legend``."""


def _flagged(inputs: PageInputs) -> set[str]:
    """Return the images a check of single images names, for what they show or for cut signal."""
    return (
        set_apart(inputs)
        | {path for _, path, *_ in saturated(inputs)}
        | {limit.path for limit in inputs.groups.limits}
        | {zero.path for zero in zero_images(inputs)}
        | {cut.slices.path for cut in over_limit(inputs)}
    )


def _distances(inputs: PageInputs, flagged: set[str]) -> dict[str, float]:
    """Return how far each measured image is from the middle of its condition, from 0 to 1.

    The mean, over its channels and measures, of the share of the images that are nearer to the
    median: ranks, so that no measure needs a scale. An image without a value that others of its
    condition have is the last in it. The median is that of the images no check names.
    """
    shares: dict[str, list[float]] = defaultdict(list)
    images: dict[str, set[str]] = defaultdict(set)
    columns: list[tuple[str, dict[str, float]]] = []
    for measure in METRICS:
        joined: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
        for (condition, _, channel), values in measured(inputs, measure, ()).items():
            joined[condition, channel] |= values
            images[condition] |= values.keys()
        columns += [(condition, values) for (condition, _), values in joined.items()]
    for condition, values in columns:
        middle = median([v for p, v in values.items() if p not in flagged] or values.values())
        away = {path: abs(value - middle) for path, value in values.items()}
        order = sorted(away.values())
        for path in images[condition]:
            near = path in away
            shares[path].append(bisect_left(order, away[path]) / len(order) if near else 1.0)
    return {path: mean(found) for path, found in shares.items()}


def _kept(inputs: PageInputs) -> tuple[list[FileEntry], dict[str, float]]:
    """Return the images in their order and their distances, worked out once for a page."""
    if KEPT not in inputs.kept:
        flagged = _flagged(inputs)
        far = _distances(inputs, flagged)

        def place(entry: FileEntry) -> tuple[bool, float, str]:
            path = entry.relative_path
            return path in flagged, far.get(path, 1.0), path

        inputs.kept[KEPT] = sorted(inputs.manifest.files, key=place), far
    return inputs.kept[KEPT]


def nearest_first(inputs: PageInputs) -> list[FileEntry]:
    """Return every image, the most representative of its condition first.

    One that a check names comes after all the others; equal ones, and those without measures, are
    in the order of their paths.
    """
    return _kept(inputs)[0]


def why_shown(inputs: PageInputs, path: str) -> int:
    """Return why the first image of a condition is its example, as the page words it."""
    labels = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    if list(labels.values()).count(labels[path]) == 1:
        return ONLY
    return REPRESENTATIVE if path in _kept(inputs)[1] else NOT_MEASURED


__all__ = ["NOT_MEASURED", "REPRESENTATIVE", "nearest_first", "why_shown"]
