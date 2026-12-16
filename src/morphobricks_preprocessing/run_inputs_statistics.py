"""The plane statistics of a run for other bricks: ``histograms`` and ``image_qc`` (ADR 0010 VC6).

Histograms, normalization and QC metrics are not computed for a volume (an image whose confirmed
``Z`` has more than one slice). Asking for them is refused with
``VOLUME_STATISTICS_NOT_COMPUTED`` (:func:`refuse_volume_statistics`, the only constructor): never
an empty result, zeros or the values of single slices. The entry points, mixed into
:class:`.run_inputs.RunInputs`:

- ``histograms(fovs=None)`` and ``image_qc(fovs=None)``: the rows of the images named, or of the
  whole run when it holds no volume;
- ``require_plane_statistics(fovs)``: the check alone. A brick calls it before it fits, loads,
  applies or reuses a normalization, and before it computes or reuses a QC metric;
- ``for_image(fov)``: the run with the histogram rows of one image only, small enough to send to
  a worker process. It refuses what would need the rows of the others.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar

from morphobricks_normalization.records import PlaneRecord

from .image_qc_table import QcRow
from .manifest import FileEntry, RunManifest
from .manifest_volume import VOLUME
from .run_inputs_checks import read_run_image_qc
from .run_inputs_error import RunInputsError

if TYPE_CHECKING:
    from .run_inputs import Fov, RunInputs

Opened = TypeVar("Opened", bound="RunInputs")

CODE = "VOLUME_STATISTICS_NOT_COMPUTED"
HISTOGRAMS, NORMALIZATION, QC = "histograms", "normalization", "qc"
SUBJECTS = {
    HISTOGRAMS: ("Plane histograms are", "plane histograms"),
    NORMALIZATION: ("Normalization is", "normalization"),
    QC: ("QC metrics are", "QC metrics"),
}
"""What a refusal is about, and how it names it (Spec ADR 0010 VZ33)."""
LISTED = 10
"""Volumes named one per line in the refusal before ``... and m more``."""


class VolumeStatisticsNotComputedError(RunInputsError):
    """``VOLUME_STATISTICS_NOT_COMPUTED``: plane statistics of a volume were asked for.

    Attributes
    ----------
    what
        ``"histograms"``, ``"normalization"`` or ``"qc"``.
    volumes
        Each volume concerned as ``(fov_key, path, z_count)``, sorted by FOV key then path.
    """

    code = CODE

    def __init__(self, message: str, what: str, volumes: tuple) -> None:
        super().__init__(message)
        self.what = what
        self.volumes = volumes

    def __reduce__(self) -> tuple:
        """Pickle with what and the volumes, so a worker process can raise it to its parent."""
        return (type(self), (str(self), self.what, self.volumes))


def refuse_volume_statistics(
    volumes: Iterable[tuple[tuple[str, str, str, str], str, int]], what: str
) -> VolumeStatisticsNotComputedError:
    """Return the ``VOLUME_STATISTICS_NOT_COMPUTED`` refusal, to be raised.

    Parameters
    ----------
    volumes
        Each volume concerned as ``(fov_key, path, z_count)``; at least one.
    what
        ``"histograms"``, ``"normalization"`` or ``"qc"``.
    """
    if what not in SUBJECTS:
        raise ValueError(f"what must be one of {tuple(SUBJECTS)}, not {what!r}")
    found = tuple(sorted((tuple(key), path, count) for key, path, count in volumes))
    if not found:
        raise ValueError("a refusal names at least one volume")
    lines = [f"  - {key!r}: {Path(path).name}, {z} Z planes" for key, path, z in found[:LISTED]]
    if len(found) > LISTED:
        lines.append(f"  ... and {len(found) - LISTED} more")
    subject, noun = SUBJECTS[what]
    shown = "\n".join(lines)
    message = (
        f"{subject} not computed for volumes; this request names {len(found)} volume(s):\n"
        f"{shown}\nPer-volume statistics are not implemented yet (not computed: volume). Name "
        f"plane images only, or analyse these volumes without {noun} ({CODE})."
    )
    return VolumeStatisticsNotComputedError(message, what, found)


class StatisticsInputs:
    """The plane statistics of ``RunInputs`` (they use its ``_entry``)."""

    output_folder: Path
    manifest: RunManifest
    _records: tuple[PlaneRecord, ...]
    _only: str | None

    def histograms(self, fovs: Iterable[Fov | str] | None = None) -> tuple[PlaneRecord, ...]:
        """Return the histogram rows of plane images, in table order, as read at open.

        Parameters
        ----------
        fovs
            The images (``Fov`` or image path); None for every image of the run.

        Raises
        ------
        VolumeStatisticsNotComputedError
            When a volume is among ``fovs``, or anywhere in the run for None. It names them.
        ValueError
            When ``fovs`` is empty or names an image twice.
        RunInputsError
            For an image the run does not have, or one :meth:`for_image` left out.
        """
        paths = self._statistics_paths(fovs, HISTOGRAMS)
        return tuple(r for r in self._records if r.source_relative_path in paths)

    def image_qc(self, fovs: Iterable[Fov | str] | None = None) -> tuple[QcRow, ...]:
        """Return the image QC rows of plane images, in table order.

        ``image_qc.csv`` is read when called, its SHA-256 and rows checked against the run. The
        argument and the refusals are :meth:`histograms`'.

        Raises
        ------
        RunFolderError
            ``RUN_FOLDER_STALE`` when the table is missing or is not the one the run wrote.
        RunInputsError
            Also when it cannot be read or misses a row of these images, or for a run of an old
            version that records no such table.
        """
        paths = self._statistics_paths(fovs, QC)
        rows = read_run_image_qc(self.output_folder, self.manifest, self._records, paths)
        return tuple(rows)

    def require_plane_statistics(self, fovs: Iterable[Fov | str]) -> None:
        """Refuse a volume among ``fovs``: call it before any normalization or QC metric.

        That is before fitting (from rows or pixels, at any scope), loading, applying or reusing
        a normalization, and before computing, reading or reusing a QC metric.

        Raises
        ------
        VolumeStatisticsNotComputedError, ValueError, RunInputsError
            As :meth:`histograms`; ``fovs`` cannot be None.
        """
        if fovs is None:
            raise ValueError("require_plane_statistics needs the images concerned, not None")
        self._statistics_paths(fovs, NORMALIZATION)

    def for_image(self: Opened, fov: Fov | str) -> Opened:
        """Return this run with the histogram rows of one image only, to send to a worker.

        The rows of every image make a large run heavy to copy to each process. Planes, masks,
        objects and pixel sizes are read through the copy exactly as through the whole run. What
        needs the rows of other images is refused: ``fovs()`` and what is built on it
        (``resolve_request``, ``repeat_groups``), and the statistics of another image.

        Raises
        ------
        RunInputsError
            For an image the run does not have, or another one than such a copy holds.
        """
        path = self._entry(fov).relative_path
        self._refuse_left_out({path})
        own = tuple(r for r in self._records if r.source_relative_path == path)
        return replace(self, _records=own, _only=path)

    def _statistics_paths(self, fovs: Iterable[Fov | str] | None, what: str) -> set[str]:
        """Return the image paths asked for, refusing volumes."""
        if fovs is None:
            chosen = list(self.manifest.files)
        elif isinstance(fovs, str):
            raise TypeError(f"fovs takes a list of images, not one path: write [{fovs!r}]")
        else:
            chosen = [self._entry(fov) for fov in fovs]
        paths = {entry.relative_path for entry in chosen}
        if not chosen:
            raise ValueError("fovs is empty: name at least one image, or leave it out")
        if len(paths) != len(chosen):
            named = [entry.relative_path for entry in chosen]
            twice = min(path for path in paths if named.count(path) > 1)
            raise ValueError(f"fovs names {twice} twice")
        if volumes := [_named(entry) for entry in chosen if entry.image_kind == VOLUME]:
            raise refuse_volume_statistics(volumes, what)
        self._refuse_left_out(paths)
        return paths

    def _refuse_left_out(self, paths: set[str] | None = None) -> None:
        """Refuse a copy of :meth:`for_image` asked for another image (None: for every image)."""
        if self._only is not None and paths != {self._only}:
            raise RunInputsError(
                f"This copy of the run holds the histogram rows of {self._only} only "
                "(RunInputs.for_image): ask the run it was made from."
            )


def _named(entry: FileEntry) -> tuple[tuple[str, str, str, str], str, int]:
    """Return a volume as ``(fov_key, path, z_count)``."""
    return (*entry.labels, entry.position_id or ""), entry.relative_path, entry.z_count
