"""Generate the H&E tissue masks of a preprocessed dataset: ``tissue-mask``, for Python.

:func:`generate_tissue_masks` runs, for every chosen RGB image of a run, the one per-image
helper of :meth:`.run_inputs_tissue.TissueMaskInputs.he_tissue_mask` (Spec ADR 0005 BM15): the
rule given (``he_tissue_v3`` by default, ``he_tissue_v2`` or ``he_tissue_v1``, all **provisional**,
fixed, no per-call threshold), one ``uint8`` binary region mask per image in the run's masks
folder, each with its line of ``mask_lineage.jsonl``; the image is never changed and
nothing is overwritten (a same call again reuses the mask). The folders are listed once for the
whole batch
(:class:`.he_tissue_reuse.BatchChecks`): a file another program adds to them meanwhile is found
after the last image (:func:`.he_tissue_reuse.lost_lines`). Every image and the rule are
checked before anything is written or created. A run with no masks folder gets one first
(``<experiment>_masks`` beside the experiment, or ``masks_folder``), recorded by running
preprocessing again with it (:func:`.tissue_masks_folder.create_masks_folder`), as the command
line does.

It stops at the first image refused; the masks written before it stay written and are listed
(:attr:`TissueMasks.complete` is False). The masks are **not** registered or validated here:
register them ``binary`` (:func:`.dataset_masks.register_masks`), run preprocessing again, then
validate them (:func:`.dataset_masks.validate_masks`). They are tissue regions, never cells.

The ``he-mask`` extra (scikit-image) is needed; this module imports none of the H&E code until
it runs, so a core install can import it.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .dataset_scan import path_list
from .he_tissue_rule import DEFAULT_RULE, RULES, component_names
from .he_tissue_tiled import AUTO, ROUTES, RouteChoice, fitted_words
from .inspection_inventory import MODES as INSPECTION_MODES
from .inspection_inventory import THUMBNAILS
from .plane_errors import PlaneReadError
from .planes import DEFAULT_MEMORY_LIMIT
from .run_inputs import RunInputs
from .run_inputs_tissue import rgb_positions
from .tissue_masks_folder import MasksFolderRefused, create_masks_folder

NO_RGB = "no_rgb_images"
"""The refusal of a run with no image declared ``rgb``."""
MASKS_FOLDER_RECORDED = "masks_folder_recorded"
"""The refusal of ``masks_folder`` for a run that already records one."""
PREREQUISITE = "tissue_mask_prerequisite"
"""The refusal of the rule, the ``he-mask`` extra or an image, before anything is written."""
MASKS_FOLDER_REFUSED = "masks_folder_refused"
"""The refusal to create and record a masks folder."""


class TissueMasksRefused(ValueError):
    """Nothing was written or created; ``code`` is stable, the message says why."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class TissueMasks:
    """What :func:`generate_tissue_masks` wrote.

    ``written`` holds one :class:`.he_tissue_mask.TissueMaskResult` per image done (its path,
    ``published`` False for a mask already there, ``fractions["kept"]`` the kept share,
    ``reusable``). ``failed`` is the image refused and why (None when every image was done);
    with every image in ``written``, the first mask found without its lineage line after the last
    image, and what to do (:func:`.he_tissue_reuse.lost_lines`).
    ``created_masks_folder`` is the masks folder created and recorded by this call, if any.
    """

    output_folder: Path
    mask_id: str
    rule: str
    masks_folder: Path | None
    written: tuple = ()
    failed: tuple[str, str] | None = None
    created_masks_folder: Path | None = None
    images: tuple[str, ...] = field(default_factory=tuple)

    @property
    def complete(self) -> bool:
        """True when every chosen image has its mask, and every mask its lineage line."""
        return self.failed is None

    @property
    def empty(self) -> tuple[str, ...]:
        """The images whose mask kept no pixel (inspect them)."""
        return tuple(r.image for r in self.written if r.fractions["kept"] == 0)

    @property
    def warnings(self) -> tuple[tuple[str, str], ...]:
        """Each ``(image, what to look at)`` before using the masks; empty when all is well."""
        return tuple((r.image, text) for r in self.written for text in r.warnings)


