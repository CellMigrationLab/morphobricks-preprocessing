"""The per-pixel stage of the H&E tissue rules, shared by both routes (Spec ADR 0005 BM15, TM4).

One plane (the whole-plane route) or one window (the tiled route) goes through the same calls:
:func:`.he_tissue_rule.measured_pixels` (v2 and v3: the rescaling to the plane's white, given),
:func:`colour_maths` (normalization's ``stain.to_scalar(..., preset="he_eosin")`` and
``optical_density``, never reimplemented) and :func:`.he_tissue_rule.pixel_components`. Every
value of this stage depends on its own pixel only, so a window gives the plane's values on its
pixels; that the library code computes them bit for bit alike on a plane and on a window is a
tested property of the installed code identity (TM4), which is why a window is always passed as
a C-contiguous ``(3, h, w)`` array of its own, as a plane is.

Imported only by the helper's modules, which are imported only when a tissue mask is asked for,
so scikit-image and normalization's ``stain`` module stay out of a core import.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

import numpy as np
from morphobricks_normalization import stain
from morphobricks_normalization.optical_density import check_white, optical_density
from morphobricks_normalization.scalar_inputs import rgb_yxc

from .he_tissue_glass import glass_share
from .he_tissue_rule import measured_pixels, pixel_components

PRESET = "he_eosin"
PRESET_VERSION = 1
WHITE = (255, 255, 255)
SOURCE_AXES = "CYX"


def optical_density_pair(pixels: np.ndarray) -> tuple[np.ndarray, float]:
    """Return normalization's ``(od, floored_fraction)``, refusing any other result (a bug).

    Raises
    ------
    TypeError
        When the result is not a 2-tuple of a float64 ``(Y, X, 3)`` array and a float.
    """
    rgb = rgb_yxc(pixels, SOURCE_AXES)
    result = optical_density(rgb, check_white(WHITE))
    if not isinstance(result, tuple) or len(result) != 2:
        raise TypeError("optical_density() did not return the pair (od, floored_fraction)")
    od, floored = result
    if (
        not isinstance(od, np.ndarray)
        or od.dtype != np.float64
        or od.shape != rgb.shape
        or not isinstance(floored, float)
    ):
        raise TypeError("optical_density() did not return a float64 (Y, X, 3) array and a float")
    return od, floored


def colour_maths(measured: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Return normalization's ``E``, ``H``, ``od`` and floored fraction of ``(3, Y, X)`` pixels."""
    scalar = stain.to_scalar(measured, axes=SOURCE_AXES, preset=PRESET)
    od, floored = optical_density_pair(measured)
    return scalar.image, scalar.exclusion, od, floored


def window_components(
    pixels: np.ndarray,
    record: Mapping[str, Any],
    white: tuple[float, float, float] | None,
    stains: Callable[[np.ndarray, np.ndarray], None] | None = None,
) -> tuple[dict[str, np.ndarray], float]:
    """Return each component's pixel rule on one window, and the window's floored fraction.

    ``pixels`` is a C-contiguous ``uint8`` ``(3, h, w)`` window of the plane, ``white`` the
    plane's white (v2 and v3, from the whole plane's joint histogram) or None (v1). The values are
    the plane's on the window's pixels (TM4); nothing here looks past the window.
    ``stains`` is given ``E`` and ``H``, for the run's inspection pictures.
    """
    E, H, od, floored = colour_maths(measured_pixels(pixels, white))
    if stains is not None:
        stains(E, H)
    return pixel_components(E, H, od, record, glass_share(pixels, white, record)), floored
