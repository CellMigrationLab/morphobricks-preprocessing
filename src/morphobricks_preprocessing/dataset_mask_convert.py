"""Convert a declared mask of a preprocessed dataset: ``convert-mask``, for Python and the notebook.

:func:`convert_masks` runs, for every chosen image of a run, one of the run's three conversion
helpers (:meth:`.run_inputs.RunInputs.binary_to_instances`: a binary mask to instance labels;
:meth:`.run_inputs.RunInputs.classes_to_binary`: a class image to one binary mask per class;
:meth:`.run_inputs.RunInputs.tissue_to_cores`: a tissue mask to numbered cores).
Each writes into the run's masks folder with its ``mask_lineage.jsonl`` line and never
overwrites (the same call again reuses the outputs). It is the one loop of the command line's
``convert-mask`` and the notebook's conversion card.

Without ``images``, every image with a recorded file of the mask is converted. A declared mask
the run recorded no file of is refused (:data:`NO_FILES`, #481): nothing converted is not a
conversion. A mask the description does not declare reaches the helper, whose refusal says so.
It stops at the first image refused; the outputs written before it stay written.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, Unpack

from .dataset_scan import path_list
from .mask_conversion import MaskConversionResult, images_with_mask
from .masks.whole import RAISE
from .run_inputs import RunInputs

NO_FILES = "mask_files_not_recorded"
"""The refusal of a declared mask the run recorded no file of."""


class MasksNotConverted(ValueError):
    """Nothing was converted; ``code`` is stable, the message says why, ``action`` what to do."""

    def __init__(self, code: str, message: str, action: str) -> None:
        self.code, self.action = code, action
        super().__init__(message)


NOTEBOOK_LIMIT = '"Memory limit (GiB)" in step 3'
"""What the notebook calls the memory limit."""


def refusal_naming(text: str, limit: str) -> str:
    """Return a mask refusal's ``text`` with the limit under the name the user gives it by."""
    return text.replace(RAISE, f"Raise {limit}")


@dataclass(frozen=True)
class MaskConversion:
    """What :func:`convert_masks` wrote: one result per image done, and the image refused."""

    output_folder: Path
    mask_id: str
    masks_folder: Path | None
    images: tuple[str, ...]
    written: tuple[MaskConversionResult, ...] = ()
    failed: tuple[str, str] | None = None

    @property
    def complete(self) -> bool:
        """True when every chosen image was converted."""
        return self.failed is None


class CoreOptions(TypedDict, total=False):
    """The keyword :func:`convert_masks` takes with ``to_cores`` only."""

    smallest_core_mm2: float | None


def convert_masks(
    output_folder: str | os.PathLike | RunInputs,
    mask_id: str,
    *,
    to_instances: str | None = None,
    to_classes: str | None = None,
    to_cores: str | None = None,
    images: Iterable[str] | None = None,
    before_each: Callable[[MaskConversion], None] | None = None,
    memory_limit: int | None = None,
    **cores: Unpack[CoreOptions],
) -> MaskConversion:
    """Convert mask ``mask_id`` of each chosen image, by one of the three ``to_...``.

    Parameters
    ----------
    output_folder
        The preprocessing run (or the run already opened).
    mask_id
        The declared mask to convert.
    to_instances
        The new mask ID of the instance labels made from a binary mask.
    to_classes
        The prefix of the binary masks ``<prefix>_class<value>`` made from a class image.
    to_cores
        The new mask ID of the numbered cores made from a tissue mask: its separate pieces of at
        least ``smallest_core_mm2``.
    images
        Image paths relative to the experiment folder; None: every image with a file of the
        mask. An empty list is refused.
    before_each
        ``before_each(so_far)`` before each image (the command line prints each line as done).
    memory_limit
        The most memory, in bytes, the conversion of one image may hold; one that needs more is
        refused before it is read. None: no mask is refused for its size, except one that keeps
        more than 1 GiB of depth slices or time points together (:func:`.masks.read.read_mask`).
    **cores
        ``smallest_core_mm2``, only with ``to_cores``: the smallest area of a core, in mm²;
        smaller pieces get no number. Not given, or None: 0.05.

    Raises
    ------
    RunInputsError, ManifestFormatError
        When the run cannot be opened (both are ``ValueError``).
    MasksNotConverted
        :data:`NO_FILES` before anything is written.
    ValueError
        For none or several of ``to_instances``, ``to_classes`` and ``to_cores``, for
        ``smallest_core_mm2`` without ``to_cores``, or ``images=()``.
    """
    if unknown := sorted(set(cores) - set(CoreOptions.__annotations__)):
        raise TypeError(f"convert_masks() got unexpected keyword arguments {unknown}")
    if (to_instances, to_classes, to_cores).count(None) != 2:
        raise ValueError("give exactly one of to_instances, to_classes and to_cores")
    sized = {name: area for name, area in cores.items() if area is not None}
    if sized and to_cores is None:
        raise ValueError("smallest_core_mm2 needs to_cores")
    given = path_list("images", images)
    if given == ():
        raise ValueError("images: give at least one image, or None for every image with one")
    run = output_folder if isinstance(output_folder, RunInputs) else RunInputs.open(output_folder)
    chosen = given or images_with_mask(run, mask_id)
    if not chosen:
        declared = run.description().masks.get(mask_id)
        if declared is not None:
            raise MasksNotConverted(
                NO_FILES,
                f"The run recorded no {mask_id} mask file (source type "
                f"{declared.source_type}); nothing was written.",
                "Put this mask's files in the masks folder, run the masks step again, then "
                "convert.",
            )
        chosen = tuple(f.relative_path for f in run.files)  # the helper names the refusal
    base = dict(
        output_folder=Path(run.output_folder).resolve(),
        mask_id=mask_id,
        masks_folder=run.masks_root,
        images=tuple(chosen),
    )
    written: list[MaskConversionResult] = []
    limit = {"memory_limit": memory_limit}
    for image in chosen:
        if before_each is not None:
            before_each(MaskConversion(**base, written=tuple(written)))
        try:
            if to_instances is not None:
                result = run.binary_to_instances(
                    image, mask_id, output_mask_id=to_instances, **limit
                )
            elif to_cores is not None:
                result = run.tissue_to_cores(
                    image, mask_id, output_mask_id=to_cores, **sized, **limit
                )
            else:
                result = run.classes_to_binary(image, mask_id, output_prefix=to_classes, **limit)
        except ValueError as exc:  # every refusal of the helpers (RunInputsError included)
            return MaskConversion(**base, written=tuple(written), failed=(image, str(exc)))
        written.append(result)
    return MaskConversion(**base, written=tuple(written))


__all__ = [
    "NOTEBOOK_LIMIT",
    "NO_FILES",
    "MaskConversion",
    "MasksNotConverted",
    "convert_masks",
    "refusal_naming",
]
