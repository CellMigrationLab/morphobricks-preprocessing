"""The code identity of a brick's entry output (Spec ADR 0007 "The run record", ``brick``).

At least as strong as MorphoFeature's ``brick_cache`` key (its ``implementation_identity``,
``library_identity`` and ``thread_identity``): the brick's installed ``RECORD`` digest and Git
commit, with **every installed file of the brick hashed** against ``RECORD`` on each run
(:func:`.code_identity.code_identity`, owner decision of 19 November 2026); the Python version
and the machine; every library the brick may compute with (each requirement of its
distribution, directly or through another, whatever its extra or marker, except the installers
:data:`INSTALL_TOOLS`; the names a caller adds, such as MorphoFeature's ``RESULT_LIBRARIES``;
every installed ``nvidia-*``), each by name,
version, Git commit and the SHA-256 of its ``RECORD``, with **no per-file hashing of
libraries**; the thread setting (recorded in the ``brick`` part but left out of the record's
identity digest: ADR 0007 RE7, owner decision 3 of 1 December 2026); a provider manifest's
and the model weights' SHA-256. An editable install of the brick or of a library, a brick or
library without ``RECORD``, or a brick file that differs from its ``RECORD`` makes the identity
``uncertain`` (never reused).

The installers ``pip``, ``setuptools`` and ``wheel`` are not followed as requirements (v0.10.1):
they install and build distributions, no brick computes a value with them, and conda installs
``setuptools`` as an ``.egg-info`` without ``RECORD``, which made every entry output written in a
conda environment uncertain (never reused). A caller that names one in ``libraries`` still has
it identified.

**Which libraries identify a result is one rule**, :func:`result_libraries`, for a run record
(:func:`brick_identity`) and for any other key of a brick's results, such as MorphoFeature's cache.
The package exports this module as the namespace ``morphobricks_preprocessing.entry_identity``.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
from collections.abc import Iterable, Mapping
from importlib import metadata

from .code_identity import code_identity

__all__ = [
    "EDITABLE_INSTALL",
    "INSTALL_TOOLS",
    "RECORD_MISSING",
    "brick_identity",
    "direct_requirements",
    "library_identity",
    "result_libraries",
    "thread_setting",
]

CUDA_PREFIX = "nvidia-"
THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "NUMBA_NUM_THREADS",
)
"""The thread variables MorphoFeature's ``brick_cache`` keys on (its ``threads.py``)."""
INSTALL_TOOLS = frozenset({"pip", "setuptools", "wheel"})
"""Installers left out of the requirement closure: no brick computes with them (v0.10.1)."""
EDITABLE_INSTALL = "editable install"
RECORD_MISSING = "RECORD missing"
"""Why :func:`library_identity` cannot identify a library (its ``uncertain``)."""
_REQUIREMENT_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")


def plain(value: object) -> object:
    """Return ``value`` as JSON data: mappings as dicts, tuples as lists."""
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    return value


