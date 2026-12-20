"""The intensity limits a run's manifest leaves out (ChatGPT review fo F2 of #699).

A run older than the repeat fold check records the other limits but not ``repeat_fold_limit``,
which normalization's reader then sets to its default (1.5). The manifest keeps which limits were
defaulted (:attr:`.manifest.RunManifest.intensity_defaulted`, never written), so the default is
never taken as the run's recorded setting.
"""

from __future__ import annotations

from morphobricks_normalization.checks import IntensityCheckSettings


def defaulted_limits(checks: object) -> tuple[str, ...]:
    """Return the limits a recorded ``intensity_checks`` object leaves out; () without one."""
    if not isinstance(checks, dict):
        return ()
    keys = IntensityCheckSettings().to_dict()
    return tuple(key for key in keys if key != "library_version" and key not in checks)


__all__ = ["defaulted_limits"]
