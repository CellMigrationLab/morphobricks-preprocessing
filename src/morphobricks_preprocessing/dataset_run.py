"""Plan and run preprocessing of a described dataset: the command line's ``run``, for Python.

:func:`.run.run_experiment` is the run; it already takes every input left out from the earlier
run in the output folder (design v0.4 §1). What the command line adds before it is decided
here, once, for both:

- :func:`resolve_axes`: the axis roles the run uses. Roles given are used as given; without
  them, the earlier run's confirmed roles; without an earlier run, the roles **every** image's
  own metadata names (design v0.4 §3, plan §12 question 73: nothing is guessed then); otherwise
  the user must state them (a plain stack names no axes).
- :func:`plan_preprocessing` says, before anything is read or written beyond the headers, where
  each input comes from (``given``, ``recorded``, ``headers``), what is still missing, and the
  image type the headers suggest (a suggestion: never applied for a Python caller).
- :func:`preprocess_dataset` runs the plan with :func:`.run.run_experiment`, with the ADR 0011
  settings resolved by :func:`.run_request.resolve_run_request` (given, else recorded, else
  the default), the one resolver of every route.

Omitted and explicit inputs differ as in the run: ``exclude=None`` keeps the recorded
exclusions and ``exclude=()`` clears them; ``masks_folder=None`` keeps the recorded masks folder
and ``masks_folder=False`` drops it.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal, TypedDict, Unpack

from .axes import AxisMapping, AxisReview, reference_axes
from .axis_check import ConfirmedAxes
from .axis_review import review_axes
from .consumer_request import request_from
from .dataset_check import RunInputsUsed, taken_over
from .dataset_scan import path_list
from .discovery import default_output_folder
from .image_type import ImageTypeReview, review_image_type, run_image_type
from .manifest import RunManifest
from .metadata import header_axes
from .required_description import description_required_issue, is_published
from .run import Preflight, RunResult, preflight, run_experiment
from .run.check_step import with_stacks_kept
from .run.description_run import load_description, published_image_type
from .run.modes import RESTART, run_mode
from .run.newer_run import newer_output_issues
from .run.planned import reread_text
from .run.recorded import usable
from .run.reuse import EARLIER_RUN_CHANGED as EARLIER_RUN_CHANGED  # for the notebook (G8)
from .run.reuse import (
    blocked_run_issues,
    read_previous,
    recorded_experiment_root,
    recorded_generation,
)
from .run_request import RunRequest, plan_target, resolve_run_request
from .validation import ValidationIssue

GIVEN, RECORDED, HEADERS = "given", "recorded", "headers"
"""Where the run's axis roles come from (:attr:`PreprocessingPlan.axes_source`)."""
NO_IMAGES, AXES_NEEDED, AXES_MISFIT = "no_readable_images", "axes_needed", "axes_do_not_fit"
"""Why no axis roles can be used (:attr:`PreprocessingPlan.axes_problem`)."""

AXES_TEXT = {
    NO_IMAGES: "No readable image gives the axes to assign roles to; read the issues.",
    AXES_NEEDED: (
        "Some images do not name their axes (plain stacks): state the role of each axis, "
        "axes=AxisMapping(axes, roles), after reviewing PreprocessingPlan.suggested_axes. "
        "Later runs in the same output folder reuse it."
    ),
    AXES_MISFIT: "The roles given do not fit the images' axes: give one role per axis.",
}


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


class ZStackChoice(TypedDict, total=False):
    """The choice :func:`plan_preprocessing` takes for the 3-D stacks (Spec ADR 0010 VZ32)."""

    keep_z_stacks: bool | None


