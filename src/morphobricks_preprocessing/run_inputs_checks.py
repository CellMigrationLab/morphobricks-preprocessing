"""The file checks of :meth:`.run_inputs.RunInputs.open` that refuse with a ``RUN_FOLDER_*`` code.

Moved from :mod:`.run_inputs` (Spec ADR 0007, J2-0): a file the manifest records, changed or gone
since the run, is ``RUN_FOLDER_STALE``; every recorded image missing where the run read it is
``RUN_FOLDER_MOVED``; a conversion record of another version is ``RUN_FOLDER_VERSION``. Only
headers, fingerprints and SHA-256s are read here, and the histogram table (:func:`read_records`,
moved from :mod:`.run_inputs`).

Whether an open verifies content is :func:`verifying` (``RunInputs.open(..., verify_content=)``);
an image whose fingerprint differs is refused by :func:`refuse_stale_images`, which, when the
open verifies content, hashes those images alone to tell a touched one from a changed one
(owner, 1 December 2026). Such an open also hashes every mask (:func:`refuse_rewritten_masks`),
and :func:`refuse_changed_since_opened` compares images and masks again when a brick has finished
reading (owner, 24 December 2026).
"""

from __future__ import annotations

import json
import os
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar

from morphobricks_normalization.parquet_io import read_with_content_sha256
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.table_format import (
    EARLIER_FILENAME,
    SCHEMA_VERSION,
    PlaneHistogramsError,
)

from .content_memo import ContentMemo
from .conversion_check import conversion_problem
from .conversion_record import RECORD_FILENAME, RECORD_VERSION
from .image_qc import QC_VERSION
from .image_qc_table import ImageQcFormatError, QcRow, coverage_problem, read_image_qc
from .manifest import FileEntry, RunManifest, file_sha256
from .manifest_versions import CLOSED_VERSIONS, CONTENT_KEY, is_later
from .open_checks import RELATIVE, Checking, counted
from .run.generation import published_path
from .run_folder_errors import (
    run_folder_content_not_recorded,
    run_folder_moved,
    run_folder_stale,
    run_folder_version,
    strongest_reason,
)
from .run_inputs_error import RunInputsError
from .source_content import changed_reason, current_content, stale_reasons

if TYPE_CHECKING:
    from .run_inputs import RunInputs

Opened = TypeVar("Opened", bound="RunInputs")


def check_sha(path: Path, expected: str) -> None:
    """Refuse a file whose SHA-256 is not the one the manifest recorded (``RUN_FOLDER_STALE``)."""
    if not path.exists():
        raise run_folder_stale([path.name], "fingerprint")
    if file_sha256(path) != expected:
        raise run_folder_stale([path.name], "content")


QC_REBUILT = (
    "It is rebuilt by running preprocessing again into the same output folder: every image is "
    "read again, and the same images give the same intensities."
)
"""How a run folder gets its image QC table back (:func:`.run.reuse._load_previous_qc`)."""
QC_NEWER = (
    "A newer version of preprocessing made this run. Update morphobricks-preprocessing first. Do "
    "not run this version again into the same output folder: it would replace the newer run."
)
"""The same for a table of a later QC version, which running this version would replace."""


def check_image_qc(inputs: Opened) -> Opened:
    """Return a run read, refused when its image QC table is gone, changed or incomplete.

    Versions 8 and 7 only (Spec ADR 0010 VC3): missing rows are never read as images without a
    problem (P90). An older run opens as before: its table is not looked at. A table of another
    ``qc_version`` must be the file the run wrote, but its rows are not read: this version does
    not know them, and an update must not make a good run unreadable.
    """
    manifest = inputs.manifest
    if manifest.manifest_version in CLOSED_VERSIONS and manifest.image_qc is not None:
        if manifest.image_qc["qc_version"] == QC_VERSION:
            read_run_image_qc(inputs.output_folder, manifest, inputs._records)
        else:
            _image_qc_file(inputs.output_folder, manifest.image_qc)
    return inputs


