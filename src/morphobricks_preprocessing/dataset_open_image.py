"""Save the image open in a viewer as a run folder of one image.

:func:`prepare_open_image` is the entry for programs that show images (napari, Fiji, QuPath): it
takes pixels, never a file. The image and its masks are written to a new folder and go through the
same description, run and mask check as an experiment, so every later tool opens and measures them
by the same rules.

One image says nothing about conditions or repeats, and nothing is asked about them. The image
lies in no condition or repeat folder, so each of these levels has the value ``single``, the one
every MorphoBricks tool gives a level that is not there. A description must also say that the
images of a repeat are comparable, and since when. One image has nothing to be compared with, so
that is stated here, with the day of the call, and :data:`OPEN_IMAGE_FILENAME` beside the run says
that nobody else stated it.
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
from morphobricks_normalization.dtypes import UnsupportedDtypeError, check_supported
from numpy.typing import ArrayLike

from .border_rule import checked_labels
from .channel_order import CHANNEL_NOT_IN_HEADER, CHANNEL_ORDER_DIFFERS
from .dataset_describe import FastStatements
from .dataset_field import IMAGES, MASKS, OUTPUT
from .dataset_prepare import (
    NotPrepared,
    Prepared,
    chosen_folder,
    free_folder,
    new_folder,
    prepare_run,
    warnings_of,
)
from .dataset_scan import scan_dataset
from .mask_declare import MaskDeclaration
from .open_image_files import write_open_image, write_open_mask
from .prepare_names import changed_names, image_name, kept_name, usable_ids
from .run import RunResult
from .validation import ValidationIssue, warning

OPEN_IMAGE_FILENAME = "open_image.json"
"""The record beside the run: that it holds one open image, and the names as they were given."""
OPEN_IMAGE_FORMAT = 1
OPEN_IMAGE_STATED = "one image, no condition or repeat stated"
"""What the record says of the run."""
NO_PIXEL_SIZE = "W_AXIS_UNCALIBRATED"
"""The run's warning of an image without a pixel size, worded here for a viewer."""
_SAID_HERE = frozenset({NO_PIXEL_SIZE, CHANNEL_NOT_IN_HEADER, CHANNEL_ORDER_DIFFERS})
"""The run's warnings left out: the size not given is worded here, and the header holds the very
names the channels were given with, so only a name changed here can differ from them."""
_NOT_COMPARED = (
    "One image has nothing to be compared with. The run's description calls its only repeat "
    "comparable, on the day the image was prepared; nobody stated a condition or a repeat."
)
_INSTANCES, _BINARY = "instances", "binary"


@dataclass(frozen=True)
class PreparedImage:
    """One open image, saved as a run folder.

    ``output_folder`` is the run folder, to open with ``RunInputs.open`` or to give to the next
    tool; ``folder`` the new folder that holds it, with the image, the masks and ``record``
    (:data:`OPEN_IMAGE_FILENAME`). ``name`` is the image's name in the results, ``channels`` and
    ``masks`` the ID of each name given. ``warnings`` are what the person should read, each with
    a ``message`` and an ``action``.
    """

    output_folder: Path
    folder: Path
    record: Path
    name: str
    channels: Mapping[str, str]
    masks: Mapping[str, str]
    warnings: tuple[ValidationIssue, ...]
    run: RunResult


def _names(what: str, given: object) -> dict[str, object]:
    """Return ``{name: pixels}`` with trimmed names, or refuse what is not that."""
    if not isinstance(given, Mapping):
        raise TypeError(f"{what}: give a mapping {{name: pixels}}, got {type(given).__name__}")
    out = {str(name).strip(): pixels for name, pixels in given.items()}
    if "" in out or len(out) != len(given):
        raise NotPrepared(
            "names_missing",
            f"Two {what} have the same name, or one has none.",
            "Give each one a name of its own.",
        )
    return out


