"""Check every reference to a run's manifest SHA-256 before a route test masks it (bm B1, L33).

The route tests compare two routes' outputs once the volatile fields are masked, and the
SHA-256 of ``run_manifest.json`` is one of them (the manifest holds the run's own times and
absolute paths). Masking it unchecked would accept a fabricated digest. So, before masking,
:func:`checked_manifest_digest` computes the SHA-256 of the route's own ``run_manifest.json``
and asserts that every reference to it in that output folder is present and equal to it: the
report's ``manifest_sha256`` (``discovery_report.json``) and its line ``Run manifest SHA-256:``
(``discovery_report.txt``), and any other ``manifest_sha256`` key a record holds.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

from morphobricks_preprocessing.discovery_report import REPORT_TEXT_FILENAME
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.run.execution import EXECUTION_FILENAME

REPORT_JSON = "discovery_report.json"
LABEL = "Run manifest SHA-256"
"""A text line naming the manifest's SHA-256: ``Run manifest SHA-256: <digest>`` and nothing
else. All the rest of the line is the reference, so a truncated, padded, suffixed or upper-case
digest is not the digest (review br FILE: exact, anchored, 64 lower-case hex)."""
KEY = "manifest_sha256"
"""The record key naming the SHA-256 of the output folder's own manifest."""
REQUIRED = (REPORT_JSON, REPORT_TEXT_FILENAME, EXECUTION_FILENAME)
"""The files that must name it (contract §9: the report of a written run), and the execution
record of its generation (``run_execution.json``, decision 51)."""


def _keys(data: object) -> Iterator[object]:
    """Yield the value of every ``manifest_sha256`` key, at any depth."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key == KEY:
                yield value
            yield from _keys(value)
    elif isinstance(data, list):
        for value in data:
            yield from _keys(value)


def _lines(text: str) -> list[str]:
    """Return the reference of every line naming the manifest's SHA-256 (:data:`LABEL`).

    A line that starts with ``LABEL: `` gives the rest of the line; any other line holding
    the label gives itself, which is never a digest.
    """
    prefix = f"{LABEL}: "
    return [
        line[len(prefix) :] if line.startswith(prefix) else line
        for line in text.splitlines()
        if LABEL in line
    ]


def manifest_references(out: Path) -> dict[str, list[object]]:
    """Return, per file of ``out`` (hidden ones left out), the manifest SHA-256s it names."""
    found = {}
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = path.relative_to(out)
        if any(part.startswith(".") for part in rel.parts):
            continue  # the lock and staging, never part of a generation
        raw = path.read_bytes()
        if path.suffix == ".json":
            values = list(_keys(json.loads(raw)))
        else:
            values = _lines(raw.decode("utf-8", "replace"))
        if values:
            found[rel.as_posix()] = values
    return found


def checked_manifest_digest(out: Path) -> str:
    """Return the SHA-256 of ``out/run_manifest.json`` once every reference to it is checked.

    Raises
    ------
    AssertionError
        When a required reference is missing, or any reference is not that SHA-256.
    """
    digest = hashlib.sha256((out / MANIFEST_FILENAME).read_bytes()).hexdigest()
    found = manifest_references(out)
    for name in REQUIRED:
        assert found.get(name) == [digest], (name, found.get(name), digest)
    for name, values in found.items():
        assert values == [digest] * len(values), (name, values, digest)
    return digest
