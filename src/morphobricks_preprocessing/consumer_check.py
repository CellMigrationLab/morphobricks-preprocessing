"""The consumer check: the user's pick, the early check, the pinned re-check and the record.

Spec ADR 0009, *The choice (CM2)*, *Where the check sits in the flow* and *The record*. The user
picks one consumer (``consumer="<ID>"``, the command line's ``--consumer ID``) or none.

- **No pick** (the default, or ``--no-consumer``): nothing is checked, nothing is refused, and
  the run records the consumers that were available (owner answer O1): the run behaves as
  without this module.
- **A pick** is discovered (:mod:`.consumer_discovery`) and classified. An ID with no candidate
  is ``R_CONSUMER_NOT_FOUND``; a conflict or an invalid ID is refused with its own class. An
  available consumer's bytes are pinned (SHA-256 and sources) and its ``[dimensions]`` rules are
  applied to the included images (:mod:`.consumer_rules`): every offence in one
  ``R_CONSUMER_DIMENSIONS_NOT_ALLOWED``. A pass binds the check to the candidate-state
  fingerprint (:func:`.consumer_record.state_sha256`).
- **Pinned re-check** (:func:`recheck`), immediately before a description or a run is published:
  the ID is discovered again and its bytes, sources and fingerprint must be the pinned ones;
  otherwise exactly one refusal, in this order: not found, conflict
  (``E_CONSUMER_CHANGED_SINCE_CHECK`` among its reasons), invalid (with
  ``E_CONSUMER_CHANGED_SINCE_CHECK``). The rules are never re-applied to let a changed state pass.

The pick is not a recorded input: a run without a pick checks nothing, whatever the earlier run
manifest's ``consumer_check`` holds, and the pick is not an ADR 0011 setting.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from .axes import AxisReview
from .consumer_discovery import (
    AVAILABLE,
    CONFLICT,
    INVALID,
    NOT_FOUND,
    Classified,
    Discovery,
    Source,
    discover,
)
from .consumer_record import checked_record, state_sha256, unchecked_record
from .consumer_request import ConsumerRequest
from .consumer_rules import CHANNEL, RGB, ImageFacts, dimensions_issue, offences
from .fast_layout import FAST_LAYOUT_CONTRADICTION
from .image_names import position_id
from .manifest_volume import manifest_sizes_to_data
from .recorded_sizes import RecordedSize
from .validation import ValidationIssue, error

CHANGED = "E_CONSUMER_CHANGED_SINCE_CHECK"
TYPE_UNSETTLED = frozenset({"R_IMAGE_TYPE_CONTRADICTS_HEADER", "R_RGB_OVERRIDE_NOT_THREE_SAMPLES"})
"""Refusals that leave a unit's image type unestablished: phase 2 is not computed (ADR 0009)."""
_TYPE_CONTRADICTION = re.compile(r"(?:\): |; )image_type: expected")
"""An ``image_type`` contradiction in ``R_FAST_LAYOUT_CONTRADICTION``'s list (one per line)."""


def type_unsettled(issues: Sequence[ValidationIssue]) -> bool:
    """Return whether a refusal leaves the image type unestablished (ADR 0009, precedence).

    ``R_IMAGE_TYPE_CONTRADICTS_HEADER``, ``R_RGB_OVERRIDE_NOT_THREE_SAMPLES``, or an
    ``image_type`` contradiction listed by ``R_FAST_LAYOUT_CONTRADICTION``.
    """
    return any(
        issue.code in TYPE_UNSETTLED
        or (issue.code == FAST_LAYOUT_CONTRADICTION and _TYPE_CONTRADICTION.search(issue.message))
        for issue in issues
    )


CHECK_AGAIN = (
    "Check again with the consumer (run or describe again): a pin is valid only for the state "
    "it was checked for."
)


@dataclass(frozen=True)
class Pin:
    """What a passed check is bound to: the bytes, sources and state it was checked for."""

    consumer: str
    display_name: str
    manifest_sha256: str
    sources: tuple[Source, ...]
    dimensions: Mapping[str, object]
    state: str
    snapshot_members: tuple[dict[str, str], ...] | None = None
    """The verified ``[snapshot]`` members checked; None without ``[snapshot]``."""

    def record(self) -> dict[str, object]:
        """Return the checked form of the ``consumer_check`` record."""
        sources = [source.to_record() for source in self.sources]
        return checked_record(
            self.consumer,
            self.display_name,
            self.manifest_sha256,
            sources,
            self.dimensions,
            self.state,
            self.snapshot_members,
        )


@dataclass(frozen=True)
class CheckState:
    """The state a check is decided on and bound to: the included images and the inputs."""

    images: tuple[ImageFacts, ...]
    excluded: tuple[str, ...] = ()
    calibration_sha256: str | None = None


@dataclass(frozen=True)
class ConsumerOutcome:
    """A first check's outcome: its refusals, the pin of a pass, and the record to publish."""

    issues: tuple[ValidationIssue, ...] = ()
    pin: Pin | None = None
    record: dict | None = field(default=None)
    request: ConsumerRequest | None = None
    """The pick the outcome answers (its bundles are discovered again at the re-check)."""


