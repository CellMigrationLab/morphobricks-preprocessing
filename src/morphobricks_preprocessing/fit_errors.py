"""The refusals of the run-level fits (Spec ADR 0012 FP7): one constructor per code.

The run-level fits moved out of MorphoFeature into the bricks that own their data (ADR 0012):
the repeat groups and the scaling fit here (:meth:`.run_inputs.RunInputs.repeat_groups`,
:func:`.scaling_fit.fit_scaling`), the crop extent in CellPatcher. Every refusal of a fit is a
:class:`FitError` built here, CellPatcher's ``FIT_NO_OBJECT`` included, so one family has one
place (ADR 0012 modelling choice 4). A caller passes it on with the same code and the same
``str()`` (ADR 0005 propagation rule): MorphoFeature names the provider in ``subjects``
(:meth:`FitError.with_subjects`), no longer as a prefix of the message (ADR 0012 answer 6).

The two repeat-group codes keep their shipped lower-case names (``missing_repeat_group``,
``repeat_group_conflict``; modelling choice 5) and CellPatcher's texts, with the brick no longer
named. ``A_SCOPE_INCOMPLETE`` is normalization's ``ChannelScopeIncompleteError``, passed on as is.
"""

from __future__ import annotations

from collections.abc import Sequence

MISSING_REPEAT_GROUP = "missing_repeat_group"
REPEAT_GROUP_CONFLICT = "repeat_group_conflict"
FIT_HISTOGRAM_BINNING = "FIT_HISTOGRAM_BINNING"
FIT_HISTOGRAM_MISSING = "FIT_HISTOGRAM_MISSING"
FIT_GROUP_UNDEFINED = "FIT_GROUP_UNDEFINED"
FIT_REPEAT_NAME_AMBIGUOUS = "FIT_REPEAT_NAME_AMBIGUOUS"
FIT_NO_OBJECT = "FIT_NO_OBJECT"
FIT_CODES = (
    MISSING_REPEAT_GROUP,
    REPEAT_GROUP_CONFLICT,
    FIT_HISTOGRAM_BINNING,
    FIT_HISTOGRAM_MISSING,
    FIT_GROUP_UNDEFINED,
    FIT_REPEAT_NAME_AMBIGUOUS,
    FIT_NO_OBJECT,
)
"""Every code a :class:`FitError` carries, in the order of ADR 0012's table."""


class FitError(ValueError):
    """A run-level fit refused: its code, message, fix and what it is about.

    Build one with the constructor of its code, never directly.

    Attributes
    ----------
    code
        One of :data:`FIT_CODES`.
    message
        The full text (also ``str()``), which ends with ``fix``.
    fix
        What to do.
    subjects
        What the refusal names (images, channels, groups), in order; a caller adds its own
        (the provider) with :meth:`with_subjects`.
    paths
        The files the refusal names (the run's relative paths, or the manifest), as CellPatcher's
        refusals gave them.
    """

    def __init__(
        self,
        code: str,
        message: str,
        fix: str,
        subjects: Sequence[str] = (),
        paths: Sequence[str] = (),
    ) -> None:
        if code not in FIT_CODES:
            raise ValueError(f"{code!r} is not a fit refusal code")
        super().__init__(message)
        self.code, self.message, self.fix = code, message, fix
        self.subjects, self.paths = tuple(subjects), tuple(paths)

    def __reduce__(self) -> tuple:
        """Pickle with every field, so a worker can raise it to its parent."""
        return (type(self), (self.code, self.message, self.fix, self.subjects, self.paths))

    def with_subjects(self, *subjects: str) -> FitError:
        """Return the same refusal with ``subjects`` added after its own; the text unchanged."""
        return FitError(self.code, self.message, self.fix, (*self.subjects, *subjects), self.paths)