@dataclass(frozen=True)
class PreprocessingPlan:
    """What a run of this dataset will use, before it runs (headers read, no pixel).

    ``refusal`` stops everything (no published description, no experiment recorded).
    ``axes`` are the roles the run uses (None with ``axes_source`` ``"recorded"``: the earlier
    run's; None with ``axes_problem``: none can be used). ``suggested_axes`` and
    ``image_type.suggested`` are suggestions from the headers, to review. ``exclude`` to
    ``missing_as_singleton`` are the inputs as given (None: the recorded ones); ``inputs`` are
    the ones the run will use (:func:`.dataset_check.taken_over`, the run's rule), and
    ``axis_review`` the roles' review with them. ``image_type_used`` is the image type the run
    will use and ``image_type_source`` where it comes from (``"given"``, ``"described"``,
    ``"recorded"``; :func:`.image_type.run_image_type`, the one rule of every interface).
    ``recorded_sha256`` is the SHA-256 of the earlier run's manifest taken before ``recorded``
    was read (``""``: none; None: a plan built by hand): the run request is bound to it, and
    a run whose output folder holds another one by then is refused (review br blocker 3).
    """

    experiment: Path | None
    output_folder: Path
    refusal: ValidationIssue | None = None
    preflight: Preflight | None = None
    recorded: RunManifest | None = None
    axes: AxisMapping | None = None
    axes_source: str | None = None
    axes_problem: str | None = None
    image_type: ImageTypeReview | None = None
    exclude: tuple[str, ...] | None = None
    masks_folder: str | os.PathLike | Literal[False] | None = None
    mask_axes: Mapping[str, str] | None = None
    missing_as_singleton: bool | None = None
    keep_z_stacks: bool | None = None
    inputs: RunInputsUsed | None = None
    axis_review: AxisReview | None = None
    image_type_used: str | None = None
    image_type_source: str | None = None
    recorded_sha256: str | None = None

    @property
    def suggested_axes(self) -> AxisMapping | None:
        """The roles the headers suggest; a suggestion to review, never applied by itself."""
        return None if self.preflight is None else self.preflight.suggested_mapping

    @property
    def ready(self) -> bool:
        """True when the run can start: described, and axis roles known."""
        return self.refusal is None and self.axes_problem is None

    @property
    def problems(self) -> tuple[str, ...]:
        """What must be done before the run, in words (empty when :attr:`ready`)."""
        if self.refusal is not None:
            return (f"{self.refusal.message} {self.refusal.action}",)
        if self.axes_problem is not None:
            return (AXES_TEXT[self.axes_problem],)
        return ()

    @property
    def reread(self) -> str | None:
        """Why a ``restart`` run will read every image again after an upgrade, and how long."""
        return None if self.recorded is None else reread_text(self.recorded.versions)


def _folders(
    experiment: str | os.PathLike | None, output_folder: str | os.PathLike | None
) -> tuple[Path | None, Path, ValidationIssue | None]:
    """Return the experiment, the output folder and the refusal of a missing experiment."""
    if experiment is not None:
        root = Path(experiment).resolve()
        return root, Path(output_folder or default_output_folder(root)).resolve(), None
    output = Path(output_folder).resolve() if output_folder else None
    root, missing = recorded_experiment_root(output)
    return (None if missing else root), output or Path.cwd(), missing


def _reviewed(
    pre: Preflight,
    roles: AxisMapping | ConfirmedAxes | None,
    used: RunInputsUsed,
    output: Path,
) -> tuple[AxisReview | None, ImageTypeReview | None]:
    """Return the review of the roles and of the image type; None twice without roles."""
    roles = roles.mapping if isinstance(roles, ConfirmedAxes) else roles
    if roles is None:
        return None, None
    review = review_axes(
        pre.metadata,
        roles,
        missing_as_singleton=used.missing_as_singleton,
        keep_z_stacks=used.keep_z_stacks,
    )
    declared = published_image_type(output)
    return review, review_image_type(pre.metadata, review, declared=declared)


