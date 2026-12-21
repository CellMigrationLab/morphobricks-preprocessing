"""The hand-off to a segmentation tool: images in by channel ID, masks out as §15 expects them.

A segmentation tool (Cellpose in the shipped notebook) runs outside this brick. This module
is everything the tool's notebook needs from preprocessing, with numpy and tifffile only, and
imports no segmentation tool (contract §15.5):

- :func:`images_to_segment`: the run's images that have no mask of a mask type yet;
- :func:`stray_backups`: hidden copies of earlier masks left by a killed overwrite, and
  :func:`stray_temporaries`: unfinished hidden masks left by a killed write (#760; both
  reported, never deleted);
- :func:`segmentation_input`: the channels asked for **by canonical channel ID**, as a
  ``(C, Y, X)`` array of the stored values in the order asked, never by position;
- :func:`mask_path` and :func:`write_mask`: one label image per image at
  ``<masks>/<type>/<image's folders>/<image name>.tif``, checked against the image, written as
  a compressed ``int32`` TIFF, atomically, and never over a mask that is already there unless
  asked; a time-lapse gets one label plane per time point (``TYX``), written plane by plane
  (:mod:`.segmentation_mask_stack`, #744);
- the provenance file of the type (:mod:`.segmentation_record`).

Nothing is guessed. A channel is resolved by :meth:`.run_inputs.RunInputs.resolve_request`,
whose refusals pass through unchanged (a channel that some images lack is
``A_SCOPE_INCOMPLETE``: choose channels every image has). Images with more than one Z plane are
refused (#438); a time-lapse is read and written one time point at a time, each segmented on its
own (labels are not linked across time points). A mask is never filled, rescaled or converted:
wrong labels are refused before anything is written.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import tifffile

from ._io import give_output_mode
from .discovery import discover_experiment
from .folder_rules import masks_folder_issues
from .links import FOLLOWED_CODES, relative_inside
from .masks import FOLDER
from .masks.files import (
    _description_name_issues,
    _duplicate_issues,
    _folder_masks,
    _label_masks,
    _name_issues,
)
from .masks.model import MaskFile
from .metadata import OME_ZARR, TiffMetadata
from .planes import format_bytes
from .run_inputs import Fov, RunInputs
from .run_inputs_request import FovSelection, Request
from .segmentation_mask_stack import INT32_MAX as INT32_MAX  # re-exported
from .segmentation_mask_stack import checked_labels, stage_stack
from .segmentation_record import (
    WRITE_LOCK_FILENAME,
    SegmentationError,
    check_mask_type,
    check_mask_type_folder,
    hold_lock,
)
from .zarr_input import is_zarr_name

STAGED_LOCK_WAIT = 120.0
"""Seconds a finished time-lapse stack waits for the type's write lock before it is refused
(#759): segmenting it may have taken an hour, so another writer's brief hold does not throw it
away. A 2-D mask is written under the lock and never waits."""
_TEMPORARY = re.compile(r"\..+\.tiff?\..+\.tmp", re.IGNORECASE)
"""A hidden mask being written: ``.<name>.tif.<random>.tmp`` (:func:`write_mask`)."""


def images_to_segment(
    inputs: RunInputs, mask_type: str, masks_root: str | os.PathLike
) -> tuple[Fov, ...]:
    """Return the run's images that have no mask of ``mask_type`` yet, sorted by path.

    "Has a mask" is decided by preprocessing's own pairing: the masks folder
    (:func:`.masks.files._folder_masks`) and the label images inside OME-Zarr images
    (:func:`.masks.files._label_masks`), the sources the run and the mask step use, so this
    list and the next run can never disagree: either layout of contract §15, any case in the
    folders, the name and the type, any TIFF extension. An OME-Zarr image with a label image of
    the type has its mask and is not listed. Excluded images are not in the run and are never
    listed.

    Parameters
    ----------
    inputs
        The opened run.
    mask_type
        The mask type, one folder name (``Cells``).
    masks_root
        The masks folder.

    Raises
    ------
    SegmentationError
        For a mask type that is not one folder name, a masks folder inside the experiment or
        the output folder (or holding them), or a masks folder the run itself would refuse
        (an ambiguous mask, a link leaving the folder), or a mask type that differs only in
        case from an entry of the masks folder, even an empty folder
        (:func:`.segmentation_record.check_mask_type_folder`; #459).
    """
    check_mask_type(mask_type)
    check_masks_folder(inputs, masks_root)
    made = {m.image for m in _paired(inputs, masks_root, mask_type)}
    check_mask_type_folder(masks_root, mask_type)  # cells/ beside Cells (#459)
    return tuple(fov for fov in inputs.fovs() if fov.relative_path not in made)


@dataclass(frozen=True)
class SegmentationPlan:
    """The channels of one request resolved once for the whole run, read image by image.

    Attributes
    ----------
    inputs
        The opened run.
    channel_ids
        The canonical channel IDs, in the order they are returned.
    selections
        The resolver's selection of each image, by its path relative to the experiment.
    """

    inputs: RunInputs
    channel_ids: tuple[str, ...]
    selections: dict[str, FovSelection]

    def read(self, fov: Fov, z: int = 0, t: int = 0) -> np.ndarray:
        """Read the planned channels of one plane as a ``(C, Y, X)`` array of stored values.

        Each channel is read at the C index this image stores it at
        (``FovSelection.index_of``), in the order of :attr:`channel_ids`; nothing is scaled
        or converted. ``t`` is the time point (0 to ``fov.t_count - 1``) of a time-lapse.

        Raises
        ------
        SegmentationError
            For an image with more than one Z plane, or one not in the run.
        """
        _check_no_z(fov)
        chosen = self.selections.get(fov.relative_path)
        if chosen is None:
            raise SegmentationError(f"{fov.relative_path} is not an image of this run.")
        plane = self.inputs.read_plane(fov, z=z, t=t)
        return np.stack([plane[chosen.index_of(channel_id)] for channel_id in self.channel_ids])


def resolve_segmentation(
    inputs: RunInputs, channel_ids: tuple[str, ...] | list[str]
) -> SegmentationPlan:
    """Resolve ``channel_ids`` by ID for the whole run once; read each image with ``plan.read``.

    Resolving costs a pass over the run's manifest, so a batch resolves once and reads many
    images (:func:`segmentation_input` resolves on every call).

    Raises
    ------
    SegmentationError
        For no channel, or a channel twice.
    RunInputsError
        The resolver's refusal, with its code and message unchanged (``A_SCOPE_INCOMPLETE``
        for a channel some images lack, ``A_RGB_NOT_SUPPORTED``, ...).
    """
    ids = tuple(channel_ids)
    if not ids or len(set(ids)) != len(ids):
        raise SegmentationError("Name at least one channel ID, each once.")
    selections = inputs.resolve_request(Request(ids)).require()
    return SegmentationPlan(inputs, ids, {s.relative_path: s for s in selections})


def segmentation_input(
    inputs: RunInputs, channel_ids: tuple[str, ...] | list[str], fov: Fov, z: int = 0, t: int = 0
) -> np.ndarray:
    """Read the channels ``channel_ids`` of one image as a ``(C, Y, X)`` array of stored values.

    The channels are resolved by ID for the whole run (``Request(channel_ids)``), then each is
    read at the C index **this image** stores it at (``FovSelection.index_of``), so a channel
    that sits at another position in other repeats is still the same stain. The result is in
    the order of ``channel_ids``, with the stored pixel type: nothing is scaled or converted.
    It resolves on every call: a batch calls :func:`resolve_segmentation` once and reads each
    image with ``plan.read``.

    Parameters
    ----------
    inputs
        The opened run.
    channel_ids
        Canonical channel IDs, at least one, each once.
    fov
        The image (one of ``inputs.fovs()``).
    z, t
        The plane; 0 for the only plane of a 2D image (``t``: the time point of a time-lapse).

    Raises
    ------
    SegmentationError
        For no channel, a channel twice, or an image with more than one Z plane.
    RunInputsError
        The resolver's refusal, with its code and message unchanged (``A_SCOPE_INCOMPLETE``
        for a channel some images lack, ``A_RGB_NOT_SUPPORTED``, ...).
    """
    _check_no_z(fov)
    return resolve_segmentation(inputs, channel_ids).read(fov, z=z, t=t)


def mask_path(masks_root: str | os.PathLike, mask_type: str, fov: Fov) -> Path:
    """Return where the mask of ``mask_type`` for ``fov`` is: the layout of contract §15.

    ``<masks>/<type>/<the image's folders>/<position ID>.tif``: the image's folders as they
    are in the experiment, and its name without its extensions (``a.ome.tif`` -> ``a.tif``).

    Raises
    ------
    SegmentationError
        For a mask type that is not one folder name.
    """
    check_mask_type(mask_type)
    return _folder(masks_root, mask_type, fov) / f"{fov.key[3]}.tif"


def write_mask(
    masks_root: str | os.PathLike,
    mask_type: str,
    fov: Fov,
    labels: np.ndarray,
    inputs: RunInputs,
    *,
    overwrite: bool = False,
    on_published: Callable[[Path], None] | None = None,
) -> Path:
    """Write ``labels`` as the mask of ``mask_type`` for ``fov``, as preprocessing expects it.

    The labels must be 2D with the image's Y and X (header only; no pixel is read), of an
    integer or boolean type, with values from 0 to 2,147,483,647. They are written as a
    zlib-compressed ``int32`` TIFF with the axes named ``YX``, to a temporary file and then
    moved into place, so a reader never sees half a mask. For a time-lapse (``fov.t_count``
    above 1) ``labels`` is one such plane per time point, in order: a ``(T, Y, X)`` array or
    any iterable of planes, read one plane at a time while the temporary file is written
    (:func:`.segmentation_mask_stack.stage_stack`: one page per time point, axes ``TYX``); that
    file is finished before the write lock is taken, so a long time-lapse never holds it.
    Nothing is converted other than the integer width and nothing is filled. One writer at a
    time works on a mask type: its write lock is held from the check for another mask of the
    image to the published file, in both modes, so an overwriting writer and a default one can
    never replace each other's mask.

    Parameters
    ----------
    masks_root
        The masks folder, outside the experiment and the output folder; created if missing.
    mask_type
        The mask type, one folder name.
    fov
        The image the mask belongs to.
    labels
        The label image, 0 for the background.
    inputs
        The opened run (the image's size, and the experiment and output folders).
    overwrite
        Replace a mask that is already there. Without it an existing mask is refused.
    on_published
        Called with the published mask's path right after it is published, while the type's
        write lock is still held (so the file cannot be replaced meanwhile: hash or stamp it
        here, and write its provenance). Not called when the write is refused. If it raises
        (any exception, ``KeyboardInterrupt`` too), the write is rolled back under the lock:
        an overwritten mask is restored byte for byte from a hidden copy kept beside it
        (``.<name>.previous.<random>``, removed once the callback returns), a new mask is
        removed; then the error propagates. The rollback happens on EVERY exception, even if the
        callback had already durably committed its provenance: a callback that commits must
        reconcile its own post-commit failures (and not raise) before returning or raising.
        The provenance record is written atomically (replaced) but not fsynced, so a power
        loss can lose it: this is not a durability guarantee.

    Returns
    -------
    Path
        The file written.

    Raises
    ------
    SegmentationError
        For labels that are not 2D (one per time point of a time-lapse), not the image's size,
        floating point or complex, negative or too large; an image with more than one Z
        plane; a mask that exists
        without ``overwrite`` (or another TIFF of the same name); a masks folder inside the
        experiment or the output folder; a mask type that differs only in case from an entry of
        the masks folder (#459); or another writer holding the type's write lock
        (``<masks>/<type>/.segmentation_write.lock``), which is refused at once (a finished
        time-lapse stack first waits up to :data:`STAGED_LOCK_WAIT` seconds) and names the
        holder; or a rollback that could not restore or remove the mask (naming the files).
    """
    target = mask_path(masks_root, mask_type, fov)
    check_masks_folder(inputs, masks_root)
    _check_no_z(fov)
    shape = inputs.plane_shape(fov)
    data = None if fov.t_count > 1 else checked_labels(labels, shape, fov.relative_path)
    type_folder = Path(masks_root) / mask_type
    _refuse_twins(inputs, masks_root, mask_type, fov, target, overwrite)  # nothing made if refused
    check_mask_type_folder(masks_root, mask_type)  # cells/ beside Cells: nothing made (#459)
    staged = None  # a time-lapse: built plane by plane, outside the lock (#744)
    if data is None:
        staged = stage_stack(target, labels, fov.t_count, shape, fov.relative_path)
    try:
        with hold_lock(
            type_folder / WRITE_LOCK_FILENAME,
            f"The {mask_type} masks in {masks_root}",
            0.0 if staged is None else STAGED_LOCK_WAIT,  # a finished stack waits (#759)
        ):
            # one writer per type for the twin check, the claim and the publish, in both modes
            _refuse_twins(inputs, masks_root, mask_type, fov, target, overwrite)
            target.parent.mkdir(parents=True, exist_ok=True)
            what = f"The {mask_type} mask of {fov.relative_path}"
            backup = _keep_backup(target) if overwrite and target.is_file() else None
            if staged is None:
                _write_and_publish(data, target, overwrite, what, backup)  # rolls back on failure
            else:
                _publish_staged(staged, target, overwrite, what, backup)  # rolls back on failure
            if on_published is not None:
                try:
                    on_published(target)  # still under the lock
                except BaseException:
                    _roll_back(target, backup)  # still under the lock; loud if it cannot
                    raise
            _drop_backup(backup, target)
    finally:
        if staged is not None:  # published (moved away), or refused: never left behind
            staged.unlink(missing_ok=True)
    return target


def _write_and_publish(
    data: np.ndarray, target: Path, overwrite: bool, what: str, backup: Path | None
) -> None:
    """Write ``data`` to a temporary file beside ``target``, then publish it there.

    A write that fails drops the backup (the earlier mask never left); the publish is
    :func:`_publish_staged`.
    """
    handle, temporary = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    os.close(handle)
    try:
        tifffile.imwrite(
            temporary, data, photometric="minisblack", compression="zlib", metadata={"axes": "YX"}
        )
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        _drop_backup(backup, target)
        raise
    _publish_staged(Path(temporary), target, overwrite, what, backup)


def _publish_staged(
    temporary: Path, target: Path, overwrite: bool, what: str, backup: Path | None
) -> None:
    """Publish the finished ``temporary`` file at ``target`` (:func:`_publish`).

    On any failure (``KeyboardInterrupt`` too) whether the publish happened is read from the
    file system, not from whether the call returned: if ``target`` is now the temporary file
    (same inode) the earlier mask is restored (or the new one removed); otherwise the backup
    is dropped, the earlier mask never left. The backup is kept until that is decided.
    """
    inode = None
    try:
        give_output_mode(temporary, target)
        inode = os.stat(temporary).st_ino
        _publish(temporary, target, overwrite, what)
    except BaseException:
        temporary.unlink(missing_ok=True)
        if inode is not None and _is_inode(target, inode):
            _roll_back(target, backup)  # published, then interrupted before returning
        else:
            _drop_backup(backup, target)  # nothing was replaced: the earlier mask is at the target
        raise


def _is_inode(path: Path, inode: int) -> bool:
    """Whether ``path`` exists and is the file with this inode."""
    try:
        return path.stat().st_ino == inode
    except OSError:
        return False


def stray_backups(masks_root: str | os.PathLike, mask_type: str) -> tuple[Path, ...]:
    """Return the hidden ``.<name>.previous.<random>`` copies left in the type's folder.

    A process killed while overwriting a mask leaves its copy of the earlier mask. They are
    only reported, never deleted: the person decides (the earlier mask may be only there).
    """
    check_mask_type(mask_type)
    folder = Path(masks_root, mask_type)
    return tuple(sorted(folder.rglob(".*.previous.*"))) if folder.is_dir() else ()


def stray_temporaries(masks_root: str | os.PathLike, mask_type: str) -> tuple[Path, ...]:
    """Return the hidden ``.<name>.tif.<random>.tmp`` files left in the type's folder (#760).

    A process killed while a mask was being written (a time-lapse is staged plane by plane, for
    up to an hour) leaves its unfinished file; the masks step skips dot-files and the image is
    segmented again, but the file stays. They are only reported, never deleted: a writer that
    is still running has one too.
    """
    check_mask_type(mask_type)
    folder = Path(masks_root, mask_type)
    if not folder.is_dir():
        return ()
    return tuple(sorted(p for p in folder.rglob(".*.tmp") if _TEMPORARY.fullmatch(p.name)))


def file_size(path: Path) -> str:
    """Return the size of a left-over file for a message (``"2.0 KiB"``), or ``"gone"``.

    A file listed by :func:`stray_temporaries` may be finished and moved by its writer meanwhile.
    """
    try:
        return format_bytes(path.stat().st_size)
    except OSError:
        return "gone"


def _keep_backup(target: Path) -> Path:
    """Copy the mask at ``target`` to a hidden file beside it and return the copy's path.

    A copy, not a move, so the earlier mask stays at its name until the new one replaces it in
    one move (a process killed meanwhile leaves the earlier mask and a stray dot-file, which
    the masks step skips). ``.<name>.previous.<random>``, the temporary-name pattern.
    """
    handle, backup = tempfile.mkstemp(prefix=f".{target.name}.previous.", dir=target.parent)
    os.close(handle)
    try:
        shutil.copyfile(target, backup)
        give_output_mode(backup, target)  # restored with the earlier mask's mode
    except BaseException:
        Path(backup).unlink(missing_ok=True)
        raise
    return Path(backup)


def _drop_backup(backup: Path | None, target: Path) -> None:
    """Remove the hidden copy of the earlier mask once ``target`` holds a mask to keep."""
    if backup is None:
        return
    try:
        backup.unlink(missing_ok=True)
    except OSError as error:
        raise SegmentationError(
            f"{target} is in place, but the copy of the earlier mask, {backup}, could not be "
            f"removed ({error}); delete it by hand."
        ) from error


def _roll_back(target: Path, backup: Path | None) -> None:
    """Undo a publish whose caller failed: put ``backup`` back at ``target``, or remove it.

    Called under the type's write lock. A failure is raised as a SegmentationError naming the
    files, never ignored; the backup is then kept.
    """
    try:
        if backup is None:
            target.unlink(missing_ok=True)
        else:
            os.replace(backup, target)
    except OSError as error:
        if backup is None:
            raise SegmentationError(
                f"The new mask {target} could not be removed after its caller failed ({error}); "
                "delete it by hand: it has no provenance."
            ) from error
        raise SegmentationError(
            f"The earlier mask could not be restored from {backup} to {target} after the "
            f"caller failed ({error}); {target} holds the new mask, which has no provenance. "
            f"Move {backup} to {target} by hand."
        ) from error
    return target


def _refuse_twins(
    inputs: RunInputs,
    masks_root: str | os.PathLike,
    mask_type: str,
    fov: Fov,
    target: Path,
    overwrite: bool,
) -> None:
    """Refuse a mask of ``fov`` and ``mask_type`` that the run pairs, unless it is ``target``.

    Checked once before the write lock (a refusal then creates nothing, not even the lock's
    folder) and again under the lock (another writer may have published meanwhile).
    """
    wanted = target.relative_to(masks_root).as_posix()
    twins = sorted(
        m.path for m in _paired(inputs, masks_root, mask_type) if m.image == fov.relative_path
    )
    if twins and (not overwrite or twins != [wanted]):
        raise SegmentationError(
            f"The {mask_type} mask of {fov.relative_path} already exists "
            f"({', '.join(twins)} in {masks_root}). Use overwrite=True to replace {wanted}; "
            "a mask of this image and type in another place or case, or in the other layout, "
            "must be moved away first (the next run would refuse both as duplicate_mask)."
        )


def _publish(temporary: Path, target: Path, overwrite: bool, what: str) -> None:
    """Move the finished ``temporary`` file to ``target``; never over a file unless asked.

    Without ``overwrite`` the name is first **claimed** with an exclusive create
    (``O_CREAT | O_EXCL``, one step that fails if anything is there, a link included), then
    the finished file is moved over our own empty placeholder. Two writers cannot both claim
    the name, so neither replaces the other's mask, and this needs no hard links (a Google
    Drive mount has none). A reader never sees half a mask: the real file arrives in one
    move. For that instant the name holds an empty file; if the move fails the placeholder is
    removed again (only while it is still empty, so another writer's file is never touched).
    A process killed between the claim and the move leaves the empty file, which the next
    write refuses as an existing mask: delete it, then write again.
    """
    if overwrite:
        os.replace(temporary, target)
        return
    try:
        claimed = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
    except FileExistsError:
        raise SegmentationError(
            f"{what} appeared at {target} while it was being written; nothing was replaced. "
            "Use overwrite=True to replace it."
        ) from None
    try:
        os.close(claimed)
        os.replace(temporary, target)
    except BaseException:
        try:
            if target.stat().st_size == 0:  # still our placeholder, not another writer's mask
                target.unlink()
        except OSError:
            pass
        raise


def _paired(inputs: RunInputs, masks_root: str | os.PathLike, mask_type: str) -> list[MaskFile]:
    """Return the masks of ``mask_type`` that preprocessing's pairing finds, of any source.

    Built from the discovery the run uses: the TIFF masks of the masks folder
    (:func:`.masks.files._folder_masks`) and the label images of the OME-Zarr images
    (:func:`.masks.files._label_masks`), then the run's own checks on them
    (:func:`.masks.files._name_issues`, :func:`.masks.files._description_name_issues`,
    :func:`.masks.files._duplicate_issues`), so the rules are the run's and exist once. Refused
    here as the run refuses them: an ambiguous mask (any error of the pairing), and a link
    leaving the folder or a mount point in it, which the run follows with a warning (PP2) but
    which a mask written here could leave the folder through, a label group that cannot be
    read, any discovered mask type that cannot be a
    ``source_type`` (``R_MASK_TYPE_NAME_INVALID``, a decomposed name), the type spelled in two
    ways (``mask_names_differ_in_case``, ``mask_type`` itself counted) and an image with two
    masks of one type (``duplicate_mask``), whichever the two sources.

    Raises
    ------
    SegmentationError
        For any of those, naming the files.
    """
    discovery = discover_experiment(inputs.experiment_root, inputs.output_folder)
    paths = {entry.relative_path for entry in inputs.files}
    found: list[MaskFile] = []
    issues = []
    folder = Path(masks_root)
    if folder.is_dir():
        found, issues = _folder_masks(folder.resolve(), discovery, paths)
    zarr_images = {
        path: TiffMetadata(relative_path=path, readable=True, kind=OME_ZARR)
        for path in paths
        if is_zarr_name(path.rsplit("/", 1)[-1])
    }
    labels, unreadable = _label_masks(discovery.root, zarr_images)
    found = [*found, *labels]
    if unreadable:
        raise SegmentationError(
            f"The label images of {', '.join(sorted(unreadable))} cannot be read; the run "
            "reports them as unreadable_mask. Repair or remove them first."
        )
    asked = MaskFile("", mask_type, mask_type, FOLDER)  # the spelling being asked for counts too
    issues = [
        *issues,
        *_name_issues([*found, asked]),
        *_description_name_issues(found),
        *_duplicate_issues(found),
    ]
    # A link leaving the masks folder, or a mount point in it, is followed by the run with a
    # warning (PP2); masks are written here, so it is refused, as the conversion helpers do.
    refusing = [issue for issue in issues if issue.is_error or issue.code in FOLLOWED_CODES]
    if refusing:
        first = refusing[0]
        named = f" ({', '.join(first.paths)})" if first.paths else ""
        raise SegmentationError(f"{first.message}{named} {first.action} ({first.code})")
    return [m for m in found if m.mask_type == mask_type]


def _check_no_z(fov: Fov) -> None:
    """Refuse an image with several Z planes (#438); a time-lapse is segmented plane by plane."""
    if fov.z_count > 1:
        raise SegmentationError(
            f"{fov.relative_path} has {fov.z_count} Z planes. Segmentation here does not "
            "support Z stacks yet (time-lapses are supported: each time point is segmented on "
            "its own). Leave this image out, or segment it with another tool and register "
            "its masks."
        )


def check_masks_folder(inputs: RunInputs, masks_root: str | os.PathLike) -> None:
    """Refuse a masks folder inside the experiment or the output folder (or holding them)."""
    issues = masks_folder_issues(masks_root, inputs.experiment_root, inputs.output_folder)
    if not issues and relative_inside(Path(masks_root).resolve(), inputs.output_folder):
        raise SegmentationError(
            f"The masks folder {masks_root} is inside the output folder of the run. Choose a "
            "masks folder next to the experiment and output folders."
        )
    if issues:
        issue = issues[0]
        raise SegmentationError(f"{issue.message} {issue.action} ({issue.code})")


def _folder(masks_root: str | os.PathLike, mask_type: str, fov: Fov) -> Path:
    """Return the folder of ``fov``'s mask: the type's folder plus the image's own folders."""
    return Path(masks_root, mask_type, *Path(fov.relative_path).parent.parts)
