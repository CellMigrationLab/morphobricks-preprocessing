"""The texts :class:`.run_inputs.RunInputs` refuses a run with (moved from :mod:`.run_inputs`).

Each says what is wrong with the run and what to do; the refusals of Spec ADR 0007's
``RUN_FOLDER_*`` family are :mod:`.run_folder_errors`' instead. Nothing here reads or writes
files.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .validation import plural

if TYPE_CHECKING:
    from .zarr_input import NgffError


def _shown(paths: tuple[str, ...] | list[str]) -> str:
    """Name up to five paths, sorted."""
    return ", ".join(sorted(paths)[:5]) + (" and more" if len(paths) > 5 else "")


def _without_axes_text(paths: list[str]) -> str:
    """Say which masks the run recorded without axes, and what to do."""
    return (
        f"The run recorded {plural(len(paths), 'mask')} without axes: "
        f"{_shown(paths)}. A run before v0.4.0 wrote such a record for a mask whose header "
        "puts X before Y; masks are never transposed. Save each such mask again with its "
        "last two axes swapped (numpy.swapaxes(mask, -1, -2)), then run preprocessing again."
    )


_ZARR_MISSING = (
    "The run holds OME-Zarr images, and the zarr package is not installed, so their label "
    "images cannot be checked against the run (none is ever skipped). Install it with: "
    'pip install "morphobricks-preprocessing[zarr]"'
)


def _labels_unreadable_text(exc: NgffError) -> str:
    """Say which OME-Zarr image's labels group cannot be read, and what to do."""
    return (
        f"The run cannot be checked: {exc}. Its label images may have changed since the "
        "run; check the image's labels group, then run preprocessing again on the "
        "experiment as it is."
    )


def _no_z_text(relative_path: str, z_count: int) -> str:
    """Return the refusal of ``read_plane`` without ``z`` on a volume (Spec ADR 0010 B2)."""
    return (
        f"{relative_path} is a volume ({z_count} Z planes) and read_plane was called without z: "
        "no plane is chosen for you (never slice 0). Pass z, or request planes through "
        "RunInputs.resolve_request with Request.z_indices."
    )


def _whole_volume_text(relative_path: str, z_count: int) -> str:
    """Return the refusal of ``read_image`` on a volume without ``volume=True`` (B2)."""
    return (
        f"{relative_path} is a volume ({z_count} Z planes): read_image reads it whole only when "
        "the caller states it reads volumes (read_image(fov, volume=True)), which only a "
        "consumer that declares volume_support = 'volumes' does. Read planes with "
        "read_plane(fov, z=...) or request them with Request.z_indices."
    )
