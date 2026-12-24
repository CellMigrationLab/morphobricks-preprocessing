"""``check``: the run's step stopped after the report.

``check`` discovers the experiment and checks the headers like a run (design v0.4 §1),
then writes ``discovery_report.json`` and its text version to the output folder, holding
the folder's lock while it writes (:func:`write_check_report`). The command line's ``check``
refuses an output folder without a published description first (``A_DESCRIPTION_REQUIRED``).
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from ..axes import AxisMapping, AxisReview
from ..axis_check import AXIS_CHECK_CODES, ConfirmedAxes
from ..axis_review import depth_slices, review_axes
from ..chunk_counts import MissingChunks
from ..discovery import check_output_folder, default_output_folder
from ..discovery_report import RunOutcome, build_report, with_left_out
from ..image_names import position_id
from ..manifest_checks import CheckedImage, compute_checks, mixed_text
from ..projection_issues import stacks_beside_copies_issue
from ..size_checks import Z_STACK_CODE, role_plane_counts, without_z_question
from ..validation import ValidationIssue, warning
from .lock import OutputLockedError, lock_issue, output_lock
from .newer_run import NewerRunRefused
from .output_guard import output_masks_issues
from .preflight import Preflight, fit_calibration
from .publish import write_report


def suggested_review(
    pre: Preflight,
    *,
    missing_as_singleton: bool = False,
    keep_z_stacks: bool = False,
    given: AxisMapping | ConfirmedAxes | None = None,
) -> tuple[Preflight, AxisReview | None]:
    """Review the suggested axis roles, and fit the pixel sizes to them, as ``check`` does.

    ``check`` runs before the user confirms the roles, so its report describes the images
    with the roles the headers suggest: no Z or T size for an image without that axis
    (:func:`.preflight.fit_calibration`). Images lacking some of the suggested axes are
    checked as the run checks them (:func:`.axis_review.review_axes`): the metadata's
    ``missing_axes`` error is replaced by the review's ``missing_axes`` or
    ``ambiguous_missing_axes``, which ``missing_as_singleton`` answers as it does for
    ``run`` (F10, matrix run of 3 November 2026). The review's other issues are about
    roles not confirmed yet, so ``check`` leaves them to ``run``.

    Parameters
    ----------
    pre
        The preflight.
    missing_as_singleton
        The user confirmed that images lacking some of the suggested mapping's axes have
        one plane along them (``check --missing-as-singleton``, the notebook's answer).
    keep_z_stacks
        The user chose to keep the 3-D stacks (``check --keep-z-stacks``): the headers'
        ``z_stacks_not_chosen`` is then not reported.
    given
        The roles the user will give the run (``check --axes``), reviewed in place of the
        suggested ones. Every finding on them is then the run's own
        (:meth:`.axes.AxisReview.combined_issues`); the axis check's stay in the review.

    Returns
    -------
    tuple
        The preflight with its sizes fitted and the arrangement issues of the review, and
        the review of the suggested roles; the preflight not fitted and None when no roles
        can be suggested.
    """
    if keep_z_stacks:
        pre = with_stacks_kept(pre)
    if given is None and pre.suggested_mapping is None:
        return pre, None
    review = review_axes(
        pre.metadata,
        pre.suggested_mapping if given is None else given,
        missing_as_singleton=missing_as_singleton,
        keep_z_stacks=keep_z_stacks,
    )
    if not keep_z_stacks and stacks_beside_copies(pre, review):  # keeping them is no way out
        return suggested_review(
            pre, missing_as_singleton=missing_as_singleton, keep_z_stacks=True, given=given
        )
    fitted = fit_calibration(replace(pre, suggested_mapping=review.mapping), review)[0]
    if given is None:
        issues = missing_answered(fitted.metadata.issues, review)
    else:
        found = review.combined_issues(fitted.metadata)
        issues = tuple(issue for issue in found if issue.code not in AXIS_CHECK_CODES)
    return replace(fitted, metadata=replace(fitted.metadata, issues=issues)), review


def with_stacks_kept(pre: Preflight) -> Preflight:
    """Return the preflight without the headers' question on Z-stacks, which the user answered."""
    issues = without_z_question(pre.metadata.issues)
    return replace(pre, metadata=replace(pre.metadata, issues=issues))


def missing_answered(
    found: tuple[ValidationIssue, ...], review: AxisReview
) -> tuple[ValidationIssue, ...]:
    """Return the headers' issues with ``missing_axes`` judged by ``review``, errors first."""
    if not any(issue.code == MISSING_AXES for issue in found):
        return found
    kept = [issue for issue in found if issue.code != MISSING_AXES]
    missing = [issue for issue in review.issues if issue.code in _MISSING_CODES]
    return tuple(sorted([*kept, *missing], key=lambda issue: not issue.is_error))


def stacks_beside_copies(pre: Preflight, review: AxisReview) -> list[ValidationIssue]:
    """Refuse Z-stacks in a tree of projected copies, by the reviewed roles (ADR 0010 VZ32)."""
    projection = None if pre.conversion is None else pre.conversion.projection
    if projection is None:
        return []
    slices = depth_slices(pre.metadata.files, review.file_mappings)
    return stacks_beside_copies_issue(projection.method, slices)


def with_copies_refusal(pre: Preflight, review: AxisReview) -> AxisReview:
    """Return the review with :func:`stacks_beside_copies` in place of the Z-stacks' choice."""
    refused = stacks_beside_copies(pre, review)
    if not refused:
        return review
    others = [issue for issue in review.issues if issue.code != Z_STACK_CODE]
    return replace(review, issues=(*refused, *others))


def mixed_kinds(pre: Preflight, review: AxisReview) -> list[ValidationIssue]:
    """Warn of volumes and plane images together, by the reviewed roles (ADR 0010 VZ31).

    The places are named by their folders; the run names them by the description's IDs. In a
    tree of projected copies, which cannot hold volumes, the refusal instead.
    """
    if refused := stacks_beside_copies(pre, review):
        return refused
    folders = {image: leaf.labels for leaf in pre.discovery.leaves for image in leaf.images}
    found = []
    for meta in pre.metadata.files:
        path, mapping = meta.relative_path, review.file_mappings.get(meta.relative_path)
        if mapping is None:
            continue
        labels = folders[path]
        unit = (labels[0], "/".join(labels[:2]), "/".join(labels))
        z_count = role_plane_counts(meta.shape, mapping.roles)["Z"]
        found.append(CheckedImage((*labels, position_id(path)), path, z_count, (), unit))
    return [
        warning(check["code"], message, [i["path"] for i in check["images"]], action)
        for check in compute_checks(found)
        for message, action in [mixed_text(check)]
    ]


MISSING_AXES = "missing_axes"
"""The error of images lacking some of the experiment's axes, unless confirmed."""

_MISSING_CODES = frozenset({MISSING_AXES, "ambiguous_missing_axes"})
"""The review's answer to images lacking some axes (:func:`.axis_review.review_axes`)."""


def write_check_report(
    pre: Preflight,
    output_folder: str | os.PathLike | None = None,
    review: AxisReview | None = None,
    extra: Sequence[ValidationIssue] = (),
    left_out: Sequence[MissingChunks] = (),
) -> tuple[Path | None, ValidationIssue | None]:
    """Write the report of ``check`` (status ``"stopped"``) to the output folder.

    It is written while holding the output folder's lock. ``check`` writes no experiment
    design: ``experiment_design.csv`` is derived from the published description by the run.

    Parameters
    ----------
    pre
        The preflight.
    output_folder
        The output folder; defaults to :func:`.discovery.default_output_folder`.
    review
        The axis review of the suggested roles, or None.
    extra
        Further issues ``check`` found besides the preflight's (an undeclared mask type,
        ``R_MASK_TYPE_NOT_DECLARED``), recorded in the report with them.
    left_out
        The OME-Zarr images' chunks probably left out as empty (#739), a line of the report.

    Returns
    -------
    tuple
        ``(path, None)`` when written; ``(None, None)`` when the output folder is inside
        the experiment (nothing is written there; the preflight reports it); ``(None,
        issue)`` when another run holds the folder's lock (``output_locked``) or a masks folder
        recorded by the run in the output folder holds it (``output_inside_masks``; the
        preflight does not know that folder).
    """
    root = pre.discovery.root
    output = default_output_folder(root) if output_folder is None else Path(output_folder)
    output = output.resolve()
    masks = pre.masks.folder if pre.masks is not None else None
    inside_masks = output_masks_issues(output, masks)
    if check_output_folder(root, output) or inside_masks:
        # Nothing is written; the refusal is returned unless the preflight reports it (a
        # masks folder recorded by the run in the output folder, not given to 'check').
        reported = {issue.code for issue in pre.issues}
        return None, next((i for i in inside_masks if i.code not in reported), None)
    output.mkdir(parents=True, exist_ok=True)
    issues = [*pre.issues, *extra]
    report = build_report(pre, output, issues, review=review, outcome=RunOutcome("check"))
    report = with_left_out(report, left_out)
    try:
        with output_lock(output):
            return write_report(report, output), None
    except OutputLockedError as exc:
        return None, lock_issue(exc)
    except NewerRunRefused as exc:  # Spec A14, under the lock (ChatGPT ip-B1)
        return None, exc.issue
