"""The mask helpers' lineage: records, digests, publication (Spec ADR 0005 BM12, BM15).

Every mask file written by ``RunInputs.binary_to_instances`` or ``RunInputs.classes_to_binary``
(:mod:`.mask_conversion`) has one line in ``mask_lineage.jsonl`` in its mask-type folder of the
masks folder. A line holds exactly the keys of :data:`LINE_KEYS`, in that order; its ``source``
and ``output`` hold :data:`FILE_KEYS`, with ``root`` always ``"masks"`` (paths relative to the
masks folder, with ``/``). A derived region mask (``RunInputs.he_tissue_mask``, BM15) has a line
of its own schema in the same file (:mod:`.lineage_schema`): the reader selects the schema by
``operation`` and refuses a key repeated in one object. :func:`content_sha256` is the digest of
a canonical header (sorted-key compact JSON of ``axes``, ``dtype`` and ``shape``, then one
newline byte) followed by the pixel bytes in stored axis order, C order and little-endian dtype:
never the file's bytes and never the run's fingerprint.

:func:`publish_output` publishes an output file and its line in three steps; the publication is
reader-consistent with rollback, not atomic: (1) the pixels go to a temporary file in the target
folder, synced and re-read to check their digest; (2) ``mask_lineage.jsonl`` is replaced by a
synced temporary file holding its previous lines plus the new one; (3) the temporary output is
renamed to its final name. A failure in (1) or (2) leaves no output, no line and no temporary
file; a failure raised in (3) restores the previous lines (the rollback). A process that dies
between (2) and (3) leaves a line whose output file does not exist: it is **pending**, and
readers stay consistent because :func:`published_lines` leaves it out and
:func:`roll_back_pending` removes it before the next publication of that output. Mask discovery
skips the lineage file and the temporary files (:func:`is_conversion_file`).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import tifffile

from ._io import give_output_mode, write_text_atomic
from .lineage_schema import (
    BM12_OPERATIONS,
    BM15_OPERATIONS,
    CORES_LINE_KEYS,
    CORES_OPERATION,
    FILE_KEYS,
    LINEAGE_ROOT,
    DuplicateKeyError,
    check_bm15,
    check_cores,
    parse_line,
)
from .plane_errors import PlaneReadError
from .tiff_pieces import series_array
from .tiff_runs import NOT_STORED, stores_nothing

LINEAGE_FILENAME = "mask_lineage.jsonl"
"""The lineage file of one mask-type folder: one JSON line per output file."""
TEMP_SUFFIX = ".conversion.tmp"
"""The ending of the helpers' temporary files (their names also start with a dot)."""
INSPECTION_FOLDER = "inspection"
"""The folder of a mask type that holds its tissue masks' pictures, ``<mask ID>/inspection``, marked
by its ``inspection.json`` (Spec ADR 0015 I1; :mod:`.he_tissue_inspection`): mask discovery skips
it."""
LINE_KEYS = (
    "source",
    "output",
    "operation",
    "connectivity",
    "class_value",
    "helper",
    "helper_version",
)


@dataclass(frozen=True)
class LineageLine:
    """One line of a lineage file: its text as stored and its parsed record."""

    text: str
    record: Mapping[str, object]

    @property
    def output_path(self) -> str:
        """The output file's path, relative to the masks folder."""
        return str(self.record["output"]["path"])


def is_conversion_file(name: str) -> bool:
    """Return True for the lineage file and the helpers' temporary files (never masks)."""
    return name == LINEAGE_FILENAME or (name.startswith(".") and name.endswith(TEMP_SUFFIX))


def little_endian(dtype: object) -> str:
    """Return a dtype's NumPy string in little-endian form (``"|u1"``, ``"<i4"``, ``"|b1"``)."""
    return np.dtype(dtype).newbyteorder("<").str


def content_sha256(pixels: np.ndarray, *, axes: str) -> str:
    """Return the lineage digest of a file's pixels, as stored with ``axes``.

    Parameters
    ----------
    pixels
        Every plane of the file as the reader returns it, in the stored axis order.
    axes
        The stored axis letters, one per dimension of ``pixels`` (``"YX"``, ``"TYX"``).

    Returns
    -------
    str
        The lower-case hex SHA-256 of the canonical header and the pixel bytes, so equal pixel
        bytes with another shape, axes or dtype give another digest.

    Raises
    ------
    ValueError
        When ``axes`` does not have one letter per dimension.
    """
    if len(axes) != pixels.ndim:
        raise ValueError(f"the axes {axes!r} do not name the {pixels.ndim} dimensions")
    dtype = little_endian(pixels.dtype)
    digest = digest_start(axes, dtype, pixels.shape)
    digest.update(np.ascontiguousarray(pixels, dtype=np.dtype(dtype)).tobytes())
    return digest.hexdigest()


