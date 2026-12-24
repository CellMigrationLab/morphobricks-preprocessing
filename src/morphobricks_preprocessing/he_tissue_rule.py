"""The fixed H&E tissue rules and their clean-up (Spec ADR 0005 BM15; design he-tissue-mask §1).

A rule is one immutable, canonical record (:func:`rule_record`): its input, the colour maths it
takes from normalization (named, never reimplemented here), its excluded components in order,
each with its pixel comparisons and its clean-up in order, the connectivity, the disk, how the
components combine, and its ``status``. :func:`tissue_components` computes a rule **from its
record**, so the record written to the lineage is exactly what ran.

``he_tissue_v3`` (status ``"provisional"``; the default since v0.12.0) aims to keep **every
kind of tissue**; it kept 98.7 % of the tissue outlined on the cores used for development. A
pixel is tissue when its grey (R + G + B) is more than 3.5 % darker than the bare glass of its
image: the brightness that most pixels share almost exactly (:mod:`.he_tissue_glass`). A record:
the background is ``(R+G+B)/glass(R+G+B) >= 0.965``, opened by a disk of radius 2,
without its pieces under 800 px (small gaps in tissue stay tissue; an image that is glass
everywhere stays glass), plus the pieces of the rest under 200 px (specks of dust);
``keep = not (background)``.

The two earlier rules leave out more than glass. They were written for fibre measurements and
exclude nuclei and red blood cells on purpose, so they are **not** masks of the tissue: on the
seven Zenodo 4550300 cores v2 leaves out 91 to 99.8 % of the dark nuclear pixels, and pale stroma.
They stay available, unchanged.

``he_tissue_v1`` (status ``"provisional"`` until its acceptance report is accepted) excludes:

- nuclei: ``H >= 0.05``; pieces under 15 px removed, then dilated by a disk of radius 2;
- red blood cells: ``E >= 0.06``, ``H < 0.03``, ``OD_G - OD_R >= 0.40`` and
  ``OD_B - OD_R >= 0.10``; pieces under 15 px removed, then dilated by a disk of radius 1;
- background: ``max(OD_R, OD_G, OD_B) < 0.08``; opened by a disk of radius 2, then pieces under
  1000 px removed (only lumens, fat and tears; not the gaps between fibres).

``keep = not (nuclei or red_cells or background)``.

``he_tissue_v2`` (provisional; the default from v0.10.1 to v0.11.3) is ``he_tissue_v1`` on the
plane rescaled to its own white: v1 fixes the white at 255, so a scan whose glass is grey (the
Zenodo 4550300 cores, glass near (127, 135, 145)) read as stained everywhere and v1 kept 0 %.
v2 estimates the white per channel as the **median of the pixels whose R + G + B is at or above
the 99.9th percentile of R + G + B** (NumPy ``percentile``, method ``linear``), raised to at
least 1 (:func:`white_from_histogram`, from the exact joint histogram of the plane), rescales
the plane with normalization's ``rescale_to_white`` (``clip(rint(I * 255 / white), 0, 255)``
as uint8, N69) and then applies v1's components unchanged to the rescaled plane. On a plane
whose brightest pixels are white (255) the rescaling is the identity and v2 equals v1. The
white is read from the plane, so a plane with no glass or empty space takes its brightest
tissue as white (recorded in the design).

``E`` and ``H`` are normalization's
``to_scalar(..., preset="he_eosin")`` ``image`` and ``exclusion`` (float32), ``OD`` its
``optical_density`` (float64, ``(Y, X, 3)``). Every comparison is made in float64 on the values
as normalization returns them, as written (``>=`` or ``<``), with no rounding and no tolerance;
the threshold is never rounded to float32. Sizes are pixels: nothing reads a pixel size.

The clean-up uses SciPy only. Pieces are 8-connected; "pieces under N px" removes each piece of
**fewer than** N pixels (a piece of exactly N is kept). A disk of radius ``r`` is
``x*x + y*y <= r*r``. The structuring element is clipped by the image border, never padded or
wrapped: a dilation adds nothing from outside the image, and an erosion (in the opening) takes
only the pixels inside the image into account, so a region touching the border is not eaten
from the border side.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from morphobricks_normalization.optical_density import check_white, rescale_to_white
from scipy import ndimage

PROVISIONAL = "provisional"
FROZEN = "frozen"
STATUSES = (PROVISIONAL, FROZEN)
OPERATION = "he_tissue_mask"
"""The lineage ``operation`` of every ``he_tissue`` rule (Spec ADR 0005 BM15)."""
HE_TISSUE_V1 = "he_tissue_v1"
HE_TISSUE_V2 = "he_tissue_v2"
HE_TISSUE_V3 = "he_tissue_v3"
DEFAULT_RULE = HE_TISSUE_V3
"""The rule used when none is named (since v0.12.0; the earlier rules stay offered unchanged)."""
WHITE_PERCENTILE = 99.9
"""The brightest level of a plane: a percentile of R + G + B. v2's white is the median of the
pixels at or above it; v3's too, of those at or above 95 % of it, but only without a glass peak."""
CONNECTIVITY = 8
DISK = "x*x + y*y <= r*r"
COMPONENT_NAMES = ("nuclei", "red_cells", "background")
BRIGHTNESS = "(R+G+B)/glass(R+G+B), 1 where R=G=B=0"
"""v3's quantity: a pixel's grey as a share of the glass's; exact black is filling, so glass."""
QUANTITIES = ("E", "H", "OD_G-OD_R", "OD_B-OD_R", "max(OD_R,OD_G,OD_B)", BRIGHTNESS)
OPERATORS = (">=", "<")
CLEANUPS = (
    "remove_pieces_smaller_than_px",
    "fill_gaps_smaller_than_px",
    "dilate_disk_radius_px",
    "open_disk_radius_px",
    "absorb_islands_smaller_than_px",
)

