"""Strict (per-acquisition) answers of a dataset, checked and published as the notebook does.

The notebook's *Channels* and *Check and save* screens hold the user's answers as
:class:`.draft_answers.DraftAnswers`; this module runs the same steps on answers a Python caller
built, with the same functions and nothing else:

1. the folder and header check (:func:`.run.preflight.preflight`) and the axis roles the user
   confirmed (:func:`.axis_review.review_axes`);
2. each unit's channel count through those roles (:func:`.channel_units.unit_layouts`,
   :func:`.channel_units.unit_channel_counts`), so tags saved for another image are refused;
3. the candidate (:func:`.draft_answers.description_from_draft`: every confirmation or none)
   checked on its exact bytes with the run's checks (:func:`.description_candidate.
   check_candidate`), with the re-confirmations the removals cover
   (:func:`.description_removal.reconfirmations`);
4. on ``publish``: :func:`.run.draft_file.save_draft` then :func:`.run.draft_file.publish_draft`
   under the output folder's lock, the draft file read back and deleted on success.

A folder that already holds a saved notebook draft (``morphobricks.draft.json``) is refused
(``R_DRAFT_EXISTS``): the user's notebook answers are never replaced from Python. If the
publication is refused after the draft was saved, the draft this call saved is removed again,
so the folder is left as it was.
"""

from __future__ import annotations

from dataclasses import replace

from .axis_review import review_axes
from .channel_units import unit_channel_counts, unit_layouts
from .dataset_describe import CANNOT_DESCRIBE, DatasetDescription, DescribeRefused
from .dataset_scan import DatasetScan
from .description_candidate import CandidateCheck, check_candidate
from .description_removal import reconfirmations
from .draft import DraftError
from .draft_answers import DraftAnswers, apply_answers, description_from_draft
from .run.description_file import DraftExists
from .run.draft_file import NO_DRAFT, draft_generation, publish_draft, save_draft
from .run.lock import output_lock
from .run.preflight import preflight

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
    pre = preflight(scan.experiment, scan.output_folder, exclude=scan.excluded)
    if axes is None:
        return pre, None, {}
    review = review_axes(pre.metadata, axes, missing_as_singleton=missing)
    keys = [(r.condition, r.biological_repeat, r.technical_repeat) for r in draft.unit_rows()]
    layouts = unit_layouts(keys, pre.discovery, scan.excluded, pre.metadata, review)
    return pre, review, unit_channel_counts(layouts)


def _terms(scan: DatasetScan, candidate: object, removals: tuple) -> tuple:
    """Return the re-confirmations the user's removals cover (the notebook's rule)."""
    if scan.published is None or scan.reconciliation is None:
        return ()
    return reconfirmations(
        scan.published.description, candidate, scan.reconciliation, removals
    ).accepted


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
        apply_answers(draft, answers)  # an answer the rules refuse is named first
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
    rec = scan.reconciliation
    if rec is not None and rec.counts and recorded_on is None:
        found = replace(found, blockers=(*found.blockers, COUNT_DAY_NEEDED))
    if not publish or not found.ready:
        return found
    terms = (confirmations, removals, recorded_on)
    return replace(found, publication=_publish(scan, answers, counts, terms))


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
    """Save the answers as the draft file and publish it (the notebook's two writers)."""
    output = scan.output_folder
    output.mkdir(parents=True, exist_ok=True)
    if draft_generation(output) != NO_DRAFT:
        raise DraftExists(output)
    confirmations, removals, recorded_on = terms
    written = save_draft(output, scan.draft, answers, expected=NO_DRAFT)
    saved = draft_generation(output)
    try:
        return publish_draft(
            output,
            scan.draft,
            channel_counts=counts,
            confirmations=confirmations,
            removals=removals,
            recorded_on=recorded_on,
            expected=saved,
        )
    except BaseException:
        _remove_own_draft(output, written, saved)
        raise


def _remove_own_draft(output: object, written: object, saved: str) -> None:
    """Remove the draft this call saved, only while it is still that file (under the lock)."""
    with output_lock(output):
        if draft_generation(output) == saved:
            written.unlink()


__all__ = ["AXES_NEEDED", "COUNT_DAY_NEEDED", "describe_strict"]
