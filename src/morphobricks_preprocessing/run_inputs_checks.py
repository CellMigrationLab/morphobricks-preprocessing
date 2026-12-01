"""The file checks of :meth:`.run_inputs.RunInputs.open` that refuse with a ``RUN_FOLDER_*`` code.

Moved from :mod:`.run_inputs` (Spec ADR 0007, J2-0): a file the manifest records, changed or gone
since the run, is ``RUN_FOLDER_STALE``; every recorded image missing where the run read it is
``RUN_FOLDER_MOVED``; a conversion record of another version is ``RUN_FOLDER_VERSION``. Only
headers, fingerprints and SHA-256s are read here.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .conversion_check import conversion_problem
from .conversion_record import RECORD_FILENAME, RECORD_VERSION
from .manifest import RunManifest, file_sha256
from .run_folder_errors import run_folder_moved, run_folder_stale, run_folder_version
from .run_inputs_error import RunInputsError


def check_sha(path: Path, expected: str) -> None:
    """Refuse a file whose SHA-256 is not the one the manifest recorded (``RUN_FOLDER_STALE``)."""
    if not path.exists():
        raise run_folder_stale([path.name], "fingerprint")
    if file_sha256(path) != expected:
        raise run_folder_stale([path.name], "content")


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
