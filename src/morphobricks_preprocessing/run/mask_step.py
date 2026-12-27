"""The optional mask step: describe the masks and write ``mask_relationships.json``.

The command line's ``masks`` and the notebook's **Describe the masks** (plan §10, PP-10d)
run the same two functions (contract §15):

- :func:`prepare_mask_step` pairs every image with its masks, with the inputs the run in the
  output folder recorded unless they are given (design v0.4 §1): the experiment folder
  (``experiment_not_recorded`` without one), the masks folder, the mask axes and the
  exclusions; a value given that differs is used and named. It reads no pixels.
- :func:`recorded_masks` says what the run in the output folder recorded (a v2 manifest):
  the notebook offers the step only when it recorded masks, also for a run of an earlier
  session.
- :func:`describe_masks` reads the masks (:func:`.mask_scan.scan_masks`) and writes the
  report, holding the output folder's lock from the first mask read to the write: a run
  may be replacing or removing the same file. A locked folder is refused before any mask
  is read.

The files of a mask the published description declares ``binary`` are checked first, file-wide
(:func:`..mask_representation.binary_refusals`, Spec ADR 0005 BM11): a refused file
(``R_MASK_CONTRADICTS_REPRESENTATION``, a float file included, which the step reports with that
code instead of the header's ``mask_pixel_type``) is left out of the scan and never recorded as
``checked``; the other masks are scanned as before.

Every mask is bound to its fingerprint from its header read to the end of its scan (issue
#165, :mod:`..mask_binding`): :func:`prepare_mask_step` fingerprints each mask before and
after its header is read, and the scan refuses a mask that no longer has that fingerprint
or changes while it is read (``mask_changed_during_scan``, also its content SHA-256 when
``verify_content`` is on: given, else the run's recorded setting). Nothing is written then.

The run's own masks must also be the files the run recorded: a mask edited, removed or added since
stops the step (``RUN_FOLDER_STALE``, ``RUN_FOLDER_UNRECORDED``), as opening the run would,
for only ``run`` records the masks (:func:`..mask_binding.recorded_mask_issues`).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from .._io import write_text_atomic
from ..description import Description
from ..discovery import default_output_folder
from ..manifest import MANIFEST_FILENAME, read_manifest
from ..mask_binding import recorded_mask_issues, refuse_other_contents
from ..mask_representation import (
    BINARY,
    REPRESENTATION_FILENAME,
    binary_refusals,
    check_representation,
)
from ..mask_scan import (
    MASK_REPORT_FILENAME,
    MaskReport,
    mask_thresholds,
    scan_masks,
    write_mask_report,
)
from ..mask_scan_windows import plan_reads
from ..masks import FOLDER, MaskInventory
from ..masks.parts import CHUNKS, PAGES
from ..masks.read import memory_beside_plane
from ..open_checks import Checking
from ..planes import DEFAULT_MEMORY_LIMIT, format_bytes
from ..required_description import description_required_issue, is_published, undescribed_issue
from ..validation import ValidationIssue, has_errors, plural, warning
from ._damaged_step import damaged_headers
from .description_run import RunDescription, load_description
from .lock import OutputLockedError, lock_issue, output_lock
from .mask_records import MaskRecords
from .newer_run import NewerRunRefused, newer_run_issues
from .newer_run import older_run_issues as older_run_issues  # for the command line (G8)
from .preflight import Preflight, preflight
from .recorded import GivenInputs, InputChange, resolve_inputs, usable
from .report_step import mark_page_pending, refresh_page
from .reuse import read_previous, recorded_experiment_root

_RECORDED = ("experiment_root", "exclude", "masks_folder", "mask_axes")
"""The recorded inputs the mask step uses."""
_EFFECT = "used for this scan only; the run keeps the recorded value until it is given this one"


@dataclass(frozen=True)
class MaskStep:
    """The masks the mask step would read, found with the inputs it uses.

    Attributes
    ----------
    preflight
        The folder check with the masks paired; None when refused.
    output_folder
        Where the report is written; None when refused.
    changes
        The inputs given that differ from the recorded ones, with their effect.
    issues
        The issues that stop the step when one is an error: the folder's, the
        exclusions' and the masks'.
    refusal
        ``experiment_not_recorded`` when no experiment folder was given or recorded.
    verify_content
        Compare each mask's content SHA-256 before and after it is read, not only its
        fingerprint (given, else the run's recorded setting).
    memory_limit
        The working-memory limit of each plane's reads and scan, in bytes: an image's masks
        are read whole when their plan fits it, else by row bands with the same results
        (:mod:`..mask_scan_windows`, roadmap B5). The pieces per label kept across planes and
        images for the summary are not bounded by it (contract §15.1).
    """

    preflight: Preflight | None
    output_folder: Path | None
    changes: tuple[InputChange, ...] = ()
    issues: tuple[ValidationIssue, ...] = ()
    refusal: ValidationIssue | None = None
    verify_content: bool = False
    memory_limit: int = DEFAULT_MEMORY_LIMIT
    page: bool = True  # False: only the findings of the report page (``RunMode.page``)

    @property
    def masks(self) -> MaskInventory:
        """The masks found (none when refused)."""
        if self.preflight is None or self.preflight.masks is None:
            return MaskInventory(folder=None)
        return self.preflight.masks

    @property
    def ready(self) -> bool:
        """True when the masks can be read: no refusal, no error, at least one mask type."""
        return self.refusal is None and not has_errors(self.issues) and bool(self.masks.types)


@dataclass(frozen=True)
class MaskStepResult:
    """What :func:`describe_masks` did.

    Attributes
    ----------
    report
        The description of the masks, or None when the output folder's lock refused the
        step or the published description is gone or unreadable (no mask was read).
    path
        The report written, or None when the output folder's lock refused it or there is no
        description to check against (an earlier report is then left as it was).
    refusal
        ``output_locked`` when another run holds the output folder's lock, else None.
    issues
        With a published description: ``R_MASK_CONTRADICTS_REPRESENTATION`` for each file of a
        mask declared ``binary`` that is stored as floats or holds, over all its planes, a
        negative value or two or more distinct positive values (such a file stays ``not yet
        checked`` and is left out of the report, which is written all the same), or the error
        that the description cannot be read, or ``A_DESCRIPTION_REQUIRED`` when it was removed
        since the step was prepared (then no mask is read and no report written, #418).
    description
        The published description the masks were checked against, as read under the lock
        (its mask IDs and representations are what governed the scan, #550); None when no
        mask was read.
    reused
        The images unchanged since an earlier step, whose kept counts were used instead of
        reading their masks again (:mod:`.mask_records`).
    """

    report: MaskReport | None
    path: Path | None
    refusal: ValidationIssue | None = None
    issues: tuple[ValidationIssue, ...] = ()
    description: Description | None = None
    reused: int = 0

    @property
    def reused_text(self) -> str:
        """How many images were not read again, in one line; empty when all were read."""
        if self.report is None or not self.reused:
            return ""
        images = plural(self.report.images, "image")
        return f"{self.reused:,} of {images} unchanged, counts reused"


@dataclass(frozen=True)
class RecordedMasks:
    """The run in an output folder, as the mask step would describe it.

    Attributes
    ----------
    output_folder
        The output folder, resolved.
    experiment_root
        The experiment folder the run recorded.
    masks_folder
        The masks folder it recorded, or None (masks of OME-Zarr images only, or none).
    mask_types
        The mask types it recorded; empty when it recorded no masks.
    written_at
        When its manifest was written (UTC, ISO 8601), or empty when unknown.
    """

    output_folder: Path
    experiment_root: Path
    masks_folder: Path | None
    mask_types: tuple[str, ...]
    written_at: str = ""


def prepare_mask_step(
    experiment_root: str | os.PathLike | None,
    output_folder: str | os.PathLike | None,
    *,
    exclude: Sequence[str] | None = None,
    masks_folder: str | os.PathLike | None = None,
    mask_axes: Mapping[str, str] | None = None,
    verify_content: bool | None = None,
    memory_limit: int | None = None,
) -> MaskStep:
    """Pair the masks the mask step reads, with the inputs the earlier run recorded.

    Each mask is fingerprinted before and after its header is read
    (:attr:`.masks.MaskFile.bound`); :func:`describe_masks` reads only masks that still
    have that fingerprint.

    Parameters
    ----------
    experiment_root
        The experiment folder; None takes the one the run in ``output_folder`` recorded.
    output_folder
        The output folder; None is the default next to the experiment.
    exclude
        Images to leave out; None takes the recorded exclusions, ``()`` clears them.
    masks_folder
        The masks folder; None takes the recorded one.
    mask_axes
        Mask axes stated per mask type; they add to (and replace per type) the recorded ones.
    verify_content
        Also compare each mask's content SHA-256 while it is read; None takes the run's
        recorded setting (False without one).
    memory_limit
        The working-memory limit of the masks' reads, in bytes (:attr:`MaskStep.memory_limit`);
        None is 1 GiB, a run's default.

    Returns
    -------
    MaskStep
        With ``refusal`` set when no experiment folder was given or recorded, or when the
        output folder holds no published description (``A_DESCRIPTION_REQUIRED``; nothing is
        read), or a run made by a newer preprocessing (``RUN_FOLDER_VERSION``, :mod:`.newer_run`).

    Raises
    ------
    ValueError
        For a ``memory_limit`` that is not a whole number of bytes above 0.
    """
    limit = _memory_limit(memory_limit)
    if output_folder and not is_published(output_folder):  # before the recorded run is read
        refusal = undescribed_issue(experiment_root, Path(output_folder))
        return MaskStep(preflight=None, output_folder=None, refusal=refusal)
    if output_folder and (newer := newer_run_issues(Path(output_folder))):  # Spec A14
        return MaskStep(preflight=None, output_folder=None, refusal=newer[0])
    if experiment_root is None:
        recorded, missing = recorded_experiment_root(
            output_folder and Path(output_folder).resolve()
        )
        if missing is not None:
            return MaskStep(preflight=None, output_folder=None, refusal=missing)
        experiment_root = str(recorded)
    root = Path(experiment_root).resolve()
    output = Path(output_folder) if output_folder else default_output_folder(root)
    if not is_published(output):
        refusal = undescribed_issue(root, output)
        return MaskStep(preflight=None, output_folder=None, refusal=refusal)
    if not output_folder and (newer := newer_run_issues(output)):  # the default output folder
        return MaskStep(preflight=None, output_folder=None, refusal=newer[0])
    given = GivenInputs(
        experiment_root=root,
        exclude=None if exclude is None else tuple(exclude),
        masks_folder=Path(masks_folder).resolve() if masks_folder else None,
        mask_axes=mask_axes or None,
        verify_content=verify_content,
    )
    previous = read_previous(output.resolve())[0]
    resolved = resolve_inputs(given, previous)
    changes = tuple(
        replace(change, effect=_EFFECT) for change in resolved.changes if change.name in _RECORDED
    )
    pre = preflight(
        experiment_root,
        output_folder,
        exclude=list(resolved.exclude),
        masks_folder=resolved.masks_folder,
        mask_axes=resolved.mask_axes,
        bind_headers=True,
        recorded=damaged_headers(() if previous is None else previous.damaged_images),
    )
    pre = replace(pre, masks=pre.masks or MaskInventory(folder=None))  # none found
    mask_issues = _binary_pixel_types(pre.masks, load_description(output.resolve())[0])
    if previous is not None and pre.masks.types and _recorded_folder(output, pre.masks):
        images = {meta.relative_path for meta in pre.metadata.files}
        mask_issues += recorded_mask_issues(pre.masks, previous, images, output)
    return MaskStep(
        preflight=pre,
        output_folder=output,
        changes=changes,
        issues=(*pre.discovery.issues, *pre.exclusion_issues, *mask_issues),
        verify_content=resolved.verify_content,
        memory_limit=limit,
    )


_PIXEL_TYPE = "mask_pixel_type"


def _binary_pixel_types(
    masks: MaskInventory, described: RunDescription | None
) -> tuple[ValidationIssue, ...]:
    """Return the masks' issues without the ``mask_pixel_type`` of files declared ``binary``.

    Such a file (floats) is the binary rule's to refuse, with its own code and message
    (``R_MASK_CONTRADICTS_REPRESENTATION``, :func:`describe_masks`), so it does not stop the
    step; every other file keeps the header's error.
    """
    if described is None:
        return masks.issues
    types = {
        m.source_type for m in described.description.masks.values() if m.representation == BINARY
    }
    binary = {f.path for f in masks.files if f.mask_type in types}
    kept = []
    for issue in masks.issues:
        if issue.code == _PIXEL_TYPE:
            paths = tuple(p for p in issue.paths if p not in binary)
            if not paths:
                continue
            issue = replace(issue, paths=paths)
        kept.append(issue)
    return tuple(kept)


def describe_masks(
    step: MaskStep,
    *,
    thresholds: Mapping[str, float] | None = None,
    progress: Callable[[int, int, str], None] | None = None,
    checking: Checking | None = None,
) -> MaskStepResult:
    """Read the masks of a ready :class:`MaskStep` and write ``mask_relationships.json``.

    The masks of an image an earlier step read, unchanged since, are not read again for their
    relationships (:mod:`.mask_records`); the report is the same.

    Parameters
    ----------
    step
        The masks to read; :attr:`MaskStep.ready`.
    thresholds
        Thresholds to change from their defaults (:func:`.mask_scan.mask_thresholds`).
    progress
        Called as ``progress(done, total, image)`` before each image is read, and once
        with ``image`` empty at the end.
    checking
        Called as ``checking(phase, done, total, image)`` for the report page, after the masks are
        read: for each image compared with its masks (:data:`.phases.OUTLINES`), then for each
        picture (:data:`.phases.PICTURES`).

    Returns
    -------
    MaskStepResult
        The masks are read and the report written holding the output folder's lock;
        ``refusal`` when another run holds it, or (``RUN_FOLDER_VERSION``, Spec A14) when it
        holds a run made by a newer preprocessing, published since the step was prepared: no
        mask is read, nothing is written.

    Raises
    ------
    ValueError
        For a step that is not ready, and for masks whose pixels cannot be used (planes,
        labels; :func:`.mask_scan.scan_masks`), among them
        :class:`..mask_scan_windows.MaskStepMemoryRefused` (``mask_step_memory``) for masks
        that cannot be read within :attr:`MaskStep.memory_limit` (before any mask is read,
        or when their labels' sums outgrow it); :class:`..mask_binding.MaskChangedError`
        (``mask_changed_during_scan``) for masks that changed since their headers were read
        or while they were read. No report is written then, and an earlier one is left as
        it was.
    """
    if not step.ready or step.preflight is None or step.output_folder is None:
        raise ValueError("the masks cannot be described: the step has errors or no masks")
    output = step.output_folder
    output.mkdir(parents=True, exist_ok=True)
    try:
        # Held from the first mask read to the write: a run may be replacing the masks'
        # recorded inputs or removing the report; a locked folder is refused before any read.
        with output_lock(output):
            described, problems = _published(output)
            if described is None:  # removed or unreadable since prepared: nothing read (#418)
                return MaskStepResult(report=None, path=None, issues=tuple(problems))
            root = step.preflight.discovery.root
            limit = step.memory_limit
            plan_reads(step.masks, root, limit)  # every route chosen, or refused, before reads
            # Before any mask record changes: a page left by an interruption says so.
            mark_page_pending(output)
            refused = binary_refusals(described.description, step.masks, root, memory_limit=limit)
            masks = _without(step.masks, refused)
            own = _recorded_folder(output, step.masks)
            # Nothing about another folder's masks is kept in the run's output folder.
            limits = mask_thresholds(thresholds)
            kept = MaskRecords(output, root, masks, limits) if own else None
            report = scan_masks(
                masks,
                root,
                progress=progress,
                thresholds=thresholds,
                verify_content=step.verify_content,
                memory_limit=limit,
                kept=kept,
            )
            if kept is not None:
                refuse_other_contents(kept.contents, output)  # as just hashed, read once
            statuses = _status_bytes(output)
            try:  # the statuses and the report of one generation, or both as they were (#426)
                if own:
                    checked = check_representation(
                        described.description, step.masks, root, output, refused=refused
                    )
                    issues = checked.issues
                else:  # another folder's checks never stand for the run's masks (ix B1)
                    issues = (*refused.values(), _status_kept(output, step.masks))
                large = over_read_limit(step.masks, root, limit)
                # Another folder's relationships are written nowhere in the run's output folder
                # (a kept file would outlive the page, which hides them).
                path = write_mask_report(report, output / MASK_REPORT_FILENAME) if own else None
            except BaseException:
                _put_status_back(output, statuses)
                raise
            if kept is not None:
                kept.remove_others()
            # The report page last, from the verified generation; until then the page carries
            # the notice mark_page_pending added.
            # Another folder's refusals are not the recorded masks' (named by path only).
            found = (step.masks, issues if own else (), report)
            refresh_page(output, root, found, checking, kept, step.page)
    except OutputLockedError as exc:
        return MaskStepResult(report=None, path=None, refusal=lock_issue(exc))
    except NewerRunRefused as exc:  # Spec A14 under the lock: a stale step (ChatGPT ip-B1)
        return MaskStepResult(report=None, path=None, refusal=exc.issue)
    return MaskStepResult(
        report,
        path,
        issues=(*issues, *large),
        description=described.description,
        reused=0 if kept is None else kept.reused,
    )


def _status_bytes(output: Path) -> bytes | None:
    """Return the bytes of the output's ``mask_representation.json``, or None without one."""
    try:
        return (output / REPRESENTATION_FILENAME).read_bytes()
    except FileNotFoundError:
        return None


def _put_status_back(output: Path, kept: bytes | None) -> None:
    """Put the statuses back as they were before the step, beside the report left (#426).

    The two files are each replaced atomically, not together: when the report could not be
    written, the new statuses would stand beside the previous report.
    """
    if _status_bytes(output) == kept:
        return
    if kept is None:
        (output / REPRESENTATION_FILENAME).unlink(missing_ok=True)
    else:
        write_text_atomic(output / REPRESENTATION_FILENAME, kept.decode("utf-8"))


STATUS_KEPT = "mask_status_not_recorded"
"""The warning of a mask step on another masks folder than the run recorded (ix B1)."""


def _recorded_folder(output: Path, masks: MaskInventory) -> bool:
    """Return True unless the output's run recorded another masks folder than the step's.

    The run records its masks folder resolved, and it is compared as written (a link made
    there since does not lead elsewhere), as the report's pictures compare it. Without a
    readable run manifest there is nothing to compare: the status is written, bound to its
    folder (:func:`..mask_representation.file_status`).
    """
    try:
        recorded = read_manifest(output / MANIFEST_FILENAME).masks
    except (OSError, ValueError):
        return True
    given = None if masks.folder is None else Path(masks.folder).resolve()
    folder = (recorded or {}).get("folder")
    return (folder is None) == (given is None) and (given is None or Path(folder) == given)


def _status_kept(output: Path, masks: MaskInventory) -> ValidationIssue:
    """Say that the run's mask statuses were left as they were."""
    return warning(
        STATUS_KEPT,
        f"The masks were read from {masks.folder or 'no masks folder'}, not from the masks "
        "folder the run in this output folder recorded, so their checks are not recorded as "
        f"the run's: {REPRESENTATION_FILENAME} and any earlier mask_relationships.json are left "
        "as they were, no mask_relationships.json is written for these masks, and the report "
        "shows no relationships for them.",
        (),
        "To check the run's masks, run the mask step on the masks folder the run recorded; "
        "to use these masks, run preprocessing with this masks folder, then the mask step.",
    )


OVER_READ_LIMIT = "mask_over_read_limit"
"""The warning of masks this step could read but ``RunInputs.read_mask`` will refuse."""


def over_read_limit(masks: MaskInventory, root: Path, limit: int) -> tuple[ValidationIssue, ...]:
    """Return the warning of masks that need more than 1 GiB to open one plane, if any.

    Only a ``limit`` above 1 GiB lets the step read such a mask, so no header is opened
    otherwise. Reading the mask afterwards keeps to 1 GiB, here and in every brick.
    """
    if limit <= DEFAULT_MEMORY_LIMIT:
        return ()
    over = [
        mask
        for mask in masks.files
        if memory_beside_plane(mask, masks.folder, root) > DEFAULT_MEMORY_LIMIT
    ]
    if not over:
        return ()
    fixes = [
        fix
        for fix, folder in ((PAGES, True), (CHUNKS, False))
        if folder in {mask.source == FOLDER for mask in over}
    ]
    return (
        warning(
            OVER_READ_LIMIT,
            "Some masks keep all their depth slices or time points together, so opening one of "
            f"them needs more than {format_bytes(DEFAULT_MEMORY_LIMIT)} of memory. This step "
            "could read them with the higher memory limit you gave, but the next steps and the "
            "other bricks will refuse them, whatever the limit.",
            [mask.path for mask in over],
            f"{'. '.join(fixes)}. Then run preprocessing and this step again.",
        ),
    )


def _memory_limit(value: int | None) -> int:
    """Return a memory limit (None: the default) after checking it is a whole number of bytes."""
    if value is None:
        return DEFAULT_MEMORY_LIMIT
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"memory_limit must be a whole number of bytes above 0, not {value!r}")
    return value


def _published(output: Path) -> tuple[RunDescription | None, list[ValidationIssue]]:
    """Return the published description, or the issues why there is none to check against.

    The caller holds the output folder's lock. A description removed since the step was
    prepared is ``A_DESCRIPTION_REQUIRED``.
    """
    described, problems = load_description(output)
    if described is None and not problems:
        problems = [description_required_issue(output)]
    return described, problems


def _without(masks: MaskInventory, refused: Mapping[str, ValidationIssue]) -> MaskInventory:
    """Return the inventory without the files the binary rule refused (none: the same one)."""
    if not refused:
        return masks
    return replace(masks, files=tuple(f for f in masks.files if f.path not in refused))


def recorded_masks(output_folder: str | os.PathLike) -> RecordedMasks | None:
    """Return what the run in the output folder recorded for the mask step (v2 manifest).

    Parameters
    ----------
    output_folder
        The output folder.

    Returns
    -------
    RecordedMasks or None
        None without a usable (v0.4.0 or later) manifest; ``mask_types`` is empty when the
        run recorded no masks.
    """
    output = Path(output_folder).resolve()
    manifest = usable(read_previous(output)[0])
    if manifest is None:
        return None
    masks = manifest.masks or {}
    folder = masks.get("folder")
    return RecordedMasks(
        output_folder=output,
        experiment_root=Path(manifest.experiment_root),
        masks_folder=Path(folder) if folder else None,
        mask_types=tuple(masks.get("types") or ()),
        written_at=manifest.written_at,
    )