_V1 = {
    "id": "he_tissue",
    "version": 1,
    "status": PROVISIONAL,
    "input": {"image_type": "rgb", "dtype": "uint8", "white": [255, 255, 255]},
    "colour": {
        "stain_preset": "he_eosin",
        "stain_preset_version": 1,
        "hed_matrix": {"source": None, "sha256": None},
        "E": "to_scalar(...).image (separate_stains component 1)",
        "H": "to_scalar(...).exclusion (separate_stains component 0)",
        "optical_density": {
            "function": "morphobricks_normalization.optical_density.optical_density",
            "floor": 1,
            "white": [255, 255, 255],
        },
    },
    "connectivity": CONNECTIVITY,
    "disk": DISK,
    "components": [
        {
            "name": "nuclei",
            "pixel": [["H", ">=", 0.05]],
            "cleanup": [["remove_pieces_smaller_than_px", 15], ["dilate_disk_radius_px", 2]],
        },
        {
            "name": "red_cells",
            "pixel": [
                ["E", ">=", 0.06],
                ["H", "<", 0.03],
                ["OD_G-OD_R", ">=", 0.40],
                ["OD_B-OD_R", ">=", 0.10],
            ],
            "cleanup": [["remove_pieces_smaller_than_px", 15], ["dilate_disk_radius_px", 1]],
        },
        {
            "name": "background",
            "pixel": [["max(OD_R,OD_G,OD_B)", "<", 0.08]],
            "cleanup": [["open_disk_radius_px", 2], ["remove_pieces_smaller_than_px", 1000]],
        },
    ],
    "combine": "keep = not (nuclei or red_cells or background)",
}