def first_check(
    request: ConsumerRequest | None,
    state: CheckState | None,
    *,
    path_entries: Sequence[object] | None = None,
    meta_path: Sequence[object] | None = None,
) -> ConsumerOutcome:
    """Discover the consumers and check the pick against the state, if one is named.

    Parameters
    ----------
    request
        The pick and the bundles; None: no consumer check, no bundle.
    state
        The included images with their confirmed roles and types; None when the check cannot
        be computed (the core refusals that stop before the axis roles are confirmed): no
        refusal is added, nothing is pinned, and nothing can be published anyway.
    path_entries
        The roots discovery searches; None: ``sys.path``.
    meta_path
        The finders discovery accounts for; None: ``sys.meta_path``.

    Returns
    -------
    ConsumerOutcome
        Without a pick, no issue and the unchecked record. With one, its refusal, or the pin
        and the checked record.
    """
    request = request or ConsumerRequest()
    found = discover(request.manifests, path_entries=path_entries, meta_path=meta_path)
    if request.consumer is None:
        return ConsumerOutcome(record=unchecked_record(found.available), request=request)
    refused = pick_issue(found, request.consumer)
    if refused is not None:
        return ConsumerOutcome((refused,), request=request)
    if state is None:
        return ConsumerOutcome(request=request)
    chosen = found.consumers[request.consumer]
    manifest = chosen.manifest
    breaks, mixed = offences(manifest.dimensions, state.images)
    named = (manifest.consumer, manifest.display_name)
    refused = dimensions_issue(named, chosen.sha256, breaks, mixed)
    if refused is not None:
        return ConsumerOutcome((refused,), request=request)
    members = chosen.snapshot_members
    pin = Pin(
        manifest.consumer,
        manifest.display_name,
        chosen.sha256,
        chosen.sources,
        manifest.dimensions,
        _state(chosen.sha256, chosen.sources, state, request.consumer, members),
        members,
    )
    return ConsumerOutcome(pin=pin, record=pin.record(), request=request)


def _state(
    sha256: str,
    sources: Sequence[Source],
    state: CheckState,
    consumer: str,
    members: Sequence[Mapping[str, str]] | None,
) -> str:
    """Return the fingerprint of one state for one consumer's bytes, sources and members."""
    return state_sha256(
        consumer,
        sha256,
        [source.to_record() for source in sources],
        state.images,
        state.excluded,
        state.calibration_sha256,
        members,
    )


def pick_issue(found: Discovery, consumer: str) -> ValidationIssue | None:
    """Return the refusal of a named consumer that is not available, or None.

    Exactly one class: not found (no candidate at all), else conflict, else invalid.
    """
    chosen = found.consumers.get(consumer)
    if chosen is None:
        return not_found_issue(found, consumer)
    if chosen.outcome == AVAILABLE:
        return None
    return unavailable_issue(chosen)


def not_found_issue(found: Discovery, consumer: str, pinned: str | None = None) -> ValidationIssue:
    """Return ``R_CONSUMER_NOT_FOUND``, naming the available IDs, near matches and the others."""
    near = sorted(k for k in found.consumers if k.casefold() == consumer.casefold())
    said = [f"No consumer manifest declares the consumer {consumer!r}."]
    if pinned is not None:
        said.append(f"It was checked with the manifest SHA-256 {pinned}.")
    if near:
        said.append(f"IDs are compared exactly; found: {', '.join(near)}.")
    said.append(f"Available: {', '.join(found.available) or 'none'}.")
    if found.unavailable_text():
        said.append(f"Unavailable: {found.unavailable_text()}.")
    if found.unknown:
        said.append(f"The search could not read: {'; '.join(found.unknown)}.")
    action = (
        "Name an available consumer (--consumer ID), install the consumer's package or give "
        "its manifest (--consumer-manifest ID=PATH), or run with no consumer check "
        "(--no-consumer)."
    )
    return error(NOT_FOUND, " ".join(said), (), action)


def unavailable_issue(chosen: Classified, extra: Sequence[str] = ()) -> ValidationIssue:
    """Return the conflict or invalid refusal of a named consumer, naming every candidate."""
    kind = "conflict" if chosen.outcome == CONFLICT else "invalid"
    message = (
        f"The consumer {chosen.consumer!r} cannot be checked: its manifest is {kind}. "
        + "; ".join([*extra, chosen.text()])
    )
    action = (
        "Correct or remove the manifest each reason names (the bundled copy must be the "
        "package's own bytes), choose another consumer, or run with no consumer check "
        "(--no-consumer)."
    )
    return error(chosen.refusal, message, (), action)


