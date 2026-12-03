"""Statistics of a run, refused for volumes: ``RunInputs.histograms``, ``image_qc`` (ADR 0010).

Histograms, normalization and QC metrics are **not computed** for a volume (an image whose
confirmed ``Z`` has more than one slice; Spec ADR 0010 VZ2): it has no row in the histogram
table and none in the QC table, and its manifest entry records ``plane_statistics =
"not_computed_volume"``. A consumer that asks for them gets a coded refusal, never missing data
treated as absent, an empty result, zeros or the per-plane values of its slices
(:class:`VolumeStatisticsNotComputedError`, ``VOLUME_STATISTICS_NOT_COMPUTED``, built by
:func:`refuse_volume_statistics` only). The entry points (VC6), mixed into
:class:`.run_inputs.RunInputs`:

- ``histograms(fovs=None)``: the rows of the named images (``Fov`` or image paths), in table
  order, any volume among them refused; with no argument every row on a run with no volume,
  refused on a run with any volume, naming every one;
- ``image_qc(fovs=None)``: the QC rows, with the same semantics;
- ``require_plane_statistics(fovs)``: the check alone, which a consumer calls **before**
  fitting, loading, applying or reusing a normalization (any ADR 0011 scope, ``patch``
  included) and before computing, reading or reusing a QC metric.

The arguments are an iterable of ``Fov`` or image paths, each an image of the run: empty or a
FOV named twice is ``ValueError``; an unknown one ``RunInputsError`` naming it. A run of
volumes only has no table: every call is refused (VC1).

The rows are checked against the manifest when read (VC3): a plane image has exactly one row
per time point at ``z = 0`` (with its channels), a volume none, and no row names another image;
the QC rows cover each histogram row's channels and nothing else.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from morphobricks_normalization.records import PlaneRecord

from .image_qc_table import ImageQcFormatError, QcRow, read_image_qc
from .manifest import FileEntry, RunManifest
from .run.generation import published_path
from .run_inputs_checks import check_sha
from .run_inputs_error import RunInputsError

if TYPE_CHECKING:
    from .run_inputs import Fov

CODE = "VOLUME_STATISTICS_NOT_COMPUTED"
HISTOGRAMS = "histograms"
NORMALIZATION = "normalization"
QC = "qc"
WHAT = (HISTOGRAMS, NORMALIZATION, QC)
"""What a refusal is about (``VolumeStatisticsNotComputedError.what``)."""
SUBJECTS = {
    HISTOGRAMS: ("Plane histograms are", "plane histograms"),
    NORMALIZATION: ("Normalization is", "normalization"),
    QC: ("QC metrics are", "QC metrics"),
}
"""How the refusal names what is not computed (owner answer of 2 December 2026, VZ33)."""
LISTED = 10
"""Volumes named one per line in the refusal before ``... and m more``."""


class VolumeStatisticsNotComputedError(RunInputsError):
    """``VOLUME_STATISTICS_NOT_COMPUTED``: statistics of a volume were asked for (ADR 0010 VC6).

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
        """Pickle with what and the volumes."""
        return (type(self), (str(self), self.what, self.volumes))


def refuse_volume_statistics(
    volumes: Iterable[tuple[tuple[str, str, str, str], str, int]], what: str
) -> VolumeStatisticsNotComputedError:
    """Return the one ``VOLUME_STATISTICS_NOT_COMPUTED`` refusal: the only constructor.

    Parameters
    ----------
    volumes
        Each volume concerned as ``(fov_key, path, z_count)``.
    what
        ``"histograms"``, ``"normalization"`` or ``"qc"``.
    """
    if what not in WHAT:
        raise ValueError(f"what must be one of {WHAT}, not {what!r}")
    found = tuple(sorted((tuple(key), path, count) for key, path, count in volumes))
    shown = "\n".join(
        f"  - {key!r}: {Path(path).name}, {count} Z planes" for key, path, count in found[:LISTED]
    )
    more = f"\n  ... and {len(found) - LISTED} more" if len(found) > LISTED else ""
    subject, noun = SUBJECTS[what]
    message = (
        f"{subject} not computed for volumes; this request names {len(found)} volume(s):\n"
        f"{shown}{more}\nPer-volume statistics are not implemented yet (not computed: "
        f"volume). Name plane images only, or analyse these volumes without {noun} ({CODE})."
    )
    return VolumeStatisticsNotComputedError(message, what, found)


def check_rows(records: Sequence[PlaneRecord], manifest: RunManifest) -> None:
    """Refuse histogram rows that do not cover exactly the planes of the plane images (VC3).

    Raises
    ------
    RunInputsError
        A row naming no plane image of the manifest (a volume, or no image), a plane image
        without exactly one row per time point at ``z = 0``, or a duplicate row.
    """
    entries = {e.relative_path: e for e in manifest.files}
    seen: dict[str, list[tuple[int, int]]] = {}
    for record in records:
        entry = entries.get(record.source_relative_path)
        if entry is None or entry.volume:
            what = "a volume" if entry is not None else "no image of the run"
            raise RunInputsError(
                f"The histogram table has the row {record.plane_id} of "
                f"{record.source_relative_path}, which is {what}: a volume has no row "
                "(not computed: volume). Run preprocessing again."
            )
        seen.setdefault(record.source_relative_path, []).append((record.t, record.z))
    for path, entry in entries.items():
        expected = [] if entry.volume else [(t, 0) for t in range(entry.t_count or 1)]
        if sorted(seen.get(path, [])) != expected:
            raise RunInputsError(
                f"The histogram table's rows of {path} are not one per time point at z = 0 "
                f"(t_count = {entry.t_count}): it is not the table of this run. Run "
                "preprocessing again."
            )