def plan_preprocessing(
    experiment: str | os.PathLike | Preflight | None = None,
    output_folder: str | os.PathLike | None = None,
    *,
    axes: AxisMapping | ConfirmedAxes | str | None = None,
    exclude: Iterable[str] | None = None,
    masks_folder: str | os.PathLike | Literal[False] | None = None,
    mask_axes: Mapping[str, str] | None = None,
    missing_as_singleton: bool | None = None,
    image_type: str | None = None,
    **choice: Unpack[ZStackChoice],
) -> PreprocessingPlan:
    """Say what a run will use and what is missing; reads the folders and headers only.

    Parameters are those of :func:`.run.run_experiment`; ``experiment`` None takes the one the
    earlier run in ``output_folder`` recorded. ``image_type`` is your answer; None: the one
    type the description declares, else the earlier run's (:func:`.image_type.run_image_type`).
    ``keep_z_stacks`` is your choice to keep the 3-D stacks (:class:`.run.modes.RunMode`).
    Nothing is written. The command line's ``run`` prints this plan, then runs it; the
    notebook gives its folder check as ``experiment``, so no header is read again.
    """
    exclude = path_list("exclude", exclude)  # a string is refused before anything
    keep_z_stacks = choice.get("keep_z_stacks")
    checked = experiment if isinstance(experiment, Preflight) else None
    if checked is not None:
        experiment = checked.discovery.root
    if experiment is None and (newer := newer_output_issues(None, output_folder)):  # Spec A14
        return PreprocessingPlan(None, Path(newer[0].paths[0]).parent, refusal=newer[0])
    root, output, missing = _folders(experiment, output_folder)
    if missing is not None:
        return PreprocessingPlan(None, output, refusal=missing)
    if not is_published(output):  # every run is described: nothing is read
        return PreprocessingPlan(root, output, refusal=description_required_issue(output))
    if blocked := blocked_run_issues(output):  # no run can be published or opened
        return PreprocessingPlan(root, output, refusal=blocked[0])
    generation = recorded_generation(output)  # before it is read: a later one is refused
    recorded = usable(read_previous(output)[0])
    used = taken_over(
        recorded, exclude, masks_folder, mask_axes, missing_as_singleton, keep_z_stacks
    )
    pre = checked or preflight(
        root,
        output,
        exclude=used.exclude,
        masks_folder=used.masks_folder,
        mask_axes=used.mask_axes or None,
    )
    mapping, source, problem = resolve_axes(pre, recorded, axes)
    if problem is not None and used.keep_z_stacks:  # its issues are then what is printed
        pre = with_stacks_kept(pre)
    roles = mapping or (recorded.mapping if recorded is not None else None)
    review, type_review = _reviewed(pre, roles, used, output)
    found, _ = load_description(output)
    kind, kind_source = run_image_type(
        image_type,
        None if found is None else found.description,
        None if recorded is None else recorded.image_type,
    )
    return PreprocessingPlan(
        root,
        output,
        preflight=pre,
        recorded=recorded,
        axes=mapping,
        axes_source=source,
        axes_problem=problem,
        image_type=type_review,
        exclude=exclude,
        masks_folder=masks_folder,
        mask_axes=mask_axes,
        missing_as_singleton=missing_as_singleton,
        keep_z_stacks=keep_z_stacks,
        inputs=used,
        axis_review=review,
        image_type_used=kind,
        image_type_source=kind_source,
        recorded_sha256=generation,
    )


