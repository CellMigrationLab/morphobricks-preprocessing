"""The whole-plane and whole-image reads of :class:`.run_inputs.RunInputs` (moved from there).

No plane of a Z-stack is chosen for the caller (Spec ADR 0010 B2): ``read_plane`` needs its
``z``, and ``read_image`` reads a Z-stack whole only with ``volume=True``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .plane_channels import read_xyc_plane
from .planes import DEFAULT_MEMORY_LIMIT, plane_layout
from .run_inputs_checks import recorded_extent
from .run_inputs_error import RunInputsError
from .run_inputs_image import LazyImage
from .run_inputs_window import _check_planes, _coordinate, _mapping

if TYPE_CHECKING:
    from .run_inputs import Fov


class PlaneInputs:
    """The plane reads of ``RunInputs``; they use its ``_entry``, ``_checked`` and ``_fov``."""

    experiment_root: Path

    def read_plane(
        self,
        fov: Fov | str,
        z: int | None = None,
        t: int = 0,
        *,
        memory_limit: int = DEFAULT_MEMORY_LIMIT,
    ) -> np.ndarray:
        """Read one plane, every channel, as a ``(C, Y, X)`` array of the stored values.

        Without ``z``, the one slice of a plane image is read; a Z-stack is refused.

        Raises
        ------
        TypeError
            If ``z`` or ``t`` is not a whole number (a ``plane_id`` is not a coordinate).
        RunInputsError
            If the image changed since the run, or is a Z-stack and ``z`` is not given.
        IndexError
            If ``z`` or ``t`` is outside the image.
        PlaneMemoryError
            If reading the plane whole, every channel, needs more working memory than
            ``memory_limit``: the decoded page, its encoded bytes and the ``(C, Y, X)``
            result (for OME-Zarr, also the plane zarr returns). Nothing is decoded then.
        """
        if z is None:
            z = self._only_slice(fov)
        z, t = (_coordinate(v, k, "read_plane(fov, z, t)") for k, v in (("z", z), ("t", t)))
        entry = self._checked(fov)
        _check_planes(entry.relative_path, self._fov(entry), z, t)
        mapping = _mapping(entry)
        path = self.experiment_root / entry.relative_path
        coordinates = {}
        for role, index in (("Z", z), ("T", t)):
            if mapping.index_of(role) is None:
                if index != 0:
                    raise IndexError(f"{entry.relative_path} has no {role} {index}")
                continue
            coordinates[role.lower()] = index
        has_c = mapping.index_of("C") is not None
        channels = self._fov(entry).c_count if has_c else 1
        # One (C, Y, X) array filled from each page decoded once, its whole memory checked
        # before any pixel is read (issue #344).
        return read_xyc_plane(
            path, mapping, channel_count=channels, memory_limit=memory_limit, **coordinates
        )

    def read_image(self, fov: Fov | str, *, volume: bool = False) -> LazyImage:
        """Return the image as a lazy ``(T, Z, C, Y, X)`` array: planes are read when indexed.

        Parameters
        ----------
        fov
            The image.
        volume
            True states that the caller reads whole Z-stacks. A plane image is read either way.

        Raises
        ------
        RunInputsError
            For a Z-stack without ``volume=True``, before any pixel is read.
        """
        if not isinstance(volume, bool):
            raise TypeError(f"volume is True or False, not {volume!r}")
        entry = self._checked(fov)
        found = self._fov(entry)
        if found.z_count > 1 and not volume:
            raise RunInputsError(
                f"{entry.relative_path} is a Z-stack ({found.z_count} Z planes). To read it whole, "
                "say so: read_image(fov, volume=True). To read one plane: read_plane(fov, z=...)."
            )
        mapping = _mapping(entry)  # the size and type are in the header: no pixel is read (#383)
        layout = plane_layout(self.experiment_root / entry.relative_path, mapping, measure=False)
        channels = found.c_count if mapping.index_of("C") is not None else 1
        shape = (found.t_count, found.z_count, channels, *layout.plane_shape)
        return LazyImage(self, entry.relative_path, shape, layout.dtype)

    def _only_slice(self, fov: Fov | str) -> int:
        """Return 0 for a plane image; refuse a Z-stack, whose plane the caller must choose."""
        entry = self._entry(fov)
        count = recorded_extent(entry)["z_count"]
        if count > 1:
            raise RunInputsError(
                f"{entry.relative_path} is a Z-stack ({count} Z planes), and no plane is chosen "
                f"for you: give z, from 0 to {count - 1}, or request planes with z_indices."
            )
        return 0
