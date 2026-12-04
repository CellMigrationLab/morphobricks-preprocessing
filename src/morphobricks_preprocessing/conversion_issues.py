"""The messages of :mod:`.conversion`: why a conversion was refused or failed (contract §17).

Each function builds one error, in plain language, naming the paths and an action. Nothing
here reads or writes anything.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from .conversion_record import RECORD_FILENAME
from .validation import ValidationIssue, agree, error, plural

if TYPE_CHECKING:
    from .conversion_record import ConversionRecordError
    from .lock_file import LockHolder
    from .run.lock import OutputLockedError


def overlap_issue(root: Path, dest: Path) -> ValidationIssue:
    """Refuse a copy tree that is the experiment folder, inside it, or holds it."""
    return error(
        "copy_folder_overlaps_experiment",
        "The folder for the named-axis copies is the experiment folder, inside it, or "
        "holds it. The copies must be kept apart from the originals, which are never "
        "changed.",
        [dest.as_posix()],
        "Choose a new folder outside the experiment, for example "
        f"{root.with_name(root.name + '_named_axes')}.",
    )


def masks_overlap_issue(dest: Path) -> ValidationIssue:
    """Refuse a copy tree inside the masks folder (read as masks there) or holding it."""
    return error(
        "copy_folder_overlaps_masks",
        "The folder for the named-axis copies is the masks folder, inside it, or holds it. "
        "Copies inside the masks folder would be read as masks.",
        [dest.as_posix()],
        "Choose a new folder outside the masks folder, next to the experiment folder.",
    )


def not_a_folder_issue(dest: Path) -> ValidationIssue:
    """Refuse a path for the copies that is a file."""
    return error(
        "copy_folder_not_a_folder",
        "The path given for the named-axis copies is a file, not a folder.",
        [dest.as_posix()],
        "Choose a new folder for the copies.",
    )


def links_issue(paths: list[str]) -> ValidationIssue:
    """Refuse a copy tree holding links or mount points, which writes would go through."""
    return error(
        "copy_folder_has_links",
        "The folder for the named-axis copies holds "
        f"{plural(len(paths), 'link or mount point', 'links or mount points')} (links shown "
        "as link -> target), through which the copies would be written somewhere else, "
        "perhaps over the originals. Nothing was written.",
        paths,
        "Remove these links or mount points from the folder for the copies, or choose a new, "
        "empty folder.",
    )


def unreadable_issue(paths: list[str]) -> ValidationIssue:
    """Refuse a copy tree with folders that cannot be read, so not checked for links."""
    return error(
        "copy_folder_unreadable",
        f"{plural(len(paths), 'folder')} in the folder for the named-axis copies cannot be "
        "read, or disappeared while it was checked, so it cannot be checked for links or "
        "mount points through which the copies would be written somewhere else. Nothing was "
        "written.",
        paths,
        "Make these folders readable, or remove them, or choose a new, empty folder for the "
        "copies.",
    )


def work_folder_issue(dest: Path, name: str, all_nul: bool = False) -> ValidationIssue:
    """Refuse a copy tree whose conversion work folder ``name`` a conversion did not make (#448).

    ``all_nul``: its owner file holds only NUL bytes, possibly left by a power loss (#488).
    """
    if all_nul:
        cause = (
            "Its owner file is unreadable: it holds only NUL bytes, possibly left by a power "
            "loss while a conversion wrote it, so it cannot be proven that a conversion made "
            "this folder."
        )
    else:
        cause = (
            "So it was not made by a conversion, or was changed since, and it cannot be "
            "proven that a conversion made it."
        )
    return error(
        "conversion_work_folder_unowned",
        f"The folder for the named-axis copies holds {name}, the name of the folder a "
        "conversion writes its copies in, but not as a conversion leaves it: the owner file a "
        "conversion writes into it first is missing or not well formed, or it holds something "
        f"else than that file and the folder 'files'. {cause} Nothing was removed and "
        "nothing was written.",
        [name],
        f"Check {dest / name}, then move or remove it yourself if you no longer need what it "
        "holds, or choose a new, empty folder for the copies.",
    )


def work_folder_in_use_issue(dest: Path, name: str, holder: LockHolder) -> ValidationIssue:
    """Refuse a copy tree whose conversion work folder ``name`` a running process holds (#482).

    Only POSIX can tell, and only for a process on this computer
    (:func:`.run.lock.holder_running`): elsewhere this is never given.
    """
    return error(
        "conversion_work_folder_in_use",
        f"The folder for the named-axis copies holds {name}, the work folder of a "
        f"conversion by {holder.describe()}, which is still running on this computer, so it "
        "may still be writing there (its lock was probably removed by mistake). Nothing was "
        "removed and nothing was written.",
        [name],
        "Wait for that conversion to finish, then convert again. If that process is not a "
        f"conversion (process IDs are reused), move or remove {dest / name} yourself.",
    )


def work_folder_not_removed_issue(dest: Path, name: str, exc: OSError) -> ValidationIssue:
    """Refuse a conversion whose leftover work folder ``name`` cannot be removed (#488)."""
    return error(
        "conversion_work_folder_not_removed",
        f"The folder for the named-axis copies holds {name}, the work folder of a conversion "
        f"that was stopped, and it cannot be removed ({exc}): a file in it may be open in "
        "another program, such as an antivirus or a sync client (OneDrive, Dropbox). Part of "
        "it may have been removed. Nothing was written.",
        [name],
        "Close the programs that may use it, or wait for them to finish, then convert again "
        f"(the conversion removes it). Or remove {dest / name} yourself.",
    )


def path_too_long_issue(
    dest: Path, paths: list[str], over: dict[str, tuple[int, int]]
) -> ValidationIssue:
    """Refuse copies whose files or folders would have paths too long for Windows (#482, #488).

    ``over``: for ``"file"`` and/or ``"folder"``, the longest such path and its limit.
    """
    what = " or ".join(
        f"a {kind} whose path is longer than {limit} characters (up to {longest})"
        for kind, (longest, limit) in over.items()
    )
    return error(
        "copy_path_too_long",
        f"{plural(len(paths), 'copy', 'copies')} would have {what} while it is written in the "
        f"conversion's work folder in {dest}, and Windows cannot handle such paths without "
        "long paths enabled. Nothing was written.",
        paths,
        "Choose a folder for the copies with a shorter path (for example near the top of the "
        "drive), or shorten the names of these images or of their folders, or ask your "
        "administrator to enable Windows' long paths (LongPathsEnabled).",
    )


def names_collide_issue(paths: list[str]) -> ValidationIssue:
    """Refuse OME-Zarr copies of images that differ only by their extension."""
    return error(
        "copy_names_collide",
        "Images of one folder differ only by their extension, so their OME-Zarr copies would "
        "have the same name. Nothing was written.",
        paths,
        "Rename one of them (its position ID changes), or exclude it.",
    )


def space_issue(dest: Path, needed: int, free: int) -> ValidationIssue:
    """Refuse a conversion that would not fit on the drive of the copy tree."""
    return error(
        "not_enough_space",
        f"The copies need about {needed / 2**30:.1f} GiB, but the drive holding {dest} has "
        f"{free / 2**30:.1f} GiB free. Nothing was written.",
        [dest.as_posix()],
        "Free some space, or choose a folder on a drive with more space.",
    )


def pixel_type_issue(paths: list[str], dtype: str) -> ValidationIssue:
    """Refuse to convert images of a pixel type that OME-TIFF cannot hold."""
    return error(
        "cannot_convert_pixel_type",
        f"{plural(len(paths), 'image')} with axis problems have the pixel type {dtype}, which "
        "OME-TIFF cannot hold, and pixel values are never changed to fit. Nothing was "
        "written.",
        paths,
        "Save these images again with their axes named in their metadata (for example as "
        "OME-TIFF in a 32-bit type, if their values fit), or correct the roles.",
    )


def header_changed_issue(paths: list[str]) -> ValidationIssue:
    """Refuse images that changed while their headers were read (issue #96)."""
    return error(
        "source_changed_during_check",
        f"{plural(len(paths), 'image')} changed while {agree(paths, 'its', 'their')} "
        "header was read, so the header may not describe the file that would be copied. "
        "Nothing was written.",
        paths,
        "Wait until nothing is writing into the experiment folder, then convert again.",
    )


def not_empty_issue(dest: Path, paths: list[str], interrupted: str = "") -> ValidationIssue:
    """Refuse a folder that holds files and no conversion record.

    ``interrupted``: the name of the work folder of a conversion that is gone, also in the
    folder, so these files may be copies it moved into place before it was killed (#482).
    """
    if interrupted:
        return error(
            "copy_folder_not_empty",
            f"The folder for the named-axis copies already holds {plural(len(paths), 'file')} "
            "and no conversion record. It also holds the work folder of a conversion that was "
            f"stopped ({interrupted}), so these files may be copies that conversion had moved "
            "into place when it was interrupted; without a record they cannot be checked, so "
            "they are not reused. Nothing was overwritten or removed.",
            paths,
            "If you did not put these files there, remove them (only these: the next "
            "conversion removes the work folder), then convert again. Otherwise choose a new "
            f"or empty folder for the copies, or empty {dest} first.",
        )
    return error(
        "copy_folder_not_empty",
        f"The folder for the named-axis copies already holds {plural(len(paths), 'file')} "
        "and no conversion record, so it is not a copy tree this conversion can complete. "
        "Nothing was overwritten.",
        paths,
        f"Choose a new or empty folder for the copies, or empty {dest} first.",
    )


def differs_issue(dest: Path, paths: list[str]) -> ValidationIssue:
    """Refuse to overwrite copies that differ from the ones this conversion would write."""
    return error(
        "copy_differs",
        f"{plural(len(paths), 'image')} in {dest} differ from the copies this conversion "
        "would write: their source or roles changed, the copy was changed, or the image is no "
        "longer in the experiment. Nothing was overwritten.",
        paths,
        "Convert into a new, empty folder, or remove these copies first (with the conversion "
        f"record {RECORD_FILENAME} if you remove the whole folder's contents).",
    )


def other_experiment_issue(dest: Path, source_root: str) -> ValidationIssue:
    """Refuse a copy tree of another experiment."""
    return error(
        "copy_differs",
        f"{dest} holds named-axis copies of another experiment ({source_root}). Nothing was "
        "overwritten.",
        [RECORD_FILENAME],
        "Choose a new, empty folder for the copies of this experiment.",
    )


def record_issue(exc: ConversionRecordError, dest: Path) -> ValidationIssue:
    """Refuse a copy tree whose conversion record cannot be read."""
    return error(
        "conversion_record_unreadable",
        f"The conversion record in {dest} cannot be read ({exc}), so its copies cannot be "
        "checked. Nothing was overwritten.",
        [RECORD_FILENAME],
        "Choose a new, empty folder for the copies.",
    )


def failed_issue(path: str, exc: Exception) -> ValidationIssue:
    """Say that a copy could not be written, and that nothing was kept."""
    return error(
        "conversion_failed",
        f"{path} could not be copied ({exc}). The copies written so far in this conversion "
        "were removed; the folder is as it was.",
        [path],
        "Check that the image can be read and is not being changed, that the folder can be "
        "written, then convert again (or exclude the image).",
    )


def lock_issue(exc: OutputLockedError) -> ValidationIssue:
    """Refuse a conversion while another one writes into the same folder.

    A lock left by a conversion on this computer that is no longer running is called stale
    (cross-brick test F11), and it is kept: only the user removes it.
    """
    from .run.lock import looks_stale

    removal = (
        "give --remove-stale-lock to the command, press 'Remove the lock of a stopped run' "
        "in the notebook, or call remove_stale_lock(folder), then convert again."
    )
    if looks_stale(exc.holder):
        return error(
            "output_locked",
            f"The lock of this folder looks stale: it was left by {exc.holder.describe()}, "
            "which is no longer running (the conversion was probably stopped). The lock was "
            "not removed, so nothing was done.",
            [exc.path.as_posix()],
            f"If no conversion is going on in this folder, remove the lock: {removal}",
        )
    return error(
        "output_locked",
        f"Another conversion is writing into this folder: {exc.holder.describe()}. Nothing "
        "was done.",
        [exc.path.as_posix()],
        "Wait for it to finish. If none is going on (it was stopped or the computer "
        f"restarted), remove the lock: {removal}",
    )


def rgb_axes_issue(paths: list[str]) -> ValidationIssue:
    """Refuse axis roles that put an RGB TIFF's colour samples on another role than C."""
    return error(
        "rgb_axes_contradict_header",
        f"{plural(len(paths), 'image')} {agree(paths, 'is', 'are')} stored as RGB colour "
        "(three samples per pixel), but the axis roles given put the colour samples on "
        "another role than C, so the copies would mix colours with image rows or columns. "
        "Nothing was written.",
        paths,
        "Give the stored order of these images with the colour samples as C: an RGB TIFF "
        "stores its colours last, so --axes YXC.",
    )
