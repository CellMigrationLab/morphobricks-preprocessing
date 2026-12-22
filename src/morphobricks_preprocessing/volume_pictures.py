"""The report's orientation pictures of a volume: one plane and the maximum over Z (Z1).

Z-stack plan §6 and its amendment A4 (MorphoFeature ``docs/restart/PLAN-2026-12-17-ZSTACKS.md``;
owner answers of 19 and 20 December 2026). Made in the run's one read of every plane
(:mod:`.volume_check`) and shown on the report page (:mod:`.report_page_volume_pictures`).

- **The plane.** At the first time point (t = 0), the same ``z`` for every channel. The lower
  middle ``(n - 1) // 2`` by default. When the volume has registered masks, the plane shown is the
  one nearest the middle where the **union** of the masks' non-background pixels is not empty; a
  tie goes to the lower index. No other time point is searched. No mask, or every mask empty at
  t = 0: the middle plane, and the label says why.
- **The maximum.** Exact, in the source pixel type, over every plane of t = 0, started from the
  first plane (never from 0, so signed and negative float values are kept), by
  :class:`.projection.PlaneAccumulator` (``"max"``, block by block: the one maximum of the brick,
  the projected copies' own). NaN propagates as in :func:`numpy.maximum`. It is taken at full
  size, then reduced for display (never reduced first). A pixel type no projection takes (64-bit
  integers) leaves the pictures out, with the reason.
- **Rendering** through :mod:`.inspection_render` (area average, 8-bit PNG, longest side at most
  :data:`.inspection_render.MAX_SIDE`, display-only limits, deterministic). Mask outlines on the
  shown plane only, one region per mask in the order given; none on the maximum. More masks than
  :data:`.inspection_render.OVERLAY_PALETTE` has colours: no outline, and the label says so.

Pictures are for orientation only. A picture that cannot be made is left out with a reason; it
is never a validation error.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from .inspection_render import (
    DISPLAY_ONLY,
    OVERLAY_PALETTE,
    RenderError,
    Thumbnail,
    reduce_array,
    render_channel,
    render_overlay,
)

MIDDLE, NEAREST_MASK, NO_MASK, EMPTY_MASKS, MASK_UNREADABLE = (
    "middle",
    "nearest_mask",
    "no_mask",
    "empty_masks",
    "mask_unreadable",
)
"""Why a plane was shown (:attr:`PlaneChoice.reason`)."""

ORIENTATION = "For orientation only."
PROJECTION_NOTE = "For orientation only: not a result, not used by any step."


def middle_plane(z_count: int) -> int:
    """Return the lower middle plane, ``(z_count - 1) // 2`` (0-based)."""
    if z_count < 1:
        raise ValueError(f"a volume has at least one plane, not {z_count}")
    return (z_count - 1) // 2


def search_order(z_count: int) -> list[int]:
    """Return the planes nearest the middle first; a tie goes to the lower index."""
    middle = middle_plane(z_count)
    return sorted(range(z_count), key=lambda z: (abs(z - middle), z))


@dataclass(frozen=True)
class VolumeMask:
    """A registered mask of the volume at t = 0, read one plane at a time.

    ``read(z)`` returns the mask's ``(Y, X)`` plane at ``z`` (0 is background); ``plane_nbytes``
    is the size of one such plane, for the memory plan.
    """

    id: str
    read: Callable[[int], np.ndarray]
    plane_nbytes: int


@dataclass(frozen=True)
class PlaneChoice:
    """The plane shown, of ``z_count``, and why (one of the reasons above)."""

    z: int
    z_count: int
    reason: str
    mask_ids: tuple[str, ...] = ()
    detail: str = ""


