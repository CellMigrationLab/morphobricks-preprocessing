"""The messages of a refused Z projection (issue #176, contract §17 "Projected copies").

Each function builds one error in plain language, naming the images and an action. Every one
of them stops the conversion before anything is written. Nothing here reads or writes
anything.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from .folder_rules import FOLDER_RULE_CODES
from .projection import Projection, ProjectionRefused
from .validation import ValidationIssue, agree, error, plural, warning

FOLDER_CODES = frozenset({"masks_folder_not_found", *FOLDER_RULE_CODES})
"""The masks-folder errors after which no mask of the folder is looked at (issue #563)."""

_METHODS_HINT = "Use max or mean, or a shorter slice range."


def _few(items: Sequence[str], shown: int = 5) -> str:
    """Return the first few items for a message."""
    listed = ", ".join(items[:shown])
    return listed + (f", and {len(items) - shown} more" if len(items) > shown else "")


def nothing_to_project_issue(roles: str) -> ValidationIssue:
    """Refuse a projection when no image has a depth axis under the confirmed roles."""
    return error(
        "nothing_to_project",
        f"--project was given, but no image has a depth axis (Z) under the roles {roles}. "
        "Nothing was written.",
        [],
        "Check the stored axis order: Z must be the axis of the slices of a stack. If these "
        "images have no depth dimension, omit --project.",
    )


def z_range_issue(projection: Projection, sizes: Mapping[str, int]) -> ValidationIssue:
    """Refuse a slice range that does not fit every image (it is never shortened to fit)."""
    start, stop = projection.z_range
    paths = sorted(sizes)
    shorter = _few([f"{p}: {sizes[p]} slice{'' if sizes[p] == 1 else 's'}" for p in paths])
    return error(
        "projection_z_range_outside",
        f"The slice range {start}:{stop} does not fit {plural(len(paths), 'image')} "
        f"({shorter}). Nothing was written.",
        paths,
        "Give a range every image has, or leave it out to use all slices.",
    )


def pixel_type_issue(paths: Sequence[str], refused: ProjectionRefused) -> ValidationIssue:
    """Refuse images of a pixel type no projected copy can hold."""
    return error(
        refused.code,
        f"{plural(len(paths), 'image')} cannot be projected: {refused} Nothing was written.",
        paths,
        "Save these images again in a type OME-TIFF holds (for example 32-bit), if their "
        "values fit, or exclude them.",
    )


def inexact_issue(paths: Sequence[str], refused: ProjectionRefused) -> ValidationIssue:
    """Refuse a sum or mean that could not be held exactly."""
    return error(
        refused.code,
        f"{refused} Images: {_few(sorted(paths))}.",
        paths,
        _METHODS_HINT,
    )


def over_memory_issue(path: str, needed: str, limit: str, count: int) -> ValidationIssue:
    """Refuse a projection whose working planes do not fit the memory limit."""
    more = f" (and {count - 1} more image{'s' if count > 2 else ''})" if count > 1 else ""
    return error(
        "projection_over_memory_limit",
        f"Projecting {path}{more} needs {needed} for one plane and its running total; the "
        f"limit is {limit}. Nothing was written.",
        [path],
        "Increase --memory-limit only if sufficient RAM is available, or export smaller images "
        "for projection.",
    )


PROJECTED_WITH_STACKS = "projected_copies_with_stacks"
"""The error of a tree of projected copies that still holds a Z-stack: a run records one
``z_handling`` (Spec ADR 0010 VZ32), projected or kept, never both."""


def stacks_beside_copies_issue(method: str, slices: Mapping[str, int]) -> list[ValidationIssue]:
    """Refuse the Z-stacks of a tree made with ``convert --project``, or return nothing."""
    stacks = sorted(path for path, n in slices.items() if n > 1)
    if not stacks:
        return []
    listed = _few([f"{path} ({slices[path]} slices)" for path in stacks])
    return [
        error(
            PROJECTED_WITH_STACKS,
            f"This experiment folder was made with convert --project {method}, but "
            f"{plural(len(stacks), 'image')} in it still {agree(stacks, 'has', 'have')} several "
            f"depth slices: {listed}. A run is recorded either as projected or as keeping its "
            "Z-stacks, never both.",
            stacks,
            "Leave the Z-stacks out of this run with --exclude, as they were left out of the "
            "projection, and publish the description again if a folder is left empty; or convert "
            "again so that every image is projected. To keep the Z-stacks as volumes, put the "
            "original images in their own experiment folder.",
        )
    ]


def zarr_issue(paths: Sequence[str]) -> ValidationIssue:
    """Refuse OME-Zarr images in a projection (they are not projected yet)."""
    return error(
        "projection_zarr_not_supported",
        "Projection of OME-Zarr source images is not supported in this release "
        f"({plural(len(paths), 'OME-Zarr image')}). No projected copies were written.",
        paths,
        "Export suitable TIFF copies of these images before projection, or process the TIFF "
        "images separately.",
    )


def masks_3d_issue(by_type: Mapping[str, Sequence[str]]) -> ValidationIssue:
    """Warn that masks of the projected images have depth slices (Z) and are not carried.

    PP2 (owner, 20 December 2026): the images are projected; the masks stay where they are.
    A run that pairs them with the projected copies refuses them (their sizes differ).
    """
    paths = sorted({p for found in by_type.values() for p in found})
    types = ", ".join(sorted(by_type))
    return warning(
        "projection_masks_3d",
        f"Masks of type {types} for {plural(len(paths), 'mask')} have depth slices (Z). "
        "Masks are never projected (a projected label image merges different objects): the "
        "images were projected, these masks were not carried to the copies.",
        paths,
        "Create new 2-D masks from the projected images and give them to the run on the "
        "copies. Keep the 3-D masks with the original images: a run that pairs them with "
        "the projected copies refuses them.",
    )


def masks_axes_unknown_issue(paths: Sequence[str]) -> ValidationIssue:
    """Refuse a projection while masks have axes that are not known (they might be 3-D)."""
    return error(
        "projection_masks_axes_unknown",
        f"{plural(len(paths), 'mask')} of the images have more than Y and X, and their axes "
        "are not named, so it is not known whether they have depth slices (Z). Masks are "
        "never projected, and no axis is guessed. Nothing was written.",
        paths,
        "If you know the axes, state them once per mask type, for example --mask-axes Cells=ZYX "
        '(in Python, mask_axes={"Cells": "ZYX"}). Otherwise check and export the mask axes '
        "correctly. If these masks belong to the original 3-D "
        "images, keep them separate from the projected experiment.",
    )


def masks_unverified_issue(
    by_code: Mapping[str, Sequence[str]], folder_messages: Sequence[str] = ()
) -> ValidationIssue:
    """Refuse a projection while masks of the images could not be looked at (issue #563).

    ``folder_messages`` are the inventory's own messages about the masks folder (they name
    it); the other problems are named by their code and paths.
    """
    paths = sorted({p for found in by_code.values() for p in found})
    named = [
        code + (f": {_few(sorted(set(found)))}" if found else "")
        for code, found in sorted(by_code.items())
        if code not in FOLDER_CODES
    ]
    why = " ".join(
        [*folder_messages, *([f"Masks not looked at: {'; '.join(named)}."] if named else [])]
    )
    return error(
        "projection_masks_unverified",
        "Not every mask of the images to project could be looked at, so it is not known "
        "whether they have depth slices (Z); masks are never projected, and a mask that was "
        f"not looked at is not taken for 2-D. {why} Nothing was written.",
        paths,
        "If the masks folder has moved, give its current place with --masks. Otherwise rename, "
        "re-save or remove the masks named, so that each one opens and names one image.",
    )


def projection_failed_issue(path: str, refused: ProjectionRefused) -> ValidationIssue:
    """Refuse a projection that the pixels made impossible (overflow, undefined sum)."""
    return error(
        refused.code,
        f"{path}: {refused} Nothing was written.",
        [path],
        "Use max, or mean if the values allow it; or exclude this image.",
    )


def _held(projection: Projection | None) -> str:
    """Return how a tree's copies were made, for a message."""
    if projection is None:
        return "no projections"
    bounds = projection.z_range
    where = "all slices" if bounds is None else f"slices {bounds[0]}:{bounds[1]}"
    return f"{projection.method} projections of {where}"


def projection_differs_issue(
    dest: Path, paths: Sequence[str], held: Projection | None, asked: Projection | None
) -> ValidationIssue:
    """Refuse another method or slice range into a tree already made with one."""
    return error(
        "copy_differs",
        f"{plural(len(paths), 'image')} in {dest} differ from the copies this conversion would "
        f"write: the folder holds {_held(held)}, and you asked for {_held(asked)}. One folder "
        "holds one method and one slice range. Nothing was overwritten.",
        list(paths),
        "Use a new, empty folder for this projection.",
    )