def read_run_image_qc(
    output: Path,
    manifest: RunManifest,
    records: Sequence[PlaneRecord],
    images: Collection[str] | None = None,
) -> list[QcRow]:
    """Read a run's image QC table, refused when it is gone, changed or incomplete.

    ``images`` are the paths whose rows must be complete (``records`` may hold only theirs);
    None for every row of both tables.
    """
    if manifest.image_qc is None:
        raise RunInputsError(f"This run records no image QC table. {QC_REBUILT}")
    name, found = manifest.image_qc["file"], manifest.image_qc["qc_version"]
    path = _image_qc_file(output, manifest.image_qc)
    if found != QC_VERSION:
        raise RunInputsError(
            f"The image QC table {name} is of QC version {found}; this version of preprocessing "
            f"reads QC version {QC_VERSION}. {_qc_fix(manifest.image_qc)}"
        )
    try:
        rows = read_image_qc(path)
    except ImageQcFormatError as exc:
        raise RunInputsError(f"The image QC table cannot be read: {exc} {QC_REBUILT}") from exc
    checked = rows if images is None else [r for r in rows if r.relative_path in images]
    if images is not None:
        records = [r for r in records if r.source_relative_path in images]
    if problem := coverage_problem(checked, records):
        raise RunInputsError(f"The image QC table {name} {problem}. {QC_REBUILT}")
    return checked


def _qc_fix(entry: Mapping) -> str:
    """Return what to do about a run's image QC table, by the QC version the run records."""
    return QC_NEWER if is_later(entry["qc_version"], QC_VERSION) else QC_REBUILT


def _image_qc_file(output: Path, entry: Mapping) -> Path:
    """Return the image QC table a run recorded; refuse one that is gone or changed since."""
    name, recorded, fix = entry["file"], entry["sha256"], _qc_fix(entry)
    path = published_path(output, name, recorded)
    if not path.exists():
        note = f"The image QC table {name} is missing. {fix}"
        raise run_folder_stale([name], "fingerprint", note=note)
    if file_sha256(path) != recorded:
        note = f"The image QC table {name} is not the one this run wrote. {fix}"
        raise run_folder_stale([name], "content", note=note)
    return path


def check_calibration(path: Path, expected: str | None) -> None:
    """Refuse a ``calibration.csv`` changed, removed or added since the run."""
    if expected is not None:
        check_sha(path, expected)
    elif path.exists():
        raise run_folder_stale([path.name], "added")


def refuse_moved(root: Path, paths: list[str], what: str) -> None:
    """Refuse with ``RUN_FOLDER_MOVED`` when none of the recorded ``paths`` is under ``root``."""
    if paths and not any((root / path).exists() for path in paths):
        raise run_folder_moved(len(paths), root, what)


def check_conversion(root: Path, manifest: RunManifest) -> None:
    """Refuse a changed or gone conversion record, or a copy changed since it was written.

    A record changed or gone since the run is ``RUN_FOLDER_STALE``, one of another version
    ``RUN_FOLDER_VERSION``; the other problems keep their own text (no ADR 0007 code).
    """
    expected = manifest.conversion_record_sha256
    if expected is not None:
        record = root / RECORD_FILENAME
        check_sha(record, expected)
        found = conversion_record_version(record)
        if found is not None and found != RECORD_VERSION:
            raise run_folder_version(record, "conversion record", found, RECORD_VERSION)
    paths = [e.relative_path for e in manifest.files]
    problem = conversion_problem(
        root,
        manifest.conversion_record_sha256,
        paths,
        manifest.projection,
        [(m["image"], m["path"]) for m in (manifest.masks or {}).get("files", [])],
    )
    if problem is not None:
        raise RunInputsError(problem)


