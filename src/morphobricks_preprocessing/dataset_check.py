"""Validate a described dataset before preprocessing: the command line's ``check``, for Python.

:func:`validate_dataset` runs exactly what ``morphobricks-preprocessing check`` runs, and the
command prints its result:

1. a published description is required (``A_DESCRIPTION_REQUIRED``, before anything is read);
2. the earlier run's exclusions, masks folder and ``missing_as_singleton`` answer are taken
   over where none is given, so the check covers what the next run will read;
3. the folder and header check (:func:`.run.preflight.preflight`, no pixel read), with the
   axis roles the headers **suggest** reviewed (:func:`.run.check_step.suggested_review`):
   they are a suggestion, never confirmed here, and the run needs them confirmed. The roles
   given with ``axes`` are judged instead, as the run judges them;
4. mask types found that the description does not declare (``R_MASK_TYPE_NOT_DECLARED``, as
   the run refuses them), OME-Zarr stores whose chunks leave no window within the memory limit,
   planes the run cannot read within its default memory limit (a warning: the run takes another),
   and the image type the headers (or the description) suggest;
5. optionally the report (``discovery_report.json`` and ``.txt``, status ``stopped``) in the
   output folder, under its lock (:func:`.run.check_step.write_check_report`). It is the only
   file written; ``write_report=False`` writes nothing.

Omitted inputs and explicit ones differ: ``exclude=None`` takes the earlier run's exclusions,
``exclude=()`` checks every image; ``masks_folder=None`` takes the earlier run's masks folder,
``masks_folder=False`` checks without one.
"""

from __future__ import annotations

import math
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from functools import cached_property
from pathlib import Path
from typing import Literal, TypedDict, Unpack

from .axes import AxisMapping, AxisReview
from .axis_check import ConfirmedAxes, only_suggested
from .axis_review import review_axes
from .dataset_axes import AXES_MISFIT, AXES_TEXT, AxisAnswer, axes_for_run, resolve_axes
from .dataset_scan import path_list
from .description_run_text import physical_issues
from .discovery import default_output_folder
from .fingerprint import unchanged_confirmation
from .frame_intervals import image_intervals, interval_warnings
from .image_consistency import ARRANGED_DIFFERENTLY
from .image_type import ImageTypeReview, review_image_type
from .manifest import RunManifest
from .mask_checks import mask_issues
from .over_limit_advice import ADVISED, ConvertCommand, with_advice
from .physical_check import undeclared_mask_types
from .planes import DEFAULT_MEMORY_LIMIT, check_planes
from .report_page_front import slices_note
from .required_description import is_published, undescribed_issue
from .run.check_step import mixed_kinds, suggested_review, write_check_report
from .run.description_run import (
    check_description,
    described_preflight,
    header_counts,
    load_description,
    published_image_type,
)
from .run.preflight import Preflight, preflight
from .run.recorded import GivenInputs, recorded_masks_folder, resolve_inputs, usable
from .run.reuse import read_previous
from .unit_consistency import unit_checked
from .validation import ValidationIssue, error, has_errors, warning
from .window_chunks import check_window_chunks
from .z_steps import z_step_warnings
from .zarr_missing import chunk_warnings, image_chunks, left_out


