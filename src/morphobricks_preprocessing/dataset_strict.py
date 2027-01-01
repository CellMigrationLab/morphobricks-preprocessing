"""Strict (per-acquisition) answers of a dataset, checked and published as the notebook does.

The notebook's *Channels* and *Check and save* screens hold the user's answers as
:class:`.draft_answers.DraftAnswers`; this module runs the same steps on answers a Python caller
built, through the same orchestration and nothing else:

1. the folder and header check as the notebook runs it (:func:`.dataset_check.check_folder`
   with the headers bound to the files, compared within each unit) and the axis roles the user
   confirmed (:func:`.axis_review.review_axes`);
2. each unit's channel count through those roles (:func:`.channel_units.unit_layouts`,
   :func:`.channel_units.unit_channel_counts`), so tags saved for another image are refused;
3. the description service the notebook's *Check and save* calls (:mod:`.description_service`):
   the candidate (:func:`~.description_service.build_candidate`: every confirmation or none),
   checked on its exact bytes with the re-confirmations the removals cover
   (:func:`~.description_service.review_candidate`);
4. on ``publish``: :func:`~.description_service.publish_answers`, the one writer with the
   answers' base and mode switch, under one hold of the output folder's lock, after the
   answers passed the draft file's strict reader and its pinned Spec commit. No draft file is
   written, so none can be left behind (an earlier version saved one and could not remove it
   when a run took the lock between the save and the publication).

A folder that already holds a saved notebook draft (``morphobricks.draft.json``) is refused
(``R_DRAFT_EXISTS``, checked under the lock): the user's notebook answers are never replaced
from Python. A refused publication writes nothing.
"""

from __future__ import annotations

from dataclasses import replace

from .axis_review import review_axes
from .channel_units import draft_unit_layouts, unit_channel_counts
from .consumer_describe import describe_gate, gated, rechecked
from .consumer_request import ConsumerRequest
from .dataset_check import check_folder
from .dataset_describe import CANNOT_DESCRIBE, DatasetDescription, DescribeRefused
from .dataset_scan import DatasetScan
from .description_candidate import CandidateCheck, refused_names, unanswered_references
from .description_service import build_candidate, publish_answers, review_candidate
from .draft import DraftError
from .draft_answers import DraftAnswers, apply_answers
from .image_type import described_image_type
from .published_answers import stale_confirmations

COUNT_DAY_NEEDED = (
    "an acquisition's image count changed since publication: give the day you confirm the new "
    "counts (recorded_on='YYYY-MM-DD'); it is recorded, never taken from the clock"
)
AXES_NEEDED = (
    "confirm the axis roles of the images (axes=AxisMapping(...)); suggested_axes holds the "
    "roles the headers suggest, to review before you confirm them"
)


def _counts(scan: DatasetScan, draft: object, axes: object, missing: bool) -> tuple:
    """Return the check, the axis review (None without axes) and each unit's channel count."""
    # The notebook's folder check: each header bound to its file's fingerprint (audit batch 33)
    # and the whole-experiment comparisons made inside each unit (a described run).
    known = {"exclude": scan.excluded, "bind_headers": True, "recorded": scan._headers}
    known["folder_order"] = scan.discovery.folder_order
    found = check_folder(scan.experiment, scan.output_folder, **known)
    pre = found.checked
    if axes is None:
        return pre, None, {}
    review = review_axes(pre.metadata, axes, missing_as_singleton=missing)
    return pre, review, unit_channel_counts(draft_unit_layouts(draft, pre, review))


def describe_strict(
    scan: DatasetScan,
    answers: DraftAnswers,
    axes: object,
    missing_as_singleton: bool,
    removals: tuple,
    *,
    recorded_on: str | None,
    publish: bool,
    consumer: ConsumerRequest | None = None,
) -> DatasetDescription:
    """Check strict answers against the dataset, and publish them when ``publish``.

    ``consumer``: the consumer the description is checked for (Spec ADR 0009, O7).
    """
    if scan.draft is None:
        raise DescribeRefused(
            CANNOT_DESCRIBE,
            "The dataset cannot be described: the folder check found errors.",
            "Read DatasetScan.issues; each says what to correct, then scan again.",
        )
    draft = scan.draft
    base = DatasetDescription(scan, answers=answers)
    try:
        applied = apply_answers(draft, answers)  # an answer the rules refuse is named first
    except DraftError as exc:
        return replace(base, blockers=(str(exc),))
    pre, review, counts = _counts(scan, draft, axes, missing_as_singleton)
    if review is None:
        return replace(base, blockers=(AXES_NEEDED,), suggested_axes=pre.suggested_mapping)
    try:
        candidate = build_candidate(draft, answers, channel_counts=counts)
    except DraftError as exc:
        questions = getattr(exc, "questions", ())
        said = tuple(f"{q.code}: {q.subject}" for q in questions) or (str(exc),)
        return replace(base, blockers=said)
    reviewed = review_candidate(  # the notebook's check (description_service)
        candidate,
        pre,
        review.file_mappings,
        published=scan.description,
        reconciliation=scan.reconciliation,
        removals=removals,
    )
    found = _found(base, reviewed.check)
    gates = _gates(scan, applied, answers, pre)
    rec = scan.reconciliation
    if rec is not None and rec.counts and recorded_on is None:
        gates = (*gates, COUNT_DAY_NEEDED)
    if gates:
        found = replace(found, blockers=(*found.blockers, *gates))
    gate = describe_gate(
        consumer,
        scan,
        axes=axes,
        missing_as_singleton=missing_as_singleton,
        image_type=described_image_type(found.description),
        issues=found.issues,
    )
    found = gated(found, gate)
    if not publish or not found.ready:
        return found
    if (refused := rechecked(found, gate)) is not None:  # just before publication
        return refused
    publication = publish_answers(  # the one writer, as the notebook's Save (description_service)
        scan.output_folder,
        draft,
        answers,
        channel_counts=counts,
        confirmations=reviewed.confirmations,
        removals=reviewed.removals,
        recorded_on=recorded_on,
    )
    return replace(found, publication=publication)


def _gates(scan: DatasetScan, applied: object, answers: DraftAnswers, pre: object) -> tuple:
    """Return what the notebook's *Check and save* also blocks on, in Python's words.

    The rules are the shared ones (:mod:`.description_candidate`, :mod:`.published_answers`):
    an unanswered comparison, a refused folder or mask type name, and a repeat whose layout
    changed since publication but whose published date is kept.
    """
    said = [
        f"what {folder} is compared against: ConditionAnswer(reference=...), '' for none"
        for folder in unanswered_references(applied, answers)
    ]
    said += [
        f"the folder or mask type names the scan refuses ({code}): rename them on disk and "
        "scan again"
        for code in refused_names(pre.issues)
    ]
    if scan.published is not None:
        said += [
            f"repeat {label}: its layout changed since publication; confirm its comparability "
            "again (RepeatAnswer confirmed_on, the day you confirm it)"
            for label in stale_confirmations(scan.draft, answers, scan.published.description)
        ]
    return tuple(said)


def _found(base: DatasetDescription, check: CandidateCheck) -> DatasetDescription:
    """Return the result of the candidate's checks (the notebook's Save gate)."""
    issues = (*check.refusals, *check.run_refusals)
    blockers = tuple(m for m in check.fast_refusals if m not in {i.message for i in issues})
    return replace(
        base,
        description=check.description,
        issues=issues,
        blockers=blockers,
        unchecked=check.unchecked,
        warnings=check.warnings,
        agreement=check.agreement,
    )


__all__ = ["AXES_NEEDED", "COUNT_DAY_NEEDED", "describe_strict"]
