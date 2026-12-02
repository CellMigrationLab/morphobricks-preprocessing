"""The plane reads of :class:`.run_inputs.RunInputs`: ``read_plane``, ``read_image``, sizes.

Moved from :mod:`.run_inputs`. No plane of a volume is chosen for the caller (Spec ADR 0010
B2): ``read_plane`` has no default ``z`` on a volume and ``read_image`` reads a volume whole
only with ``volume=True``. ``pixel_sizes`` gives the version 7 calibration record (VC4).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from .manifest import FileEntry
from .manifest_volume import size_view
from .plane_channels import read_xyc_plane
from .planes import DEFAULT_MEMORY_LIMIT
from .recorded_sizes import RecordedSize
from .run_inputs_error import RunInputsError
from .run_inputs_image import LazyImage
from .run_inputs_text import _no_z_text, _whole_volume_text
from .run_inputs_window import _check_planes, _coordinate, _mapping

if TYPE_CHECKING:
    from .run_inputs import Fov


class PlaneInputs:
    """The plane reads of ``RunInputs``; they use its ``_entry``, ``_checked`` and ``_fov``."""

    def pixel_sizes(self, fov: Fov | str) -> dict[str, RecordedSize]:
        """Return the recorded size of one step along X, Y, Z and T, by role (ADR 0010 VC4).

        Each has its value, unit and source: ``"header"`` (the image's metadata),
        ``"stated"`` (``calibration.csv``), ``"pixels"`` (stated as deliberately
        uncalibrated, no value) or ``"unknown"`` (nothing gives a size: no value, no unit), and
        its ``reason``: ``"W_AXIS_UNCALIBRATED"`` for an ``X`` or ``Y`` without a length, and
        for a ``Z`` without one on a volume; None otherwise (always for ``T``, and for the
        ``Z`` of a plane image). The one place consumers read calibration from. Nothing is
        guessed: an unknown step is never 0, 1 or another axis's size.
        """
        entry = self._entry(fov)
        return size_view(entry.pixel_sizes, entry.volume)

    def read_plane(
        self,
        fov: Fov | str,
        z: int | None = None,
        t: int = 0,
        *,
        memory_limit: int = DEFAULT_MEMORY_LIMIT,
    ) -> np.ndarray:
        """Read one plane, every channel, as a ``(C, Y, X)`` array of the stored values.

        ``z`` has no default index on a volume (Spec ADR 0010 B2): a call without it on an
        image whose ``z_count`` > 1 is refused, never read as slice 0. On a plane image a
        missing ``z`` reads ``z = 0``.

        Raises
        ------
        TypeError
            If ``z`` or ``t`` is not a whole number (a ``plane_id`` is not a coordinate).
        RunInputsError
            If the image changed since the run, or ``z`` is omitted on a volume.
        IndexError
            If ``z`` or ``t`` is outside the image.
        PlaneMemoryError
            If reading the plane whole, every channel, needs more working memory than
            ``memory_limit``: the decoded page, its encoded bytes and the ``(C, Y, X)``
            result (for OME-Zarr, also the plane zarr returns). Nothing is decoded then.
        """
        if z is None:
            z = self._default_z(self._entry(fov))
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

        On a volume it is refused unless ``volume=True``, which states that the caller reads a
        whole volume (Spec ADR 0010 B2): a consumer whose ``volume_support`` is not
        ``volumes`` never passes it. Its first plane is read with an explicit ``z = 0``.

        Raises
        ------
        RunInputsError
            For a volume without ``volume=True``, naming the image, its ``z_count`` and the fix.
        """
        if not isinstance(volume, bool):
            raise TypeError(f"volume must be True or False, not {volume!r}")
        entry = self._checked(fov)
        found = self._fov(entry)
        if found.volume and not volume:
            raise RunInputsError(_whole_volume_text(entry.relative_path, found.z_count))
        first = self.read_plane(fov, z=0)
        shape = (found.t_count, found.z_count, *first.shape)
        return LazyImage(self, entry.relative_path, shape, first.dtype)

    @staticmethod
    def _default_z(entry: FileEntry) -> int:
        """Return ``z = 0`` for a plane image; refuse an omitted ``z`` on a volume (B2)."""
        if entry.volume:
            raise RunInputsError(_no_z_text(entry.relative_path, entry.z_count or 1))
        return 0
