"""The run's answer on the axis roles, before the user confirms any: for ``check`` and ``describe``.

The run judges the roles it is given with :func:`.axis_review.review_axes`. ``check`` and
``describe`` have only the roles that the headers suggest, so they ask the same function
(:func:`axes_for_run`): first with the suggested roles, then without those of single-plane axes, and
with any answer for an axis that the headers do not name. They stop only when the run refuses all
of these, so neither passes a folder that no ``--axes`` fits, nor stops one that some ``--axes``
does (#831, #833).
"""

from __future__ import annotations

import itertools
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from .axes import PLANE_ROLES, AxisMapping, prefill_mapping, reference_axes
from .axis_review import review_axes
from .image_consistency import arrangement_issues
from .metadata import TiffMetadata
from .size_checks import Z_STACK_CODE
from .validation import ValidationIssue

ASKED_ELSEWHERE = frozenset({Z_STACK_CODE, "different_channel_counts"})
"""What the review also says and the header check reports itself: Z-stacks and channel counts."""


@dataclass(frozen=True)
class AxisAnswer:
    """What the run will say about the axis roles.

    ``mapping`` are the roles to suggest: the headers' own, without those of single-plane axes
    that the run takes only when they are left out (None: no readable image, or TIFF images
    arranged differently). ``refused`` is why the run takes no roles. ``single_planes`` is True
    when it takes the headers' own roles only with the user's word that images lacking some axes
    have one plane along them.
    """

    mapping: AxisMapping | None
    refused: tuple[ValidationIssue, ...] = ()
    single_planes: bool = False


def axes_for_run(
    files: Iterable[TiffMetadata], *, missing_as_singleton: bool = False
) -> AxisAnswer:
    """Ask the run's review which axis roles it takes for these images.

    Parameters
    ----------
    files
        The headers of the images.
    missing_as_singleton
        The user's word that images lacking some axes have one plane along them.

    Returns
    -------
    AxisAnswer
        With ``refused`` as the review words it for the suggested roles.
    """
    files = [f for f in files if f.readable]
    axes = reference_axes(files)
    if axes is None:
        return AxisAnswer(None, tuple(arrangement_issues([f for f in files if not f.is_ome_zarr])))
    suggested = prefill_mapping(axes)
    taken = _taken(files, suggested, missing_as_singleton)
    if taken == suggested:
        return AxisAnswer(suggested)
    asked = not missing_as_singleton and _taken(files, suggested, True) == suggested
    if taken is not None:
        return AxisAnswer(taken, single_planes=asked)
    refused = _refused(files, suggested, missing_as_singleton)
    return AxisAnswer(suggested, refused, single_planes=asked)


def _refused(
    files: list[TiffMetadata], mapping: AxisMapping, missing_as_singleton: bool
) -> tuple[ValidationIssue, ...]:
    """Return the errors of the run's review of these roles, without those said elsewhere."""
    review = review_axes(files, mapping, missing_as_singleton=missing_as_singleton)
    return tuple(i for i in review.issues if i.is_error and i.code not in ASKED_ELSEWHERE)


def _taken(
    files: list[TiffMetadata], suggested: AxisMapping, missing_as_singleton: bool
) -> AxisMapping | None:
    """Return the suggestion the run takes, with the fewest of its roles left out, or None.

    An axis without a suggested role stays so: only the user can name it, and one role that the
    run takes is enough. A role left out is one of an axis with a single plane.
    """
    named = [i for i, role in enumerate(suggested.roles) if role in PLANE_ROLES]
    for count in range(len(named) + 1):
        for dropped in itertools.combinations(named, count):
            roles = tuple(None if i in dropped else r for i, r in enumerate(suggested.roles))
            kept = AxisMapping(suggested.axes, roles)
            answers = _answers(suggested, kept)
            if any(not _refused(files, one, missing_as_singleton) for one in answers):
                return kept
    return None


def _answers(suggested: AxisMapping, kept: AxisMapping) -> Iterator[AxisMapping]:
    """Yield ``kept`` with every answer the user can give for the axes nobody named."""
    unnamed = [i for i, role in enumerate(suggested.roles) if role is None]
    for given in itertools.product((None, *PLANE_ROLES), repeat=len(unnamed)):
        roles = list(kept.roles)
        for i, role in zip(unnamed, given, strict=True):
            roles[i] = role
        named = [role for role in roles if role is not None]
        if len(set(named)) == len(named):
            yield AxisMapping(kept.axes, tuple(roles))
