"""The versions of the packages that determine a run's output (moved from :mod:`.manifest`).

:mod:`.manifest` re-exports :func:`package_versions`.
"""

from __future__ import annotations

import platform
from collections.abc import Mapping
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version

import morphobricks_normalization
import numpy as np
import tifffile

ROW_PACKAGES = ("morphobricks-preprocessing", "morphobricks-normalization")
"""The packages whose versions a file's rows (histograms and image QC) depend on."""


def package_versions() -> dict[str, str]:
    """Return the versions of the packages that determine the output.

    Returns
    -------
    dict
        ``{package: version}`` for this package, the normalization brick (it computes the
        histograms and writes the plane-histogram table), ``pyarrow`` (which writes and reads
        that Parquet table, Spec ADR 0008 PQ6: recorded, never compared), NumPy, tifffile and
        Python. ``pyarrow``'s version is read from its installed metadata, not imported.
    """
    try:
        own = version("morphobricks-preprocessing")
    except PackageNotFoundError:  # running from a source checkout without installing
        own = "0.0.0+unknown"
    return {
        "morphobricks-preprocessing": own,
        "morphobricks-normalization": morphobricks_normalization.__version__,
        "pyarrow": version("pyarrow"),
        "numpy": np.__version__,
        "tifffile": tifffile.__version__,
        "python": platform.python_version(),
    }


def row_versions() -> dict[str, str]:
    """Return the versions of the packages that compute rows (:data:`ROW_PACKAGES`)."""
    return dict(_row_versions())


@lru_cache(maxsize=1)
def _row_versions() -> tuple[tuple[str, str], ...]:
    """Read :func:`row_versions` once per process (it is asked for every file of a run)."""
    versions = package_versions()
    return tuple((name, versions[name]) for name in ROW_PACKAGES)


def other_versions(recorded: Mapping[str, str]) -> list[str]:
    """Name each package that computes rows whose recorded version is not the installed one.

    Rows of an earlier run (:mod:`.run.reuse`) are then recomputed and the report does not
    compute its findings again (:mod:`.report_page_source`). The rows an interrupted run staged
    follow the same :func:`row_versions`, which are in their key (:mod:`.run.staging`).

    Parameters
    ----------
    recorded
        The versions recorded with the rows, by package name; more packages may be named.

    Returns
    -------
    list of str
        ``"<package> <recorded version, or not recorded> (now <installed version>)"``; empty
        when the versions are the same.
    """
    return [
        f"{name} {recorded.get(name, 'not recorded')} (now {now})"
        for name, now in row_versions().items()
        if recorded.get(name) != now
    ]
