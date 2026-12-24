"""What the H&E tissue rule saw and left out, as pictures (Spec ADR 0015 I1; contract §15.3).

Three pictures an image beside the input and the mask of :mod:`.he_tissue_inspection`:

- ``stain_hematoxylin`` and ``stain_eosin``: ``H`` and ``E``, the single-stain signals after the
  plane is set to its glass, in grey, for information: the rule does not use the stains.
  ``colour_scale`` is ``"display_only"``.
- ``excluded``: the empty space the mask leaves out, after its clean-up, over the green channel,
  where both stains show. It is exactly the pixels the mask holds as 0.

Both routes add what they computed to the same :class:`.inspection_reduce.BlockSums`, the
whole-plane route at once and the tiled route window by window, and give the same bytes.
"""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np

from .he_tissue_rule import TissueComponents
from .inspection_inventory import REGION, TRANSFORM
from .inspection_key import Key, KeyedThumbnail, keyed_grid, render_named_regions, render_signal
from .inspection_reduce import BlockSums, Bounds, Reduced
from .inspection_render import DISPLAY_ONLY, MEASURED

HEMATOXYLIN, EOSIN, EXCLUDED = "stain_hematoxylin", "stain_eosin", "excluded"
SHOWN = {
    HEMATOXYLIN: {"kind": TRANSFORM},
    EOSIN: {"kind": TRANSFORM},
    EXCLUDED: {"kind": REGION},
}
"""The pictures of this module, in the shared inventory grammar (contract §24)."""
GREEN = 1
"""The input channel under the excluded regions: both stains absorb green light."""
EMPTY_SPACE = 3
"""The colour of the empty space in ``OVERLAY_PALETTE``: yellow, which shows on dark tissue."""
Sums = dict[str, BlockSums]


def shown_sums(shape: tuple[int, int]) -> Sums:
    """Return the empty sums of one plane: the green channel, both stains, the background."""
    grid = keyed_grid(shape)
    return {name: BlockSums(grid) for name in ("green", "H", "E", "background")}


def add_stains(sums: Sums, bounds: Bounds, E: np.ndarray, H: np.ndarray) -> None:
    """Add one window of the stain signals the rule was computed from."""
    sums["E"].add(bounds, E)
    sums["H"].add(bounds, H)


def plane_shown(
    pixels: np.ndarray, E: np.ndarray, H: np.ndarray, components: TissueComponents
) -> Sums:
    """Return the sums of a plane held whole (the whole-plane route)."""
    sums = shown_sums(E.shape)
    plane = (0, E.shape[0], 0, E.shape[1])
    sums["green"].add(plane, pixels[GREEN])
    add_stains(sums, plane, E, H)
    sums["background"].add(plane, components.background)
    return sums


def _stain(reduced: Reduced, title: str) -> KeyedThumbnail:
    """Return a stain map, for information: no limit is marked on its scale."""
    words = (
        "For information: this rule does not use the stains,",
        "it leaves out empty space only.",
        "Brighter = more stain. Scale set for this image.",
    )
    key = Key(title, words)
    return render_signal(reduced, DISPLAY_ONLY, key, math.inf, off_scale=key)


def _excluded(sums: Sums) -> KeyedThumbnail:
    """Return the picture of the empty space the mask leaves out."""
    words = Key(
        "What the mask leaves out",
        (
            "Outlined: mostly left out, so not analysed.",
            "Paler tint, no outline: at least partly left out.",
            "Green channel. Small gaps kept, specks left out.",
        ),
    )
    regions = [("Empty space", EMPTY_SPACE, sums.pop("background").reduced())]
    return render_named_regions(sums.pop("green").reduced(), regions, MEASURED, (0.0, 255.0), words)


def shown_pictures(sums: Sums) -> dict[str, Callable[[], KeyedThumbnail]]:
    """Return each picture of :data:`SHOWN` as a call that draws it once, from complete sums.

    Each call takes the sums it draws out of ``sums``, so that their memory is freed.
    """
    return {
        HEMATOXYLIN: lambda: _stain(
            sums.pop("H").reduced(), "Hematoxylin signal (blue-purple stain)"
        ),
        EOSIN: lambda: _stain(sums.pop("E").reduced(), "Eosin signal (pink stain)"),
        EXCLUDED: lambda: _excluded(sums),
    }