def preprocess_dataset(
    plan: PreprocessingPlan,
    *,
    settings: str | os.PathLike | Mapping[str, Any] | RunRequest | None = None,
    image_type: str | None = None,
    progress: Callable[[int, int, str], None] | None = None,
    run_options: Mapping[str, object] | None = None,
    consumer: str | None = None,
    consumer_manifests: Sequence[tuple[str, str | os.PathLike]] = (),
    no_consumer: bool = False,
) -> RunResult:
    """Run preprocessing as planned (:func:`.run.run_experiment`, the one run).

    Parameters
    ----------
    plan
        :func:`plan_preprocessing`'s result; it must be :attr:`~PreprocessingPlan.ready`.
    settings
        The run's ADR 0011 settings: a settings file (``"preprocessing.toml"``), a mapping of
        the same shape, or a :class:`.run_request.RunRequest`. Resolved by
        :func:`.run_request.resolve_run_request`, as on every route: a key the settings give
        wins, then the earlier run's recorded value, then the default (owner decision of 7
        December 2026). A partial file changes only what it names; note that
        :func:`.settings.load_settings` fills in every key, so its result gives every key.
        None: each as recorded, else its default (workers: Auto under half the available
        memory).
    image_type
        ``"fluorescence"`` or ``"rgb"``, your answer; None: the plan's
        (``plan.image_type_used``: given to the plan, else the one type the description
        declares, else the earlier run's). The headers' suggestion is never applied.
    progress
        ``progress(done, total, relative_path)`` per image read.
    run_options
        Any other keyword of :func:`.run.run_experiment` (``mode``, ``memory_limit``, ...),
        overriding ``settings``.
    consumer, consumer_manifests, no_consumer
        The next app the run is checked for (Spec ADR 0009): its consumer ID, matched exactly,
        and the manifests a LabConstrictor app bundles, a list of ``(ID, path)`` pairs. A
        mismatch is refused before any pixel is read, naming the consumer, and the run
        publishes nothing. None (the default) or ``no_consumer=True``: nothing is checked and
        the run manifest records the consumers available. Never taken from an earlier run.

    Raises
    ------
    ValueError
        When the plan is not ready (its :attr:`~PreprocessingPlan.problems` say why), for
        settings refused, or for a value the run refuses.
    """
    if not plan.ready:
        raise ValueError("The run cannot start: " + " ".join(plan.problems))
    request = settings if isinstance(settings, RunRequest) else resolve_run_request(plan, settings)
    if request.plan_target != plan_target(plan):
        # Review bw, blocker B2: a request is resolved against one plan's earlier run, folders
        # and images; run with another plan, its values would not be the ones resolved.
        raise ValueError(
            "The run request was resolved against another plan (another experiment, output "
            "folder or earlier run): resolve it again with resolve_run_request(plan), or give "
            "the settings themselves."
        )
    arguments = request.run_arguments()
    arguments.update(run_options or {})
    picked = request_from(consumer, consumer_manifests, no_consumer=no_consumer)
    if picked is not None:  # not a recorded input and not a setting (ADR 0009, CM2)
        arguments["mode"] = replace(run_mode(arguments.get("mode", RESTART)), consumer=picked)
    chosen = run_mode(arguments.get("mode", RESTART))
    if chosen.keep_z_stacks is None and plan.keep_z_stacks is not None:  # the plan's choice
        arguments["mode"] = replace(chosen, keep_z_stacks=plan.keep_z_stacks)
    if "mode" in (run_options or {}):  # still bound to the plan's earlier run (br blocker 3)
        mode = run_mode(arguments["mode"])
        bound = request.mode.recorded_manifest
        if mode.recorded_manifest is None:
            arguments["mode"] = replace(mode, recorded_manifest=bound)
        elif mode.recorded_manifest != bound:  # review bw B2: never silently another binding
            raise ValueError(
                "run_options' mode is bound to another earlier run than the plan "
                "(recorded_manifest): plan the run again, or leave recorded_manifest unset."
            )
    return run_experiment(
        plan.experiment,
        plan.axes,
        output_folder=plan.output_folder,
        exclude=plan.exclude,
        masks_folder=plan.masks_folder,
        mask_axes=plan.mask_axes,
        missing_as_singleton=plan.missing_as_singleton,
        image_type=image_type or plan.image_type_used,
        progress=progress,
        **arguments,
    )


__all__ = [
    "AXES_NEEDED",
    "AXES_MISFIT",
    "GIVEN",
    "HEADERS",
    "NO_IMAGES",
    "RECORDED",
    "PreprocessingPlan",
    "named_mapping",
    "plan_preprocessing",
    "preprocess_dataset",
    "resolve_axes",
]
