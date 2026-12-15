"""The run's consumer check (Spec ADR 0009): early, before any pixel, and again at the commit.

:func:`consumer_outcome` runs once the header checks are done and the calibration fitted to the
confirmed roles, before the run stops on errors and before any pixel is read: a refused check
is reported with every other refusal (ADR 0001 AQ2) and the run publishes nothing.
:func:`consumer_recheck` runs immediately before the run's generation is staged and committed:
the pinned consumer is discovered again and must still be the bytes, sources and state checked.

Precedence (ADR 0009, *Refusal codes*): with ``R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`` (the only
issue reported) no consumer check is computed or reported; without confirmed axis roles, with an
axis error or a Z-stack refused for everyone, the dimension rules are not computed (the run is
refused anyway); a unit whose image type is not established has its phase-2 rules pending.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from ..consumer_check import CheckState, ConsumerOutcome, first_check, recheck, run_state
from ..consumer_request import ConsumerRequest
from ..image_type import described_image_type
from ..physical_check import HETEROGENEOUS_LAYOUT
from ..size_checks import Z_STACK_CODE
from ..validation import ValidationIssue
from .preflight import calibration_now
from .state import RunState
from .steps import Checked


def consumer_outcome(
    request: ConsumerRequest | None, pre: object, checked: Checked, image_type: str | None
) -> ConsumerOutcome:
    """Return the run's first consumer check; its refusals go with the run's other issues.

    Parameters
    ----------
    request
        The run's pick and bundles (``RunMode.consumer``); None: none.
    pre
        The run's preflight, its calibration fitted to the confirmed roles.
    checked
        The run's header checks.
    image_type
        The run's confirmed image type, ``"rgb"`` or ``"fluorescence"``.
    """
    if any(issue.code == HETEROGENEOUS_LAYOUT for issue in checked.issues):
        return ConsumerOutcome(request=request)
    return first_check(request, check_state(pre, checked, image_type))


def check_state(pre: object, checked: Checked, image_type: str | None) -> CheckState | None:
    """Return the state the check is decided on, or None when it cannot be computed."""
    review = checked.review
    if review is None or not review.ok or _z_refused(checked.issues):
        return None
    return run_state(pre, review, image_type, checked.issues)


def _z_refused(issues: Sequence[ValidationIssue]) -> bool:
    """Return whether preprocessing refused a Z-stack for everyone."""
    return any(issue.code == Z_STACK_CODE for issue in issues)


def run_image_type(run: RunState) -> str | None:
    """Return the run's confirmed image type: the user's answer, else the description's."""
    if run.inputs.image_type is not None:
        return run.inputs.image_type
    return described_image_type(None if run.description is None else run.description.description)


def with_consumer(run: RunState, request: ConsumerRequest | None) -> RunState:
    """Return the run with its first consumer check; its refusals join the run's issues."""
    outcome = consumer_outcome(request, run.pre, run.checked, run_image_type(run))
    run.checked.issues.extend(outcome.issues)
    return replace(run, consumer=outcome)


def consumer_recheck(run: RunState) -> list[ValidationIssue]:
    """Return the pinned re-check's refusal just before the commit, or nothing.

    Nothing without a passed check (no consumer named: the record lists the available ones).
    """
    outcome = run.consumer
    if outcome.pin is None or outcome.request is None:
        return []
    checked, image_type = run.checked, run_image_type(run)
    state = check_state(run.pre, checked, image_type)
    if state is None:  # never after a pass: the same inputs gave a state then
        return []
    pre = calibration_now(run.pre, run.output, checked.review)
    now = check_state(pre, checked, image_type)
    return recheck(outcome.request, outcome.pin, now, checked=state)


__all__ = ["consumer_outcome", "consumer_recheck", "run_image_type", "with_consumer"]
