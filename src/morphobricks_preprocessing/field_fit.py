"""Whether one new image fits the experiment it was acquired for (:mod:`.dataset_field`).

A small run of one image has nothing to compare it with, so on its own it accepts an image that
the run of the whole experiment refuses later. :func:`experiment_issues` finds that now, with the
whole run's own checks, on the new image and one image the experiment's run recorded.
:func:`zero_planes` finds planes no pixel was saved into yet. Nothing is written.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

from .axes import AxisMapping
from .axis_review import review_axes
from .dataset_check import taken_over
from .discovery import DiscoveryResult, discover_experiment
from .manifest import FileEntry, RunManifest
from .mask_names import images_named_as_masks, mask_name_issues
from .masks.files import ambiguous_issue
from .masks.pairing import ImageNames
from .planes import Plane, iter_planes
from .run import preflight
from .run.description_run import RunDescription, check_description
from .run.image_reads import ImageReads, known_headers
from .size_checks import without_z_question
from .unit_consistency import WHOLE_EXPERIMENT_CODES
from .validation import ValidationIssue, error


def _neighbour(root: Path, recorded: RunManifest, image: str) -> str | None:
    """Return a recorded image that is unchanged, of the image's folder if there is one.

    The image itself comes last: recorded and unchanged, it has passed the whole run.
    """
    folder = image.rpartition("/")[0]

    def distance(entry: FileEntry) -> tuple[bool, bool]:
        """Order the image itself last, and the images of its folder first."""
        path = entry.relative_path
        return path == image, path.rpartition("/")[0] != folder

    for entry in sorted(recorded.files, key=distance):
        try:
            found = (root / entry.relative_path).stat()
        except OSError:
            continue
        if (found.st_size, found.st_mtime_ns) == (entry.size, entry.mtime_ns):
            return entry.relative_path
    return None


def _named_after(
    found: DiscoveryResult, image: str, excluded: Iterable[str]
) -> list[ValidationIssue]:
    """Return the run's refusal of images already there that are named as a mask of this one."""
    named = {name for name, owner in images_named_as_masks(found.leaves) if owner == image}
    others = [path for path in found.images if path not in named]
    return mask_name_issues(found.leaves, excluded=[*others, *excluded])


def _ambiguous(found: DiscoveryResult, masks: Iterable[str]) -> list[ValidationIssue]:
    """Return the run's refusal of masks that another image of the experiment could have too."""
    names = ImageNames(image for leaf in found.leaves for image in leaf.images)
    paths = [path for path in masks if len(names.matches(PurePosixPath(path))) > 1]
    return [ambiguous_issue(paths)] if paths else []


def experiment_issues(
    root: Path,
    output: Path,
    recorded: RunManifest,
    described: RunDescription,
    image: str,
    mapping: AxisMapping,
    masks: Iterable[str] = (),
    reads: ImageReads | None = None,
) -> tuple[ValidationIssue, ...] | None:
    """Return why the whole experiment's run would refuse the image; None: nothing to compare.

    Parameters
    ----------
    root, output
        The experiment folder and its run's output folder; both are only read.
    recorded, described
        The run and the description there.
    image
        The new image, relative to ``root``.
    mapping
        The image's own axis roles in its small run. The whole run reads it with the recorded
        ones; an image the two read differently is reported (``axes_differ``).
    masks
        The image's masks registered with it, relative to the masks folder.
    reads
        The headers already read; that of the recorded image is added.

    Returns
    -------
    tuple of ValidationIssue or None
        Errors only. None when no recorded image is unchanged, so nothing can be compared.
    """
    neighbour = _neighbour(root, recorded, image)
    if neighbour is None:
        return None
    found = discover_experiment(root, output)
    pair = {image, neighbour}
    others, known = [path for path in found.images if path not in pair], known_headers(reads, {})
    pre = preflight(root, output, exclude=others, recorded=known)
    if reads is not None:
        reads.keep_headers(pre)
    settings = recorded.settings
    review = review_axes(
        pre.metadata,
        recorded.mapping,
        missing_as_singleton=settings.missing_as_singleton,
        keep_z_stacks=taken_over(recorded, (), False).keep_z_stacks,
    )
    names = [issue for issue in pre.discovery.issues if image in issue.paths]
    names += _named_after(found, image, settings.exclude)
    names += _ambiguous(found, masks)
    # The comparisons of whole folders are the axis review's and the description's, as in a run.
    # So is the question about Z-stacks: the axis review asks it unless the run recorded an answer.
    asked = without_z_question(pre.metadata.issues)
    headers = [issue for issue in asked if issue.code not in WHOLE_EXPERIMENT_CODES]
    _, layout = check_description(described, pre, review.file_mappings)
    # The folders left out of this comparison count as missing; those issues name no image of it.
    issues = [*names, *headers, *review.issues, *(i for i in layout if pair & set(i.paths))]
    errors = tuple(dict.fromkeys(issue for issue in issues if issue.is_error))
    read = review.file_mappings.get(image)
    if errors or read is None or read.roles == mapping.roles:
        return errors
    differ = error(
        "axes_differ",
        f"{image} was given other axis roles than the experiment's run reads it with.",
        [image],
        "Give the axis roles you confirmed for the experiment.",
    )
    return (differ,)


def _all_zero(plane: Plane) -> bool:
    """Return whether every pixel of a plane is 0."""
    return not any(block.pixels.any() for block in plane.blocks())


def zero_planes(path: str | os.PathLike, mapping: AxisMapping) -> tuple[tuple[int, ...], int]:
    """Return the channels (C index) with a plane of only zeros, and how many planes those are."""
    empty = [plane.c or 0 for plane in iter_planes(path, mapping) if _all_zero(plane)]
    return tuple(sorted(set(empty))), len(empty)


__all__ = ["experiment_issues", "zero_planes"]
