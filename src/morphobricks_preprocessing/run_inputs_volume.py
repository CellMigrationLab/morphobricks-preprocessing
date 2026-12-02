"""The resolver's volume rules (resolver contract version 5, Spec ADR 0010 VZ11, VC13).

A **volume** is an image whose confirmed ``Z`` role has more than one slice (``Fov.z_count > 1``);
any other image is a plane image. The resolver never chooses a plane of a volume for the
consumer, never expands Z into planes implicitly and never projects:

- :func:`volume_refusals` builds every ``A_VOLUME_NOT_SUPPORTED`` refusal, in this order:
  (a) a ``volume`` request without ``Capabilities.volume_support``; (b) a ``plane`` request
  **without** ``z_indices`` covering a volume, one refusal per such position (sorted by path),
  with or without ``volume_support``; (c) a ``binary_mask_policy`` on a volume, for a ``plane``
  request (with or without ``z_indices``) or a ``volume`` request (Spec ADR 0005 BM5, kept by
  ADR 0010 VZ16);
- :func:`z_index_refusals` builds every ``A_Z_INDEX_NOT_IN_IMAGE`` refusal: a listed Z index a
  covered position does not have, one per such position, sorted by path; never clipped,
  wrapped or served for the positions that have it only;
- :func:`plane_selections` gives the planes to read of one position: for a ``plane`` request
  with ``z_indices``, exactly ``(t, z)`` for every ``t`` and every listed ``z``.

Only the positions a request covers (its ``fov_subset``) are given to these functions.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .mask_requests import mask_uses
from .run_inputs_error import RunInputsError

if TYPE_CHECKING:
    from .run_inputs_request import Request

PLANE = "plane"
VOLUME = "volume"


class VolumeNotSupportedError(RunInputsError):
    """A Z-volume was requested without ``volume_support``, or a volume would be served as planes.

    The resolver contract's own code (Spec ADR 0002 AR3, ADR 0010): (a) a ``volume`` request
    without ``volume_support``; (b) a ``plane`` request without ``z_indices`` on a volume, with
    or without the capability (Z is never expanded into planes implicitly); (c) a
    ``binary_mask_policy`` on a position with more than one Z plane, with or without the
    capability (Spec ADR 0005 BM5): the labeller labels 2-D planes only.
    """

    code = "A_VOLUME_NOT_SUPPORTED"


class ZIndexNotInImageError(RunInputsError):
    """``A_Z_INDEX_NOT_IN_IMAGE``: a requested Z index a covered image does not have (ADR 0010)."""

    code = "A_Z_INDEX_NOT_IN_IMAGE"


class FovNotInRunError(RunInputsError):
    """``A_FOV_NOT_IN_RUN``: the request's ``fov_subset`` names a FOV the run does not have."""

    code = "A_FOV_NOT_IN_RUN"


@dataclass(frozen=True)
class Refusal:
    """One reason the request is refused, with its Spec code."""

    code: str
    subject: str
    message: str
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlaneSelection:
    """The planes of one read: time point ``t`` and the Z slices, one for a plane."""

    t: int
    z: tuple[int, ...]


def plane_selections(
    t_count: int, z_count: int, kind: str, z_indices: tuple[int, ...] | None = None
) -> tuple[PlaneSelection, ...]:
    """Return the planes to read of one position.

    A ``volume`` request: every Z of each ``t``. A ``plane`` request with ``z_indices``: exactly
    ``(t, z)`` for every ``t`` and every listed ``z``. A ``plane`` request without: one plane per
    ``t`` (a plane image; a volume is refused before, rule (b)).
    """
    if kind == VOLUME:
        return tuple(PlaneSelection(t, tuple(range(z_count))) for t in range(t_count))
    zs = tuple(range(z_count)) if z_indices is None else z_indices
    return tuple(PlaneSelection(t, (z,)) for t in range(t_count) for z in zs)


def volume_refusals(request: Request, z_counts: Mapping[str, int]) -> tuple[Refusal, ...]:
    """Return every ``A_VOLUME_NOT_SUPPORTED`` refusal of a request: the one place that builds it.

    Parameters
    ----------
    request
        The request (:class:`.run_inputs_request.Request`).
    z_counts
        Each covered position's image path to its number of Z planes (``Fov.z_count``).

    Returns
    -------
    tuple of Refusal
        (a), then (b) per volume sorted by path, then (c) per mask ID with a policy (in request
        order) and per volume sorted by path.
    """
    found = []
    if request.planes == VOLUME and not request.capabilities.volume_support:
        found.append(
            Refusal(
                VolumeNotSupportedError.code,
                VOLUME,
                "A Z-volume selection was requested and this consumer does not declare "
                "volume_support; ask for planes (A_VOLUME_NOT_SUPPORTED).",
            )
        )
    stacks = sorted((path, count) for path, count in z_counts.items() if count > 1)
    if request.planes == PLANE and request.z_indices is None:
        found.extend(
            Refusal(
                VolumeNotSupportedError.code,
                PLANE,
                f"{path} is a volume ({count} Z planes) and the plane request names no Z "
                "index: Z is never expanded into planes and no plane is chosen for the "
                "consumer. Name the Z indices to read (Request.z_indices), or request whole "
                "volumes with volume_support (A_VOLUME_NOT_SUPPORTED).",
                (path,),
            )
            for path, count in stacks
        )
    for mask in mask_uses(request.masks):
        if mask.binary_mask_policy is None:
            continue
        found.extend(
            Refusal(
                VolumeNotSupportedError.code,
                mask.mask_id,
                f"{mask.mask_id!r} would be converted by {mask.binary_mask_policy}, which labels "
                f"2-D planes only; the images of {path} have {count} Z planes. Converting a "
                "Z-stack is not supported (A_VOLUME_NOT_SUPPORTED).",
                (path,),
            )
            for path, count in stacks
        )
    return tuple(found)


def z_index_refusals(
    z_indices: tuple[int, ...] | None, z_counts: Mapping[str, int]
) -> tuple[Refusal, ...]:
    """Return one ``A_Z_INDEX_NOT_IN_IMAGE`` per covered position lacking a requested Z index.

    Parameters
    ----------
    z_indices
        ``Request.z_indices``; None gives no refusal.
    z_counts
        Each covered position's image path to its number of Z planes.

    Returns
    -------
    tuple of Refusal
        Sorted by path, each with the message of ADR 0010 VC13.
    """
    if z_indices is None:
        return ()
    found = []
    for path, count in sorted(z_counts.items()):
        missing = [z for z in z_indices if z >= count]
        if not missing:
            continue
        found.append(
            Refusal(
                ZIndexNotInImageError.code,
                "z_indices",
                f"{path} has {count} Z plane(s) (0 to {count - 1}); the request names Z "
                f"{_listed(missing)}, which it does not have. Nothing was selected or read. "
                "Name Z indices every covered image has, or narrow the request with fov_subset "
                "(A_Z_INDEX_NOT_IN_IMAGE).",
                (path,),
            )
        )
    return tuple(found)


def _listed(indices: Iterable[int]) -> str:
    """Return the Z indices as text: ``"5"``, ``"5, 6"``."""
    return ", ".join(str(i) for i in indices)
