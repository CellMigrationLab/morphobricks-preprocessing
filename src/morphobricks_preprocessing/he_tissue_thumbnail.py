"""A bounded display preview of a written H&E tissue mask (Spec ADR 0005, owner answer 5 of TM).

``RunInputs.preview_he_tissue_mask`` returns whole-plane arrays, so it is whole-plane only and
refuses a plane over the memory budget (TM10). For a whole slide, the preview is the ADR 0015
inspection thumbnail of the **written** mask, not a second computation:
:func:`tissue_mask_thumbnail` reads the mask file by row windows (never whole, ADR 0004) and
reduces it with the shared rendering code (:mod:`.inspection_render`): one grey 8-bit PNG of at
most 1024 px a side, each pixel the share of its block that is kept (black: excluded, white:
kept), colour scale ``"measured"`` with limits ``(0, 1)``. It is for display only: the numbers
of a mask are its lineage line's ``fractions``. The notebook's tissue mask card shows it after
writing an image computed by tiles; the command line shows no picture.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .he_tissue_file import check_written
from .he_tissue_tiles import OUTPUT_CACHE, OUTPUT_MAPPING
from .inspection_render import MEASURED, Thumbnail, read_reduced, render_channel
from .planes import DEFAULT_MEMORY_LIMIT
from .window_reader import WindowReader

if TYPE_CHECKING:
    from .he_tissue_mask import TissueMaskResult
    from .run_inputs import RunInputs

LIMITS = (0.0, 1.0)
"""The mask's values drawn as black and white: excluded (0) and kept (1)."""


def tissue_mask_thumbnail(
    run: RunInputs, result: TissueMaskResult, *, memory_limit: int = DEFAULT_MEMORY_LIMIT
) -> Thumbnail:
    """Return the inspection thumbnail of a tissue mask written in ``run`` (display only).

    Parameters
    ----------
    run
        The run whose masks folder holds the mask.
    result
        What ``RunInputs.he_tissue_mask`` returned for it (its path and its shape).
    memory_limit
        Largest working memory of one window read, in bytes.

    Raises
    ------
    ValueError
        When the stored file is not laid out as written (another shape, dtype or layout):
        a crop is never shown as the whole mask.
    RenderError, WindowError, OSError
        As the rendering code and the window reader (a missing or changed file included).
    """
    shape = tuple(result.record["output"]["shape"])
    path = run.masks_root / result.path
    check_written(path, shape)
    with WindowReader(
        path, OUTPUT_MAPPING, cache_bytes=OUTPUT_CACHE, memory_limit=memory_limit
    ) as reader:
        (reduced,) = read_reduced(
            lambda bounds: reader.read_window(bounds=bounds, channels=(0,))[0], shape
        )
    return render_channel(reduced, MEASURED, LIMITS)