_V2 = copy.deepcopy(_V1)
_V2["version"] = 2
_V2["input"]["white"] = "estimated"
_V2["white"] = {
    "estimate": "per channel: median of the pixels whose R+G+B >= percentile(R+G+B, 99.9, "
    "method='linear'), at least 1",
    "rescale": {
        "function": "morphobricks_normalization.optical_density.rescale_to_white",
        "definition": "clip(rint(I * 255 / white), 0, 255) as uint8, rint half to even",
    },
    "then": "the components of he_tissue v1 on the rescaled plane, white [255, 255, 255]",
}
GLASS_PEAK = {"band": 0.02, "least_share": 0.01, "largest_spread": 0.04, "least_of_brightest": 0.3}
"""What a glass peak is under v3, as shares (:mod:`.he_tissue_glass` says why)."""
_V3 = copy.deepcopy(_V2)
_V3["version"] = 3
_V3["white"].update(
    {
        "estimate": "glass: per channel, the median of the largest narrow peak of R+G+B",
        "peak": {**GLASS_PEAK, "without": "the pixels at [255, 255, 255]"},
        "pure_white": "[255, 255, 255] when it holds least_share of the pixels and there is no "
        "peak, or more pixels than a peak at 0.98 of it or brighter",
        "otherwise": "per channel: median of the pixels whose R+G+B >= 0.95 * "
        "percentile(R+G+B, 99.9, method='linear'), at least 1",
        "then": "the component below on the plane as read; E, H and OD on the rescaled plane",
    }
)
_V3["components"] = [
    {
        "name": "background",
        "pixel": [[BRIGHTNESS, ">=", 0.965]],
        "cleanup": [
            ["open_disk_radius_px", 2],
            ["fill_gaps_smaller_than_px", 800],
            ["absorb_islands_smaller_than_px", 200],
        ],
    }
]
_V3["combine"] = "keep = not (background)"
_RECORDS = {HE_TISSUE_V1: _V1, HE_TISSUE_V2: _V2, HE_TISSUE_V3: _V3}

WHITES = (_V2["white"], _V3["white"])
"""The white estimates with an exact method on tiles: a function of the joint histogram (TM3)."""
RULES: Mapping[str, str] = dict.fromkeys(_RECORDS, PROVISIONAL)
"""The known rule IDs and the ``status`` each is offered with (all provisional)."""


def rule_record(rule_id: str, *, hed_source: str, hed_sha256: str) -> dict:
    """Return the canonical record of a known rule, with the HED matrix's source and digest.

    Parameters
    ----------
    rule_id
        A key of :data:`RULES`.
    hed_source
        The qualified name of the matrix normalization's ``he_eosin`` preset deconvolves with
        (``"skimage.color.hed_from_rgb"``).
    hed_sha256
        The SHA-256 of that matrix as imported (float64, little-endian, C order).

    Raises
    ------
    ValueError
        For an unknown rule ID (the message lists the known ones) or status.
    """
    if rule_id not in RULES:
        known = ", ".join(sorted(RULES))
        raise ValueError(f"The rule {rule_id!r} is not known; the known rules are {known}")
    if RULES[rule_id] not in STATUSES:
        raise ValueError(f"The rule {rule_id!r} has the unknown status {RULES[rule_id]!r}")
    record = copy.deepcopy(_RECORDS[rule_id])
    record["status"] = RULES[rule_id]
    record["colour"]["hed_matrix"] = {"source": hed_source, "sha256": hed_sha256}
    return record


@dataclass(frozen=True)
class TissueComponents:
    """The excluded components of one plane after their clean-up, and the pixels kept.

    Every array is boolean ``(Y, X)``; ``True`` means "in the component" (excluded), and in
    ``keep`` "kept". The components may overlap. One the rule does not exclude (v3: nuclei and
    red cells) is empty.
    """

    nuclei: np.ndarray
    red_cells: np.ndarray
    background: np.ndarray
    keep: np.ndarray

    def fractions(self) -> dict[str, float]:
        """Return the share of all pixels kept and in each component (full resolution)."""
        return {
            "kept": float(np.mean(self.keep)),
            "nuclei": float(np.mean(self.nuclei)),
            "red_cells": float(np.mean(self.red_cells)),
            "background": float(np.mean(self.background)),
        }


def estimates_white(rule: Mapping[str, object]) -> bool:
    """Return True when a rule record rescales the plane to its own white first (v2, v3)."""
    return "white" in rule


