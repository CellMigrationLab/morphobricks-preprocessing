"""What the H&E tissue rule saw and left out, as pictures (Spec ADR 0015 I1; contract §15.3).

Three pictures an image beside the input and the mask of :mod:`.he_tissue_inspection`:

- ``stain_hematoxylin`` and ``stain_eosin``: ``H`` and ``E``, the single-stain signals the rule
  compares with its limits (for v2 and v3 after the plane is rescaled to its own white), in grey,
  with the rule's limit marked on the scale (none for v3, which does not use the stains).
  ``colour_scale`` is ``"display_only"``.
- ``excluded``: what the mask leaves out (v1, v2: nuclei, red blood cells and empty space; v3:
  empty space), after their clean-up (small pieces dropped, edges grown), over the green channel,
  where both stains show.
  Together they are exactly the pixels the mask holds as 0. They may overlap; the last drawn is
  on top.

Both routes add what they computed to the same :class:`.inspection_reduce.BlockSums`, the
whole-plane route at once and the tiled route window by window, and give the same bytes.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from functools import partial
from typing import Any

import numpy as np

from .he_tissue_rule import COMPONENT_NAMES, TissueComponents, component_names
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
_REGIONS = (("nuclei", "Nuclei", 1), ("red_cells", "Red blood cells", 5),
            ("background", "Empty space", 3))  # fmt: skip
# each component's name in the legend and its colour in OVERLAY_PALETTE: light blue, dark orange
# and yellow, which stay apart for colour-blind readers and over dark tissue
Sums = dict[str, BlockSums]


def shown_sums(shape: tuple[int, int]) -> Sums:
    """Return the empty sums of one plane: the green channel, both stains, each component."""
    grid = keyed_grid(shape)
    return {name: BlockSums(grid) for name in ("green", "H", "E", *COMPONENT_NAMES)}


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
    for name in COMPONENT_NAMES:
        sums[name].add(plane, getattr(components, name))
    return sums


def _limit(rule: Mapping[str, Any], name: str, quantity: str) -> float:
    """Return the value the rule's component ``name`` compares ``quantity`` with."""
    tests = next(c["pixel"] for c in rule["components"] if c["name"] == name)
    return next(float(value) for compared, _operator, value in tests if compared == quantity)


def _stain(
    reduced: Reduced, title: str, mark: float | None, words: tuple[str, ...]
) -> KeyedThumbnail:
    """Return a stain map; ``{where}`` in ``words`` says if the limit ``mark`` is on the scale.

    ``mark`` is None for a rule without a limit on this stain: nothing is marked.
    """
    more = ("Brighter = more stain. Scale set for this image.",)
    if mark is None:
        mark = math.inf  # never on the scale
    else:
        more = ("Limits are for single pixels; points are averages.", *more)
    on, off = (
        Key(title, (*(line.format(where=where) for line in words), *more))
        for where in ("orange mark", "off this scale")
    )
    return render_signal(reduced, DISPLAY_ONLY, on, mark, off_scale=off)


def _excluded(sums: Sums, names: tuple[str, ...]) -> KeyedThumbnail:
    """Return the picture of what the mask leaves out: the rule's components ``names``."""
    overlaps = ("Overlaps: empty space on top, then red blood cells.",) if len(names) > 1 else ()
    specks = (
        "Specks the rule ignores are kept."
        if len(names) > 1
        else "Small gaps kept, specks left out."
    )
    words = Key(
        "What the mask leaves out",
        (
            "Outlined: mostly left out, so not analysed.",
            "Paler tint, no outline: at least partly left out.",
            *overlaps,
            "Green channel. " + specks,
        ),
    )
    regions = []
    for name, label, colour in _REGIONS:
        if name not in names:
            continue
        region = sums.pop(name).reduced()
        none = name == "red_cells" and not region.values.any()
        regions.append((f"{label} (none)" if none else label, colour, region))
    return render_named_regions(sums.pop("green").reduced(), regions, MEASURED, (0.0, 255.0), words)


def shown_pictures(sums: Sums, rule: Mapping[str, Any]) -> dict[str, Callable[[], KeyedThumbnail]]:
    """Return each picture of :data:`SHOWN` as a call that draws it once, from complete sums.

    Each call takes the sums it draws out of ``sums``, so that their memory is freed.
    """
    names = component_names(rule)
    excluded = partial(_excluded, sums, names)
    if names == ("background",):  # v3 compares brightness only: no limit on either stain
        unused = ("For information: this rule does not use the stains,",
                  "it leaves out empty space only.")  # fmt: skip
        return {
            HEMATOXYLIN: lambda: _stain(
                sums.pop("H").reduced(), "Hematoxylin signal (blue-purple stain)", None, unused
            ),
            EOSIN: lambda: _stain(
                sums.pop("E").reduced(), "Eosin signal (pink stain)", None, unused
            ),
            EXCLUDED: excluded,
        }
    nuclei, red_cells = _limit(rule, "nuclei", "H"), _limit(rule, "red_cells", "E")
    little = _limit(rule, "red_cells", "H")
    return {
        HEMATOXYLIN: lambda: _stain(
            sums.pop("H").reduced(), "Hematoxylin signal (blue-purple stain)", nuclei,
            (f"Nuclei: {nuclei:g} or more ({{where}}).",),
        ),
        EOSIN: lambda: _stain(
            sums.pop("E").reduced(), "Eosin signal (pink stain)", red_cells,
            (f"Red blood cells: {red_cells:g} or more ({{where}}),",
             f"strongly red, little hematoxylin (under {little:g})."),
        ),
        EXCLUDED: excluded,
    }  # fmt: skip