def digest_start(axes: str, dtype: str, shape: Iterable[int]) -> hashlib._Hash:
    """Return the SHA-256 of :func:`content_sha256` fed its canonical header only.

    A caller that cannot hold the pixels feeds the rest itself, in stored axis order, C order
    and little-endian dtype (the tiled tissue mask's streamed digests, Spec ADR 0005 TM7).
    """
    header = json.dumps(
        {"axes": axes, "dtype": dtype, "shape": [int(n) for n in shape]},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(header.encode("utf-8") + b"\n")


def file_record(mask_id: str, path: str, axes: str, pixels: np.ndarray) -> dict:
    """Return the ``source`` or ``output`` object of a lineage line, keys in order."""
    digest = content_sha256(pixels, axes=axes)
    return digest_record(mask_id, path, axes, pixels.shape, little_endian(pixels.dtype), digest)


def digest_record(
    mask_id: str, path: str, axes: str, shape: Iterable[int], dtype: str, digest: str
) -> dict:
    """Return a ``source`` or ``output`` object from its shape, dtype and digest, keys in order."""
    return {
        "root": LINEAGE_ROOT,
        "mask_id": mask_id,
        "path": path,
        "axes": axes,
        "shape": [int(n) for n in shape],
        "dtype": dtype,
        "content_sha256": digest,
    }


def line_text(record: Mapping[str, object]) -> str:
    """Return a lineage record as its one line of JSON, with the newline."""
    return json.dumps(dict(record), ensure_ascii=False) + "\n"


def read_lineage(folder: Path) -> tuple[LineageLine, ...]:
    """Return every line of a mask-type folder's lineage file, pending ones included.

    The schema is selected by the line's ``operation`` (:mod:`.lineage_schema`): BM12's two
    operations select :data:`LINE_KEYS`, a BM15 rule operation selects
    :data:`.lineage_schema.BM15_LINE_KEYS` (:func:`.lineage_schema.check_bm15`).

    Raises
    ------
    ValueError
        For a line that is not a lineage record (other keys, another key order, an operation of
        neither schema), that repeats a key in one object, or whose ``source`` or ``output`` has
        a ``root`` the schema does not allow (``"masks"``; ``"experiment"`` for a BM15
        ``source`` only): it is named, never skipped.
    """
    path = Path(folder) / LINEAGE_FILENAME
    if not path.is_file():
        return ()
    text = path.read_text(encoding="utf-8")
    known, checked = _CHECKED.get(path, ("", ()))
    if not text.startswith(known):
        known, checked = "", ()
    lines = checked + _checked_lines(path, text[len(known) :], len(checked) + 1)
    if text.endswith("\n"):
        _CHECKED.clear()  # one folder's lines at most
        _CHECKED[path] = (text, lines)
    return tuple(LineageLine(line.text, _own_copy(line.record)) for line in lines)


_CHECKED: dict[Path, tuple[str, tuple[LineageLine, ...]]] = {}
"""The last lineage file read and its lines. A batch adds a line to the file for each image and
reads it several times: only what follows the same text is parsed (#468). The file itself is read
every time."""


def _own_copy(value: object) -> object:
    """Return a record's own copy: what a caller changes is not what the next caller reads."""
    if isinstance(value, dict):
        return {key: _own_copy(item) for key, item in value.items()}
    return [_own_copy(item) for item in value] if isinstance(value, list) else value


def _checked_lines(path: Path, added: str, first: int) -> tuple[LineageLine, ...]:
    """Return the lines of ``added``, checked (:func:`read_lineage`); ``first`` is its number."""
    lines = []
    for number, text in enumerate(added.splitlines(keepends=True), start=first):
        try:
            record = parse_line(text)
        except DuplicateKeyError as exc:
            raise ValueError(f"{path} line {number} is refused: {exc}") from None
        except ValueError:
            record = None
        operation = record.get("operation") if isinstance(record, dict) else None
        if isinstance(operation, str) and operation in BM15_OPERATIONS:
            check_bm15(record, f"{path} line {number}")
            lines.append(LineageLine(text, record))
            continue
        cores = operation == CORES_OPERATION
        if (
            not isinstance(record, dict)
            or tuple(record) != (CORES_LINE_KEYS if cores else LINE_KEYS)
            or not (cores or operation in BM12_OPERATIONS)
        ):
            raise ValueError(f"{path} line {number} is not a mask lineage record")
        for side in ("source", "output"):
            item = record[side]
            if not isinstance(item, dict) or tuple(item) != FILE_KEYS:
                raise ValueError(f"{path} line {number} has no complete {side} record")
            if item["root"] != LINEAGE_ROOT:
                raise ValueError(
                    f"{path} line {number} has the {side} root {item['root']!r}; a lineage "
                    f"path is relative to the masks folder ({LINEAGE_ROOT!r}) only"
                )
        if cores:
            check_cores(record, f"{path} line {number}")
        lines.append(LineageLine(text, record))
    return tuple(lines)


def published_lines(masks_root: Path, folder: Path) -> tuple[LineageLine, ...]:
    """Return a folder's lineage lines whose output file exists (pending lines left out)."""
    return tuple(line for line in read_lineage(folder) if (masks_root / line.output_path).is_file())


def without_line(masks_root: Path, folder: Path, paths: Iterable[str], operation: str) -> list[str]:
    """Return those of ``paths`` that no published line of ``operation`` in ``folder`` names."""
    lines = published_lines(masks_root, folder)
    named = {line.output_path for line in lines if line.record["operation"] == operation}
    return [path for path in paths if path not in named]


def conversion_outputs(
    masks_root: Path | None, paths: Iterable[str], recorded_types: Collection[str]
) -> set[str]:
    """Return the masks-folder paths that are published outputs of a mask type not recorded.

    A path counts when its mask-type folder (its first part), case-folded, is not in
    ``recorded_types`` and that folder's lineage file has a published line naming it as its
    output. A lineage file that cannot be read counts for nothing (its files stay listed).
    """
    if masks_root is None:
        return set()
    found: set[str] = set()
    by_type: dict[str, set[str]] = {}
    for path in paths:
        folder = path.split("/", 1)[0]
        if "/" not in path or folder.casefold() in recorded_types:
            continue
        if folder not in by_type:
            try:
                lines = published_lines(masks_root, masks_root / folder)
            except (OSError, ValueError):
                lines = ()
            by_type[folder] = {line.output_path for line in lines}
        if path in by_type[folder]:
            found.add(path)
    return found


def staging_prefix(relative: str) -> str:
    """Return the start of the hidden name an output's inspection pictures are staged under.

    The folder is written in the masks folder as ``<prefix><random hex>`` + :data:`TEMP_SUFFIX`
    (``he_tissue_inspection.stage``); the prefix is derived from ``relative`` alone, so the
    rollback of that output finds a folder a stopped process left behind.
    """
    digest = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    return f".{digest}.{INSPECTION_FOLDER}."


def remove_staged(masks_root: Path, relative: str) -> None:
    """Remove the staged inspection folders a stopped or failed publication of ``relative`` left."""
    for leftover in masks_root.glob(f"{staging_prefix(relative)}*{TEMP_SUFFIX}"):
        if leftover.is_dir() and not leftover.is_symlink():
            shutil.rmtree(leftover)
        else:
            leftover.unlink(missing_ok=True)


def roll_back_pending(masks_root: Path, relative: str) -> None:
    """Remove a pending line of one output and its leftover temporary files.

    The line was published but the process stopped before its output was renamed into place;
    removing it gives the same files and lines as a publication that never started. Staged
    inspection folders of the output (:func:`remove_staged`) are removed in every case, the
    output published or not.
    """
    remove_staged(masks_root, relative)
    target = masks_root / relative
    folder = masks_root / relative.split("/", 1)[0]
    if target.is_file():
        return
    lines = read_lineage(folder)
    kept = [line.text for line in lines if line.output_path != relative]
    if len(kept) != len(lines):
        _write_lines(folder / LINEAGE_FILENAME, "".join(kept) if kept else None)
    if target.parent.is_dir():
        for leftover in target.parent.glob(f".{target.name}.*{TEMP_SUFFIX}"):
            leftover.unlink(missing_ok=True)


def read_written(path: Path, axes: str) -> np.ndarray:
    """Return the pixels of a file the helpers wrote, as stored (every plane).

    Raises
    ------
    ValueError
        When the file does not hold one array with one dimension per axis, or is damaged, or a
        page of it stores no pixels at all.
    """
    with tifffile.TiffFile(path) as tif:
        if not tif.series:
            raise ValueError(f"the mask {path} cannot be read: it holds no image")
        try:
            pixels = series_array(tif.series[0], path)
        except PlaneReadError as exc:
            raise ValueError(str(exc)) from exc
        if any(stores_nothing(page) for page in tif.series[0].pages):
            raise ValueError(f"the mask {path} cannot be read: {NOT_STORED}")
    if pixels.ndim != len(axes):
        raise ValueError(f"{path} does not hold the {len(axes)}-D {axes} array it was given")
    return pixels


def publish_output(
    masks_root: Path, relative: str, pixels: np.ndarray, record: Mapping[str, object]
) -> None:
    """Publish one output file and its lineage line (steps (1)-(3) above).

    The publication is reader-consistent with rollback, not atomic: a failure raised in any
    step leaves nothing published, and a line left by a process that died between (2) and (3)
    is pending (ignored by readers, removed by the next publication of that output).

    Parameters
    ----------
    masks_root
        The masks folder.
    relative
        The output's path relative to it, ``<mask ID>/<folders>/<name>.tif``.
    pixels
        The array to write, in the stored axis order ``record["output"]["axes"]``.
    record
        The lineage record; its ``output.content_sha256`` must be the digest of ``pixels``.

    Raises
    ------
    ValueError
        When the written file does not re-read to the record's digest, or the target appeared
        meanwhile; nothing is left published.
    OSError
        From the file system; nothing is left published.
    """
    axes = str(record["output"]["axes"])

    def write(temporary: Path) -> None:
        tifffile.imwrite(temporary, pixels, photometric="minisblack", metadata={"axes": axes})

    def finish(temporary: Path) -> Mapping[str, object]:
        if (
            content_sha256(read_written(temporary, axes), axes=axes)
            != (record["output"]["content_sha256"])
        ):
            raise ValueError(f"{relative} did not re-read as written; nothing was published")
        return record

    publish_file(masks_root, relative, write, finish)


def publish_file(
    masks_root: Path,
    relative: str,
    write: Callable[[Path], None],
    finish: Callable[[Path], Mapping[str, object]],
    recheck: Callable[[], None] | None = None,
) -> Mapping[str, object]:
    """Publish one output file written by ``write`` and the line ``finish`` returns for it.

    :func:`publish_output`'s three steps for a writer that streams the file: (1) ``write``
    fills a synced temporary file in the target folder and ``finish`` re-reads it, checks it
    and returns its lineage record (raising ``ValueError`` when it is not as written); (2) the
    line; (3) the rename. A failure raised in any step leaves nothing published.
    Writing the file can take minutes, so the lineage is read only for (2), right after
    ``recheck``, which raises to refuse the publication for what was written meanwhile.

    Returns
    -------
    Mapping
        The record published.
    """
    target = masks_root / relative
    lineage = masks_root / relative.split("/", 1)[0] / LINEAGE_FILENAME
    created = _make_folders(target.parent, masks_root)
    temporary = None
    try:
        temporary = _write_temporary(target, write)  # (1)
        record = finish(temporary)
        if recheck is not None:
            recheck()
        previous = lineage.read_text(encoding="utf-8") if lineage.is_file() else None
        _write_lines(lineage, (previous or "") + line_text(record))  # (2)
        try:
            if target.exists():
                raise ValueError(f"{relative} appeared while it was written; nothing is replaced")
            os.replace(temporary, target)  # (3)
        except BaseException:
            _write_lines(lineage, previous)
            raise
    except BaseException:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)
        for folder in reversed(created):
            _remove_empty(folder)
        raise
    return record


def _write_temporary(target: Path, write: Callable[[Path], None]) -> Path:
    """Let ``write`` fill a synced temporary file next to ``target``; return its path."""
    handle, name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=TEMP_SUFFIX, dir=target.parent
    )
    os.close(handle)
    try:
        write(Path(name))
        with open(name, "r+b") as stream:
            os.fsync(stream.fileno())
        give_output_mode(name, target)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    return Path(name)


def _write_lines(lineage: Path, text: str | None) -> None:
    """Replace the lineage file by ``text`` (synced), or remove it for None."""
    if text is None:
        lineage.unlink(missing_ok=True)
    else:
        write_text_atomic(lineage, text, sync=True)


def _make_folders(folder: Path, masks_root: Path) -> list[Path]:
    """Create ``folder`` and its missing parents below the masks folder; return those created."""
    missing = []
    current = folder
    while current != masks_root and not current.exists():
        missing.append(current)
        current = current.parent
    for item in reversed(missing):
        item.mkdir()
    return list(reversed(missing))


def _remove_empty(folder: Path) -> None:
    """Remove a folder this publication created, if it is still empty."""
    try:
        folder.rmdir()
    except OSError:
        pass