@dataclass(frozen=True)
class DatasetCheck:
    """What validating a dataset found; nothing in it is confirmed for the user.

    ``refusal`` is ``A_DESCRIPTION_REQUIRED`` when the output folder holds no published
    description (``experiment_not_found`` when the experiment folder does not exist; then nothing
    else ran), or ``axes_do_not_fit`` for roles that do not fit the
    images' axes. ``preflight`` is the folder and header check;
    ``axis_review`` reviews the roles you gave, else the **suggested** ones: ``suggested_axes``
    (pass suggested roles to the run only once you confirmed them). ``taken_over`` names the
    earlier run's inputs reused. ``report`` is the report written (None when not asked, or
    refused with ``report_refusal``).
    """

    experiment: Path
    output_folder: Path
    refusal: ValidationIssue | None = None
    preflight: Preflight | None = None
    axis_review: AxisReview | None = None
    image_type: ImageTypeReview | None = None
    description_issues: tuple[ValidationIssue, ...] = ()
    """The run's refusals from the description: layouts, image types, undeclared masks."""
    window_issues: tuple[ValidationIssue, ...] = ()
    exclude: tuple[str, ...] = ()
    masks_folder: Path | None = None
    missing_as_singleton: bool = False
    missing_reused: bool = False
    """True when ``missing_as_singleton`` is the earlier run's yes, not given now."""
    keep_z_stacks: bool = False
    """The choice to keep the 3-D stacks, given or the earlier run's (ADR 0010 VZ32)."""
    taken_over: tuple[str, ...] = ()
    report: Path | None = None
    report_refusal: ValidationIssue | None = None
    run_axes: AxisAnswer | None = None
    """What the run will say about the axis roles, with those to choose from when one is needed."""

    @property
    def suggested_axes(self) -> AxisMapping | None:
        """The roles you gave, else those the headers suggest (None: none); not confirmed."""
        return None if self.preflight is None else self.preflight.suggested_mapping

    @property
    def issues(self) -> tuple[ValidationIssue, ...]:
        """Every issue found, errors first within each part, in the order ``check`` prints."""
        if self.refusal is not None:
            return (self.refusal,)
        out = [*self.preflight.issues, *self.description_issues]
        if self.axis_review is not None:
            out += [*self.axis_review.axis_errors, *self.axis_review.axis_check]
        out += self.window_issues
        if self.report_refusal is not None:
            out.append(self.report_refusal)
        return tuple(dict.fromkeys(out))

    @property
    def ok(self) -> bool:
        """True when nothing stops preprocessing (warnings may remain: read them)."""
        if self.refusal is not None or self.report_refusal is not None:
            return False
        axis_errors = () if self.axis_review is None else self.axis_review.axis_errors
        others = (*self.description_issues, *self.window_issues)  # the run stops on both
        return self.preflight.ok and not axis_errors and not has_errors(others)

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        """The issues that stop preprocessing."""
        return tuple(issue for issue in self.issues if issue.is_error)


@dataclass(frozen=True)
class RunInputsUsed:
    """The inputs the next run uses, each given or else the earlier run's (the run's own rule).

    ``taken_over`` names, in words, what was taken from the earlier run (for the message that
    says so); ``missing_reused`` is True when the earlier run's yes to
    ``missing_as_singleton`` is reused.
    """

    exclude: tuple[str, ...]
    masks_folder: Path | None
    mask_axes: dict[str, str]
    missing_as_singleton: bool
    missing_reused: bool
    taken_over: tuple[str, ...]
    keep_z_stacks: bool = False


def taken_over(
    recorded: RunManifest | None,
    exclude: Iterable[str] | None,
    masks_folder: str | os.PathLike | Literal[False] | None,
    mask_axes: Mapping[str, str] | None = None,
    missing_as_singleton: bool | None = None,
    keep_z_stacks: bool | None = None,
) -> RunInputsUsed:
    """Return the inputs the run will use: :func:`.run.recorded.resolve_inputs`, the run's rule.

    ``None`` is the earlier run's (exclusions, masks folder and its mask axes,
    ``missing_as_singleton``); ``exclude=()`` and ``masks_folder=False`` clear them. ``check``,
    ``run``, :func:`validate_dataset` and :func:`.dataset_run.plan_preprocessing` all take their
    inputs from here, as the run itself and the notebook's defaults do.
    """
    given_exclude = path_list("exclude", exclude)
    folder = masks_folder if masks_folder in (None, False) else Path(masks_folder)
    given = GivenInputs(
        exclude=given_exclude,
        masks_folder=folder,
        mask_axes=None if mask_axes is None else dict(mask_axes),
        missing_as_singleton=missing_as_singleton,
        keep_z_stacks=keep_z_stacks,
    )
    resolved = resolve_inputs(given, recorded)
    taken = []
    if given_exclude is None and recorded is not None and recorded.settings.exclude:
        taken.append(f"{len(resolved.exclude)} excluded image(s)")
    recorded_folder = None if recorded is None else recorded_masks_folder(recorded)
    if masks_folder is None and recorded_folder is not None:
        taken.append(f"the masks folder {(recorded.masks or {}).get('folder')}")
    return RunInputsUsed(
        exclude=tuple(resolved.exclude),
        masks_folder=None if resolved.masks_folder is None else Path(resolved.masks_folder),
        mask_axes=dict(resolved.mask_axes or {}),
        missing_as_singleton=bool(resolved.missing_as_singleton),
        missing_reused=missing_as_singleton is None and bool(resolved.missing_as_singleton),
        taken_over=tuple(taken),
        keep_z_stacks=resolved.keep_z_stacks,
    )


def undeclared_masks(pre: Preflight, output: Path) -> list[ValidationIssue]:
    """Return the run's refusal of every mask type found that the description does not declare.

    The mask types are names only, so they are reported exactly as the run refuses them
    (``R_MASK_TYPE_NOT_DECLARED``), OME-Zarr label images included; no pixel is read.
    """
    if pre.masks is None or not pre.masks.types:
        return []
    found, _ = load_description(output.resolve())
    if found is None:  # an unreadable description is refused by the run with its own words
        return []
    return physical_issues(undeclared_mask_types(found.description, pre.masks.types))


