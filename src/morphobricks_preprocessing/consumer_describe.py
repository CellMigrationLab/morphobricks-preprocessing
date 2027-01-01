"""The consumer check of a description (``describe --consumer``; Spec ADR 0009, owner answer O7).

A description published with a consumer named is checked first: the same discovery, rules and
refusals as the run (:mod:`.consumer_check`), on the state the description is checked on (the
headers bound to their fingerprints, the confirmed axis roles, the image type stated, the
calibration). A refused check publishes nothing. Immediately before the description is
written, the pinned consumer is discovered again (:meth:`DescribeGate.recheck`). The description
never names the consumer (experiment-v1 section 1: no brick routing), and nothing is recorded:
the record is the run's.

The axis roles are the user's in strict answers (``axes``). The fast mode states none: its check
takes the roles every image's own metadata names, the run's rule without ``--axes``
(:func:`.dataset_run.named_mapping`); when an image is a plain stack, the check cannot be
computed and nothing is published with a consumer named (publish without it, then check the run
with ``run --consumer`` and ``--axes``).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from .axes import AxisMapping
from .axis_review import review_axes
from .consumer_check import CheckState, ConsumerOutcome, first_check, recheck, run_state
from .consumer_request import ConsumerRequest
from .dataset_check import check_folder
from .dataset_run import named_mapping
from .physical_check import HETEROGENEOUS_LAYOUT
from .run.preflight import calibration_now, fit_calibration
from .validation import ValidationIssue

ROLES_NEEDED = (
    "the consumer check needs the axis roles: some images do not name their axes (plain "
    "stacks). Publish without --consumer, then check the run with run --consumer ID --axes ..."
)
ROLES_REFUSED = (
    "the consumer check needs axis roles that fit every image, and preprocessing refuses "
    "these roles (an axis error, or a Z-stack, which is refused for every consumer): correct "
    "them first (the check command names them)"
)


@dataclass(frozen=True)
class DescribeGate:
    """A description's consumer check: its refusals, what blocks it, and its pin."""

    outcome: ConsumerOutcome
    state: CheckState | None = None
    blockers: tuple[str, ...] = ()
    now: Callable[[], CheckState] | None = None
    """The same state with ``calibration.csv`` read again (Spec ADR 0009 P115)."""

    @property
    def issues(self) -> tuple[ValidationIssue, ...]:
        """The check's refusals."""
        return self.outcome.issues

    def recheck(self) -> list[ValidationIssue]:
        """Return the pinned re-check's refusal just before publication, or nothing."""
        pin, request = self.outcome.pin, self.outcome.request
        if pin is None or request is None or self.state is None:
            return []
        now = self.state if self.now is None else self.now()
        return recheck(request, pin, now, checked=self.state)


def describe_gate(
    request: ConsumerRequest | None,
    scan: object,
    *,
    axes: AxisMapping | None,
    missing_as_singleton: bool = False,
    image_type: str | None,
    issues: Sequence[ValidationIssue] = (),
) -> DescribeGate | None:
    """Return the consumer check of a description, or None when no consumer is named.

    Parameters
    ----------
    request
        The pick and the bundles.
    scan
        The :class:`.dataset_scan.DatasetScan` described.
    axes, missing_as_singleton
        The confirmed axis roles (strict answers); None: the roles the headers name (fast mode).
    image_type
        The image type stated, ``"rgb"`` or ``"fluorescence"``.
    issues
        The description's refusals so far: with units of different image types no consumer
        check is computed or reported (``R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`` stands alone).
    """
    if request is None or request.consumer is None:
        return None
    if any(issue.code == HETEROGENEOUS_LAYOUT for issue in issues):
        return DescribeGate(ConsumerOutcome(request=request))
    pre = check_folder(
        scan.experiment,
        scan.output_folder,
        exclude=scan.excluded,
        bind_headers=True,
        folder_order=scan.discovery.folder_order,
    ).checked
    mapping = axes if axes is not None else named_mapping(pre)
    if mapping is None:
        return DescribeGate(first_check(request, None), blockers=(ROLES_NEEDED,))
    review = review_axes(
        pre.metadata, mapping, missing_as_singleton=missing_as_singleton, keep_z_stacks=True
    )  # a volume is the consumer's to take or refuse; the choice is the run's (ADR 0010)
    if not review.ok:  # preprocessing's own refusals come first (ADR 0009, precedence)
        return DescribeGate(first_check(request, None), blockers=(ROLES_REFUSED,))
    pre, _ = fit_calibration(pre, review)
    state = run_state(pre, review, image_type, issues)

    def now() -> CheckState:
        return run_state(
            calibration_now(pre, scan.output_folder, review), review, image_type, issues
        )

    return DescribeGate(first_check(request, state), state, now=now)


def gated(found: object, gate: DescribeGate | None) -> object:
    """Return a :class:`.dataset_describe.DatasetDescription` with the gate's refusals added."""
    if gate is None:
        return found
    return replace(
        found,
        issues=(*found.issues, *gate.issues),
        blockers=(*found.blockers, *gate.blockers),
    )


def rechecked(found: object, gate: DescribeGate | None) -> object | None:
    """Return the description refused by the pinned re-check, or None when it may publish."""
    refused = [] if gate is None else gate.recheck()
    return replace(found, issues=(*found.issues, *refused)) if refused else None


__all__ = [
    "ROLES_NEEDED",
    "ROLES_REFUSED",
    "DescribeGate",
    "describe_gate",
    "gated",
    "rechecked",
]