def choose_plane(z_count: int, masks: Sequence[VolumeMask] = ()) -> PlaneChoice:
    """Return the plane to show: the middle, or the nearest with a labelled pixel in any mask.

    Mask planes are read one at a time, nearest the middle first, and the search stops at the
    first plane where any mask has a non-zero pixel. A mask that cannot be read is not a
    validation error here (the mask step checks masks): the middle plane is shown and the
    reason says so.
    """
    middle = middle_plane(z_count)
    ids = tuple(mask.id for mask in masks)
    if not masks:
        return PlaneChoice(middle, z_count, NO_MASK)
    for z in search_order(z_count):
        try:
            occupied = any(np.any(np.asarray(mask.read(z)) != 0) for mask in masks)
        except (OSError, ValueError, RuntimeError) as error:
            return PlaneChoice(middle, z_count, MASK_UNREADABLE, ids, str(error))
        if occupied:
            return PlaneChoice(z, z_count, MIDDLE if z == middle else NEAREST_MASK, ids)
    return PlaneChoice(middle, z_count, EMPTY_MASKS, ids)


def plane_label(choice: PlaneChoice, channel: str) -> str:
    """Return the label of the shown plane, naming its source coordinates."""
    where = f"slice {choice.z + 1} of {choice.z_count}, first time point, channel {channel}"
    masks = f" Masks: {', '.join(choice.mask_ids)}." if choice.mask_ids else ""
    if choice.reason == NEAREST_MASK:
        head = (
            f"{where[0].upper()}{where[1:]}: the slice nearest the middle "
            f"(slice {middle_plane(choice.z_count) + 1}) with a mask."
        )
    else:
        head = f"{where[0].upper()}{where[1:]}: the middle slice."
        if choice.reason == NO_MASK:
            masks = " No mask registered."
        elif choice.reason == EMPTY_MASKS:
            masks += " No labelled pixels at the first time point."
        elif choice.reason == MASK_UNREADABLE:
            masks += f" A mask could not be read ({choice.detail}); outlines left out."
    return f"{head}{masks} {ORIENTATION}"


def projection_label(z_count: int, channel: str) -> str:
    """Return the label of the maximum projection."""
    where = f"{z_count} slices at the first time point, channel {channel}"
    return f"Maximum over Z of {where}. {PROJECTION_NOTE}"


@dataclass(frozen=True)
class VolumePicture:
    """One rendered picture: ``kind`` is ``"plane"`` or ``"maximum"``."""

    kind: str
    channel: int
    label: str
    thumbnail: Thumbnail


def _regions(choice: PlaneChoice, masks: Sequence[VolumeMask]) -> list:
    """Return the shown plane's mask regions, reduced; none when they cannot be drawn."""
    if choice.reason not in (MIDDLE, NEAREST_MASK) or _too_many(masks):
        return []
    return [reduce_array(np.asarray(mask.read(choice.z)) != 0)[0] for mask in masks]


def _too_many(masks: Sequence[VolumeMask]) -> bool:
    """Return True when the masks are more than the outline colours."""
    return len(masks) > len(OVERLAY_PALETTE)


def render_pictures(
    choice: PlaneChoice,
    planes: Sequence[np.ndarray],
    maxima: Sequence[np.ndarray],
    channel_names: Sequence[str],
    masks: Sequence[VolumeMask] = (),
) -> tuple[tuple[VolumePicture, ...], str | None]:
    """Render the shown plane and the maximum of every channel.

    Returns the pictures and None; or, when they cannot be made, no picture and the reason (a
    picture is never a validation error).
    """
    try:
        regions = _regions(choice, masks)
        pictures: list[VolumePicture] = []
        for c, (plane, maximum) in enumerate(zip(planes, maxima, strict=True)):
            name = channel_names[c]
            shown = reduce_array(plane, undefined="nan")[0]
            drawn = (
                render_overlay(shown, regions, DISPLAY_ONLY)
                if regions
                else render_channel(shown, DISPLAY_ONLY)
            )
            label = plane_label(choice, name)
            if _too_many(masks) and choice.reason in (MIDDLE, NEAREST_MASK):
                label += (
                    f" Outlines left out: {len(masks)} masks, more than the "
                    f"{len(OVERLAY_PALETTE)} outline colours."
                )
            pictures.append(VolumePicture("plane", c, label, drawn))
            top = render_channel(reduce_array(maximum, undefined="nan")[0], DISPLAY_ONLY)
            label = projection_label(choice.z_count, name)
            pictures.append(VolumePicture("maximum", c, label, top))
    except (RenderError, OSError, ValueError, RuntimeError) as error:
        return (), f"The pictures could not be made: {error}"
    return tuple(pictures), None
