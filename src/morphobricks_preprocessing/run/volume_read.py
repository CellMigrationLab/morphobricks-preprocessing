"""Read a volume in a run: its plane read check and pictures, and what they depend on (Z2).

Z-stack plan §5, §6 and the amendments A2-A4 (MorphoFeature
``docs/restart/PLAN-2026-12-17-ZSTACKS.md``). A run reaches this module only when the user
chose to keep the 3-D stacks (``z_stacks_not_chosen`` stops it before any read otherwise).

The plane choice reads the image's registered masks that have a depth axis, at t = 0
(:func:`.masks.read.read_mask_plane`), one plane at a time. A mask without a ``Z`` axis is not a
mask of the volume's planes (a 2-D mask is never shared by slices, ADR 0010) and is not read.
"""

from __future__ import annotations

import math

import numpy as np

from ..axes import AxisMapping
from ..fingerprint import current_fingerprint
from ..manifest import FileEntry
from ..masks.model import MaskFile
from ..masks.read import read_mask_plane
from ..plane_errors import image_at_fault
from ..volume_check import CHECK_MEMORY, VolumeCheck, VolumeCheckError, check_volume
from ..volume_pictures import VolumeMask
from .preflight import Preflight


def _depth_masks(pre: Preflight, rel: str) -> list[MaskFile]:
    """Return the image's masks that have a depth axis, sorted by type."""
    if pre.masks is None:
        return []
    found = pre.masks.for_image(rel)
    return [found[kind] for kind in sorted(found) if "Z" in found[kind].axes]


def mask_identity(pre: Preflight, rel: str) -> list[list[str]]:
    """Return ``[type, path, fingerprint]`` of every mask the plane choice reads (A2)."""
    identity = []
    for mask in _depth_masks(pre, rel):
        # The fingerprint the mask step bound, else the mask's own now: never none, so a
        # changed mask is always seen on resume (#793 review).
        where = mask.location(pre.masks.folder, pre.discovery.root)
        bound = mask.bound or current_fingerprint(where)
        known = "gone" if bound is None else repr(sorted(bound.to_data().items()))
        identity.append([mask.mask_type, mask.path, known])
    return identity


def _volume_mask(pre: Preflight, mask: MaskFile, memory_limit: int) -> VolumeMask:
    """Return a mask as the plane choice reads it: its plane at ``z`` and t = 0."""
    root, folder = pre.discovery.root, pre.masks.folder
    t = 0 if "T" in mask.axes else None
    height, width = (mask.shape[mask.axes.index(axis)] for axis in "YX")
    itemsize = 8 if mask.dtype is None else mask.dtype.itemsize

    def read(z: int) -> np.ndarray:
        return read_mask_plane(mask, folder, root, z=z, t=t, memory_limit=memory_limit)

    return VolumeMask(mask.mask_type, read, math.prod((height, width, itemsize)))


def read_volume(
    pre: Preflight, rel: str, mapping: AxisMapping, entry: FileEntry, how: tuple[int, bool]
) -> tuple[VolumeCheck | None, str | None, bool]:
    """Check one volume with ``how`` (the memory limit, whether to add up its slices).

    Returns ``(check, None, False)`` or ``(None, failure text, damaged)``.

    The failure names the file, ``t``, ``z`` and channel, with the code of
    :class:`..volume_check.VolumeCheckError`. ``damaged``: whether it is the image's fault
    (:func:`..plane_errors.image_at_fault`).
    """
    root, (memory_limit, summed) = pre.discovery.root, how
    masks = [_volume_mask(pre, mask, memory_limit) for mask in _depth_masks(pre, rel)]
    try:
        check = check_volume(
            root / rel,
            mapping,
            memory_limit=memory_limit,
            masks=masks,
            channel_names=entry.channel_ids or None,
            bits=entry.significant_bits,
            summed=summed,
        )
    except VolumeCheckError as exc:
        message = str(exc).replace(str(root / rel), rel)
        damaged = exc.code != CHECK_MEMORY and image_at_fault(exc)
        return None, f"{rel}: {exc.code}: {message}", damaged
    return check, None, False
