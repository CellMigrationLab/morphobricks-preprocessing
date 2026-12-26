"""The run's answer on the axis roles, before the user confirms any: for ``check`` and ``describe``.

The run judges the roles it is given with :func:`.axis_review.review_axes`. ``check`` and
``describe`` have only the roles that the headers suggest, so they ask the same function
(:func:`axes_for_run`): first with the suggested roles, then without those of single-plane axes, and
with any answer for an axis that the headers do not name. They stop only when the run refuses all
of these, so neither passes a folder that no ``--axes`` fits, nor stops one that some ``--axes``
does (#831, #833). An axis with several planes that the headers do not name needs a role before
any run: the answer then holds the roles the run takes for it, and nothing is chosen.

Roles the user gives are read for ``check`` and ``run`` alike by :func:`resolve_axes`.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .axes import PLANE_ROLES, AxisMapping, prefill_mapping, reference_axes
from .axis_check import ConfirmedAxes
from .axis_review import review_axes
from .image_consistency import arrangement_issues
from .metadata import TiffMetadata, header_axes
from .size_checks import Z_STACK_CODE
from .validation import ValidationIssue

if TYPE_CHECKING:
    from .manifest import RunManifest
    from .run.preflight import Preflight

ASKED_ELSEWHERE = frozenset({Z_STACK_CODE, "different_channel_counts"})
"""What the review also says and the header check reports itself: Z-stacks and channel counts."""
UNASSIGNED = "unassigned_axis"
"""The run's refusal of an axis with several planes and no role."""

GIVEN, RECORDED, HEADERS = "given", "recorded", "headers"
"""Where the run's axis roles come from (:attr:`.dataset_run.PreprocessingPlan.axes_source`)."""
NO_IMAGES, AXES_NEEDED, AXES_MISFIT = "no_readable_images", "axes_needed", "axes_do_not_fit"
"""Why no axis roles can be used (:attr:`.dataset_run.PreprocessingPlan.axes_problem`)."""
AXES_TEXT = {
    NO_IMAGES: "No readable image gives the axes to assign roles to; read the issues.",
    AXES_NEEDED: (
        "Some images do not name their axes (plain stacks): state the role of each axis, "
        "axes=AxisMapping(axes, roles), after reviewing PreprocessingPlan.suggested_axes. "
        "Later runs in the same output folder reuse it."
    ),
    AXES_MISFIT: "The roles given do not fit the images' axes: give one role per axis.",
}


@dataclass(frozen=True)
class AxisAnswer:
    """What the run will say about the axis roles.

    ``mapping`` are the roles to suggest: the headers' own, without those of single-plane axes
    that the run takes only when they are left out (None: no readable image, or TIFF images
    arranged differently). ``refused`` is why the run takes no roles. ``single_planes`` is True
    when it takes the headers' own roles only with the user's word that images lacking some axes
    have one plane along them. ``needs_role`` is the run's refusal of these roles while an axis
    the headers do not name has none, and ``choices`` are the roles it takes once the user says what
    that axis is. ``stated`` is True when the run needs ``--axes``, because the headers leave an
    axis without a name. ``recorded`` is True when the roles are the earlier run's, confirmed then.
    """

    mapping: AxisMapping | None
    refused: tuple[ValidationIssue, ...] = ()
    single_planes: bool = False
    needs_role: ValidationIssue | None = None
    choices: tuple[AxisMapping, ...] = ()
    stated: bool = False
    recorded: bool = False

    @property
    def several_planes(self) -> bool:
        """True when the axis that needs a role has several planes itself."""
        return self.needs_role is not None and self.needs_role.code == UNASSIGNED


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
        return _with_choices(files, AxisAnswer(suggested), missing_as_singleton)
    asked = not missing_as_singleton and _taken(files, suggested, True) == suggested
    if taken is not None:
        answer = AxisAnswer(taken, single_planes=asked)
    else:
        refused = _refused(files, suggested, missing_as_singleton)
        answer = AxisAnswer(suggested, refused, single_planes=asked)
    return _with_choices(files, answer, missing_as_singleton or asked)


def named_mapping(pre: Preflight) -> AxisMapping | None:
    """Return the roles every image's own metadata names, or None when any image needs them.

    A plain stack names no axes, so its roles must be stated; when every readable image names
    all its axes (:func:`.metadata.header_axes`) and the suggested mapping gives each axis a
    role, the roles are the headers' and nothing is guessed.
    """
    suggested = pre.suggested_mapping
    readable = [f for f in pre.metadata.files if f.readable]
    if suggested is None or None in suggested.roles or not readable:
        return None
    return None if any(header_axes(f) is None for f in readable) else suggested


def resolve_axes(
    pre: Preflight, recorded: RunManifest | None, given: AxisMapping | str | None
) -> tuple[AxisMapping | None, str | None, str | None]:
    """Return the roles the run uses, where they come from, and why none can be used.

    ``given`` is an :class:`.axes.AxisMapping`, or the roles as one letter per axis (``"CYX"``,
    ``-`` for none) of the images' axes. Returns ``(mapping, source, problem)``: the mapping is
    None with source :data:`RECORDED` (the run takes the earlier run's), or with a problem
    (:data:`NO_IMAGES`, :data:`AXES_NEEDED`, :data:`AXES_MISFIT`).
    """
    axes = reference_axes(pre.metadata.files)
    if isinstance(given, (AxisMapping, ConfirmedAxes)):
        return given, GIVEN, None
    if given is None:
        if recorded is not None:
            return None, RECORDED, None
        named = named_mapping(pre)
        if named is not None:
            return named, HEADERS, None
        return None, None, NO_IMAGES if axes is None else AXES_NEEDED
    if axes is None:
        return None, None, NO_IMAGES
    try:
        return AxisMapping(axes, tuple(given)), GIVEN, None
    except ValueError:
        return None, None, AXES_MISFIT


def _with_choices(
    files: list[TiffMetadata], answer: AxisAnswer, missing_as_singleton: bool
) -> AxisAnswer:
    """Add the roles the run takes for an axis nobody named, when it refuses it without one.

    Whatever the refusal (#860): an axis with several planes (:data:`UNASSIGNED`), or another
    image with several planes along an axis these roles leave out.
    """
    mapping = answer.mapping
    suggested = prefill_mapping(mapping.axes)
    answer = replace(answer, stated=None in suggested.roles)
    issues = _refused(files, mapping, missing_as_singleton)
    if not answer.stated or not issues:
        return answer
    needed = next((issue for issue in issues if issue.code == UNASSIGNED), issues[0])
    taken = [
        given
        for given in _answers(suggested, mapping)
        if not _refused(files, given, missing_as_singleton)
    ]
    fewest = max((given.roles.count(None) for given in taken), default=0)  # one plane: no role
    choices = tuple(given for given in taken if given.roles.count(None) == fewest)
    return replace(answer, needs_role=needed if choices else None, choices=choices)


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