def component_names(rule: Mapping[str, object]) -> tuple[str, ...]:
    """Return the names of the components a rule record excludes, in order.

    Raises
    ------
    ValueError
        When they are not one or more of :data:`COMPONENT_NAMES`, once each, in that order.
    """
    names = tuple(component.get("name") for component in rule.get("components", ()))
    if not names or names != tuple(name for name in COMPONENT_NAMES if name in names):
        raise ValueError(f"the rule record's components are {names}, not among {COMPONENT_NAMES}")
    return names


SUMS = 3 * 255 + 1
"""The values ``R + G + B`` takes on ``uint8`` pixels (0 to 765)."""
LEVELS = 256
"""The values one ``uint8`` channel takes."""


def joint_histogram(pixels: np.ndarray) -> np.ndarray:
    """Return the exact joint counts ``J[c, s, v]`` of a ``uint8`` ``(3, Y, X)`` plane or window.

    ``J[c, s, v]`` counts the pixels whose ``R + G + B`` is ``s`` (0 to 765) and whose channel
    ``c`` is ``v`` (0 to 255), as ``int64`` (Spec ADR 0005 TM3). Counts of disjoint windows add
    up exactly to the plane's, so the tiled route sums its windows' and the whole-plane route
    takes the plane's; both then call :func:`white_from_histogram`. Pure counting.
    """
    sums = pixels[0].astype(np.intp)
    sums += pixels[1]
    sums += pixels[2]
    sums *= LEVELS
    joint = np.empty((3, SUMS, LEVELS), np.int64)
    for channel in range(3):
        index = sums + pixels[channel]
        joint[channel] = np.bincount(index.ravel(), minlength=SUMS * LEVELS).reshape(SUMS, LEVELS)
    return joint


_EXACT_COUNTS = 2**53
# a pixel count must stay below it, where a float64 fraction of it is exact (Spec ADR 0005 TM6)
_S, _V = np.meshgrid(np.arange(SUMS), np.arange(LEVELS), indexing="ij")
_IMPOSSIBLE = (_V > _S) | (_S > _V + 2 * 255)
# the (R + G + B, channel value) pairs no pixel has: the other two channels add 0 to 510
del _S, _V


def _order_statistic(cumulative: np.ndarray, rank: int) -> int:
    """Return the value of 0-based ``rank`` among sorted values, from their cumulative counts."""
    return int(np.searchsorted(cumulative, rank, side="right"))


def _linear_percentile(cumulative: np.ndarray, count: int) -> float:
    """Return NumPy's ``percentile(values, 99.9, method="linear")`` from cumulative counts.

    NumPy's own arithmetic, step by step (``numpy.lib._function_base_impl._quantile`` and
    ``_lerp``): the virtual index ``(n - 1) * (99.9 / 100)`` in float64; at or past the last
    index, the largest value; otherwise ``a + (b - a) * g``, or ``b - (b - a) * (1 - g)`` when
    ``g >= 0.5``, with ``a``, ``b`` the order statistics at the index's floor and the next one
    and ``g`` its fraction. The values are integers, so only those two order statistics matter.
    """
    virtual = (count - 1) * (WHITE_PERCENTILE / 100)
    if virtual >= count - 1:
        return float(_order_statistic(cumulative, count - 1))
    below = math.floor(virtual)
    low = float(_order_statistic(cumulative, below))
    high = float(_order_statistic(cumulative, below + 1))
    fraction = virtual - below
    if 2 * fraction >= 1:  # NumPy's "t >= 0.5" (doubling is exact)
        return high - (high - low) * (1 - fraction)
    return low + (high - low) * fraction


