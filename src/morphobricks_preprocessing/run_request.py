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
  (``outlier_limit``, ``saturation_limit``, ``min_images``, ``repeat_fold_limit``) and the
  limits of the report page (:mod:`.report_limits`). A field
  given replaces only itself (:func:`.run.recorded.settings_over_recorded`); the rest is the
  run's own rule
  (:func:`.run.recorded.resolve_inputs`).
- not taken over (each run's own choice): ``mode``, ``workers``, ``max_ram``, ``memory_limit``
  and ``image_bank``; not given, they are the defaults of ``defaults.toml``.

**Workers** (owner decision 11 of 7 December 2026): the default is Auto under half the memory
available when the run starts, one image at a time when that cannot be read
or when the images are small (:data:`.run.workers.SMALL_IMAGE`;
:func:`.run.workers.default_workers`); ``workers = "auto"`` without ``max_ram`` is that
default, ``max_ram = 0`` is Auto without a cap (:func:`.run.modes.settings_workers`).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, fields, replace
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings

from . import _brick_settings
from .content_memo import ContentMemo
from .entry_defaults import defaults_text
from .entry_settings import BRICK_DEFAULT
from .lab_links import LabLinks
from .report_limits import LIMIT_KEYS, ReportLimits
from .run.expected import ExpectedSources
from .run.modes import AUTO as AUTO
from .run.modes import RunMode, run_mode
from .run.modes import settings_workers as settings_workers
from .run.recorded import settings_over_recorded
from .run.workers import default_max_ram as default_max_ram
from .settings import (
    COMMON,
    default_settings,
    limit_help,
    load_settings,
    run_arguments,
    write_settings,
)
from .settings import _defaults as _declared

if TYPE_CHECKING:
    from .dataset_run import PreprocessingPlan

GIVEN, RECORDED, DEFAULT = "given", "recorded", "default"
"""Where each run setting comes from (:attr:`RunRequest.sources`)."""
HISTOGRAM_KEYS = tuple(f.name for f in fields(HistogramSettings))
"""The ``common`` keys of the histogram settings."""
INTENSITY_KEYS = tuple(f.name for f in fields(IntensityCheckSettings))
"""The ``common`` keys of the intensity limits."""
RECORDED_KEYS = ("verify_content", "bin_count", *HISTOGRAM_KEYS, *INTENSITY_KEYS, *LIMIT_KEYS)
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
        run's, else True), ``workers`` and ``max_ram`` (None: the default of every route),
        ``report_limits`` (the ones given over the recorded ones; None when none is given), and
        the operational options of the route (the command line's lab-tool links, the
        notebook's progress, content memo and expected generation).
    memory_limit, bin_count
        As :func:`.run.run_experiment` takes them; ``bin_count`` None: the earlier run's (for
        its pixel type), else the pixel type's default (the run's own rule).
    histogram_settings, intensity_settings
        The fields given over the recorded ones (else the defaults); None when none is given
        (the run then takes the recorded ones).
    plan_target
        The plan it was resolved against (:func:`plan_target`): its experiment folder, its
        output folder and the earlier run's generation. :func:`.dataset_run.preprocess_dataset`
        runs the request only with a plan of the same target (review bw, blocker B2); None (a
        request not made by :func:`resolve_run_request`) is run with no plan.
    """

    given: Mapping[str, Any]
    sources: Mapping[str, str]
    mode: RunMode
    memory_limit: int
    bin_count: int | None
    histogram_settings: HistogramSettings | None
    intensity_settings: IntensityCheckSettings | None
    plan_target: tuple[str | None, str | None, str | None] | None = None

    def defaults_text(self) -> str:
        """Return the list of the settings left at their default, as every brick prints it.

        A setting that has no default, and one the earlier run recorded, is not among them.
        """
        declared = _declared()[COMMON]
        left = {
            f"{COMMON}.{key}": {"value": declared[key].default, "source": BRICK_DEFAULT}
            for key, source in self.sources.items()
            if source == DEFAULT and declared[key].has_default
        }
        return defaults_text(left)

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
    # Read once (review br blocker 3): the values checked are the values named, even when the
    # file is replaced while it is read.
    snapshot = _brick_settings._read(settings)  # noqa: SLF001 (the vendored reader)
    load_settings(snapshot)  # every value checked against what the run accepts
    named = _brick_settings.set_values(snapshot, _declared()).get(COMMON, {})
    if "robust_quantiles" in named:
        named["robust_quantiles"] = tuple(named["robust_quantiles"])
    return named


WORKER_KEYS = ("workers", "max_ram")
"""The two keys of one choice: how many images are read at once."""


def layered_workers(base: Mapping[str, Any], over: Mapping[str, Any]) -> dict[str, Any]:
    """Return ``workers`` and ``max_ram`` of ``over`` laid over those of ``base``.

    A key ``over`` names wins (owner decision 10: the key named explicitly). The two keys are
    one choice, so ``over`` replaces the pair where they would contradict: a whole number of
    workers it names drops ``base``'s ``max_ram`` (a cap is Auto's only), and a ``max_ram`` it
    names without ``workers`` drops ``base``'s whole number of workers (``max_ram`` alone is
    Auto under that cap). The command line's options over ``--settings`` and the notebook's
    *Load settings* over its own choice. Only these two keys are returned.
    """
    out = {key: base[key] for key in WORKER_KEYS if key in base}
    named = {key: over[key] for key in WORKER_KEYS if key in over}
    if "workers" in named and named["workers"] != AUTO and "max_ram" not in named:
        out.pop("max_ram", None)
    if "max_ram" in named and "workers" not in named and out.get("workers", AUTO) != AUTO:
        out.pop("workers")
    return out | named


def cap_text(max_ram: int) -> str:
    """Return a ``max_ram`` byte count as the routes show it: ``2.79 GiB``, ``0 (no cap)``.

    One text for the command line's and the notebook's replaced-value lines (owner
    decision 55): GiB with at most two decimals.
    """
    if max_ram == 0:
        return "0 (no cap)"
    if max_ram < 0.01 * 2**30:  # never "0 GiB", which reads as no cap
        return f"{max_ram / 2**20:.2f}".rstrip("0").rstrip(".") + " MiB"
    return f"{max_ram / 2**30:.2f}".rstrip("0").rstrip(".") + " GiB"


def replaced_workers(base: Mapping[str, Any], over: Mapping[str, Any]) -> list[str]:
    """Return the keys of ``base`` that :func:`layered_workers` drops for ``over``'s other key.

    Owner decision 55: the newest explicit choice wins, but the value it replaces is said.
    """
    kept = layered_workers(base, over)
    return [key for key in WORKER_KEYS if key in base and key not in over and key not in kept]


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
    limits = {key: given[key] for key in LIMIT_KEYS if key in given}
    if limits:  # the others stay as the earlier run recorded them
        limits = replace(plan.recorded_limits or ReportLimits(), **limits)
    mode = RunMode(
        given.get("mode", defaults["mode"]),
        given.get("verify_content"),
        lab_links,
        workers,
        max_ram,
        checking,
        memo,
        expected,
        plan.recorded_sha256,  # bound to the earlier run resolved against (br blocker 3)
        report_limits=limits or None,
        image_bank=given.get("image_bank", defaults["image_bank"]),
    )
    applied = _recorded_applied(plan)
    _check_effective(given, defaults, plan, applied, (intensity, histogram))
    return RunRequest(
        given=MappingProxyType(dict(given)),
        sources=MappingProxyType(_sources(given, applied)),
        mode=run_mode(mode),  # refuses what the run would refuse, before anything is read
        memory_limit=given.get("memory_limit", defaults["memory_limit"]),
        bin_count=given.get("bin_count"),
        histogram_settings=histogram,
        intensity_settings=intensity,
        plan_target=plan_target(plan),
    )


def plan_target(plan: PreprocessingPlan) -> tuple[str | None, str | None, str | None]:
    """Return what a run request is bound to: the plan's experiment, output folder and generation.

    The experiment and output folders resolved, as text; the generation is the plan's
    ``recorded_sha256`` (the earlier run its settings were resolved against, br blocker 3).
    """
    experiment = getattr(plan, "experiment", None)
    output = getattr(plan, "output_folder", None)
    return (
        None if experiment is None else str(Path(experiment).resolve()),
        None if output is None else str(Path(output).resolve()),
        getattr(plan, "recorded_sha256", None),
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


def _recorded_applied(plan: PreprocessingPlan) -> dict[str, Any]:
    """Return the earlier run's values the run takes over when not given, by ``common`` key.

    Only those it actually applies (review br blocker 3): the intensity limits when the
    earlier run recorded them, and the bin count only for the pixel type it was recorded for
    (:func:`.run.steps._bins`).
    """
    recorded = plan.recorded
    if recorded is None:
        return {}
    settings = recorded.settings
    applied: dict[str, Any] = {"verify_content": settings.verify_content}
    applied |= {key: getattr(settings.histogram, key) for key in HISTOGRAM_KEYS}
    if recorded.intensity_checks is not None:
        applied |= {key: getattr(recorded.intensity_checks, key) for key in INTENSITY_KEYS}
    if plan.recorded_limits is not None:
        applied |= plan.recorded_limits.to_dict()
    pre = plan.preflight
    dtype = None if pre is None or pre.metadata.dtype is None else pre.metadata.dtype.name
    if settings.bin_count is not None and dtype is not None and recorded.dtype == dtype:
        applied["bin_count"] = settings.bin_count
    return applied


def recorded_values(plan: PreprocessingPlan) -> dict[str, Any]:
    """Return a recorded run's settings as ``common`` values to give to another run.

    ``plan.recorded`` is the run they come from, ``plan.preflight`` the images they are for (a
    bin count holds only for the pixel type it was recorded for). Values not recorded are left
    out, so each is the default.
    """
    values = {key: value for key, value in _recorded_applied(plan).items() if value is not None}
    if "robust_quantiles" in values:  # a settings file's array
        values["robust_quantiles"] = list(values["robust_quantiles"])
    return values


def _check_effective(
    given: Mapping[str, Any],
    defaults: Mapping[str, Any],
    plan: PreprocessingPlan,
    applied: Mapping[str, Any],
    merged: tuple[IntensityCheckSettings | None, HistogramSettings | None],
) -> None:
    """Check the settings the run will use, given over recorded over default, as one whole.

    Review br blocker 3: not only the keys named (checked against the defaults by
    :func:`given_settings`) but the effective request, merged with the earlier run's values.

    Raises
    ------
    ValueError
        For an effective value the run refuses.
    """
    effective = {**defaults, **applied, **given}
    intensity, histogram = merged
    for value in (intensity, histogram):
        effective |= (
            {} if value is None else {f.name: getattr(value, f.name) for f in fields(value)}
        )
    effective = {key: value for key, value in effective.items() if value is not None}
    if "robust_quantiles" in effective:
        effective["robust_quantiles"] = list(effective["robust_quantiles"])
    run_arguments({COMMON: effective})


def _sources(given: Mapping[str, Any], applied: Mapping[str, Any]) -> dict[str, str]:
    """Return where each ``common`` value comes from: "recorded" only for a value applied."""
    sources = {}
    for key in _declared()[COMMON]:
        if key in given:
            sources[key] = GIVEN
        elif key in applied:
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
    "LIMIT_KEYS",
    "RECORDED",
    "RECORDED_KEYS",
    "RunRequest",
    "cap_text",
    "default_max_ram",
    "given_settings",
    "layered_workers",
    "plan_target",
    "replaced_workers",
    "resolve_run_request",
    "save_run_settings",
    "settings_workers",
    "ReportLimits",
    "limit_help",
]
