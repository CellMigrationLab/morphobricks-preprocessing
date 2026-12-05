"""Strict (per-acquisition) answers of a dataset, checked and published as the notebook does.

The notebook's *Channels* and *Check and save* screens hold the user's answers as
:class:`.draft_answers.DraftAnswers`; this module runs the same steps on answers a Python caller
built, with the same functions and nothing else:

1. the folder and header check as the notebook runs it (:func:`.run.preflight.preflight` with
   the headers bound to the files, then :func:`.unit_consistency.unit_checked`) and the axis
   roles the user confirmed (:func:`.axis_review.review_axes`);
2. each unit's channel count through those roles (:func:`.channel_units.unit_layouts`,
   :func:`.channel_units.unit_channel_counts`), so tags saved for another image are refused;
3. the candidate (:func:`.draft_answers.description_from_draft`: every confirmation or none)
   checked on its exact bytes with the run's checks (:func:`.description_candidate.
   check_candidate`), with the re-confirmations the removals cover
   (:func:`.description_removal.reconfirmations`);
4. on ``publish``: the answers pass the draft file's strict reader and its pinned Spec commit
   (:func:`.draft_format.answers_to_bytes`, :func:`.run.draft_file.require_current_spec`), as
   :func:`.run.draft_file.save_draft` checks them, then the candidate built from them is
   published by the one writer, :func:`.run.description_file.publish_description`, with the
   answers' base and mode switch, as :func:`.run.draft_file.publish_draft` passes them; all of it
   under one hold of the output folder's lock. No draft file is written, so none can be left
   behind (an earlier version saved one and could not remove it when a run took the lock
   between the save and the publication).

A folder that already holds a saved notebook draft (``morphobricks.draft.json``) is refused
(``R_DRAFT_EXISTS``, checked under the lock): the user's notebook answers are never replaced
from Python. A refused publication writes nothing.
"""

from __future__ import annotations

from dataclasses import replace

from .axis_review import review_axes
from .channel_moves import publication_terms
from .channel_units import draft_unit_layouts, unit_channel_counts
from .dataset_describe import CANNOT_DESCRIBE, DatasetDescription, DescribeRefused
from .dataset_scan import DatasetScan
from .description_candidate import (
    CandidateCheck,
    check_candidate,
    refused_names,
    unanswered_references,
)
from .draft import DraftError
from .draft_answers import DraftAnswers, apply_answers, description_from_draft
from .draft_format import answers_from_bytes, answers_to_bytes
from .published_answers import stale_confirmations
from .run.description_file import publish_description
from .run.draft_file import answers_publication, require_current_spec
from .run.output_guard import refuse_output_inside_masks
from .run.preflight import preflight
from .unit_consistency import unit_checked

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
    pre = unit_checked(
        preflight(scan.experiment, scan.output_folder, exclude=scan.excluded, bind_headers=True)
    )
    if axes is None:
        return pre, None, {}
    review = review_axes(pre.metadata, axes, missing_as_singleton=missing)
    return pre, review, unit_channel_counts(draft_unit_layouts(draft, pre, review))


def _terms(scan: DatasetScan, candidate: object, removals: tuple) -> tuple:
    """Return the re-confirmations the user's removals cover (the notebook's rule)."""
    if scan.published is None or scan.reconciliation is None:
        return ()
    return publication_terms(  # the notebook's rule; Python confirms no move or name change
        scan.published.description, candidate, scan.reconciliation, removals, {}
    )


def describe_strict(
    scan: DatasetScan,
    answers: DraftAnswers,
    axes: object,
    missing_as_singleton: bool,
    removals: tuple,
    *,
    recorded_on: str | None,
    publish: bool,
) -> DatasetDescription:
    """Check strict answers against the dataset, and publish them when ``publish``."""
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
        candidate = description_from_draft(draft, answers, channel_counts=counts)
    except DraftError as exc:
        questions = getattr(exc, "questions", ())
        said = tuple(f"{q.code}: {q.subject}" for q in questions) or (str(exc),)
        return replace(base, blockers=said)
    confirmations = _terms(scan, candidate, removals)
    published = scan.description
    check = check_candidate(
        candidate, pre, review.file_mappings, published, confirmations, removals
    )
    found = _found(base, check)
    gates = _gates(scan, applied, answers, pre)
    rec = scan.reconciliation
    if rec is not None and rec.counts and recorded_on is None:
        gates = (*gates, COUNT_DAY_NEEDED)
    if gates:
        found = replace(found, blockers=(*found.blockers, *gates))
    if not publish or not found.ready:
        return found
    terms = (confirmations, removals, recorded_on)
    return replace(found, publication=_publish(scan, answers, counts, terms))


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
    )


def _publish(
    scan: DatasetScan,
    answers: DraftAnswers,
    counts: dict,
    terms: tuple,
) -> object:
    """Publish the answers' description under one hold of the lock; no draft file is written."""
    output = scan.output_folder
    refuse_output_inside_masks(output)
    checked = answers_from_bytes(answers_to_bytes(answers))  # the draft file's strict reader
    require_current_spec(checked)
    candidate, publication = answers_publication(scan.draft, checked, counts)  # as publish_draft
    confirmations, removals, recorded_on = terms
    output.mkdir(parents=True, exist_ok=True)
    return publish_description(
        output,
        candidate,
        confirmations=confirmations,
        removals=removals,
        recorded_on=recorded_on,
        **publication,
    )


__all__ = ["AXES_NEEDED", "COUNT_DAY_NEEDED", "describe_strict"]
