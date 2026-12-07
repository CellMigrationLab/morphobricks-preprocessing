"""One run request for every route: the run's settings, each given, recorded or default.

The run's settings (the ``common`` section of an ADR 0011 settings file, ``defaults.toml``) are
resolved here, once, for every route (MorphoBricks-Spec ADR 0014 S3 and S4):
:func:`.dataset_run.preprocess_dataset` (``settings=`` a file or a mapping), the command line's
``run`` (``--settings FILE`` and its options) and the notebook's step 7 (*Load settings* and
its own widgets) all call :func:`resolve_run_request` and run the :class:`RunRequest` it
returns.

**Precedence** (owner decision 10 of 7 December 2026): a key the settings give wins, then the
earlier run's recorded value, then the default. A partial file changes only what it names:

- recorded by the earlier run, and taken over when not given: ``verify_content``,
  ``bin_count`` (for the pixel type it was recorded for), the histogram settings
  (``histogram_range``, ``robust_quantiles``, ``min_central_bins``) and the intensity limits
  (``outlier_limit``, ``saturation_limit``, ``min_images``). A field given replaces only itself
  (:func:`.run.recorded.settings_over_recorded`); the rest is the run's own rule
  (:func:`.run.recorded.resolve_inputs`).
- not taken over (each run's own choice): ``mode``, ``workers``, ``max_ram`` and
  ``memory_limit``; not given, they are the defaults of ``defaults.toml``.

**Workers** (owner decision 11 of 7 December 2026): the default is Auto under half the memory
available when the run starts, one image at a time when that cannot be read
(:func:`.run.workers.default_workers`); ``workers = "auto"`` without ``max_ram`` is that
default, ``max_ram = 0`` is Auto without a cap (:func:`.run.modes.settings_workers`).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings

from . import _brick_settings
from .content_memo import ContentMemo
from .lab_links import LabLinks
from .run.expected import ExpectedSources
from .run.modes import AUTO as AUTO
from .run.modes import RunMode, run_mode
from .run.modes import settings_workers as settings_workers
from .run.recorded import settings_over_recorded
from .run.workers import default_max_ram as default_max_ram
from .settings import COMMON, default_settings, load_settings, write_settings
from .settings import _defaults as _declared

if TYPE_CHECKING:
    from .dataset_run import PreprocessingPlan

GIVEN, RECORDED, DEFAULT = "given", "recorded", "default"
"""Where each run setting comes from (:attr:`RunRequest.sources`)."""
HISTOGRAM_KEYS = tuple(f.name for f in fields(HistogramSettings))
"""The ``common`` keys of the histogram settings."""
INTENSITY_KEYS = tuple(f.name for f in fields(IntensityCheckSettings))
"""The ``common`` keys of the intensity limits."""
RECORDED_KEYS = ("verify_content", "bin_count", *HISTOGRAM_KEYS, *INTENSITY_KEYS)
"""The keys the earlier run records and a run takes over when they are not given."""

Settings = str | os.PathLike | Mapping[str, Any]
"""A settings file (TOML, or JSON by suffix) or a mapping of the same shape."""


@dataclass(frozen=True)
class RunRequest:
    """The settings of one run, resolved: what :func:`.dataset_run.preprocess_dataset` runs.

    Attributes
    ----------
    given
        The ``common`` values the settings named (read-only), checked: what a partial file
        changes.
    sources
        For every ``common`` key, where its value comes from: :data:`GIVEN`, :data:`RECORDED`
        (the earlier run's, taken over by the run) or :data:`DEFAULT`.
    mode
        The :class:`.run.RunMode`, checked: ``mode``, ``verify_content`` (None: the earlier
        run's, else True), ``workers`` and ``max_ram`` (None: the default of every route), and
        the operational options of the route (the command line's lab-tool links, the
        notebook's progress, content memo and expected generation).
    memory_limit, bin_count
        As :func:`.run.run_experiment` takes them; ``bin_count`` None: the earlier run's (for
        its pixel type), else the pixel type's default (the run's own rule).
    histogram_settings, intensity_settings
        The fields given over the recorded ones (else the defaults); None when none is given
        (the run then takes the recorded ones).
    """

    given: Mapping[str, Any]
    sources: Mapping[str, str]
    mode: RunMode
    memory_limit: int
    bin_count: int | None
    histogram_settings: HistogramSettings | None
    intensity_settings: IntensityCheckSettings | None

    def run_arguments(self) -> dict[str, Any]:
        """Return the keyword arguments of :func:`.run.run_experiment` this request gives."""
        return {
            "mode": self.mode,
            "memory_limit": self.memory_limit,
            "bin_count": self.bin_count,
            "histogram_settings": self.histogram_settings,
            "intensity_settings": self.intensity_settings,
        }


def given_settings(settings: Settings | None) -> dict[str, Any]:
    """Return the ``common`` values ``settings`` names, every value checked; nothing added.

    Parameters
    ----------
    settings
        A settings file (TOML, or JSON by its ``.json`` suffix) or a mapping of the same shape;
        other sections (``cellpose``) are checked and left to their own step. None: nothing.

    Raises
    ------
    ValueError
        A ``SettingsError`` for an unknown section or key or another ``settings_version``, or
        the refusal of a value the run would refuse (:func:`.settings.load_settings`).
    """
    if settings is None:
        return {}
    if not isinstance(settings, Mapping):
        settings = Path(settings)
    load_settings(settings)  # every value checked against what the run accepts
    named = _brick_settings.set_values(settings, _declared()).get(COMMON, {})
    if "robust_quantiles" in named:
        named["robust_quantiles"] = tuple(named["robust_quantiles"])
    return named


def resolve_run_request(
    plan: PreprocessingPlan,
    settings: Settings | None = None,
    *,
    lab_links: LabLinks | None = None,
    checking: Callable[[str, int, int, str], None] | None = None,
    memo: ContentMemo | None = None,
    expected: ExpectedSources | None = None,
) -> RunRequest:
    """Resolve the run's settings: given, else the earlier run's recorded value, else default.

    Parameters
    ----------
    plan
        :func:`.dataset_run.plan_preprocessing`'s result: its ``recorded`` is the earlier run.
    settings
        The settings given (:func:`given_settings`): a file, or a mapping of what changes. A
        key it does not name keeps the earlier run's value where the run records one
        (:data:`RECORDED_KEYS`), else its default.
    lab_links, checking, memo, expected
        Operational options carried to :class:`.run.RunMode` (:class:`RunRequest`).

    Returns
    -------
    RunRequest

    Raises
    ------
    ValueError
        For a settings file or value refused (:func:`given_settings`), or ``max_ram`` with a
        whole number of workers.
    """
    given = given_settings(settings)
    defaults = default_settings()[COMMON]
    recorded = plan.recorded
    workers, max_ram = settings_workers(given.get("workers"), given.get("max_ram"))
    intensity, histogram = settings_over_recorded(
        recorded,
        {key: given[key] for key in INTENSITY_KEYS if key in given},
        {key: given[key] for key in HISTOGRAM_KEYS if key in given},
    )
    mode = RunMode(
        given.get("mode", defaults["mode"]),
        given.get("verify_content"),
        lab_links,
        workers,
        max_ram,
        checking,
        memo,
        expected,
    )
    return RunRequest(
        given=MappingProxyType(dict(given)),
        sources=MappingProxyType(_sources(given, recorded is not None)),
        mode=run_mode(mode),  # refuses what the run would refuse, before anything is read
        memory_limit=given.get("memory_limit", defaults["memory_limit"]),
        bin_count=given.get("bin_count"),
        histogram_settings=histogram,
        intensity_settings=intensity,
    )


def save_run_settings(
    values: Mapping[str, Any], path: str | os.PathLike, *, overwrite: bool = False
) -> Path:
    """Write ``values`` as the ``common`` section of a settings file (the notebook's export).

    The file the other routes read (``preprocess_dataset(settings=path)``, ``run --settings
    path``): every ``common`` key, those not in ``values`` at their default
    (:func:`.settings.write_settings`; checked, atomic, read back). An existing file is
    refused unless ``overwrite``.

    Raises
    ------
    FileExistsError
        When ``path`` exists and ``overwrite`` is False.
    ValueError
        For a value the run refuses.
    """
    return write_settings({COMMON: dict(values)}, path, overwrite=overwrite)


def _sources(given: Mapping[str, Any], has_recorded: bool) -> dict[str, str]:
    """Return where each ``common`` value comes from."""
    sources = {}
    for key in _declared()[COMMON]:
        if key in given:
            sources[key] = GIVEN
        elif has_recorded and key in RECORDED_KEYS:
            sources[key] = RECORDED
        else:
            sources[key] = DEFAULT
    return sources


__all__ = [
    "AUTO",
    "DEFAULT",
    "GIVEN",
    "HISTOGRAM_KEYS",
    "INTENSITY_KEYS",
    "RECORDED",
    "RECORDED_KEYS",
    "RunRequest",
    "default_max_ram",
    "given_settings",
    "resolve_run_request",
    "save_run_settings",
    "settings_workers",
]