def _checked_planes(planes: Mapping[str, ArrayLike]) -> dict[str, np.ndarray]:
    """Return the channels as 2-D arrays of one shape and one supported pixel type, or refuse."""
    found = {name: np.asarray(pixels) for name, pixels in _names("channels", planes).items()}
    if not found:
        raise NotPrepared("no_channel", "There is no channel to measure.", "Choose an image.")
    for name, plane in found.items():
        if plane.ndim != 2 or not plane.size:
            raise NotPrepared(
                "not_a_plane",
                f"The channel {name!r} is not one flat picture: its shape is {plane.shape}.",
                "Give each channel as one 2-D picture. Colour images, films and Z-stacks cannot be "
                "prepared from a viewer: use the folder tool or the notebook for them.",
            )
        try:
            check_supported(plane.dtype)
        except UnsupportedDtypeError as error:
            raise NotPrepared(
                "pixel_type",
                f"The channel {name!r} cannot be measured. {error}",
                "Give the original image, not a mask or a processed copy.",
            ) from error
    for what, values in (
        ("sizes", {name: plane.shape for name, plane in found.items()}),
        ("pixel types", {name: plane.dtype.newbyteorder("=") for name, plane in found.items()}),
    ):
        if len(set(values.values())) > 1:
            listed = ", ".join(f"{name}: {value}" for name, value in values.items())
            raise NotPrepared(
                "channels_differ",
                f"The channels have different {what} ({listed}).",
                "Give channels of one image, as they were saved by the microscope.",
            )
    return {name: plane.astype(check_supported(plane.dtype), copy=False)
            for name, plane in found.items()}  # fmt: skip


def _checked_masks(
    masks: Mapping[str, ArrayLike] | None, shape: tuple[int, int]
) -> dict[str, np.ndarray]:
    """Return the masks as label or true/false arrays of the image's size, or refuse."""
    found = {}
    for name, pixels in _names("masks", {} if masks is None else masks).items():
        try:
            labels = checked_labels(pixels, f"The mask {name!r}")
        except ValueError as error:
            raise NotPrepared(
                "mask_not_usable",
                str(error),
                "Give a label image (0 is background, one number per object), or true and false "
                "for an area.",
            ) from error
        if labels.shape != shape:
            raise NotPrepared(
                "mask_size",
                f"The mask {name!r} is {labels.shape[1]} x {labels.shape[0]} pixels, and the image "
                f"{shape[1]} x {shape[0]}.",
                "Choose the mask that was made from this image, at full size.",
            )
        found[name] = labels
    return found


def _checked_size(pixel_size: float | None) -> float | None:
    """Return the pixel size as a number of micrometres, None when not known, or refuse."""
    if pixel_size is None:
        return None
    try:
        size = float(pixel_size)
    except (TypeError, ValueError):
        size = math.nan
    if isinstance(pixel_size, bool) or not (math.isfinite(size) and size > 0):
        raise NotPrepared(
            "pixel_size",
            f"The pixel size {pixel_size!r} is not a length.",
            "Give the side of one pixel in micrometres, for example 0.325.",
        )
    return size


def _write_record(
    folder: Path,
    given: str,
    pixel_size: float | None,
    ids: tuple[Mapping[str, str], Mapping[str, str]],
    kinds: Mapping[str, str],
) -> Path:
    """Write what the run is and the names as given, once everything else is there."""
    channels, masks = ids
    content = {
        "record": "morphobricks-preprocessing open image",
        "format": OPEN_IMAGE_FORMAT,
        "stated": OPEN_IMAGE_STATED,
        "comparable_because": _NOT_COMPARED,
        "name_given": given,
        "pixel_size_um": pixel_size,
        "channels": {channels[name]: {"name_given": name} for name in channels},
        "masks": {
            masks[name]: {"name_given": name, "representation": kinds[name]} for name in masks
        },
    }
    path = folder / OPEN_IMAGE_FILENAME
    text = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _warnings(
    names: Iterable[ValidationIssue], pixel_size: float | None, run: Iterable[ValidationIssue]
) -> tuple[ValidationIssue, ...]:
    """Return the names changed, a missing pixel size, and what the run warned about."""
    found = [*names, *(issue for issue in run if issue.code not in _SAID_HERE)]
    if pixel_size is None:
        found.append(
            warning(
                NO_PIXEL_SIZE,
                "The pixel size is not known: lengths and areas can only be given in pixels.",
                (),
                "If you know it, give it in micrometres and prepare the image again.",
            )
        )
    return warnings_of(found)