def _normalized(name: str) -> str:
    """Return a distribution name as pip compares it (PEP 503)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def direct_requirements(distribution: str) -> frozenset[str] | None:
    """Return the distributions ``distribution`` itself requires, or None when not installed.

    Names are normalized as pip compares them (PEP 503). Every requirement counts, whatever its
    extra or marker, except the installers :data:`INSTALL_TOOLS`.
    """
    try:
        requires = metadata.distribution(distribution).requires or []
    except metadata.PackageNotFoundError:
        return None
    found = (_REQUIREMENT_NAME.match(requirement.strip()) for requirement in requires)
    return frozenset(_normalized(match.group()) for match in found if match) - INSTALL_TOOLS


def _requirements(name: str) -> set[str]:
    """Return every distribution ``name`` requires, directly or through an installed one.

    The closure of :func:`direct_requirements`, so an installer is neither listed nor followed.
    """
    found: set[str] = set()
    pending = [_normalized(name)]
    while pending:
        new = (direct_requirements(pending.pop()) or frozenset()) - found  # absent: recorded so
        found |= new
        pending += new
    return found


def result_libraries(distribution: str, libraries: Iterable[str] = ()) -> tuple[str, ...]:
    """Return the libraries that identify a brick's results: the one rule, sorted names.

    Parameters
    ----------
    distribution
        The brick's distribution name. It is never in the result: its own code is identified
        apart (:func:`brick_identity`'s ``code``).
    libraries
        Libraries the brick computes with besides its requirements, kept whatever they are.

    Returns
    -------
    tuple of str
        Every requirement of the brick, directly or through an installed one, whatever its extra
        or marker (an optional library that is installed changes results as much as a required
        one) but the installers :data:`INSTALL_TOOLS`; ``libraries``; and every installed
        ``nvidia-*`` distribution (the CUDA libraries of a pip-installed torch). Names are
        normalized (PEP 503); one that is not installed is listed too, as its absence counts.
    """
    installed = (_normalized(found.metadata["Name"] or "") for found in metadata.distributions())
    cuda = {name for name in installed if name.startswith(CUDA_PREFIX)}
    named = {_normalized(name) for name in libraries}
    return tuple(sorted((_requirements(distribution) | named | cuda) - {_normalized(distribution)}))


def _direct_url(dist: metadata.Distribution) -> dict:
    """Return PEP 610 ``direct_url.json`` as a dict, or an empty one."""
    try:
        found = json.loads(dist.read_text("direct_url.json") or "{}")
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def library_identity(name: str) -> dict[str, object]:
    """Return one library's identity: version, Git commit and ``RECORD`` SHA-256, no file hashed.

    ``{"absent": true}`` when it is not installed; ``uncertain`` names why when it is editable
    (:data:`EDITABLE_INSTALL`) or has no ``RECORD`` (:data:`RECORD_MISSING`).
    """
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return {"absent": True}
    direct = _direct_url(dist)
    commit = (direct.get("vcs_info") or {}).get("commit_id")
    try:
        record = dist.read_text("RECORD")
    except OSError:
        record = None
    found: dict[str, object] = {
        "version": dist.version,
        "vcs_commit": commit if isinstance(commit, str) else None,
        "record_sha256": None if not record else hashlib.sha256(record.encode()).hexdigest(),
    }
    if (direct.get("dir_info") or {}).get("editable") is True:
        found["uncertain"] = EDITABLE_INSTALL
    elif not record:
        found["uncertain"] = RECORD_MISSING
    return found


def uncertain_library(brick: Mapping[str, object]) -> tuple[str, str | None, str] | None:
    """Return the library that makes a ``brick`` part uncertain: name, version and why.

    None when the brick is certain or when its own code is what is uncertain (the brick's
    reason comes first, as in :func:`brick_identity`).
    """
    code = brick.get("code")
    if not brick.get("uncertain") or not isinstance(code, Mapping) or not code.get("verified"):
        return None
    libraries = brick.get("libraries")
    for name, found in (libraries if isinstance(libraries, Mapping) else {}).items():
        if isinstance(found, Mapping) and found.get("uncertain"):
            version = found.get("version")
            return str(name), version if isinstance(version, str) else None, str(found["uncertain"])
    return None


def thread_setting(threads: Mapping[str, object] | None = None) -> dict[str, object]:
    """Return the thread setting of the identity (RE7, MorphoFeature's ``thread_identity``).

    A brick's own count when it fixes one (``{"threads": 1}``), else the thread variables of the
    process (each its value or None).
    """
    if threads is not None:
        return {"own": plain(threads)}
    return {"environment": {name: os.environ.get(name) for name in THREAD_VARIABLES}}


def brick_identity(
    distribution: str,
    brick_id: str,
    *,
    libraries: Iterable[str] = (),
    provider_manifest_sha256: str | None = None,
    weights: Mapping[str, str] | None = None,
    threads: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Return the ``brick`` part of a record: the brick's code identity, or ``uncertain``.

    Parameters
    ----------
    distribution
        The brick's distribution name (``cellpatcher``, ``morphobricks-preprocessing``, ...).
    brick_id
        The brick's ID, as the output name uses it.
    libraries
        Libraries the brick computes with besides its requirements (MorphoFeature's
        ``RESULT_LIBRARIES``), identified even when one is in :data:`INSTALL_TOOLS`; every
        installed ``nvidia-*`` is always added.
    provider_manifest_sha256
        For a MorphoFeature provider, its manifest's SHA-256.
    weights
        Model weight file name -> its SHA-256, verified by the caller against the brick's
        published checksum.
    threads
        The brick's own thread count when it fixes one; None: the process's thread variables.

    Returns
    -------
    dict
        ``brick_id``, ``distribution``, ``version``, ``code`` (the verified code identity of
        :func:`.code_identity.code_identity`), ``python``, ``machine``, ``libraries`` (name ->
        :func:`library_identity`), ``provider_manifest_sha256``, ``weights``, ``threads``, and
        ``uncertain``: None, or the first reason the identity cannot be established.
    """
    code = code_identity(distribution)
    found = {name: library_identity(name) for name in result_libraries(distribution, libraries)}
    uncertain = None if code["verified"] else f"{distribution}: {code['reason']}"
    if uncertain is None:
        uncertain = next(
            (f"{name}: {lib['uncertain']}" for name, lib in found.items() if "uncertain" in lib),
            None,
        )
    return {
        "brick_id": brick_id,
        "distribution": code["distribution"],
        "version": code["version"],
        "code": {k: code[k] for k in ("record_sha256", "vcs_commit", "verified", "reason")},
        "python": platform.python_version(),
        "machine": platform.machine(),
        "libraries": found,
        "provider_manifest_sha256": provider_manifest_sha256,
        "weights": dict(sorted((weights or {}).items())),
        "threads": thread_setting(threads),
        "uncertain": uncertain,
    }