def missing_repeat_group(paths: Sequence[str]) -> FitError:
    """Return ``missing_repeat_group``: images of the run without a repeat group."""
    fix = (
        "Run preprocessing again on the experiment with its published description, and give "
        "that run."
    )
    message = (
        "normalization.scope='biological_repeat' pools the biological repeats as the run's "
        "experiment description pairs them, but these images of the run have no repeat group."
    )
    return FitError(MISSING_REPEAT_GROUP, f"{message} {fix}", fix, tuple(paths), tuple(paths))


def repeat_group_conflict(
    conflicts: Sequence[tuple[str, Sequence[str]]], manifest: str
) -> FitError:
    """Return ``repeat_group_conflict``: one condition and repeat folder in several groups.

    ``conflicts`` gives each ``condition/biological_repeat`` with its groups, sorted;
    ``manifest`` is the run manifest's path (the refusal's path, as CellPatcher gave it).
    """
    fix = (
        "Correct the experiment description in the preprocessing notebook, publish it and run "
        "preprocessing again."
    )
    named = "; ".join(f"{pair}: {', '.join(sorted(groups))}" for pair, groups in conflicts)
    message = (
        "The run's description gives several repeat groups to the images of one condition and "
        f"biological-repeat folder ({named}), so the biological_repeat scope cannot pool them."
    )
    return FitError(
        REPEAT_GROUP_CONFLICT,
        f"{message} {fix}",
        fix,
        tuple(pair for pair, _ in conflicts),
        (manifest,),
    )


def fit_histogram_binning(where: str, problem: str) -> FitError:
    """Return ``FIT_HISTOGRAM_BINNING``: a histogram's binning is not the image route's."""
    fix = (
        "Run preprocessing again with the default bin count and the minmax range, or fit from "
        "the images (source='images')."
    )
    return FitError(
        FIT_HISTOGRAM_BINNING,
        f"{FIT_HISTOGRAM_BINNING}: {where}: {problem}, so the scaling fit would differ from the "
        f"image route's. {fix}",
        fix,
        (where,),
    )


def fit_histogram_missing(where: str, problem: str) -> FitError:
    """Return ``FIT_HISTOGRAM_MISSING``: a plane or channel without its one histogram entry."""
    fix = "Run preprocessing again; an absent channel is never fitted as zero."
    return FitError(
        FIT_HISTOGRAM_MISSING, f"{FIT_HISTOGRAM_MISSING}: {where}: {problem}. {fix}", fix, (where,)
    )


def fit_group_undefined(group: str, problem: str) -> FitError:
    """Return ``FIT_GROUP_UNDEFINED``: no finite pixel, or no spread for the method."""
    fix = (
        "Choose another normalization method or scope, or leave the empty or constant images "
        "out of the request's FOVs."
    )
    return FitError(
        FIT_GROUP_UNDEFINED,
        f"{FIT_GROUP_UNDEFINED}: the group {group!r} cannot be fitted: {problem}. {fix}",
        fix,
        (group,),
    )


def fit_repeat_name_ambiguous(name: str, groups: Sequence[str]) -> FitError:
    """Return ``FIT_REPEAT_NAME_AMBIGUOUS``: one repeat folder name in two repeat groups."""
    fix = "Use the normalization scope 'fov', 'plane' or 'patch' (never rename a folder)."
    return FitError(
        FIT_REPEAT_NAME_AMBIGUOUS,
        f"{FIT_REPEAT_NAME_AMBIGUOUS}: the repeat groups put biological repeat folders named "
        f"{name!r} in two repeat groups ({', '.join(repr(g) for g in groups)}); a scaling looked "
        f"up by repeat folder name could not tell them apart. {fix}",
        fix,
        (name, *groups),
    )


def fit_no_object(object_set: str) -> FitError:
    """Return ``FIT_NO_OBJECT``: an object set with no interior object (for CellPatcher)."""
    fix = "Give a fixed crop size, or check the masks of that object set."
    return FitError(
        FIT_NO_OBJECT,
        f"{FIT_NO_OBJECT}: the object set {object_set!r} has no object inside the image in the "
        f"planes fitted, so its largest extent is undefined. {fix}",
        fix,
        (object_set,),
    )