def _run(folder: Path, statements: FastStatements, kinds: Mapping[str, str]) -> Prepared:
    """Make the run of the one image written in ``folder``."""
    declared = [MaskDeclaration(mask, kind, mask) for mask, kind in kinds.items()]
    scan = scan_dataset(folder / IMAGES, folder / OUTPUT)
    # Nobody opens the report page of one image, and it takes longer than all the rest.
    return prepare_run(scan, statements, folder / MASKS, declared, page=False)


def prepare_open_image(
    planes: Mapping[str, ArrayLike],
    masks: Mapping[str, ArrayLike] | None,
    pixel_size: float | None,
    name: str,
    output: str | os.PathLike,
) -> PreparedImage:
    """Save the image open in a viewer, with its masks, as a run folder of one image.

    Nothing is asked about conditions or repeats. The folder says that none was stated
    (:data:`OPEN_IMAGE_FILENAME`).

    Parameters
    ----------
    planes
        ``{channel name: pixels}``, in the image's order: one 2-D array per channel, all of one size
        and pixel type, unchanged since the microscope. Colour images, films and Z-stacks are
        refused.
    masks
        ``{mask name: pixels}``, each of the image's size, or None. An array of whole numbers is a
        label image: 0 is background and each other number is one object. An array of true and
        false is an area in which to measure, and holds no objects.
    pixel_size
        The side of a pixel in micrometres. None when it is not known: the image is prepared, and a
        warning says that sizes will be in pixels.
    name
        The image's name, such as the layer's or the file's. Characters that a file name cannot
        have are replaced, with a warning.
    output
        The folder to save in. The result is always a new folder in it,
        ``<name>_open_image``, then ``<name>_open_image_2``: nothing is written over.

    Returns
    -------
    PreparedImage

    Raises
    ------
    NotPrepared
        When the image or a mask cannot be used; ``str()`` is the sentence to show. Nothing is kept.
    TypeError
        When ``planes`` or ``masks`` is not a mapping.
    """
    parent = chosen_folder(output)
    pixels = _checked_planes(planes)
    shape = next(iter(pixels.values())).shape
    drawn = _checked_masks(masks, shape)
    size, given = _checked_size(pixel_size), str(name)
    position = image_name(given)
    channels, mask_ids = usable_ids("channels", pixels), usable_ids("masks", drawn)
    kinds = {mask: _BINARY if drawn[mask].dtype.kind == "b" else _INSTANCES for mask in drawn}
    statements = FastStatements(
        channels=tuple(channels.values()),
        image_type="channels",
        comparable=True,
        accept_ids=True,
        confirmed_on=date.today().isoformat(),
    )
    with new_folder(free_folder(parent, f"{position}_open_image")) as folder:
        write_open_image(folder / IMAGES / f"{position}.tif", pixels, size)
        for mask, labels in drawn.items():
            write_open_mask(folder / MASKS / mask_ids[mask] / f"{position}.tif", labels)
        made = _run(folder, statements, {mask_ids[mask]: kind for mask, kind in kinds.items()})
        record = _write_record(folder, given, size, (channels, mask_ids), kinds)
    names = changed_names("image", {given: position}) if not kept_name(given, position) else []
    names += [*changed_names("channel", channels), *changed_names("mask", mask_ids)]
    return PreparedImage(
        folder / OUTPUT,
        folder,
        record,
        position,
        channels,
        mask_ids,
        _warnings(names, size, made.warnings),
        made.run,
    )


__all__ = ["OPEN_IMAGE_FILENAME", "PreparedImage", "prepare_open_image"]