def described(
    pre: Preflight, output: Path, roles: Mapping[str, AxisMapping] | None = None
) -> tuple[Preflight, tuple[ValidationIssue, ...]]:
    """Return the preflight as the run judges a described experiment, and the layout refusals.

    The experiment-wide channel, pixel-type and dimension checks are replaced by the
    description's own per unit (:func:`.run.description_run.described_preflight`), as in the
    run; the description's layout and per-type checks are added. The physical checks need
    confirmed axis ``roles`` by image: without any given to ``check``, only what the headers show
    by themselves is reported (:func:`.run.description_run.header_counts`), the rest by the run.
    """
    found, problems = load_description(output)
    if found is None:  # unreadable: the run refuses it with these words
        return pre, tuple(problems)
    counted = [] if roles is not None else header_counts(found.description, pre)
    kept = described_preflight(pre, with_roles=roles is not None or bool(counted))
    return kept, (*check_description(found, pre, roles)[1], *counted)


@dataclass(frozen=True)
class FolderCheck:
    """The folder and header check (pass 1, no pixel read) of an experiment.

    ``found`` is :func:`.run.preflight.preflight`'s result, the check ``check`` judges and
    reports (:func:`check_findings`); :attr:`checked` the same check with its
    whole-experiment comparisons made inside each unit, as a described run (the notebook's
    folder check, strict answers) reads it.
    """

    found: Preflight

    @cached_property
    def checked(self) -> Preflight:
        """The check compared within each unit (:func:`.unit_consistency.unit_checked`)."""
        return unit_checked(self.found)


def check_folder(
    experiment: str | os.PathLike, output_folder: str | os.PathLike | None, **options: object
) -> FolderCheck:
    """Check the folders and the image headers (no pixel): the first step of every route.

    :func:`validate_dataset` (``check``), the notebook's *Check folder* and the strict answers
    of :func:`.dataset_describe.describe_dataset` start here, then judge the result with
    :func:`check_findings` or read :attr:`FolderCheck.checked`.

    Parameters
    ----------
    experiment, output_folder
        The experiment folder (never written to) and the output folder.
    **options
        The keywords of :func:`.run.preflight.preflight`, as given: ``exclude``,
        ``masks_folder``, ``mask_axes`` (no earlier run's input is taken over here:
        :func:`taken_over`), ``bind_headers`` (each header read between two fingerprints that
        must agree, so later pictures and the save are of the images as this check read them),
        ``progress``, ``recorded`` (an earlier check's headers, reused where unchanged) and
        ``folder_order`` (before the experiment is described).
    """
    return FolderCheck(preflight(experiment, output_folder, **options))


def _mask_planes(pre: Preflight, review: AxisReview) -> list[ValidationIssue]:
    """Return the run's mask findings by the reviewed roles that the header check did not give.

    An image with an axis of several planes that has no role yet is left to the run, which is
    told the roles; one of a single plane needs none.
    """
    if pre.masks is None:
        return []
    said = set(pre.masks.issues)
    shapes = {meta.relative_path: meta.shape for meta in pre.metadata.files}
    named = {
        path: m
        for path, m in review.file_mappings.items()
        if all(role or size == 1 for role, size in zip(m.roles, shapes[path], strict=True))
    }
    review = replace(review, file_mappings=named)
    return [i for i in mask_issues(pre.masks, pre.metadata, review) if i not in said]


def _planes_over_memory(
    pre: Preflight, review: AxisReview, output: Path, missing_as_singleton: bool
) -> list[ValidationIssue]:
    """Return, as warnings, the planes the run refuses at its default memory limit.

    Warnings, since the run may be given a higher limit (``--memory-limit``). Images the axis
    review refuses are left to it. Only an image of more than 1/64 of that limit is opened again:
    the run plans at most about 40 times the bytes of a plane.
    """
    small = {
        f.relative_path
        for f in pre.metadata.files
        if f.dtype and math.prod(f.shape) * f.dtype.itemsize * 64 <= DEFAULT_MEMORY_LIMIT
    }
    skip = {*review.axis_error_files, *small}
    mappings = {path: m for path, m in review.file_mappings.items() if path not in skip}
    root, roles = pre.discovery.root, review.mapping.roles_string
    left_out = pre._chosen_exclusions  # convert names a damaged image itself
    command = ConvertCommand(root, roles, output, left_out, missing_as_singleton)
    found = [i for i in check_planes(root, mappings) if i.code in ADVISED]
    advised = with_advice(found, root, mappings, command, DEFAULT_MEMORY_LIMIT)
    return [warning(i.code, i.message, i.paths, i.action) for i in advised]