def check_prerequisites(run: RunInputs, images: Iterable[str], rule: str) -> str | None:
    """Return the first refusal of the rule, the ``he-mask`` extra or an image; None when met.

    Nothing is read or written: the images are checked from the run's records (declared rgb,
    8-bit, three channels, one plane), the rule and the extra by
    :func:`.he_tissue_mask.current_rule`; the H&E module is imported only here.
    """
    from .he_tissue_mask import current_rule, resolved_fov  # noqa: PLC0415

    try:
        current_rule(rule)
    except (TypeError, ValueError, ImportError) as exc:
        return f"No tissue mask written; nothing was created. {exc}"
    positions = {item.relative_path: item for item in run.fovs()}
    for image in images:
        try:
            resolved_fov(run, image, positions)
        except ValueError as exc:  # RunInputsError included
            return image_refusal(image, exc)
    return None


def image_refusal(image: str, exc: Exception) -> str:
    """Return the refusal of one image, naming the image once (a message may name it already)."""
    text = str(exc).removeprefix(f"{image}: ")
    if image in text:
        return f"No tissue mask written. {text}"
    return f"{image}: no tissue mask written. {text}"


def _opened(
    output_folder: str | os.PathLike | RunInputs,
    images: Iterable[str] | None,
    masks_folder: str | os.PathLike | None,
    rule: str,
) -> tuple[RunInputs, tuple[str, ...]]:
    """Open the run and check every input before anything is written or created."""
    run = output_folder if isinstance(output_folder, RunInputs) else RunInputs.open(output_folder)
    given = path_list("images", images)
    if given == ():  # () never stands for "every image"
        raise ValueError("images: give at least one image, or None for every RGB image")
    chosen = rgb_positions(run) if given is None else given
    if not chosen:
        raise TissueMasksRefused(
            NO_RGB,
            "No images in this preprocessing run are declared RGB; tissue masks require RGB "
            "H&E images. Nothing was written.",
        )
    if masks_folder and run.masks_root is not None:
        raise TissueMasksRefused(
            MASKS_FOLDER_RECORDED,
            f"A masks folder is created only for a run without one; this run records "
            f"{run.masks_root}, where the tissue masks go. Nothing was written.",
        )
    refused = check_prerequisites(run, chosen, rule)
    if refused is not None:  # before a masks folder is created (review of v0.10.1)
        raise TissueMasksRefused(PREREQUISITE, refused)
    return run, chosen