def check_qc_rows(rows: Sequence[QcRow], records: Sequence[PlaneRecord]) -> None:
    """Refuse QC rows that are not exactly one per channel of each histogram row (VC3, P90)."""
    expected = sorted(QcRow.identity_of(r, c) for r in records for c in r.channels)
    if sorted(row.identity for row in rows) != expected:
        raise RunInputsError(
            "The image QC table does not hold exactly one row per channel of each plane of the "
            "plane images (a volume has none): it is not the QC table of this run. Run "
            "preprocessing again."
        )


class StatisticsInputs:
    """The statistics entry points of ``RunInputs`` (Spec ADR 0010 VC6)."""

    output_folder: Path
    manifest: RunManifest
    _records: tuple[PlaneRecord, ...]

    def fovs(self) -> tuple[Fov, ...]:  # pragma: no cover - RunInputs provides it
        """Return every position (``RunInputs``)."""
        raise NotImplementedError

    def histograms(self, fovs: Iterable[Fov | str] | None = None) -> tuple[PlaneRecord, ...]:
        """Return the histogram rows of plane images, in table order; volumes are refused.

        Parameters
        ----------
        fovs
            The images (``Fov`` or image paths) whose rows to return; None: every row, on a
            run with no volume only.

        Raises
        ------
        VolumeStatisticsNotComputedError
            For any volume among ``fovs``, for ``fovs=None`` on a run with any volume (naming
            every one), and for every call on a run of volumes only.
        ValueError, RunInputsError
            For ``fovs`` empty, naming an image twice, or naming one the run does not have.
        """
        paths = self._statistics_paths(fovs, HISTOGRAMS)
        return tuple(r for r in self._records if r.source_relative_path in paths)

    def image_qc(self, fovs: Iterable[Fov | str] | None = None) -> tuple[QcRow, ...]:
        """Return the image QC rows of plane images, in table order (contract §19).

        The table is read and checked when called: its SHA-256 is the one the run recorded,
        and it holds exactly one row per channel of each histogram row. Same arguments and
        refusals as :meth:`histograms`, with ``what = "qc"``.
        """
        paths = self._statistics_paths(fovs, QC)
        recorded = self.manifest.image_qc or {}
        table = published_path(self.output_folder, recorded["file"], recorded["sha256"])
        check_sha(table, recorded["sha256"])
        try:
            rows = read_image_qc(table)
        except ImageQcFormatError as exc:
            raise RunInputsError(f"The image QC table cannot be used: {exc}") from exc
        check_qc_rows(rows, self._records)
        return tuple(row for row in rows if row.relative_path in paths)

    def require_plane_statistics(self, fovs: Iterable[Fov | str]) -> None:
        """Refuse the statistics of any volume among ``fovs``; return None otherwise.

        A consumer calls it, with the FOVs of the selection concerned, before fitting
        (from rows or from pixels, at every scope, ``patch`` included), loading, applying or
        reusing a normalization, and before computing, reading or reusing a QC metric (VC6).

        Raises
        ------
        VolumeStatisticsNotComputedError
            ``what = "normalization"``, naming every volume among ``fovs``.
        ValueError, RunInputsError
            As :meth:`histograms`; ``fovs`` is required.
        """
        if fovs is None:
            raise ValueError("require_plane_statistics needs the FOVs of the selection concerned")
        self._statistics_paths(fovs, NORMALIZATION)

    def _statistics_paths(self, fovs: Iterable[Fov | str] | None, what: str) -> set[str]:
        """Return the image paths asked for, refusing volumes (and every call with no table)."""
        entries = {e.relative_path: e for e in self.manifest.files}
        if fovs is None:
            chosen = list(entries)
        else:
            chosen = [f if isinstance(f, str) else f.relative_path for f in fovs]
            _check_named(chosen, entries)
        # A run of volumes only has no table (VC1): every call names only volumes, so is refused.
        volumes = [entries[path] for path in chosen if entries[path].volume]
        if volumes:
            raise refuse_volume_statistics(_named(volumes), what)
        return set(chosen)


def _check_named(chosen: list[str], entries: dict[str, FileEntry]) -> None:
    """Refuse an empty list, an image named twice, or one the run does not have."""
    if not chosen:
        raise ValueError("fovs is empty: name at least one image, or leave it unset (None)")
    twice = sorted({path for path in chosen if chosen.count(path) > 1})
    if twice:
        raise ValueError(f"fovs names {twice[0]!r} twice")
    unknown = sorted(path for path in chosen if path not in entries)
    if unknown:
        raise RunInputsError(f"{unknown[0]} is not an image of this run.")


def _named(volumes: Iterable[FileEntry]) -> list[tuple[tuple[str, str, str, str], str, int]]:
    """Return each volume as ``(fov_key, path, z_count)``."""
    return [((*v.labels, v.position_id or ""), v.relative_path, v.z_count or 1) for v in volumes]
