"""The opt-in H&E tissue mask methods of ``RunInputs`` (Spec ADR 0005 BM15), imported lazily.

The work is in :mod:`.he_tissue_mask`, imported only when a method is called, so importing the
package, opening a run and every command that does not ask for a tissue mask never import
scikit-image, normalization's ``stain`` module or the helper's module (the ``he-mask`` extra is
optional). Nothing is computed unless the user calls a method or clicks the notebook card.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from .he_tissue_rule import DEFAULT_RULE, HE_TISSUE_V2, HE_TISSUE_V3
from .planes import DEFAULT_MEMORY_LIMIT

if TYPE_CHECKING:
    from .he_tissue_mask import TissueMaskPreview, TissueMaskResult
    from .run_inputs import Fov


class TissueMaskInputs:
    """The H&E tissue mask helper of ``RunInputs`` (mixed into it)."""

    def he_tissue_mask(
        self,
        fov: Fov | str,
        *,
        output_mask_id: str,
        rule: str = DEFAULT_RULE,
        route: str = "auto",
        memory_limit: int = DEFAULT_MEMORY_LIMIT,
        workers: int = 1,
        inspection: str = "thumbnails",
    ) -> TissueMaskResult:
        """Write one RGB position's H&E tissue mask as a new ``binary`` region mask.

        The position is resolved from this run by its image path (a ``Fov``'s other attributes are
        ignored). The rule (``he_tissue_v3`` by default) is **provisional** and fixed: it leaves
        out empty space (v1 and v2 also nuclei and red blood cells), sizes in pixels, colour maths
        from normalization. The output goes to ``<masks folder>/<output_mask_id>/...`` with its
        line of ``mask_lineage.jsonl``; declare it ``representation = "binary"``, run
        preprocessing and the masks step again, and use it as a region: in memory, never pass it
        as cell-mode labels.

        Parameters
        ----------
        fov
            The position, as a :class:`.run_inputs.Fov` or its image path.
        output_mask_id
            The new mask ID (experiment-v1 section 3.2), typed by the user.
        rule
            The rule ID: ``"he_tissue_v3"`` (the default: every kind of tissue),
            ``"he_tissue_v2"`` (the tissue between the nuclei, for fibre measurements)
            or ``"he_tissue_v1"`` (v2 with the white fixed at 255).
        route
            ``"auto"`` (the default): the whole-plane route when its memory plan fits
            ``memory_limit``, else the tiled route, decided from the header before any read;
            ``"whole_plane"`` or ``"tiled"`` to ask for one. Both write the same pixels and
            the same lineage line (Spec ADR 0005 TM1); the route is recorded on the result's
            ``execution``, never in the line. Neither switches to the other after a refusal.
        memory_limit
            The working-memory budget in bytes (1 GiB by default); a route whose plan is over
            it is refused before any read.
        workers
            Threads of the tiled route (the output is the same for any number).
        inspection
            ``"thumbnails"`` (the default, Spec ADR 0015 I2), ``"none"`` or ``"full"``: the
            pictures written with the mask, in ``<output mask ID>/inspection/`` (the input as
            read and the mask over it, one per channel, the two stain maps and what the mask
            leaves out; ``"full"`` adds nothing, the mask file being the full-resolution region);
            ``"none"`` writes nothing but the mask. Outside the identity: a reused mask keeps
            the inspection it was written with.

        Returns
        -------
        TissueMaskResult
            ``published`` False for an idempotent retry; ``reusable`` False when a code
            identity is unverified (the mask is written but never reused on retry);
            ``execution`` the route and its geometry; ``inspection`` the folder of its
            pictures.

        Raises
        ------
        ValueError
            Every refusal of :mod:`.he_tissue_mask` (nothing is written, and before any pixel is
            read where the module says so).
        ImportError
            scikit-image is missing: ``pip install "morphobricks-preprocessing[he-mask]"``.
        """
        from .he_tissue_route import TileGeometry, he_tissue_mask

        return he_tissue_mask(
            self,
            fov,
            output_mask_id=output_mask_id,
            rule=rule,
            route=route,
            memory_limit=memory_limit,
            geometry=TileGeometry(workers=workers),
            inspection=inspection,
        )

    def preview_he_tissue_mask(
        self, fov: Fov | str, *, rule: str = DEFAULT_RULE, memory_limit: int = DEFAULT_MEMORY_LIMIT
    ) -> TissueMaskPreview:
        """Compute one RGB position's H&E tissue mask in memory; nothing is written.

        Returns
        -------
        TissueMaskPreview
            ``E``, ``H`` and ``od`` as normalization returns them, the components, the kept
            share and each component's share, the rule record and the code identities.

        Raises
        ------
        ValueError, ImportError
            As :meth:`he_tissue_mask`, without the masks folder and output checks.
        PlaneMemoryError
            When the whole plane's arrays need more than ``memory_limit``: a preview is
            whole-plane only (for a whole slide, write the mask and look at its picture:
            :func:`.he_tissue_thumbnail.tissue_mask_thumbnail`, shown by the notebook card).
        """
        from .he_tissue_mask import preview

        return preview(self, fov, rule=rule, memory_limit=memory_limit)


def provisional_note(rule: str) -> str:
    """Return the note naming the tissue-mask ``rule`` actually used (review P1.14).

    Parameters
    ----------
    rule
        The rule the masks are computed with, for example ``he_tissue_v3``.

    Returns
    -------
    str
    """
    kept = (
        "It aims to keep every kind of tissue and to leave out empty space (it kept 98.7 % of the "
        "tissue outlined on the cores used for development). To measure fibres between the nuclei, "
        f"use {HE_TISSUE_V2}. "
        if rule == HE_TISSUE_V3
        else "It leaves out nuclei and red blood cells too, so it does not give the tissue area. "
    )
    return (
        f"Tissue-mask rule: {rule} (provisional, a fixed rule, not a trained segmentation). "
        f"{kept}"
        "All spatial thresholds are in pixels. Inspect the resulting masks before analysis."
    )


NOT_REUSED = "this mask will not be reused on retry"
"""Said whenever a code identity is unverified (the mask is written but never reused)."""


STACK, NOT_8_BIT, NOT_THREE = "stack", "not_8_bit", "not_three_channels"
"""Why an RGB position cannot take the H&E rule (:func:`tissue_problem`)."""


def tissue_problem(fov: object) -> str | None:
    """Return why a position cannot take the H&E tissue rule, or None: the one rule.

    A Z or T stack (:data:`STACK`), a pixel type other than ``uint8`` (:data:`NOT_8_BIT`), or
    other than three channels (:data:`NOT_THREE`). The write refuses it in full words
    (:func:`.he_tissue_mask.resolved_fov`) and the notebook's card greys it out in short ones
    (:func:`unusable_reason`); both decide with this.
    """
    if fov.z_count > 1 or fov.t_count > 1:
        return STACK
    if fov.dtype != "uint8":
        return NOT_8_BIT
    return NOT_THREE if fov.c_count != 3 else None


def unusable_reason(fov: object) -> str | None:
    """Return why a position cannot take the rule, in a few words (the card's list), or None."""
    problem = tissue_problem(fov)
    if problem == STACK:
        return f"a Z or T stack ({fov.z_count} Z planes, {fov.t_count} time points)"
    if problem == NOT_8_BIT:
        return f"not 8-bit ({fov.dtype})"
    if problem == NOT_THREE:
        return f"{fov.c_count} channels, not R, G, B"
    return None


def rgb_positions(run: object) -> tuple[str, ...]:
    """Return the images of the run whose unit is declared ``rgb``, sorted (nothing is read)."""
    return tuple(fov.relative_path for fov in run.fovs() if fov.image_type == "rgb")


def tissue_next_steps(
    mask_ids: Iterable[str], masks_root: object, commands: Iterable[str] = ()
) -> str:
    """Return what to do with the tissue masks written: declare, run again, use as a region.

    ``commands`` are the command lines that declare the masks and run again (the command line's
    ``tissue-mask`` gives them); without them the steps are said in words (the notebook).
    The region is named as a brick's settings name it (``region_mask``), never as Python.
    """
    ids = sorted(set(mask_ids))
    if not ids:
        return "No mask was written."
    lines = [
        f"Masks saved in the masks folder {masks_root}.",
        "Inspect representative images with their masks overlaid (in Fiji or QuPath). Check "
        "that the retained regions are the tissue you intend to measure. If the masks are "
        "suitable, register and check them:",
    ]
    commands = list(commands)
    if commands:
        lines += [f"  {command}" for command in commands]
    else:
        lines += [f"- declare the mask {mask_id} as binary" for mask_id in ids]
        lines.append("- then run preprocessing and the masks step again to check them.")
    lines.append(
        f'- use it as a region: in the next brick\'s settings, region_mask = "{ids[0]}" (for '
        "example fiberfeatures); never as cell-mode labels."
    )
    return "\n".join(lines)
