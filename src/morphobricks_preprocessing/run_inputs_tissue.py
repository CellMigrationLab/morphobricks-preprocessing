"""The opt-in H&E tissue mask methods of ``RunInputs`` (Spec ADR 0005 BM15), imported lazily.

The work is in :mod:`.he_tissue_mask`, imported only when a method is called, so importing the
package, opening a run and every command that does not ask for a tissue mask never import
scikit-image, normalization's ``stain`` module or the helper's module (the ``he-mask`` extra is
optional). Nothing is computed unless the user calls a method or clicks the notebook card.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .he_tissue_mask import TissueMaskPreview, TissueMaskResult
    from .run_inputs import Fov

HE_TISSUE_V2 = "he_tissue_v2"
"""The default rule (provisional; :mod:`.he_tissue_rule`; ``he_tissue_v1`` on request)."""


class TissueMaskInputs:
    """The H&E tissue mask helper of ``RunInputs`` (mixed into it)."""

    def he_tissue_mask(
        self, fov: Fov | str, *, output_mask_id: str, rule: str = HE_TISSUE_V2
    ) -> TissueMaskResult:
        """Write one RGB position's H&E tissue mask as a new ``binary`` region mask.

        The position is resolved from this run by its image path (a ``Fov``'s other attributes
        are ignored). The rule (``he_tissue_v2`` by default) is **provisional** and fixed: it
        leaves out nuclei, red blood cells and empty space, sizes in pixels, colour maths from
        normalization. The output goes to ``<masks folder>/<output_mask_id>/...`` with its line
        of ``mask_lineage.jsonl``; declare it ``representation = "binary"``, run preprocessing
        and the masks step again, and use it as a region: in memory, never pass it as
        cell-mode labels.

        Parameters
        ----------
        fov
            The position, as a :class:`.run_inputs.Fov` or its image path.
        output_mask_id
            The new mask ID (experiment-v1 section 3.2), typed by the user.
        rule
            The rule ID: ``"he_tissue_v2"`` (the default: the white estimated from the
            plane) or ``"he_tissue_v1"`` (the white fixed at 255).

        Returns
        -------
        TissueMaskResult
            ``published`` False for an idempotent retry; ``reusable`` False when a code
            identity is unverified (the mask is written but never reused on retry).

        Raises
        ------
        ValueError
            Every refusal of :mod:`.he_tissue_mask` (nothing is written, and before any pixel is
            read where the module says so).
        ImportError
            scikit-image is missing: ``pip install "morphobricks-preprocessing[he-mask]"``.
        """
        from .he_tissue_mask import he_tissue_mask

        return he_tissue_mask(self, fov, output_mask_id=output_mask_id, rule=rule)

    def preview_he_tissue_mask(
        self, fov: Fov | str, *, rule: str = HE_TISSUE_V2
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
        """
        from .he_tissue_mask import preview

        return preview(self, fov, rule=rule)


def provisional_note(rule: str) -> str:
    """Return the note naming the tissue-mask ``rule`` actually used (review P1.14).

    Parameters
    ----------
    rule
        The rule the masks are computed with, for example ``he_tissue_v1``.

    Returns
    -------
    str
    """
    return (
        f"Tissue-mask rule: {rule} (provisional, a fixed rule, not a trained segmentation). "
        "All spatial thresholds are in pixels. Inspect the resulting masks before analysis."
    )


PROVISIONAL_NOTE = provisional_note(HE_TISSUE_V2)
"""The note of the default rule (the notebook's previews use it)."""
NOT_REUSED = "this mask will not be reused on retry"
"""Said whenever a code identity is unverified (the mask is written but never reused)."""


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