def recheck(
    request: ConsumerRequest,
    pin: Pin,
    state: CheckState,
    *,
    checked: CheckState | None = None,
    path_entries: Sequence[object] | None = None,
    meta_path: Sequence[object] | None = None,
) -> list[ValidationIssue]:
    """Re-discover the pinned consumer just before publishing; return its refusal, or nothing.

    The bytes and **every** source must be valid and equal to the pinned ones, and the
    fingerprint of the state about to be committed equal to the checked one. ``checked``, the
    state the first check was decided on, lets the refusal name the inputs that changed.
    """
    found = discover(request.manifests, path_entries=path_entries, meta_path=meta_path)
    chosen = found.consumers.get(pin.consumer)
    if chosen is None:
        return [not_found_issue(found, pin.consumer, pin.manifest_sha256)]
    current = {c.sha256 for c in chosen.candidates if c.sha256} or {None}
    changed = [f"{CHANGED}: checked with SHA-256 {pin.manifest_sha256}, now {sorted(current)}"]
    if chosen.outcome == CONFLICT:
        return [unavailable_issue(chosen, changed)]
    said = []  # every reason found, each on its own (never only the first)
    if chosen.outcome == INVALID:
        said.append(f"{CHANGED}: the source verified at the check no longer validates")
    if current != {pin.manifest_sha256}:
        said += changed
    if chosen.sources != pin.sources:
        before = ", ".join(s.text() for s in pin.sources)
        now = ", ".join(s.text() for s in chosen.sources)
        said.append(f"{CHANGED}: checked with the sources {before}, now {now}")
    pinned = _state(pin.manifest_sha256, pin.sources, state, pin.consumer, pin.snapshot_members)
    if pinned != pin.state:
        said.append(f"{CHANGED}: {_changed_inputs(checked, state)}")
    if not said:
        return []
    message = f"The consumer check of {pin.consumer!r} no longer holds. " + "; ".join(
        [*said, chosen.text()]
    )
    return [error(INVALID, message, (), CHECK_AGAIN)]


def _changed_inputs(checked: CheckState | None, now: CheckState) -> str:
    """Name what differs between the state checked and the one about to be committed."""
    if checked is None or checked.calibration_sha256 == now.calibration_sha256:
        return "the images, their roles, type, exclusions or calibration changed"
    before = {image.path: image.pixel_sizes for image in checked.images}
    sizes = [i.path for i in now.images if before.get(i.path) != i.pixel_sizes]
    named = f" and, with it, the pixel sizes of {', '.join(sizes)}" if sizes else ""
    return f"calibration.csv changed{named}"


def run_state(
    pre: object,
    review: AxisReview,
    image_type: str | None,
    issues: Sequence[ValidationIssue] = (),
) -> CheckState:
    """Return the check state of a run or a description from its preflight and axis review.

    Parameters
    ----------
    pre
        The :class:`.run.preflight.Preflight` (headers, fingerprints, calibration, exclusions).
    review
        The confirmed axis review: every included image with its roles.
    image_type
        The run's confirmed image type, ``"rgb"`` or ``"fluorescence"`` (one per run: units of
        different image types are refused before any check); None: not established.
    issues
        The issues found so far: a refusal :func:`type_unsettled` names leaves phase 2 pending.
    """
    unsettled = image_type is None or type_unsettled(issues)
    kind = None if unsettled else (RGB if image_type == RGB else CHANNEL)
    headers = {meta.relative_path: meta for meta in pre.metadata.files if meta.readable}
    sizes = pre.calibration.sizes
    bound = getattr(pre, "header_fingerprints", {}) or {}
    images = []
    for path, mapping in sorted(review.file_mappings.items()):
        meta = headers.get(path)
        if meta is None:
            continue
        roles = {r: int(n) for r, n in zip(mapping.roles, meta.shape, strict=False) if r}
        roles.update({r: 1 for r in mapping.singleton_roles})
        fov = "/".join((*pre.discovery.labels_for(path), position_id(path)))
        images.append(
            ImageFacts(
                fov,
                path,
                roles,
                kind,
                _header(bound.get(path)),
                _spatial(sizes.get(path), mapping.roles, roles.get("Z", 1) > 1),
            )
        )
    return CheckState(tuple(images), tuple(pre.excluded), pre.calibration.sha256)


def _header(found: object) -> dict[str, object]:
    """Return the header fingerprint the scan bound, or nulls when none was bound."""
    if found is None:
        return {"size": None, "mtime_ns": None, "inventory": None}
    return {"size": found.size, "mtime_ns": found.mtime_ns, "inventory": found.inventory}


def _spatial(
    sizes: Sequence[RecordedSize] | None, roles: Sequence[str | None], volume: bool
) -> tuple[dict[str, object], ...]:
    """Return an image's ``X``, ``Y`` (then ``Z``, if it has one) calibration as the run records it.

    The run manifest's own codec (Spec ADR 0010 VC4), which refuses an invalid record: no
    calibration check passes on the source alone (ADR 0009 P116).
    """
    if not sizes:
        return ()
    fitted = [size if size.role in roles else RecordedSize(size.role) for size in sizes]
    recorded = manifest_sizes_to_data(fitted, volume, roles)
    return tuple(s for s in recorded if s["role"] != "T" and s["role"] in roles)


__all__ = [
    "CHANGED",
    "CheckState",
    "ConsumerOutcome",
    "Pin",
    "first_check",
    "not_found_issue",
    "pick_issue",
    "recheck",
    "run_state",
    "type_unsettled",
]
