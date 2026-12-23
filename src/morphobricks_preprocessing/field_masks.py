"""The masks of one new image, for its small run (:mod:`.dataset_field`).

The masks folder is the one the experiment's run recorded and the mask types are those its
description declares, with the representation you stated there: nothing about a mask is asked or
guessed. A mask is found where the run of the whole experiment looks for it, in either layout
(``<type>/<image's folders>/<image name>`` or ``<image's folders>/<image name>_<type>``, contract
§15), by the same rule (:class:`.masks.pairing.ImageNames`). Only the folders on the way to it are
listed, so a large masks folder costs nothing. Both files are returned when both layouts have one: the small run then refuses them as the whole
run does.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .dataset_scan import id_list
from .description import Description
from .field_files import FieldRefused
from .image_names import is_tiff_name
from .manifest import RunManifest
from .masks.pairing import ImageNames
from .run.recorded import recorded_mask_axes
from .validation import ValidationIssue


def _files(folder: Path, parts: Iterable[str]) -> Iterator[Path]:
    """Return the TIFF files directly in a folder below ``folder``, in any case; none without it."""
    folders = [folder]
    for part in parts:
        below = (path for place in folders for path in sorted(place.iterdir()) if path.is_dir())
        folders = [path for path in below if path.name.casefold() == part.casefold()]
    for place in folders:
        yield from (path for path in sorted(place.iterdir()) if is_tiff_name(path.name))


def masks_of(folder: Path, image: str, mask_type: str) -> tuple[str, ...]:
    """Return the paths, relative to the masks folder, of an image's masks of one type."""
    if not folder.is_dir():
        return ()
    place, names = PurePosixPath(image).parent.parts, ImageNames([image])
    listed = (*_files(folder, (mask_type, *place)), *_files(folder, place))
    found = [path.relative_to(folder) for path in listed]
    asked = mask_type.casefold()
    return tuple(
        path.as_posix()
        for path in found
        if any(kind.casefold() == asked for _, kind in names.matches(path))
    )


def stated_mask_axes(recorded: RunManifest, types: Iterable[str]) -> Mapping[str, str] | None:
    """Return the axes you stated for these mask types in the experiment's run, None without."""
    stated, asked = recorded_mask_axes(recorded), set(types)
    return {name: axes for name, axes in stated.items() if name in asked} or None


@dataclass(frozen=True)
class FieldMasks:
    """Where an experiment's new images have their masks: a caller can wait for them with this.

    ``folder`` is the masks folder the experiment's run recorded, ``types`` mask ID -> its type,
    the name its files have there.
    """

    folder: Path
    types: Mapping[str, str]

    def files(self, image: str) -> dict[str, tuple[str, ...]]:
        """Return mask ID -> the image's files there, relative to the folder; none if not yet."""
        return {name: masks_of(self.folder, image, kind) for name, kind in self.types.items()}

    def required(self, image: str) -> dict[str, tuple[str, ...]]:
        """Return :meth:`files`; refuse the image when one of its masks is not there."""
        found = self.files(image)
        if missing := [self.types[name] for name, files in found.items() if not files]:
            raise FieldRefused(
                "field_mask_missing",
                f"{image} has no mask {', '.join(missing)} in {self.folder} yet.",
                f"Save it as {missing[0]}/{image}, then register the image again.",
            )
        return found


def declared_masks(
    described: Description, folder: Path | None, output: Path, masks: Iterable[str]
) -> FieldMasks:
    """Return where these mask IDs are found; refuse one the experiment does not have."""
    asked = tuple(dict.fromkeys(id_list("masks", masks)))
    if unknown := [name for name in asked if name not in described.masks]:
        raise FieldRefused(
            "mask_not_described",
            f"The description of {output} declares no mask {', '.join(unknown)}.",
            "Declare the mask type, then preprocess the experiment with its masks folder.",
        )
    if asked and (folder is None or not folder.is_dir()):
        raise FieldRefused(
            "masks_folder_not_found",
            f"The run in {output} recorded no masks folder."
            if folder is None
            else f"The masks folder {folder} is not there.",
            "Preprocess the experiment with its masks folder, or connect its drive.",
        )
    return FieldMasks(folder or Path(), {name: described.masks[name].source_type for name in asked})


def check_masks(image: str, issues: Iterable[ValidationIssue], ok: bool) -> None:
    """Refuse masks the run or the mask step cannot use."""
    if not ok:
        issues = tuple(issue for issue in issues if issue.is_error)
        raise FieldRefused(
            "field_mask_not_accepted",
            f"The masks of {image} cannot be used. {' '.join(i.message for i in issues)}".strip(),
            "Read the issues; finish saving the mask, or make it again.",
            issues,
        )


__all__ = ["FieldMasks", "check_masks", "declared_masks", "masks_of", "stated_mask_axes"]
