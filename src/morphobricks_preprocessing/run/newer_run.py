"""Refuse an output folder whose run was made by a newer preprocessing (Spec ADR 0007 A14).

Owner decision of 16 December 2026 (Stable 2, Spec #138 Q-A14): ``run``, its plan and the mask
step refuse an output folder that holds a run made by a newer preprocessing, before anything is
read or written, so that an older preprocessing never replaces a newer run. Same and older runs
are taken as before.

A run is **newer** when either holds:

- its ``manifest_version`` is a whole number above the one this package writes
  (:func:`.manifest_versions.is_later`), as Spec A14 defines it; or
- the preprocessing release it records (``versions["morphobricks-preprocessing"]``) is above
  the installed one, both compared as PEP 440 public versions (:func:`release_key`): release
  numbers, then ``aN``, ``bN``, ``rcN``, ``.postN`` and ``.devN`` in PEP 440 order. A local label
  (``+...``) is left out, because local labels are not ordered between builds.

Anything else is **not newer**, and the run goes on as before: a lower or equal version, and a
version that cannot be compared (missing, not normalized PEP 440 text, or ``0.0.0+unknown``, which
a source checkout that was not installed reports). That case is logged as a warning, never
refused: refusing a run on a version nobody can read would block it for nothing. A manifest that
cannot be read at all is left to the readers, as before.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from ..manifest import MANIFEST_FILENAME
from ..manifest_versions import MANIFEST_VERSION, READ_VERSIONS_TEXT, is_later
from ..validation import ValidationIssue, error
from ..versions import package_versions

logger = logging.getLogger(__name__)

NEWER_RUN = "run_folder_newer"
"""The code of an output folder whose run was made by a newer preprocessing."""
PACKAGE = "morphobricks-preprocessing"
UNKNOWN = "0.0.0+unknown"
"""The version a source checkout that was not installed reports (:mod:`.versions`)."""

_PUBLIC = re.compile(
    r"v?(?P<release>\d+(?:\.\d+)*)"
    r"(?:(?P<pre>a|b|rc)(?P<pre_n>\d+))?"
    r"(?:\.post(?P<post>\d+))?"
    r"(?:\.dev(?P<dev>\d+))?"
    r"(?:\+[a-z0-9]+(?:\.[a-z0-9]+)*)?",
    re.IGNORECASE,
)
_PRE = {"a": 0, "b": 1, "rc": 2}


def release_key(text: object) -> tuple | None:
    """Return a key that orders PEP 440 public versions, or None when it cannot be compared.

    Parameters
    ----------
    text
        A version as recorded, e.g. ``"0.10.1"``, ``"0.11.0rc1"``, ``"0.11.0.dev3+g1a2b"``.

    Returns
    -------
    tuple or None
        None for anything but normalized PEP 440 text, and for ``0.0.0+unknown``.
    """
    if not isinstance(text, str) or text.strip() == UNKNOWN:
        return None
    match = _PUBLIC.fullmatch(text.strip())
    if match is None:
        return None
    release = [int(part) for part in match["release"].split(".")]
    while len(release) > 1 and release[-1] == 0:
        release.pop()
    pre, post, dev = match["pre"], match["post"], match["dev"]
    if pre is not None:
        pre_key = (_PRE[pre.lower()], int(match["pre_n"]))
    elif dev is not None and post is None:
        pre_key = (-1, 0)  # X.devN comes before X's pre-releases
    else:
        pre_key = (3, 0)  # a final release (or its post-releases)
    post_key = -1 if post is None else int(post)
    dev_key = float("inf") if dev is None else int(dev)
    return (tuple(release), pre_key, post_key, dev_key)


def newer_release(recorded: object, installed: object) -> bool | None:
    """Return whether ``recorded`` is a later release than ``installed``; None if unknown."""
    found, own = release_key(recorded), release_key(installed)
    if found is None or own is None:
        return None
    return found > own


def recorded_versions(output: Path) -> tuple[object, object] | None:
    """Return ``(manifest_version, preprocessing release)`` of the run in ``output``.

    Only these two keys are read, so a manifest of a later version is still understood. None
    when there is no manifest file, or it is not a JSON object (the readers refuse it).
    """
    path = Path(output) / MANIFEST_FILENAME
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    versions = data.get("versions")
    release = versions.get(PACKAGE) if isinstance(versions, dict) else None
    return data.get("manifest_version"), release


def newer_run_issues(output: Path, installed: str | None = None) -> list[ValidationIssue]:
    """Refuse an output folder holding a run made by a newer preprocessing (Spec A14, Q-A14).

    Parameters
    ----------
    output
        The output folder.
    installed
        This preprocessing's release; the installed package's by default.

    Returns
    -------
    list of ValidationIssue
        ``[run_folder_newer]``, naming both releases, or empty (no run, or not a newer one).
    """
    if installed is None:
        installed = package_versions()[PACKAGE]
    found = recorded_versions(output)
    if found is None:
        return []
    manifest_version, release = found
    later = newer_release(release, installed)
    if later is None:
        logger.warning(
            "Cannot tell whether the run in %s was made by a newer preprocessing (it records "
            "%r, this one is %r); it is taken as not newer.",
            output,
            release,
            installed,
        )
    if not (later or is_later(manifest_version, MANIFEST_VERSION)):
        return []
    made_by = release if later else None  # only a later release is named (else the manifest's)
    return [_newer_issue(Path(output), manifest_version, made_by, str(installed))]


def _newer_issue(
    output: Path, manifest_version: object, release: str | None, installed: str
) -> ValidationIssue:
    """Return the ``run_folder_newer`` error, naming both versions and what to do.

    ``release`` is the later release the run records, or None when only its manifest version
    is later: then only the manifest version is named, in the message and in the fix.
    """
    version = manifest_version if isinstance(manifest_version, str) else repr(manifest_version)
    made_by = (
        f"{release}, run manifest version {version}"
        if release
        else (f"run manifest version {version}")
    )
    use = (
        f"preprocessing {release} or later"
        if release
        else f"a preprocessing that reads run manifest version {version}"
    )
    return error(
        NEWER_RUN,
        f"The output folder holds a run made by a newer preprocessing ({made_by}); this one is "
        f"{installed} (it reads run manifest version {READ_VERSIONS_TEXT}), and running it here "
        "would replace that run. Nothing was read or written.",
        [output.as_posix()],
        f"Use {use} (install the current release of the MorphoBricks tool you are using, "
        "which brings its own preprocessing), or choose a new output folder.",
    )