def generate_tissue_masks(
    output_folder: str | os.PathLike | RunInputs,
    *,
    mask_id: str,
    rule: str = DEFAULT_RULE,
    images: Iterable[str] | None = None,
    masks_folder: str | os.PathLike | None = None,
    route: str | RouteChoice = AUTO,
    progress: Callable[[int, int, str], None] | None = None,
    before_each: Callable[[TissueMasks], None] | None = None,
) -> TissueMasks:
    """Write the H&E tissue mask of each chosen RGB image of a run as region mask ``mask_id``.

    Parameters
    ----------
    output_folder
        The preprocessing run (it must open: :meth:`.run_inputs.RunInputs.open`), or the run
        already opened (the notebook's card passes its own).
    mask_id
        The new, unused mask ID (for example ``"HETissue"``); register it ``binary`` after
        inspecting the masks.
    rule
        ``"he_tissue_v3"`` (every kind of tissue: only empty space is meant to be left out),
        ``"he_tissue_v2"`` (the tissue between the nuclei, for fibre measurements:
        nuclei and red blood cells are left out too) or ``"he_tissue_v1"`` (v2 with the
        white fixed at 255); all provisional. Areas of different rules are not comparable. The
        default is the command line's and the notebook's (ADR 0014 S4: one default on every route);
        the rule used is recorded.
    images
        Image paths relative to the experiment folder; None: every image declared ``rgb``.
    masks_folder
        Only for a run without a masks folder: the new, empty folder to create and record
        (None: ``<experiment>_masks``).
    route
        ``"auto"`` (the default on every route, ADR 0014 S4): per image, the whole-plane route
        when its memory plan fits the budget, else the tiled route, decided from the header;
        ``"whole_plane"`` or ``"tiled"`` to ask for one. Both write the same mask (Spec ADR
        0005 TM1); each result's ``execution`` names the route used. A
        :class:`.he_tissue_tiled.RouteChoice` also gives the memory budget (1 GiB by default),
        the tiled route's threads (1) and the pictures written with each mask (``inspection``,
        ``"thumbnails"`` by default: :mod:`.he_tissue_inspection`), as ``tissue-mask
        --memory-limit``, ``--workers`` and ``--inspection``.
    progress
        ``progress(done, total, image)`` before each image.
    before_each
        ``before_each(so_far)`` before each image, with what is done so far (the masks folder
        created, if any, and the masks already written): the command line prints its opening
        lines before the first image and each image's line before the next one is read.

    Raises
    ------
    RunInputsError, ManifestFormatError
        When the run cannot be opened (both are ``ValueError``).
    ValueError
        For ``images=()``, never read as every image.
    TissueMasksRefused
        Before anything is written or created (no RGB image, the rule, the extra, an image the
        rule cannot take, a masks folder that cannot be created).
    """
    try:  # an unknown route, budget or worker count is refused before anything is written
        choice = route if isinstance(route, RouteChoice) else RouteChoice(route)
    except ValueError as exc:
        raise TissueMasksRefused(PREREQUISITE, f"No tissue mask written. {exc}") from None
    run, chosen = _opened(output_folder, images, masks_folder, rule)
    created = None
    if run.masks_root is None:
        try:
            made = create_masks_folder(run, masks_folder)
        except MasksFolderRefused as exc:
            raise TissueMasksRefused(
                MASKS_FOLDER_REFUSED, f"No tissue mask written. {exc}"
            ) from exc
        run, created = made.run, made.folder
    from .he_tissue_reuse import BatchChecks, lost_lines  # noqa: PLC0415 - after the extra is checked
    from .he_tissue_route import TileGeometry, write_tissue_mask  # noqa: PLC0415

    written, checks, geometry = [], BatchChecks(run), TileGeometry(workers=choice.workers)
    base = dict(output_folder=Path(run.output_folder).resolve(), mask_id=mask_id, rule=rule)
    base |= {"masks_folder": run.masks_root, "created_masks_folder": created, "images": chosen}
    for done, image in enumerate(chosen):
        if progress is not None:
            progress(done, len(chosen), image)
        if before_each is not None:
            before_each(TissueMasks(**base, written=tuple(written)))
        try:
            written.append(write_tissue_mask(run, image, mask_id, rule, choice, geometry, checks))
        # Every refusal: RunInputsError, a missing extra, and a plane that cannot be read (#469).
        except (ValueError, ImportError, PlaneReadError, OSError) as exc:
            failed = (image, image_refusal(image, exc))
            return TissueMasks(**base, written=tuple(written), failed=failed)
    if progress is not None:
        progress(len(chosen), len(chosen), "")
    return TissueMasks(**base, written=tuple(written), failed=lost_lines(run, mask_id))


def tissue_mask_picture(run: RunInputs, result: object) -> bytes:
    """Return the PNG of a written tissue mask's inspection thumbnail (display only).

    :func:`.he_tissue_thumbnail.tissue_mask_thumbnail`, imported only when called (it needs the
    ``he-mask`` extra): the mask read by windows, at most 1024 px a side, white kept.
    """
    from .he_tissue_thumbnail import tissue_mask_thumbnail

    return tissue_mask_thumbnail(run, result).png


__all__ = [
    "AUTO",
    "DEFAULT_MEMORY_LIMIT",
    "DEFAULT_RULE",
    "INSPECTION_MODES",
    "MASKS_FOLDER_RECORDED",
    "MASKS_FOLDER_REFUSED",
    "NO_RGB",
    "PREREQUISITE",
    "ROUTES",
    "RULES",
    "THUMBNAILS",
    "RouteChoice",
    "TissueMasks",
    "TissueMasksRefused",
    "check_prerequisites",
    "component_names",
    "fitted_words",
    "generate_tissue_masks",
    "image_refusal",
    "tissue_mask_picture",
]
