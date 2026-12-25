"""Publish a run's outputs as one generation, made current in one atomic step (contract §9).

A run's published outputs (``plane_histograms.parquet``, ``image_qc.csv``,
``experiment_design.csv``, ``run_manifest.json`` and the report files) are one
**generation**. Publication is crash-consistent (owner decision of 2 November 2026, PP-12):

1. The whole new generation is written into the publication folder ``.publish`` in the
   output folder, each file flushed to disk, and then the **publication record**
   ``.publish/publication.json`` naming every file with its SHA-256 (and the files the
   generation removes, such as ``mask_relationships.json``).
2. **Commit, the one atomic step:** the new ``run_manifest.json`` replaces the old one
   (:func:`os.replace`), and the output folder is flushed to disk (POSIX), so a power cut
   after the commit keeps the new generation. Before it nothing in the output folder has
   changed: a run killed then leaves the earlier generation exactly as it was, and the
   next run discards the publication folder. After it the new generation is the current one.
3. The other files are moved into place (:func:`os.replace` each), the removed files
   removed, and the publication folder deleted.

A generation is **committed** exactly when its manifest has left the publication folder:
the record is there, ``.publish/run_manifest.json`` is not, and the output folder's
manifest is the one the record names. A folder that still holds its staged manifest, or no
record, is not committed and is discarded, also when the output folder's manifest is
byte-identical to the staged one (an identical rerun refused before its commit). A
publication folder is discarded record first, so a removal that stops halfway never leaves a
record without its staged manifest: such a record exists only after the commit. When it
cannot be read, or the manifest in place is not the one it names (missing, or changed
since), the publication is uncertain and nothing is discarded
(:class:`PublicationIncompleteError`, issue #399). So is a folder without record whose staged
file may be the only copy of one the manifest in place names (a lost record, review pa I1),
and a committed one whose files are not those its record names (review pa I2).

A run killed during step 3 leaves the new manifest with some files still in ``.publish``.
The next run, ``check``, ``masks`` or ``calibrate`` (whatever takes the output
folder's lock) finishes the moves first (:func:`finish_publication`). Readers that go
through the manifest (``RunInputs``) never see a mix: they read each file the manifest
names by its SHA-256, from the output folder or, while a publication is unfinished, from
``.publish`` (:func:`published_path`). A plain reader of ``plane_histograms.parquet`` alone
always reads one whole table of one generation (each move is one rename), the old one
until its move; one that reads several files without the manifest can pair files of two
generations during step 3 or after a kill in it, until the next run finishes it.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypeVar

from morphobricks_normalization.table_format import EARLIER_FILENAME, OUTPUT_FILENAME

from .._io import give_output_mode, write_text_atomic
from ..design import DESIGN_FILENAME
from ..discovery_report import REPORT_FILENAME, REPORT_HTML_FILENAME, REPORT_TEXT_FILENAME
from ..image_qc_record import IMAGE_QC_FILENAME
from ..manifest import MANIFEST_FILENAME, file_sha256, manifest_bytes
from ..mask_scan import MASK_REPORT_FILENAME
from ..report_findings import FINDINGS_FILENAME
from .execution import EXECUTION_FILENAME

logger = logging.getLogger(__name__)

T = TypeVar("T")

PUBLISH_FOLDER = ".publish"
"""The publication folder in the output folder, holding a generation being published."""
PUBLICATION_RECORD = "publication.json"
"""The record of a generation being published, written last into :data:`PUBLISH_FOLDER`."""
PUBLICATION_VERSION = "1"
MOVED_IN_ORDER = (
    OUTPUT_FILENAME,
    IMAGE_QC_FILENAME,
    DESIGN_FILENAME,
    EXECUTION_FILENAME,
    REPORT_TEXT_FILENAME,
    REPORT_FILENAME,
    FINDINGS_FILENAME,
    REPORT_HTML_FILENAME,
)
"""The files moved into place after the commit, in this order (the manifest is the commit)."""
REMOVABLE = (MASK_REPORT_FILENAME, EARLIER_FILENAME, OUTPUT_FILENAME, IMAGE_QC_FILENAME)
"""The only output files a publication may remove (#398): a record naming any other entry is
refused, never followed, so a damaged or edited record cannot remove another file; nor can
it remove a file it publishes itself (it would delete the table it just moved in). The
schema version 5 ``plane_histograms.csv`` of an earlier run is removed when a run publishes
``plane_histograms.parquet`` (Spec ADR 0008), so no table of another generation is left. A run
whose every image is a volume removes both tables of an earlier run (ADR 0010 VC1, P99, Z2)."""


class PublicationIncompleteError(RuntimeError):
    """Raised when a committed generation's files cannot all be moved into place.

    The new generation is the current one (its manifest is in place) and readers that go
    through the manifest read it; the next run that takes the output folder's lock finishes
    the moves. Also raised, keeping everything, when a publication may have been committed
    but its record cannot be read (issue #399), or names files a run may not remove (#398):
    the user looks at the publication folder.
    """


class ManifestIsFolderError(OSError):
    """Raised before the commit when a folder stands where the manifest goes (#674).

    It appeared after the run checked the output folder. Nothing was published: the folder and
    the earlier generation's other files are as they were.
    """


@contextmanager
def staged_generation(
    output: Path, removes: Iterable[str] = (), before_commit: Callable[[], None] | None = None
) -> Iterator[Path]:
    """Give a fresh publication folder to write a generation into, then publish it.

    Parameters
    ----------
    output
        The output folder (its lock held).
    removes
        Output files the new generation removes (for example ``mask_relationships.json``).
    before_commit
        Called last before the commit, once the generation is written, flushed and
        recorded and right before the manifest replaces the earlier one (a strict run
        hashes its sources again, :func:`.pipeline.run_experiment`). An exception it raises
        stops the publication as any other: the folder is removed (discarded, also when
        the new manifest is the same as the published one) and the earlier generation is
        intact.

    Yields
    ------
    Path
        The publication folder: write the manifest there and any of
        :data:`MOVED_IN_ORDER`. When the block ends without an exception, the generation
        is published (:func:`publish_generation`); on an exception the folder is removed
        and nothing in the output folder has changed.
    """
    finish_publication(output)
    staged = output / PUBLISH_FOLDER
    staged.mkdir()
    try:
        yield staged
        _commit(output, staged, tuple(removes), before_commit)
    except BaseException:
        # Not committed (or interrupted right after the commit): discarded, or finished.
        try:
            finish_publication(output)
        except Exception:
            logger.warning("Cannot clean up the publication in %s", staged, exc_info=True)
        raise
    _finish_committed(output, staged)


def _commit(
    output: Path,
    staged: Path,
    removes: tuple[str, ...],
    before_commit: Callable[[], None] | None = None,
) -> None:
    """Write the publication record, then replace the manifest: the one atomic step.

    Nothing in the output folder changes before the replacement, which either happens
    whole or not at all; ``before_commit`` (:func:`staged_generation`) runs right before
    it. The output folder is flushed right after it (POSIX), so a power cut after the
    commit returns cannot bring back the earlier manifest.
    """
    names = [name for name in (*MOVED_IN_ORDER, MANIFEST_FILENAME) if (staged / name).exists()]
    if MANIFEST_FILENAME not in names:
        raise ValueError("a generation needs its manifest")
    if _not_removable(removes, names):
        raise ValueError(
            f"a generation removes only {', '.join(REMOVABLE)} and never a file it publishes, "
            f"not {removes!r}"
        )
    for name in names:
        _flush(staged / name)
    record = {
        "publication_version": PUBLICATION_VERSION,
        "files": {name: file_sha256(staged / name) for name in names},
        "removes": sorted(removes),
    }
    write_text_atomic(staged / PUBLICATION_RECORD, json.dumps(record, indent=2) + "\n")
    _flush(staged / PUBLICATION_RECORD)
    _flush_folder(staged)
    if before_commit is not None:
        try:
            before_commit()
        except BaseException:
            # Not committed, whatever the output folder holds: a manifest byte-identical to
            # the staged one (an identical rerun) must not make it look committed.
            _discard_refused(staged)
            raise
    if (output / MANIFEST_FILENAME).is_dir():  # made during the run: it is never replaced (#674)
        _discard_refused(staged)
        raise ManifestIsFolderError((output / MANIFEST_FILENAME).as_posix())
    give_output_mode(staged / MANIFEST_FILENAME, output / MANIFEST_FILENAME)
    os.replace(staged / MANIFEST_FILENAME, output / MANIFEST_FILENAME)
    # The rename is durable only once the output folder's entries are on the disk.
    _flush_folder(output)


def finish_publication(output: Path) -> str | None:
    """Finish or discard a publication an earlier run left in the output folder.

    Called by everything that takes the output folder's lock, before it reads or writes
    the outputs. A publication whose manifest was moved into place (committed: its record
    is there, its staged manifest is not, and the output folder's manifest is the one the
    record names) is finished: its remaining files are moved into place and the files it
    removes removed. A publication folder that still holds its staged manifest, or has no
    record (not committed: the run was killed or refused before its manifest replaced the
    earlier one, or a discard stopped halfway) is deleted, record first; the earlier
    generation is then intact. Anything else is uncertain and kept (issue #399).

    Parameters
    ----------
    output
        The output folder (its lock held).

    Returns
    -------
    str or None
        ``"finished"``, ``"discarded"``, or None when there was no publication folder.

    Raises
    ------
    PublicationIncompleteError
        If a committed generation's files cannot be moved into place, or a record that is
        there cannot be read while no staged manifest is left (the publication may have been
        committed: everything is kept, issue #399), or a well-formed record without its
        staged manifest names a manifest that is not the one in place (the same).
    OSError
        If a publication that was not committed cannot be removed (its record stays
        with its staged manifest, so it is still not committed).
    """
    staged = output / PUBLISH_FOLDER
    if not staged.exists():
        return None
    if not _committed(output, staged):
        _discard(staged)
        return "discarded"
    logger.info("Finishing the publication an earlier run left in %s", staged)
    _check_payload(output, staged)
    _flush_folder(output)  # the earlier commit on the disk before any move
    _finish_committed(output, staged)
    return "finished"


def _committed(output: Path, staged: Path) -> bool:
    """Return True when the publication in ``staged`` was committed.

    Only the commit moves the staged manifest out of the publication folder, so a staged
    manifest still there means not committed, whatever the output folder holds: an
    identical rerun refused before its commit has a byte-identical manifest in place.
    Without it, a missing record means not committed (a discard removes the record first).
    A record left without its staged manifest exists only after the commit, so a record
    that is there and cannot be read, or whose manifest is not the one in place (missing,
    or changed since), leaves it uncertain (issue #399).

    Raises
    ------
    PublicationIncompleteError
        For those uncertain cases: nothing is moved, removed or discarded, as the folder may
        hold the only copy of a committed generation's files.
    """
    if (staged / MANIFEST_FILENAME).exists():
        return False
    record = _record(staged)
    if record is None:
        if os.path.lexists(staged / PUBLICATION_RECORD):
            raise PublicationIncompleteError(_uncertain_message(output, staged, "cannot be read"))
        if _only_copies(output, staged):
            raise PublicationIncompleteError(_uncertain_message(output, staged, "is missing"))
        return False
    manifest = output / MANIFEST_FILENAME
    if manifest.is_file() and file_sha256(manifest) == record["files"].get(MANIFEST_FILENAME):
        return True
    why = f"names a {MANIFEST_FILENAME} that is not the one in {output} (missing or changed)"
    raise PublicationIncompleteError(_uncertain_message(output, staged, why))


def _only_copies(output: Path, staged: Path) -> bool:
    """Return True when a folder without record or staged manifest may hold committed files (I1).

    A discard stopped after removing the record leaves such a folder, and so does a committed
    publication whose record was lost: then a staged file may be the only copy of one the
    manifest in place names (review pa I1). A committed generation always holds its report
    page, written after its staged manifest and moved last, so only a folder that still holds
    ``report.html`` can be one: a run interrupted while it staged its files, before its
    manifest (a Ctrl-C), never is, and is discarded (review of #677, F1). Such a folder is
    kept when a staged file's SHA-256 is one the manifest in place records while the output
    folder's file of that name is another, or when that manifest is there but cannot be read
    (nothing tells the two apart). With no manifest in place nothing names the staged files,
    and they are discarded.
    """
    staged_files = [staged / name for name in MOVED_IN_ORDER if (staged / name).is_file()]
    manifest = output / MANIFEST_FILENAME
    if not (staged / REPORT_HTML_FILENAME).is_file() or not os.path.lexists(manifest):
        return False
    try:
        named = _recorded_digests(json.loads(manifest_bytes(manifest).decode("utf-8")))
    except (OSError, ValueError):  # a folder, unreadable or not JSON: uncertain
        return True
    for path in staged_files:
        digest = file_sha256(path)
        if digest in named and not _has_sha(output / path.name, digest):
            return True
    return False


def _recorded_digests(data: object) -> set[str]:
    """Return every SHA-256 (64 hexadecimal characters) recorded anywhere in a manifest."""
    if isinstance(data, dict):
        return set().union(*(_recorded_digests(v) for v in data.values()))
    if isinstance(data, list):
        return set().union(*(_recorded_digests(v) for v in data))
    if isinstance(data, str) and len(data) == 64 and all(c in _HEX for c in data):
        return {data}
    return set()


_HEX = frozenset("0123456789abcdef")


def _uncertain_message(output: Path, staged: Path, why: str) -> str:
    """Say why a publication folder that may be committed is kept, and what to do (#399)."""
    return (
        f"The publication record {staged / PUBLICATION_RECORD} {why}, and the folder holds "
        f"no staged {MANIFEST_FILENAME}: the new results may already be published "
        f"({MANIFEST_FILENAME} in {output} may name the files still in {staged}). Nothing was "
        "moved, removed or discarded. Look at the record and the manifest and restore them "
        f"if you have a copy, then run again; otherwise, if {MANIFEST_FILENAME} names the "
        f"files in {staged}, move them into the output folder yourself, else delete {staged}, "
        "and run again."
    )


def _finish_committed(output: Path, staged: Path) -> None:
    """Move a committed generation's files into place, remove what it removes, clean up.

    A record that removes anything but :data:`REMOVABLE` is refused before anything moves.
    """
    record = _record(staged)
    if record is None:  # never read as "removes nothing": nothing is moved without it
        raise PublicationIncompleteError(_uncertain_message(output, staged, "cannot be read"))
    wrong = _not_removable(record["removes"], record["files"])
    if wrong:
        raise PublicationIncompleteError(
            f"The new results are published ({MANIFEST_FILENAME} names them), but the record "
            f"{staged / PUBLICATION_RECORD} cannot remove {', '.join(map(repr, wrong))}: a run "
            f"removes only {', '.join(REMOVABLE)}, never a file it publishes. Nothing was "
            "moved or removed. The record was damaged or edited: look at it, then delete the "
            "folder "
            f"{staged} yourself and run again."
        )
    named = _recorded_in_place(output, record["removes"])
    if named:
        raise PublicationIncompleteError(
            f"The record {staged / PUBLICATION_RECORD} cannot remove {', '.join(named)}: "
            f"{MANIFEST_FILENAME} in {output} records that very file as one of the new results. "
            "Nothing was moved or removed. The record was damaged or edited: look at it, then "
            f"delete the folder {staged} yourself and run again."
        )
    try:
        for name in MOVED_IN_ORDER:
            if (staged / name).exists():
                give_output_mode(staged / name, output / name)
                os.replace(staged / name, output / name)
        for name in record["removes"]:
            (output / name).unlink(missing_ok=True)
    except OSError as exc:
        raise PublicationIncompleteError(
            f"The new results are published ({MANIFEST_FILENAME} names them), but some "
            f"files could not be moved into place from {staged} ({exc}). Close programs "
            "using the output files and run again: the next run finishes the move first. "
            "Later bricks already read the new results."
        ) from exc
    try:
        shutil.rmtree(staged)
    except OSError:
        # Every file is in place: a leftover folder is removed by the next run.
        logger.warning("Cannot remove the publication folder %s", staged, exc_info=True)


def _recorded_in_place(output: Path, removes: Iterable[str]) -> list[str]:
    """Return the files of ``removes`` whose bytes the manifest in place records by SHA-256.

    A record edited to drop a table from ``files`` and add it to ``removes``, once the table was
    moved into place, would otherwise delete a result of the generation it finishes.
    """
    there = [name for name in removes if (output / name).is_file()]
    if not there:
        return []
    try:
        manifest = json.loads(manifest_bytes(output / MANIFEST_FILENAME).decode("utf-8"))
    except (OSError, ValueError):  # what it records is not known: nothing is removed
        return there
    recorded = _recorded_digests(manifest)
    return [name for name in there if file_sha256(output / name) in recorded]


def _check_payload(output: Path, staged: Path) -> None:
    """Refuse to finish a committed publication whose files are not the ones its record names.

    Before anything is moved or removed (review pa I2): every file the record names is in
    the publication folder with its recorded SHA-256, or, already moved, in the output
    folder with it; the publication folder holds no output file the record does not name.

    Raises
    ------
    PublicationIncompleteError
        Naming the files that do not match; nothing is moved, removed or discarded.
    """
    record = _record(staged)
    if record is None:
        raise PublicationIncompleteError(_uncertain_message(output, staged, "cannot be read"))
    files = record["files"]
    wrong = []
    for name, digest in files.items():
        if name == MANIFEST_FILENAME:  # its place in the output folder was checked (_committed)
            continue
        if name not in MOVED_IN_ORDER or not isinstance(digest, str):
            wrong.append(f"{name!r} is not a file a run publishes")
        elif os.path.lexists(staged / name):
            if not _has_sha(staged / name, digest):
                wrong.append(f"{name} in {staged} is not the file the record names")
        elif not _has_sha(output / name, digest):
            wrong.append(f"{name} is neither in {staged} nor in place as the record names it")
    wrong += [
        f"{name} in {staged} is not named by the record"
        for name in MOVED_IN_ORDER
        if name not in files and os.path.lexists(staged / name)
    ]
    if wrong:
        raise PublicationIncompleteError(
            f"The new results are published ({MANIFEST_FILENAME} names them), but the files "
            f"left in {staged} do not match its record {staged / PUBLICATION_RECORD}: "
            f"{'; '.join(wrong)}. Nothing was moved or removed. A file was changed or removed "
            "after the run: restore it from a copy if you have one, then run again; otherwise "
            f"delete {staged} and run again (the run computes the results again)."
        )


def published_path(output: Path, name: str, sha256: str) -> Path:
    """Return where the file of the current generation named ``name`` is (for readers).

    Parameters
    ----------
    output
        The output folder.
    name
        The output file, for example ``plane_histograms.parquet``.
    sha256
        Its SHA-256 as the current manifest records it.

    Returns
    -------
    Path
        The file in the output folder when its SHA-256 is ``sha256``; else the copy an
        unfinished publication holds in :data:`PUBLISH_FOLDER` when its SHA-256 is; else
        the file in the output folder (the caller's check then refuses it).
    """
    path = output / name
    if _has_sha(path, sha256):
        return path
    pending = output / PUBLISH_FOLDER / name
    return pending if _has_sha(pending, sha256) else path


def read_stable(output: Path, read: Callable[[], T], attempts: int = 3) -> T | None:
    """Call ``read`` until no publication happened while it read (for readers).

    A publication changes the manifest before it moves any other file into place, so a
    reader that finds the same manifest before and after reading the files it names has
    read one generation, whatever a run did meanwhile.

    Parameters
    ----------
    output
        The output folder.
    read
        Reads the files the manifest names (through :func:`published_path`). A
        ``FileNotFoundError`` (a file moved into place meanwhile) counts as a try.
    attempts
        How many times to try.

    Returns
    -------
    object or None
        What ``read`` returned, or None when every try overlapped a publication.
    """
    for _ in range(attempts):
        before = _manifest_bytes(output)
        try:
            value = read()
        except FileNotFoundError:
            continue
        if _manifest_bytes(output) == before:
            return value
    return None


def _discard(staged: Path) -> None:
    """Delete a publication folder that was not committed, its record first.

    Without its record a leftover is never taken for committed. When the record cannot be
    removed, nothing else is (the error propagates): the staged manifest stays beside it,
    which still marks the folder as not committed (:func:`_committed`).
    """
    logger.info("Discarding the unfinished publication in %s", staged)
    (staged / PUBLICATION_RECORD).unlink(missing_ok=True)
    shutil.rmtree(staged)


def _discard_refused(staged: Path) -> None:
    """Delete a publication refused before its commit, never masking why it was refused.

    The folder holds its staged manifest, so it is not committed (:func:`_committed`)
    even when the output folder's manifest is byte-identical to the refused one, and
    :func:`_discard` removes the record before anything else; a folder that cannot be
    removed whole (a file held open on Windows) is discarded by the next run.
    """
    try:
        _discard(staged)
    except OSError:
        logger.warning("Cannot remove the refused publication in %s", staged, exc_info=True)


def _manifest_bytes(output: Path) -> bytes | None:
    """Return the manifest's bytes, or None when there is none.

    Raises
    ------
    ManifestFormatError
        If a folder is in its place (:func:`.manifest.manifest_bytes`): an unreadable manifest.
    """
    try:
        return manifest_bytes(output / MANIFEST_FILENAME)
    except FileNotFoundError:
        return None


def _has_sha(path: Path, sha256: str) -> bool:
    """Return True when ``path`` is a file whose SHA-256 is ``sha256``."""
    try:
        return path.is_file() and file_sha256(path) == sha256
    except FileNotFoundError:  # moved away meanwhile
        return False


def _record(staged: Path) -> dict | None:
    """Read a publication record, or None when it is absent or cannot be read."""
    try:
        data = json.loads((staged / PUBLICATION_RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("publication_version") != PUBLICATION_VERSION:
        return None
    files, removes = data.get("files"), data.get("removes")
    if not isinstance(files, dict) or not isinstance(removes, list):
        return None
    return data


def _not_removable(removes: Iterable[object], published: Iterable[str]) -> list[object]:
    """Return the entries of a removal list that a publication may not remove.

    Those not named in :data:`REMOVABLE`, and those naming a file the same publication
    publishes (it would remove what it just moved in).
    """
    kept = set(published)
    return [
        name
        for name in removes
        if not isinstance(name, str) or name not in REMOVABLE or name in kept
    ]


def _flush(path: Path) -> None:
    """Flush a written file to the disk, so a power cut cannot commit a partial file."""
    with open(path, "rb+") as stream:
        os.fsync(stream.fileno())


def _flush_folder(folder: Path) -> None:
    """Flush a folder's entries (POSIX only; Windows cannot open a folder)."""
    if os.name != "posix":
        return
    handle = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)
