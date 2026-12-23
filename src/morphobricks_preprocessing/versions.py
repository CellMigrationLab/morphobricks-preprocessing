"""The versions of the packages that determine a run's output (moved from :mod:`.manifest`).

:mod:`.manifest` re-exports :func:`package_versions`. They are read **once, when the package is
imported**: the versions of the code this process runs. Installing another version in a running
kernel changes the files, not the loaded code, so a version read later would name code that
computed nothing. The same values decide which rows are kept (:mod:`.run.reuse`,
:mod:`.run.staging`) and are written in the manifest.

Rows of an earlier version are kept when every version since gives the same values
(:data:`ROW_VALUES_SINCE`, #837; owner, 23 December 2026). ``tests/test_row_values.py`` compares the
values with a stored reference, and says to raise it when one changes.
"""

from __future__ import annotations

import platform
import re
from collections.abc import Mapping
from importlib.metadata import PackageNotFoundError, version

import morphobricks_normalization
import numpy as np
import tifffile

ROW_PACKAGES = ("morphobricks-preprocessing", "morphobricks-normalization")
"""The packages whose versions a file's rows (histograms and image QC) depend on."""
UNKNOWN_VERSION = "0.0.0+unknown"
"""The version of code run from a source checkout without installing: equal to none, itself
included, since two checkouts with it can hold any code."""

ROW_VALUES_SINCE = {ROW_PACKAGES[0]: "0.12.0", ROW_PACKAGES[1]: "0.12.1"}
"""The first version of each package whose rows have the values of this code. A change of any row
value (a histogram or an image QC metric) raises the first to the release that makes it. Up to
v0.11.3 the version recorded with kept rows could be a later one than theirs (#823)."""
NORMALIZATION_TESTED = "0.12.1"
"""The latest normalization the reference values were compared with: the pinned one."""


def _installed(name: str) -> str:
    """Return the version of the installed package now, or :data:`UNKNOWN_VERSION`."""
    try:
        return version(name)
    except PackageNotFoundError:  # running from a source checkout without installing
        return UNKNOWN_VERSION


_INSTALLED_AT_IMPORT = {name: _installed(name) for name in ROW_PACKAGES}
_LOADED = {
    "morphobricks-preprocessing": _INSTALLED_AT_IMPORT["morphobricks-preprocessing"],
    "morphobricks-normalization": morphobricks_normalization.__version__,
    "pyarrow": _installed("pyarrow"),
    "numpy": np.__version__,
    "tifffile": tifffile.__version__,
    "python": platform.python_version(),
}


def package_versions() -> dict[str, str]:
    """Return the versions of the packages that determine the output, as loaded.

    Returns
    -------
    dict
        ``{package: version}`` for this package, the normalization brick (it computes the
        histograms and writes the plane-histogram table), ``pyarrow`` (which writes and reads
        that Parquet table, Spec ADR 0008 PQ6: recorded, never compared), NumPy, tifffile and
        Python. ``pyarrow``'s version is read from its installed metadata, not imported.
    """
    return dict(_LOADED)


def row_versions() -> dict[str, str]:
    """Return the versions of the packages that compute rows (:data:`ROW_PACKAGES`)."""
    return {name: _LOADED[name] for name in ROW_PACKAGES}


def versions_known() -> bool:
    """Return False when a package that computes rows has no version: no row is then kept."""
    return UNKNOWN_VERSION not in row_versions().values()


def other_versions(recorded: Mapping[str, str]) -> list[str]:
    """Name each package that computes rows whose recorded version is not the loaded one.

    Rows of an earlier run (:mod:`.run.reuse`) are then recomputed, unless
    :func:`recompute_reason` finds that their values are the same, and the report does not
    compute its findings again (:mod:`.report_page_source`). The rows an interrupted run staged
    follow the same :func:`row_versions`, which are in their key (:mod:`.run.staging`). Only
    version numbers are compared: two development copies with one number are not told apart.

    Parameters
    ----------
    recorded
        The versions recorded with the rows, by package name; more packages may be named.

    Returns
    -------
    list of str
        ``"<package> <recorded version, or not recorded> (now <loaded version>)"``; empty
        when the versions are the same. An unknown version is never the same as another.
    """
    return [
        f"{name} {_shown(recorded.get(name, 'not recorded'))} (now {_shown(now)})"
        for name, now in row_versions().items()
        if now == UNKNOWN_VERSION or recorded.get(name) != now
    ]


def _same_values(name: str, recorded: str, now: str) -> bool:
    """Return whether rows computed by ``recorded`` have the values the loaded ``now`` gives.

    The same version, or one from :data:`ROW_VALUES_SINCE` on that is not later than ``now``.
    Versions are compared by order only when both are plain releases (``1.2.3``).
    """
    if UNKNOWN_VERSION in (recorded, now):
        return False
    if recorded == now:
        return True
    latest = NORMALIZATION_TESTED if name == ROW_PACKAGES[1] else now
    order = [_release(v) for v in (ROW_VALUES_SINCE[name], recorded, now, latest)]
    return None not in order and order == sorted(order)


def _release(version_text: str) -> tuple[int, ...] | None:
    """Return a plain release number as whole numbers, None for any other version."""
    plain = re.fullmatch(r"\d+\.\d+\.\d+", version_text, re.ASCII)
    return tuple(map(int, version_text.split("."))) if plain else None


def recompute_reason(recorded: Mapping[str, str]) -> str | None:
    """Say why no earlier row is kept because of the versions, or None when rows can be.

    ``recorded`` is as for :func:`other_versions`; an earlier version whose rows have the same
    values (:data:`ROW_VALUES_SINCE`) is no reason.
    """
    if unknown := [name for name, now in row_versions().items() if now == UNKNOWN_VERSION]:
        return (
            f"the version of {' and '.join(unknown)} in use is unknown (it is run without being "
            "installed), so earlier rows are never reused; install it with pip to reuse them"
        )
    if all(_same_values(n, recorded.get(n, ""), now) for n, now in row_versions().items()):
        return None
    differ = ", ".join(other_versions(recorded))
    return f"the earlier rows were computed by another version: {differ}"


def _shown(recorded: str) -> str:
    """Return a version as shown to the user: words for :data:`UNKNOWN_VERSION`."""
    return "unknown version" if recorded == UNKNOWN_VERSION else recorded


def restart_text() -> str | None:
    """Say that a package was replaced since it was loaded and the kernel must restart, or None.

    Until then this process runs, and records, the version it loaded.
    """
    replaced = [
        f"{name} {now} is installed, but {_LOADED[name]} is still running"
        for name, now in ((name, _installed(name)) for name in ROW_PACKAGES)
        if now != _INSTALLED_AT_IMPORT[name]
    ]
    if not replaced:
        return None
    return f"Restart the kernel, then run again: {'; '.join(replaced)}."
