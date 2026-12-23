"""The one description service: candidate, confirmation, publication (Spec ADR 0014 S3).

The notebook's *Check and save* and Python's strict answers (:func:`.dataset_describe.
describe_dataset`, :func:`.dataset_describe.register_dataset`) describe a dataset in the same
three steps, and both call this module for each of them:

1. **Candidate.** :func:`build_candidate` makes the description the answers would publish
   (:func:`.draft_answers.description_from_draft`: every confirmation present, or a
   :class:`.draft.DraftError` naming what is missing), with each unit's channel count read
   through the axis roles the user confirmed.
2. **Confirmation.** :func:`review_candidate` gives a reopened description's publication the
   re-confirmations the user's removals and confirmed changes cover
   (:func:`.channel_moves.publication_terms`) and checks the candidate on its exact bytes with
   the run's checks (:func:`.description_candidate.check_candidate`). The notebook's Save button
   and Python's ``ready`` are both read from this check.
3. **Publication**, through the one writer, all or nothing, under the output folder's lock:

   - :func:`publish_saved_draft`: the notebook's answers saved in ``morphobricks.draft.json``,
     published only while the file is the ``expected`` generation the notebook checked
     (:func:`.run.draft_file.publish_draft`; the file is deleted once published);
   - :func:`publish_answers`: answers held in memory (Python); a folder holding a saved
     notebook draft is refused (``R_DRAFT_EXISTS``), so the notebook's answers are never
     replaced from Python. The answers pass the draft file's strict reader and its pinned Spec
     commit first, as :func:`.run.draft_file.save_draft` checks them, and no draft file is
     written.

Nothing here confirms anything for the user, infers a channel or reads the clock: the days of
the removals and of changed counts (``recorded_on``) are the caller's.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .channel_moves import publication_terms
from .description import Description
from .description_candidate import CandidateCheck, check_candidate
from .draft import Draft
from .draft_answers import DraftAnswers, UnitKey, description_from_draft
from .draft_format import answers_from_bytes, answers_to_bytes
from .run.description_file import Publication, publish_description
from .run.draft_file import NO_DRAFT, answers_publication, publish_draft, require_current_spec
from .run.output_guard import refuse_output_inside_masks
from .run.preflight import Preflight


@dataclass(frozen=True)
class CandidateReview:
    """The candidate's checks and the terms its publication is given.

    ``check`` is :func:`.description_candidate.check_candidate`'s result (``can_publish``,
    the refusals in words and codes); ``confirmations`` and ``removals`` go to publication
    unchanged, so what is published is what was checked.
    """

    check: CandidateCheck
    confirmations: tuple = ()
    removals: tuple = ()


def build_candidate(
    draft: Draft, answers: DraftAnswers, *, channel_counts: Mapping[UnitKey, int]
) -> Description:
    """Return the description the answers would publish (step 1).

    Raises
    ------
    DraftError
        When an answer is missing or refused (``DraftIncomplete`` lists every question).
    """
    return description_from_draft(draft, answers, channel_counts=channel_counts)


def confirmations_for(
    candidate: Description,
    published: Description | None,
    reconciliation: object | None,
    removals: tuple = (),
    confirmed: Mapping[object, str] | None = None,
) -> tuple:
    """Return the re-confirmations a reopened description's publication is given.

    None without a published description (or its comparison with the folders). ``confirmed``
    are the moves and header-name changes the user confirmed, each with its day (the
    notebook's *Channels* clicks); Python confirms none.
    """
    if published is None or reconciliation is None:
        return ()
    return publication_terms(published, candidate, reconciliation, removals, dict(confirmed or {}))


def review_candidate(
    candidate: Description,
    pre: Preflight,
    file_mappings: Mapping | None,
    *,
    published: Description | None = None,
    reconciliation: object | None = None,
    removals: tuple = (),
    confirmed: Mapping[object, str] | None = None,
) -> CandidateReview:
    """Check the candidate on its exact bytes with the terms of its publication (step 2).

    Parameters
    ----------
    candidate
        :func:`build_candidate`'s result (or the published description, to check it again).
    pre
        The folder and header check the answers were given on.
    file_mappings
        Each image's axis roles, from the roles the user confirmed; None before they are
        confirmed (the physical checks then wait).
    published, reconciliation
        The published description and its comparison with the folders now (both None for a
        new description).
    removals, confirmed
        The user's removals of folders gone and confirmed changes, each with its day.
    """
    terms = confirmations_for(candidate, published, reconciliation, removals, confirmed)
    removals = tuple(removals)
    check = check_candidate(candidate, pre, file_mappings, published, terms, removals)
    return CandidateReview(check, terms, removals)


def publish_saved_draft(
    output_folder: str | os.PathLike,
    draft: Draft,
    *,
    channel_counts: Mapping[UnitKey, int],
    expected: str,
    confirmations: tuple = (),
    removals: tuple = (),
    recorded_on: str | None = None,
) -> Publication:
    """Publish the answers saved in ``morphobricks.draft.json`` (step 3, the notebook's).

    Only while the draft file is the ``expected`` generation (the one the caller checked); the
    file is deleted once published. See :func:`.run.draft_file.publish_draft` for every refusal.
    """
    return publish_draft(
        output_folder,
        draft,
        channel_counts=channel_counts,
        confirmations=confirmations,
        removals=removals,
        recorded_on=recorded_on,
        expected=expected,
    )


def publish_answers(
    output_folder: str | os.PathLike,
    draft: Draft,
    answers: DraftAnswers,
    *,
    channel_counts: Mapping[UnitKey, int],
    confirmations: tuple = (),
    removals: tuple = (),
    recorded_on: str | None = None,
) -> Publication:
    """Publish answers held in memory under one hold of the lock (step 3, Python's).

    No draft file is written, so none can be left behind; a folder holding one is refused
    (``R_DRAFT_EXISTS``, checked under the lock by the writer).

    The answers are published as given: ``answers.tag_review``, the folders the notebook's *Tag
    channels* refused, is not checked here, unlike :func:`.run.draft_file.publish_draft`
    (``unit_review_unconfirmed``).

    Raises
    ------
    OutputInsideMasksError, DraftFileError, DraftExists, PublicationRefused, OutputLockedError
        Nothing is written.
    """
    output = Path(output_folder)
    refuse_output_inside_masks(output)
    checked = answers_from_bytes(answers_to_bytes(answers))  # the draft file's strict reader
    require_current_spec(checked)
    candidate, publication = answers_publication(draft, checked, channel_counts)
    output.mkdir(parents=True, exist_ok=True)
    return publish_description(
        output,
        candidate,
        confirmations=confirmations,
        removals=removals,
        recorded_on=recorded_on,
        **publication,
    )


__all__ = [
    "NO_DRAFT",
    "CandidateReview",
    "build_candidate",
    "confirmations_for",
    "publish_answers",
    "publish_saved_draft",
    "review_candidate",
]
