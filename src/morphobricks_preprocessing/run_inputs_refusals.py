"""The resolver's refusals of a scope, a Z-stack or an image the run does not have (pure).

Each code has one constructor here: ``A_SCOPE_INCOMPLETE`` (:func:`scope_refusal`),
``A_FOV_NOT_IN_RUN`` (:func:`subset_refusal`, Spec ADR 0002 AR12), ``A_VOLUME_NOT_SUPPORTED``
(:func:`volume_refusals`) and ``A_Z_INDEX_NOT_IN_IMAGE`` (:func:`z_index_refusals`, Spec ADR 0010
VC13). :mod:`.run_inputs_request` imports and re-exports every name here.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .mask_requests import mask_uses
from .mask_rules import NO_MASKS_FIX
from .run_inputs_error import RunInputsError
from .run_inputs_scope import PLANE, VOLUME, FovKey

if TYPE_CHECKING:
    from .run_inputs_request import Request

LISTED = 10
"""How many images or FOV keys a refusal names before ``... and n more``."""


class VolumeNotSupportedError(RunInputsError):
    """A Z-stack was requested in a form the resolver does not serve (resolver contract's own code).

    A ``volume`` request without ``volume_support``; a ``plane`` request without ``z_indices`` on
    a Z-stack, with or without it (Spec ADR 0010: no plane is chosen for the consumer); and a
    ``binary_mask_policy`` on a Z-stack, with or without it (Spec ADR 0005 BM5: the labeller
    labels 2-D planes only).
    """

    code = "A_VOLUME_NOT_SUPPORTED"


class ZIndexNotInImageError(RunInputsError):
    """The request names a Z plane that a covered image does not have (Spec ADR 0010 VC13)."""

    code = "A_Z_INDEX_NOT_IN_IMAGE"


class FovNotInRunError(RunInputsError):
    """``fov_subset`` names an image the run does not have (Spec ADR 0002 AR12)."""

    code = "A_FOV_NOT_IN_RUN"


@dataclass(frozen=True)
class Refusal:
    """One reason the request is refused, with its Spec code."""

    code: str
    subject: str
    message: str
    files: tuple[str, ...] = ()


def scope_refusal(
    subject: str,
    kind: str,
    missing: Iterable[str],
    total: int,
    *,
    subset: bool = False,
    has: Iterable[str] = (),
) -> Refusal | None:
    """Return the ``A_SCOPE_INCOMPLETE`` refusal of a channel or mask, or None when complete.

    Parameters
    ----------
    subject
        The channel or mask ID.
    kind
        ``channel`` or ``mask``, for the message.
    missing
        The images that lack it.
    total
        The images the request covers.
    subset
        Whether the request names them (``fov_subset``), else they are all the run's.
    has
        The channels or masks these images do have: named in place of the images when none of
        them has ``subject`` (a misspelled name, or a run without masks).
    """
    lacking = tuple(sorted(missing))
    if not lacking:
        return None
    present = total - len(lacking)
    shown = "\n".join(f"  - {path}" for path in lacking[:LISTED])
    more = f"\n  ... and {len(lacking) - LISTED} more" if len(lacking) > LISTED else ""
    if subset:
        of, fix = " of the requested FOV subset", "No further subset is taken: change fov_subset"
    else:
        of = ""
        fix = "No subset is taken: name the images to use in the request's fov_subset (by FOV key)"
    if not present:
        names = ", ".join(dict.fromkeys(has))
        known = f"They have: {names}. Use one of these names"
        if not names:  # a run always has channels
            known = f"They have no masks. {NO_MASKS_FIX}"
        return Refusal(
            "A_SCOPE_INCOMPLETE",
            subject,
            f"The {kind} {subject!r} is present in 0 of {total} images{of}. {known} "
            "(A_SCOPE_INCOMPLETE).",
            lacking,
        )
    return Refusal(
        "A_SCOPE_INCOMPLETE",
        subject,
        f"The {kind} {subject!r} is present in {present} of {total} images{of}; the images "
        f"without it:\n{shown}{more}\n{fix}, or complete the data (A_SCOPE_INCOMPLETE).",
        lacking,
    )


def subset_refusal(unknown: Iterable[FovKey], run_images: int) -> Refusal | None:
    """Return the ``A_FOV_NOT_IN_RUN`` refusal of a ``fov_subset``, or None when all are known.

    Parameters
    ----------
    unknown
        The keys of the request's ``fov_subset`` that the run does not have.
    run_images
        The images of the run.
    """
    keys = sorted(unknown)
    if not keys:
        return None
    shown = "\n".join(f"  - {key!r}" for key in keys[:LISTED])
    more = f"\n  ... and {len(keys) - LISTED} more" if len(keys) > LISTED else ""
    return Refusal(
        FovNotInRunError.code,
        "fov_subset",
        f"The requested FOV subset names {len(keys)} FOV(s) that this run does not have:\n"
        f"{shown}{more}\nNothing was selected or read. Name each FOV by its key (condition, "
        "biological_repeat, technical_repeat, position_id) exactly as RunInputs.fovs() lists it, "
        f"or leave fov_subset unset to use all {run_images} images of the run (A_FOV_NOT_IN_RUN).",
    )


def volume_refusals(request: Request, z_counts: Mapping[str, int]) -> tuple[Refusal, ...]:
    """Return every ``A_VOLUME_NOT_SUPPORTED`` refusal of a request: the one place that builds it.

    Parameters
    ----------
    request
        The request.
    z_counts
        Each covered position's image path to its number of Z planes (``Fov.z_count``).

    Returns
    -------
    tuple of Refusal
        (a) A ``volume`` request without ``volume_support``; (b) for a ``plane`` request without
        ``z_indices``, one refusal per position with more than one Z plane (sorted by path), with
        or without ``volume_support`` (Spec ADR 0010 VZ11); (c) for each mask ID with a
        ``binary_mask_policy`` (in request order), one refusal per position with more than one
        Z plane (sorted by path), as a ``plane`` or a ``volume`` request, with or without
        ``volume_support`` (Spec ADR 0005 BM5: the labeller labels 2-D planes only).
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
                f"{path} is a Z-stack ({count} Z planes), and no plane is chosen for you: name the "
                f"planes to read in the request's z_indices, from 0 to {count - 1} "
                "(A_VOLUME_NOT_SUPPORTED).",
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
    """Return one ``A_Z_INDEX_NOT_IN_IMAGE`` per covered position that lacks a Z plane asked for.

    Parameters
    ----------
    z_indices
        The request's ``z_indices``; None asks for none.
    z_counts
        Each covered position's image path to its number of Z planes.

    Returns
    -------
    tuple of Refusal
        Sorted by path. An index is never clipped, nor served for the images that have it only.
    """
    found = []
    for path, count in sorted(z_counts.items()):
        missing = ", ".join(str(z) for z in z_indices or () if z >= count)
        if missing:
            message = (
                f"{path} has {count} Z plane(s) (0 to {count - 1}); the request names Z {missing}, "
                "which it does not have. Nothing was selected or read. Name Z indices every "
                "covered image has, or narrow the request with fov_subset "
                "(A_Z_INDEX_NOT_IN_IMAGE)."
            )
            found.append(Refusal(ZIndexNotInImageError.code, "z_indices", message, (path,)))
    return tuple(found)