def check_findings(
    found: Preflight,
    output: Path,
    *,
    missing_as_singleton: bool = False,
    keep_z_stacks: bool = False,
    write: bool = True,
    axes: AxisMapping | ConfirmedAxes | None = None,
) -> DatasetCheck:
    """Judge a folder check as the next run will and write its report: ``check``'s one sequence.

    Called by :func:`validate_dataset` and by the notebook's folder check (the same report, made
    before the user names the axes there). ``axes`` are the roles the user gave the run, judged
    in place of the suggested ones.
    Raises ``OSError`` when the report cannot be written.
    """
    if axes is not None:  # a plain stack changed since it was confirmed is not covered, as in 'run'
        axes = unchanged_confirmation(axes, found.discovery.root)
    pre, review = suggested_review(
        found,
        missing_as_singleton=missing_as_singleton,
        keep_z_stacks=keep_z_stacks,
        given=axes,
    )
    undeclared: tuple[ValidationIssue, ...] = ()
    if is_published(output):
        roles = None if axes is None else review.file_mappings
        pre, layout = described(pre, output, roles)
        undeclared = tuple(dict.fromkeys((*layout, *undeclared_masks(pre, output))))
    if review is None and keep_z_stacks:  # no one --axes fits: the run refuses that too
        clash = (i for i in found.metadata.issues if i.code == ARRANGED_DIFFERENTLY)
        undeclared = (*undeclared, *clash)
    chunks, kind, path, refused, images = (), None, None, None, ()
    if axes is None:
        pre, review, undeclared, answer = _as_run(pre, review, undeclared, missing_as_singleton)
    else:  # the run is told these roles: nothing is left to ask
        answer = AxisAnswer(review.mapping, stated=True)
    if review is not None:
        root = pre.discovery.root
        images = image_chunks(root, review)  # #739
        times = image_intervals(pre.metadata.files, pre.discovery.leaves, review.file_mappings)
        chunks = (
            *check_window_chunks(root, review),
            *chunk_warnings(images),
            *interval_warnings(times),  # #749
            *z_step_warnings(pre, review.file_mappings),  # #750
            *mixed_kinds(pre, review),
            *_mask_planes(pre, review),
            *_planes_over_memory(pre, review, output, missing_as_singleton),
        )
        kind = review_image_type(pre.metadata, review, declared=published_image_type(output))
    if write:
        extra = [*undeclared, *chunks]
        path, refused = write_check_report(pre, output, review, extra, left_out(images))
    return DatasetCheck(
        pre.discovery.root,
        output,
        None,
        pre,
        review,
        kind,
        undeclared,
        chunks,
        missing_as_singleton=missing_as_singleton,
        keep_z_stacks=keep_z_stacks,
        report=path,
        report_refusal=refused,
        run_axes=answer,
    )


def _as_run(
    pre: Preflight,
    review: AxisReview | None,
    said: tuple[ValidationIssue, ...],
    missing_as_singleton: bool,
) -> tuple[Preflight, AxisReview | None, tuple[ValidationIssue, ...], AxisAnswer]:
    """Take the run's answer on the axis roles (:func:`.dataset_axes.axes_for_run`).

    Returns the check and the review with the roles the run takes, ``said`` with why it takes
    none, and the answer; an error the check already has is not given twice. An axis that needs
    a role is a warning here: the folder can be run, and only the run is told the roles.
    """
    answer = axes_for_run(pre.metadata.files, missing_as_singleton=missing_as_singleton)
    if review is not None and answer.mapping != review.mapping:
        pre = replace(pre, suggested_mapping=answer.mapping)
        review = review_axes(
            pre.metadata, answer.mapping, missing_as_singleton=missing_as_singleton
        )
    if review is not None:
        review = replace(review, issues=only_suggested(review.issues))
    codes = {issue.code for issue in (*pre.metadata.issues, *said)}
    codes |= set() if review is None else {issue.code for issue in review.axis_errors}
    said = (*said, *(i for i in answer.refused if i.code not in codes))
    if (needed := answer.needs_role) is not None:
        said = (*said, warning(needed.code, needed.message, needed.paths, needed.action))
    return pre, review, said, answer


class GivenRoles(TypedDict, total=False):
    """The axis roles :func:`validate_dataset` takes, as the run does (issue #914)."""

    axes: AxisMapping | ConfirmedAxes | str | None