def conversion_record_version(path: str | os.PathLike) -> object | None:
    """Return the ``record_version`` a conversion record file holds, as written.

    None when the file cannot be read as a JSON object with that key: :func:`read_record`
    then says why. Only the version is read, so ``RunInputs.open`` can refuse a record of
    another version as ``RUN_FOLDER_VERSION`` (Spec ADR 0007) before anything else of it.
    """
    try:
        data = json.loads(Path(path).read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return data.get("record_version") if isinstance(data, dict) else None


def verifying(manifest: RunManifest, output: Path, verify_content: object) -> bool:
    """Return whether an open verifies the images' content (``RunInputs.open``'s argument).

    None follows the run (``settings.verify_content``); True is refused
    (``RUN_FOLDER_CONTENT_NOT_RECORDED``, paths the run folder) for a run that recorded no
    content SHA-256; anything but a bool or None is a ``TypeError``.
    """
    if verify_content is None:
        return manifest.settings.verify_content
    if not isinstance(verify_content, bool):
        raise TypeError(f"verify_content must be True, False or None, not {verify_content!r}")
    if verify_content and not manifest.settings.verify_content:
        raise run_folder_content_not_recorded(output)
    return verify_content


def refuse_stale_images(
    changed: Sequence[FileEntry], root: Path, memo: ContentMemo | None, verify: bool
) -> None:
    """Refuse images whose fingerprint differs: ``RUN_FOLDER_STALE`` with each one's reason.

    With ``verify`` (the open verifies content) these images, and only these, are hashed
    (:func:`.source_content.stale_reasons`): ``touched``, ``content`` or ``fingerprint``;
    otherwise every one is ``fingerprint`` and nothing is read whole.
    """
    paths = sorted(entry.relative_path for entry in changed)
    reasons = stale_reasons(changed, root, memo) if verify else "fingerprint"
    raise run_folder_stale(paths, reasons)


def refuse_stale_masks(
    changed: Sequence[Mapping], where: Callable[[Mapping], Path | None], verify: bool
) -> None:
    """Refuse masks whose fingerprint differs, with each one's reason, as for images (#609).

    With ``verify`` (the open verifies content) these masks, and only these, are hashed, when
    the run recorded their content (manifest version 8).
    """
    reasons = {}
    for mask in changed:
        path = where(mask) if verify else None
        reasons[mask["path"]] = changed_reason(mask.get(CONTENT_KEY), path)
    raise run_folder_stale(sorted(reasons), reasons)


def refuse_rewritten_masks(
    recorded: Sequence[Mapping], where: Callable[[Mapping], Path | None], memo: ContentMemo | None
) -> None:
    """Refuse masks whose content SHA-256 is not the run's, their fingerprint being the run's.

    As for images (owner, 24 December 2026). A mask of a run made before manifest version 8
    recorded no content: it is not hashed, and not refused.
    """
    kept = [mask for mask in recorded if CONTENT_KEY in mask]
    changed = [m["path"] for m in kept if _other_content(m[CONTENT_KEY], where(m), memo)]
    if changed:
        raise run_folder_stale(sorted(changed), "content")


def _other_content(recorded: str, path: Path | None, memo: ContentMemo | None = None) -> bool:
    """Return whether a file's content SHA-256 now is not the recorded one, or cannot be taken."""
    return path is None or current_content(path, memo) != recorded


def refuse_changed_since_opened(inputs: RunInputs, checking: Checking) -> None:
    """Refuse every image and mask that is not as the run recorded it, all named together.

    What :meth:`.run_inputs.RunInputs.refuse_changed_content` does. No SHA-256 is reused. A file
    only touched (its content is the recorded one) is accepted here, not when a run is opened.
    """
    verify, found = inputs.manifest.settings.verify_content, []
    for entry in counted(checking, "contents" if verify else "images", inputs.files, RELATIVE):
        path = inputs.experiment_root / entry.relative_path
        reason = _reason_now(
            inputs._unchanged(entry), entry.content_sha256 if verify else None, path
        )
        found.append((entry.relative_path, reason))
    masks = (inputs.manifest.masks or {}).get("files", ())
    for mask in counted(checking, "masks", masks, lambda m: m["path"]):
        sha = mask.get(CONTENT_KEY) if verify else None
        reason = _reason_now(inputs._mask_unchanged(mask), sha, inputs._mask_path(mask))
        found.append((mask["path"], reason))
    why = defaultdict(list)  # an image and a mask may have the same relative path
    for path, reason in found:
        if reason is not None:
            why[path].append(reason)
    if why:
        reasons = {path: strongest_reason(why[path]) for path in sorted(why)}
        raise run_folder_stale(list(reasons), reasons, at_end=True)


def _reason_now(unchanged: bool, recorded: str | None, path: Path | None) -> str | None:
    """Return why a file is stale, None when it is not (``unchanged``: by its fingerprint)."""
    if not unchanged:
        reason = changed_reason(recorded, path)
        return None if reason == "touched" else reason
    return "content" if recorded is not None and _other_content(recorded, path) else None


def check_table_version(output: Path, manifest: RunManifest) -> None:
    """Refuse a run whose histogram table is not schema version 6, before looking for it.

    A version 5 manifest (still readable, owner decision 10) names ``plane_histograms.csv``,
    which no reader of this release reads (Spec ADR 0008 PQ7): ``RUN_FOLDER_VERSION`` with the
    fix, run preprocessing again into the same folder (it recomputes the table). Nothing is
    converted.
    """
    if manifest.schema_version != str(SCHEMA_VERSION):
        name = EARLIER_FILENAME if manifest.histogram_table_content_sha256 is None else ""
        raise run_folder_version(
            output / (name or "plane_histograms.parquet"),
            "histogram table",
            manifest.schema_version,
            str(SCHEMA_VERSION),
        )


def read_records(table: Path, manifest: RunManifest) -> tuple[PlaneRecord, ...]:
    """Read the histogram table (schema version 6); each row's channels are its entry's.

    The table must pass every check of normalization's reader (Spec ADR 0008 PQ4) and have the
    content digest the manifest records (PQ6; its file SHA-256 was checked before). A table of
    another version, another content, or rows whose channel IDs are not the ones the manifest
    recorded for their image are refused: nothing is converted or relabelled.
    """
    check_table_version(table.parent, manifest)
    try:
        read, content = read_with_content_sha256(table)
    except PlaneHistogramsError as exc:
        raise RunInputsError(f"The histogram table cannot be used: {exc}") from exc
    check_content(table, content, manifest)
    records = read.records
    recorded = recorded_channels(manifest)
    for record in records:
        if record.channels != recorded.get(record.source_relative_path):
            raise other_channels(record, recorded)
    check_row_planes(((r.source_relative_path, r.t, r.z) for r in records), manifest)
    return tuple(records)


def check_row_planes(rows: Iterable[tuple[str, int, int]], manifest: RunManifest) -> None:
    """Refuse rows that are not exactly one per time point of each image (Spec ADR 0010 VC3).

    Parameters
    ----------
    rows
        ``(image path, t, z)`` of every row of the histogram table.
    manifest
        The run manifest: a plane image has one row for each ``t`` at ``z = 0``.

    Raises
    ------
    RunInputsError
        For a missing, duplicate or extra row, or a row naming no image of the run.
    """
    found: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for path, t, z in rows:
        found[path].append((t, z))
    expected = {e.relative_path: [(t, 0) for t in range(e.rows_expected)] for e in manifest.files}
    for path in sorted({*found, *expected}):
        if path not in expected:
            raise RunInputsError(
                f"The histogram table has rows of {path}, which is not an image of this run: it is "
                "not the table of the images this run records. Run preprocessing again."
            )
        if sorted(found.get(path, [])) != expected[path]:
            raise RunInputsError(
                f"The histogram table's rows of {path} are not exactly one per time point at "
                "z = 0: it is not the table of the images this run records. Run preprocessing "
                "again."
            )


def recorded_extent(entry: FileEntry) -> dict[str, int]:
    """Return ``z_count``, ``t_count`` and ``c_count`` as the manifest gives them (VC2).

    Never read from histogram rows. A version 6 manifest does not record them: its run refused
    every Z-stack, so each image has one slice, and its ``plane_count`` is its time points.
    """
    if entry.z_count is None:
        return {"z_count": 1, "t_count": entry.plane_count, "c_count": len(entry.channel_ids)}
    return {"z_count": entry.z_count, "t_count": entry.t_count, "c_count": entry.c_count}


def check_content(table: Path, content: str, manifest: RunManifest) -> None:
    """Refuse a table whose content digest is not the one the manifest records (PQ6)."""
    if content != manifest.histogram_table_content_sha256:
        raise RunInputsError(
            f"The histogram table {table} has the file the run manifest records but another "
            f"content digest ({content}; the manifest records "
            f"{manifest.histogram_table_content_sha256}). Run preprocessing again."
        )


def recorded_channels(manifest: RunManifest) -> dict[str, tuple[str, ...]]:
    """Return the channel IDs the manifest records for each image, by relative path."""
    return {entry.relative_path: tuple(entry.channel_ids) for entry in manifest.files}


def other_channels(record: PlaneRecord, recorded: Mapping[str, tuple[str, ...]]) -> RunInputsError:
    """Return the refusal of a row whose channels are not the ones recorded for its image."""
    return RunInputsError(
        f"The histogram table's row {record.plane_id} has the channels "
        f"{', '.join(record.channels)}, but the run manifest records "
        f"{', '.join(recorded.get(record.source_relative_path, ())) or 'none'} for its "
        "image. Run preprocessing again."
    )