def _median(counts: np.ndarray) -> float:
    """Return NumPy's ``median`` of values given by their counts (the middle one or two, halved)."""
    cumulative = np.cumsum(counts)
    total = int(cumulative[-1])
    low = _order_statistic(cumulative, (total - 1) // 2)
    high = _order_statistic(cumulative, total // 2)
    return (float(low) + float(high)) / 2


def white_from_histogram(
    joint: np.ndarray, count: int, share: float = 1.0
) -> tuple[float, float, float]:
    """Return a plane's white as v2 estimates it, from its exact joint histogram (TM3).

    Per channel, the median of the pixels whose ``R + G + B`` is at or above ``share`` (v2: 1) of
    the 99.9th percentile of ``R + G + B`` (NumPy ``percentile``,
    method ``linear``), raised to at least 1
    so that normalization accepts it as a white. ``joint`` is :func:`joint_histogram` of the
    whole plane (or the sum of its windows'), ``count`` the plane's pixels. The one
    implementation of the statistic: both routes call it, and the tests compare it with NumPy's
    ``percentile`` and ``median`` on the pixels. Pure counting: no colour maths.

    The counts must be ones an RGB plane can have (what :func:`joint_histogram` returns, or a
    sum of its windows'): ``count`` a whole number from 1 to below ``2**53`` (where a float64
    fraction of it is exact, TM6), no negative count, each channel holding ``count`` pixels
    with the same counts of each ``R + G + B``, and no channel value that sum cannot hold
    (``v <= s <= v + 510``). Anything else is refused before any statistic is taken.

    Raises
    ------
    ValueError
        When ``joint`` or ``count`` is not as above.
    """
    if (
        isinstance(count, bool)
        or not isinstance(count, (int, np.integer))
        or not 1 <= count < _EXACT_COUNTS
    ):
        raise ValueError(
            "the joint counts must be of a whole number of pixels from 1 to below 2**53; "
            f"got {count!r}"
        )
    if joint.shape != (3, SUMS, LEVELS) or joint.dtype.kind not in "iu":
        raise ValueError("the white needs the (3, 766, 256) integer joint counts")
    if joint.dtype.kind == "i" and bool((joint < 0).any()):
        raise ValueError("the joint counts hold a negative count")
    if int(joint.max()) >= _EXACT_COUNTS:
        raise ValueError("the joint counts hold a count of 2**53 or more")
    joint = joint.astype(np.int64, copy=False)  # no sum below can overflow now
    by_sum = joint.sum(axis=2, dtype=np.int64)
    if any(int(by_sum[c].sum()) != count for c in range(3)):
        raise ValueError(f"the joint counts do not hold {count} pixels")
    if not (np.array_equal(by_sum[0], by_sum[1]) and np.array_equal(by_sum[0], by_sum[2])):
        raise ValueError(
            "the channels' joint counts disagree on how many pixels each R + G + B has"
        )
    if bool(joint[:, _IMPOSSIBLE].any()):
        raise ValueError("the joint counts hold a channel value its R + G + B cannot hold")
    sums = by_sum[0]
    threshold = share * _linear_percentile(np.cumsum(sums), count)
    first = math.ceil(threshold)  # R + G + B is an integer: >= threshold is >= its ceiling
    bright = joint[:, first:].sum(axis=1, dtype=np.int64)
    if int(bright[0].sum()) < 1:  # cannot happen for valid counts: the maximum is >= threshold
        raise ValueError("the joint counts hold no pixel at or above the percentile")
    white = (max(_median(bright[c]), 1.0) for c in range(3))
    return tuple(white)


def measured_pixels(pixels: np.ndarray, white: tuple[float, float, float] | None) -> np.ndarray:
    """Return the ``uint8`` ``(3, Y, X)`` pixels a rule measures, given its white.

    With a white (v2, v3), the pixels rescaled to it with normalization's ``rescale_to_white``,
    per pixel; with None (v1), ``pixels`` itself. A plane and a window take the same path.
    """
    if white is None:
        return pixels
    rescaled, _clipped = rescale_to_white(np.moveaxis(pixels, 0, -1), check_white(white))
    return np.ascontiguousarray(np.moveaxis(rescaled, -1, 0))


def disk(radius: int) -> np.ndarray:
    """Return the boolean disk ``x*x + y*y <= r*r`` of side ``2 r + 1``."""
    yy, xx = np.mgrid[-radius : radius + 1, -radius : radius + 1]
    return xx * xx + yy * yy <= radius * radius


def remove_pieces_smaller_than(mask: np.ndarray, size: int) -> np.ndarray:
    """Return ``mask`` without its 8-connected pieces of fewer than ``size`` pixels."""
    labels, count = ndimage.label(mask, structure=np.ones((3, 3), bool))
    if count == 0:
        return np.zeros(mask.shape, bool)
    sizes = np.bincount(labels.ravel(), minlength=count + 1)
    kept = sizes >= size
    kept[0] = False
    return kept[labels]


def dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    """Return ``mask`` dilated by the disk of ``radius``; nothing comes from outside the image."""
    return ndimage.binary_dilation(mask, structure=disk(radius), border_value=0)


def open_disk(mask: np.ndarray, radius: int) -> np.ndarray:
    """Return ``mask`` opened by the disk of ``radius``, the disk clipped by the image border.

    The erosion takes only the pixels inside the image into account (outside counts as in the
    mask, which a minimum ignores), the dilation adds nothing from outside the image.
    """
    eroded = ndimage.binary_erosion(mask, structure=disk(radius), border_value=1)
    return ndimage.binary_dilation(eroded, structure=disk(radius), border_value=0)


def quantities(E: np.ndarray, H: np.ndarray, od: np.ndarray) -> dict[str, np.ndarray]:
    """Return each quantity a rule compares, in float64, from normalization's arrays.

    ``E`` and ``H`` are widened exactly (float32 to float64); the OD differences are computed in
    float64 from ``od[..., 1] - od[..., 0]`` and ``od[..., 2] - od[..., 0]``.
    """
    return {
        "E": E.astype(np.float64),
        "H": H.astype(np.float64),
        "OD_G-OD_R": od[..., 1] - od[..., 0],
        "OD_B-OD_R": od[..., 2] - od[..., 0],
        "max(OD_R,OD_G,OD_B)": od.max(axis=-1),
    }


def pixel_components(
    E: np.ndarray,
    H: np.ndarray,
    od: np.ndarray,
    rule: Mapping[str, object],
    brightness: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Return each component's pixel rule (every comparison joined by "and"), before clean-up.

    ``brightness`` is :func:`.he_tissue_glass.glass_share` of the pixels, for v3 only.

    Raises
    ------
    ValueError
        When the arrays do not have the shapes and dtypes normalization returns, or the record
        names a quantity or operator this module does not know.
    """
    _check_arrays(E, H, od)
    values = quantities(E, H, od) if brightness is None else {BRIGHTNESS: brightness}
    found = {}
    for component in rule["components"]:
        inside = np.ones(E.shape, bool)
        for quantity, operator, threshold in component["pixel"]:
            if quantity not in values or operator not in OPERATORS:
                raise ValueError(f"unknown comparison {quantity} {operator} in the rule record")
            limit = np.float64(threshold)  # a float64 scalar keeps the comparison in float64
            inside &= values[quantity] >= limit if operator == ">=" else values[quantity] < limit
        found[component["name"]] = inside
    return found


def clean_up(mask: np.ndarray, steps: list) -> np.ndarray:
    """Apply a component's clean-up steps to its pixel mask, in their order.

    Raises
    ------
    ValueError
        For a step this module does not know.
    """
    for name, value in steps:
        if name == "remove_pieces_smaller_than_px":
            mask = remove_pieces_smaller_than(mask, int(value))
        elif name == "fill_gaps_smaller_than_px":  # an image that is all glass has no gap
            mask = mask if mask.all() else remove_pieces_smaller_than(mask, int(value))
        elif name == "dilate_disk_radius_px":
            mask = dilate(mask, int(value))
        elif name == "open_disk_radius_px":
            mask = open_disk(mask, int(value))
        elif name == "absorb_islands_smaller_than_px":
            mask = ~remove_pieces_smaller_than(~mask, int(value))
        else:
            raise ValueError(f"unknown clean-up step {name!r} in the rule record")
    return mask


REACHES = {
    "remove_pieces_smaller_than_px": ("pieces of fewer than N px", lambda size: size - 1),
    "fill_gaps_smaller_than_px": ("pieces of fewer than N px", lambda size: size - 1),
    "dilate_disk_radius_px": ("dilation by a disk of radius r", lambda radius: radius),
    "open_disk_radius_px": ("opening by a disk of radius r", lambda radius: 2 * radius),
    "absorb_islands_smaller_than_px": ("other pieces of fewer than N px", lambda size: size - 1),
}
"""Each clean-up step's reach in pixels (Chebyshev distance), from its value (Spec ADR 0005 TM5).

Removing pieces of fewer than ``N`` px reaches ``N - 1``: a piece reaching that far holds at
least ``N`` pixels on an 8-connected path; absorbing the pieces of the rest is the same step on
the complement. Filling gaps is that step too, but for a mask that is True everywhere: with under
``N`` px such a window is the whole plane, its halo being wider than ``N``. A dilation by a disk of
radius ``r`` reaches ``r``, an opening (an erosion then a dilation) ``2 r``. A step not listed here
has no stated reach, so the tiled route refuses it (TM8 a)."""


def step_reach(step: object) -> int:
    """Return one clean-up step's reach in pixels (:data:`REACHES`).

    Raises
    ------
    ValueError
        For a step without a stated reach, or a value that is not a whole number of at least 1.
    """
    name, value = step
    if name not in REACHES:
        raise ValueError(f"the clean-up step {name!r} has no stated reach on tiles")
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"the clean-up step {name!r} has the value {value!r}, not a whole number")
    return REACHES[name][1](value)


def component_halo(component: Mapping[str, object]) -> int:
    """Return a component's halo: the sum of its clean-up steps' reaches, in order (TM5).

    ``he_tissue`` v1 and v2 give nuclei 16, red cells 15 and background 1003; v3 background 1002.

    Raises
    ------
    ValueError
        As :func:`step_reach`.
    """
    return sum(step_reach(step) for step in component["cleanup"])


def tissue_components(
    E: np.ndarray,
    H: np.ndarray,
    od: np.ndarray,
    rule: Mapping[str, object],
    brightness: np.ndarray | None = None,
) -> TissueComponents:
    """Return the components of one plane after clean-up, and ``keep``, from a rule record.

    Parameters
    ----------
    E, H
        normalization's eosin and hematoxylin maps, float32 ``(Y, X)``.
    od
        normalization's optical density, float64 ``(Y, X, 3)``.
    rule
        The rule's canonical record (:func:`rule_record`).
    brightness
        :func:`.he_tissue_glass.glass_share` of the pixels, for a rule that compares it (v3).

    Returns
    -------
    TissueComponents
        Boolean ``(Y, X)`` arrays.

    Raises
    ------
    ValueError
        As :func:`component_names`, :func:`pixel_components` and :func:`clean_up`.
    """
    names = component_names(rule)
    pixels = pixel_components(E, H, od, rule, brightness)
    cleaned = {
        component["name"]: clean_up(pixels[component["name"]], component["cleanup"])
        for component in rule["components"]
    }
    keep = ~np.logical_or.reduce([cleaned[name] for name in names])
    found = {name: cleaned.get(name) for name in COMPONENT_NAMES}
    empty = {name: np.zeros(E.shape, bool) for name in COMPONENT_NAMES if found[name] is None}
    return TissueComponents(**{**found, **empty}, keep=keep)


def _check_arrays(E: np.ndarray, H: np.ndarray, od: np.ndarray) -> None:
    """Refuse arrays that are not normalization's ``E``, ``H`` and ``OD`` of one plane."""
    if E.dtype != np.float32 or H.dtype != np.float32 or E.ndim != 2 or H.shape != E.shape:
        raise ValueError("E and H must be float32 (Y, X) maps of the same shape")
    if od.dtype != np.float64 or od.shape != (*E.shape, 3):
        raise ValueError("od must be a float64 (Y, X, 3) array of the plane of E and H")