def _given_roles(
    pre: Preflight, axes: AxisMapping | ConfirmedAxes | str | None
) -> tuple[AxisMapping | ConfirmedAxes | None, ValidationIssue | None]:
    """Return the roles given by the run's rule (:func:`.dataset_axes.resolve_axes`), or why not.

    None twice without any, or without a readable image to give roles to (the check says why).
    """
    if axes is None:
        return None, None
    mapping, _, problem = resolve_axes(pre, None, axes)
    misfit = error(AXES_MISFIT, AXES_TEXT[AXES_MISFIT]) if problem == AXES_MISFIT else None
    return mapping, misfit


def validate_dataset(
    experiment: str | os.PathLike,
    output_folder: str | os.PathLike | None = None,
    *,
    exclude: Iterable[str] | None = None,
    masks_folder: str | os.PathLike | Literal[False] | None = None,
    mask_axes: Mapping[str, str] | None = None,
    missing_as_singleton: bool | None = None,
    keep_z_stacks: bool | None = None,
    write_report: bool = True,
    **roles: Unpack[GivenRoles],
) -> DatasetCheck:
    """Check a described dataset as the next run will read it (headers only, no pixel).

    Parameters
    ----------
    experiment
        The experiment folder (never written to).
    output_folder
        The folder holding the published description; default
        :func:`.discovery.default_output_folder`.
    exclude
        Images to leave out; None: the earlier run's exclusions; ``()``: none.
    masks_folder
        A masks folder; None: the earlier run's; False: none.
    mask_axes
        Stated axes of mask types (``{"cells": "TYX"}``), as the run takes them.
    missing_as_singleton
        Your answer that images lacking some axes have one plane along them; None: the
        earlier run's answer, else no.
    keep_z_stacks
        Your choice to keep the 3-D stacks, as the run takes it (:class:`.run.modes.RunMode`);
        None: the earlier run's, else none, and Z-stacks are ``z_stacks_not_chosen``.
    write_report
        Write ``discovery_report.json`` and ``.txt`` to the output folder (as ``check``).
    **roles
        ``axes``: the axis roles you will give the run, as
        :func:`.dataset_run.plan_preprocessing` takes them; without it, those confirmed for the
        earlier run, as the next run takes them, else those the headers suggest.

    Returns
    -------
    DatasetCheck
        Read :attr:`DatasetCheck.ok`, :attr:`~DatasetCheck.issues` (each with its ``code``,
        ``message``, ``paths`` and ``action``) and :attr:`~DatasetCheck.suggested_axes`.
    """
    axes = roles.pop("axes", None)
    if roles:  # a misspelled name is refused before anything is read
        raise TypeError(f"validate_dataset() got an unexpected argument {next(iter(roles))!r}")
    exclude = path_list("exclude", exclude)  # a string is refused before anything
    root = Path(experiment).resolve()
    output = Path(output_folder).resolve() if output_folder else default_output_folder(root)
    if not is_published(output):  # every run is described: nothing is read or written
        return DatasetCheck(root, output, refusal=undescribed_issue(root, output))
    recorded = usable(read_previous(output)[0])
    used = taken_over(
        recorded, exclude, masks_folder, mask_axes, missing_as_singleton, keep_z_stacks
    )
    missing = used.missing_as_singleton
    found = check_folder(
        root,
        output,
        exclude=used.exclude,
        masks_folder=used.masks_folder,
        mask_axes=used.mask_axes or None,
    ).found
    reused = axes is None and recorded is not None  # the run's rule (resolve_axes)
    if reused:  # only the plain stacks unchanged since they were confirmed, in the same folder
        axes, refusal = resolve_inputs(GivenInputs(experiment_root=root), recorded).mapping, None
    else:
        axes, refusal = _given_roles(found, axes)
    if refusal is not None:  # as 'run' refuses them: nothing is written
        return DatasetCheck(root, output, refusal=refusal, preflight=found)
    seen = check_findings(
        found,
        output,
        missing_as_singleton=missing,
        keep_z_stacks=used.keep_z_stacks,
        write=write_report,
        axes=axes,
    )
    if reused and seen.run_axes is not None:
        seen = replace(seen, run_axes=replace(seen.run_axes, recorded=True))
    return replace(
        seen,
        experiment=root,
        exclude=used.exclude,
        masks_folder=used.masks_folder,
        missing_reused=used.missing_reused,
        taken_over=used.taken_over,
    )


__all__ = [
    "DatasetCheck",
    "axes_for_run",
    "slices_note",
    "FolderCheck",
    "RunInputsUsed",
    "check_findings",
    "check_folder",
    "taken_over",
    "undeclared_masks",
    "validate_dataset",
]
