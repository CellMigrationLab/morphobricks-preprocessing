"""The code identity of an installed distribution (Spec ADR 0005 BM15 "Code identity").

Version, Git commit and the SHA-256 of ``RECORD``: :func:`library_identity` for a library a
result depends on, and :func:`code_identity` for a distribution whose own code computed it, an
object with the keys of :data:`.lineage_schema.IDENTITY_KEYS`. No installed file is hashed again
(owner, 24 December 2026). A code identity is verified only when the install is not editable, has
a ``RECORD``, is the one its imported packages come from, and was not replaced while Python runs
(``pip install`` in an open notebook leaves the code loaded earlier running): ``RECORD`` must
still have the bytes it had when this process loaded the distribution, else the reason is
:data:`.lineage_schema.INSTALL_REPLACED` (issue #539; owner, 23 December 2026). For
:data:`LOADED_WITH_PACKAGE` that is when this package was imported; for any other distribution,
when its identity was first asked for, so a replacement before that is not seen. A version or a
commit alone is never an identity: two builds of one commit with different ``RECORD`` bytes are two.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Mapping
from importlib import metadata
from pathlib import Path
from types import ModuleType

from .lineage_schema import EDITABLE_INSTALL, IDENTITY_KEYS, INSTALL_REPLACED, RECORD_MISSING

LOADED_WITH_PACKAGE = ("morphobricks-preprocessing", "morphobricks-normalization")
"""The distributions whose code is loaded with this package: their ``RECORD`` is noted at import."""
_LOADED: dict[Path, str] = {}
"""``RECORD`` file -> its SHA-256 when this process loaded the distribution."""


def library_identity(name: metadata.Distribution | str) -> dict[str, object]:
    """Return one library's identity: version, Git commit and ``RECORD`` SHA-256, no file hashed.

    ``{"absent": true}`` when it is not installed; ``uncertain`` names why when it is editable
    (:data:`EDITABLE_INSTALL`) or has no ``RECORD`` (:data:`RECORD_MISSING`).
    """
    try:
        dist = metadata.distribution(name) if isinstance(name, str) else name
    except metadata.PackageNotFoundError:
        return {"absent": True}
    try:
        direct = json.loads(dist.read_text("direct_url.json") or "{}")
    except ValueError:
        direct = {}
    direct = direct if isinstance(direct, dict) else {}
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


def code_identity(
    distribution: metadata.Distribution | str,
    modules: Mapping[str, ModuleType | None] | None = None,
) -> dict[str, object]:
    """Return the code identity of one installed distribution, verified or with its reason.

    Parameters
    ----------
    distribution
        The installed distribution, or its name (looked up on ``sys.path``).
    modules
        The imported modules; ``sys.modules`` by default.

    Returns
    -------
    dict
        The keys of :data:`.lineage_schema.IDENTITY_KEYS`, in order, all present.
        ``record_sha256`` is that of the file's exact bytes; :func:`library_identity` hashes its
        text, which differs when its lines end in CR LF (as pip writes them).
    """
    dist = metadata.distribution(distribution) if isinstance(distribution, str) else distribution
    found = library_identity(dist)
    reason = found.get("uncertain") or _imported_elsewhere(
        dist, sys.modules if modules is None else modules
    )
    if reason is None and replaced_since_loaded(dist):
        reason = INSTALL_REPLACED
    record = _record_sha256(dist)
    name = dist.metadata["Name"]
    values = (name, found["version"], reason is None, record, found["vcs_commit"], reason)
    return dict(zip(IDENTITY_KEYS, values, strict=True))


def replaced_since_loaded(distribution: metadata.Distribution | str) -> bool:
    """Return True when ``RECORD`` no longer has the bytes noted for this process.

    The first call for a distribution notes them. A reinstallation of the same build has the
    same bytes, so it is not a replacement.
    """
    dist = metadata.distribution(distribution) if isinstance(distribution, str) else distribution
    path, now = _record_path(dist), _record_sha256(dist)
    if path is None or now is None:
        return False  # refused: no RECORD
    return _LOADED.setdefault(_place(path), now) != now


def _place(path: Path) -> Path:
    """Return what is noted for a ``RECORD``: its folder's name without the version.

    An upgrade writes ``name-2.dist-info`` where ``name-1.dist-info`` was.
    """
    folder = path.parent
    return Path(os.path.realpath(folder.parent)) / folder.name.split("-", 1)[0]


def _note_loaded() -> None:
    """Note the ``RECORD`` of :data:`LOADED_WITH_PACKAGE`; one not installed is passed over."""
    for name in LOADED_WITH_PACKAGE:
        try:
            replaced_since_loaded(name)
        except metadata.PackageNotFoundError:  # run from a source tree: refused
            continue


def _record_path(dist: metadata.Distribution) -> Path | None:
    """Return the path of the distribution's ``RECORD`` file, or None when it has no folder."""
    folder = getattr(dist, "_path", None)  # PathDistribution: the .dist-info folder
    return None if folder is None else Path(folder) / "RECORD"


def _record_sha256(dist: metadata.Distribution) -> str | None:
    """Return the SHA-256 of the exact bytes of ``RECORD``, or None when it cannot be read."""
    path = _record_path(dist)
    try:
        return None if path is None else hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _imported_elsewhere(
    dist: metadata.Distribution, modules: Mapping[str, ModuleType | None]
) -> str | None:
    """Return why the code running may not be this installation's (a source tree), or None."""
    packages = [f for f in dist.files or () if f.name == "__init__.py" and len(f.parts) == 2]
    if not packages:  # an install whose code is reached through a .pth path
        return "no import package in RECORD"
    for item in packages:
        name = item.parts[0]
        where = getattr(modules.get(name), "__file__", None)
        if modules.get(name) is not None and (
            not where or os.path.realpath(where) != os.path.realpath(dist.locate_file(item))
        ):
            return f"module not from this installation: {name}"
    return None


_note_loaded()
