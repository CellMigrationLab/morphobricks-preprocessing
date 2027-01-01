"""The brick's settings: load, modify, save and pass them (MorphoBricks-Spec ADR 0011).

Every MorphoBricks brick exposes the same five functions under the same names, built on the
vendored Spec module ``_brick_settings``. The defaults are declared once, in the package's
``defaults.toml``, in three sections:

- ``common``: the run (:func:`.run.run_experiment`): its mode, workers, memory limit, bins,
  histogram range and the limits of the intensity checks;
- ``cellpose``: the Cellpose segmentation (:class:`.segmentation_cellpose.Settings`, with the
  model and the device);
- ``live``: your limits that leave out poor images automatically while they are acquired
  (:class:`.live_limits.LiveQualityLimits`), each unset: none is left out.

Load, modify, run::

    settings = load_settings("preprocessing.toml")      # or None: the defaults
    settings = update_settings(settings, {"cellpose": {"flow_threshold": 0.6}})
    save_settings(settings, "settings_used/preprocessing.toml")
    result = run_experiment(folder, axes, output_folder=out, **run_arguments(settings))
    cellpose = cellpose_settings(settings)               # the Settings of a segmentation

Every value is checked when settings are loaded, updated or saved, by the same classes the
run and the segmentation use. Not settings: the experiment description (``morphobricks.toml``),
the run manifest and the records, and every rule the Spec defines.
"""

from __future__ import annotations

import copy
import functools
import json
import os
import tempfile
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import fields
from importlib import resources
from pathlib import Path
from typing import Any

from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings

from . import _brick_settings
from .live_limits import LiveQualityLimits
from .report_limits import LIMIT_KEYS, ReportLimits
from .run.modes import RunMode, run_mode, settings_workers
from .segmentation_cellpose_model import BUILTIN_MODELS
from .segmentation_cellpose_settings import Settings
from .segmentation_record import DEVICES, SegmentationError

DEFAULTS_FILE = "defaults.toml"
"""The package-data file that declares every setting, its default, unit and help."""
COMMON = _brick_settings.COMMON
"""The section of the run's settings."""
CELLPOSE = "cellpose"
"""The section of the Cellpose segmentation's settings."""
LIVE = "live"
"""The section of the limits that leave out images during an acquisition."""
CELLPOSE_CHOICES = ("model", "device")
"""The keys of :data:`CELLPOSE` that are not fields of :class:`.Settings`."""


def default_settings(section: str | None = None) -> dict[str, Any]:
    """Return the settings at their defaults: ``common`` and ``cellpose``, or ``section``.

    ``live`` has no default: it is there only when it is asked for or set.

    A setting off by default (``verify_content``, ``max_ram``, ``bin_count``, ``diameter``)
    is left out: unset, it keeps its meaning (for example the model's native scale).
    """
    return _brick_settings.default_settings(_defaults(), [section or CELLPOSE])


def limit_help() -> dict[str, str]:
    """Return the help of each report limit, as ``defaults.toml`` gives it."""
    declared = _defaults()[COMMON]
    return {key: declared[key].help for key in LIMIT_KEYS}


def load_settings(path_or_mapping: str | os.PathLike | Mapping | None = None) -> dict[str, Any]:
    """Return a settings file or mapping merged onto the defaults, every value checked.

    Parameters
    ----------
    path_or_mapping
        A TOML settings file (JSON by its ``.json`` suffix) or a mapping of the same shape
        (``{"cellpose": {"batch_size": 4}}``); it may set only what it changes. None gives
        :func:`default_settings`.

    Returns
    -------
    dict
        The whole effective settings, for :func:`update_settings`, :func:`save_settings`,
        :func:`request_parameters`, :func:`run_arguments` and :func:`cellpose_settings`.

    Raises
    ------
    ValueError
        A ``SettingsError`` for an unknown section or key or another ``settings_version``;
        otherwise the refusal of the class that checks the value (a ``SegmentationError``
        for a Cellpose setting).
    """
    if path_or_mapping is None:
        return default_settings()
    return _checked(_brick_settings.load_settings(path_or_mapping, _defaults(), [CELLPOSE]))


def update_settings(settings: Mapping, changes: Mapping) -> dict[str, Any]:
    """Return ``settings`` with ``changes`` merged in (the "modify" step), every value checked.

    ``changes`` has the shape of a settings file, ``{"common": {"workers": "auto"}}``. The
    same refusals as :func:`load_settings`; ``settings`` itself is left unchanged.
    """
    return _checked(_brick_settings.update_settings(settings, changes, _defaults()))


def save_settings(settings: Mapping, path: str | os.PathLike) -> Path:
    """Write the whole settings to ``path`` (TOML, or JSON by suffix), atomically; return it.

    Every section, key and value is checked first, and a setting ``settings`` lacks is
    written with its default (one off by default stays unwritten).
    """
    whole = _brick_settings.update_settings(default_settings(), settings, _defaults())
    return _brick_settings.save_settings(_checked(whole), path)


def request_parameters(settings: Mapping, section: str | None = None) -> dict[str, Any]:
    """Return the flat parameters of one request: ``common`` overlaid with ``section``.

    The same values whether the brick runs alone or through MorphoFeature (ADR 0011).
    """
    return _brick_settings.request_parameters(settings, section)


def run_arguments(settings: Mapping) -> dict[str, Any]:
    """Return the keyword arguments of :func:`.run.run_experiment` the ``common`` settings give.

    ``mode`` (a :class:`.run.RunMode`), ``memory_limit``, ``bin_count`` (None when unset),
    ``histogram_settings`` and ``intensity_settings``.

    Raises
    ------
    ValueError
        For a value the run refuses.
    """
    params = request_parameters(settings)
    memory_limit = params["memory_limit"]
    if isinstance(memory_limit, bool) or not isinstance(memory_limit, int) or memory_limit < 1:
        raise ValueError(
            f"memory_limit must be a whole number of bytes above 0, not {memory_limit!r}"
        )
    bins = params.get("bin_count")
    if bins is not None and (isinstance(bins, bool) or not isinstance(bins, int) or bins < 1):
        raise ValueError(f"bin_count must be a whole number of at least 1, not {bins!r}")
    workers, max_ram = settings_workers(params["workers"], params.get("max_ram"))
    mode = RunMode(
        params["mode"],
        params.get("verify_content"),
        workers=workers,
        max_ram=max_ram,
        report_limits=ReportLimits(**{key: params[key] for key in LIMIT_KEYS}),
        image_bank=params["image_bank"],
    )
    return {
        "mode": run_mode(mode),
        "memory_limit": memory_limit,
        "bin_count": bins,
        "histogram_settings": HistogramSettings(
            **{f.name: params[f.name] for f in fields(HistogramSettings)}
        ),
        "intensity_settings": IntensityCheckSettings(
            **{f.name: params[f.name] for f in fields(IntensityCheckSettings)}
        ),
    }


def cellpose_settings(settings: Mapping) -> Settings:
    """Return the Cellpose :class:`.Settings` of the ``cellpose`` section.

    The model and the device (:data:`CELLPOSE_CHOICES`) are read with
    :func:`request_parameters` too; they are checked here and chosen when the model loads.

    Raises
    ------
    SegmentationError
        For a value :class:`.Settings` refuses, or an unknown model or device.
    """
    params = request_parameters(settings, CELLPOSE)
    if params["model"] not in BUILTIN_MODELS:
        raise SegmentationError(
            f"The model must be one of {', '.join(BUILTIN_MODELS)}, not {params['model']!r}."
        )
    if params["device"] not in DEVICES:
        raise SegmentationError(
            f"The device must be one of {', '.join(DEVICES)}, not {params['device']!r}."
        )
    return Settings(**{f.name: params[f.name] for f in fields(Settings) if f.name in params})


def live_limits(settings: Mapping) -> LiveQualityLimits | None:
    """Return the limits of the ``live`` section for a session; None when the section is empty.

    With ``channels`` alone they leave out nothing, and the session says so at its start.

    Raises
    ------
    ValueError
        For a value :class:`.live_limits.LiveQualityLimits` refuses.
    """
    found = LiveQualityLimits(**settings.get(LIVE, {}))
    return found if found or found.channels else None


def limit_sections(settings: Mapping, sections: Iterable[str]) -> dict[str, Any]:
    """Return ``settings`` holding only ``common`` and ``sections`` (the command's ``--section``).

    A section ``settings`` does not hold is taken at its defaults.

    Raises
    ------
    ValueError
        A ``SettingsError`` naming an unknown section.
    """
    sections = list(sections)
    wanted = default_settings()
    for section in sections:
        wanted |= default_settings(section)  # refuses an unknown section, naming it
    return {
        key: copy.deepcopy(settings.get(key, value))
        for key, value in wanted.items()
        if key == "settings_version" or key == COMMON or key in sections
    }


def settings_text(settings: Mapping) -> str:
    """Return the TOML text of a settings file of exactly the sections ``settings`` holds.

    Each section is completed with its defaults and checked as :func:`save_settings` checks
    it; ``common`` is always written.

    Raises
    ------
    ValueError
        As :func:`save_settings`; also when the text would not read back as the settings.
    """
    whole = _complete(settings)
    text = _brick_settings.dumps(whole)
    if tomllib.loads(text) != json.loads(json.dumps(whole)):
        raise _brick_settings.SettingsError(
            "the settings do not read back as written; nothing was written"
        )
    return text


def write_settings(settings: Mapping, path: str | os.PathLike, *, overwrite: bool = False) -> Path:
    """Write exactly the sections ``settings`` holds to ``path`` (TOML, or JSON by suffix).

    Like :func:`save_settings` (checked, atomic, read back), but a section ``settings`` lacks
    stays out, and an existing ``path`` is refused unless ``overwrite``. Without
    ``overwrite`` the file is created exclusively (a hard link of the checked file, else an
    exclusive create where the folder takes no links), so a file created by another program
    in between is never replaced (review br FILE).

    Raises
    ------
    FileExistsError
        When ``path`` exists (also a broken link) and ``overwrite`` is False.
    ValueError
        As :func:`save_settings`.
    """
    path = Path(path)
    whole = _complete(settings)
    if overwrite:
        return _brick_settings.save_settings(whole, path)
    exists = FileExistsError(f"{path} exists already; it is kept (overwrite it to replace it)")
    if path.exists() or path.is_symlink():
        raise exists
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=path.suffix)
    os.close(fd)
    checked = Path(name)
    try:
        _brick_settings.save_settings(whole, checked)  # checked and read back, by suffix
        try:
            os.link(checked, path)  # atomic, and never over an existing file
        except FileExistsError:
            raise exists from None
        except OSError:  # a folder that takes no hard links
            _claim_and_replace(checked, path, exists)
    finally:
        checked.unlink(missing_ok=True)
    return path


def _claim_and_replace(checked: Path, path: Path, exists: FileExistsError) -> None:
    """Put ``checked`` at ``path`` whole, never over a file created in between.

    The name is claimed by an exclusive create (an empty file), then the checked file is
    renamed over that claim: the settings appear whole, never half written (review of
    7 December 2026, finding 8). A failed rename takes the claim back.
    """
    try:
        path.open("xb").close()
    except FileExistsError:
        raise exists from None
    try:
        os.replace(checked, path)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _complete(settings: Mapping) -> dict[str, Any]:
    """Return ``settings`` with ``common`` and each section it holds completed, checked."""
    held = [key for key in settings if key not in ("settings_version", COMMON)]
    base = _brick_settings.default_settings(_defaults(), held)
    return _checked(_brick_settings.update_settings(base, settings, _defaults()))


@functools.cache
def _defaults() -> dict[str, dict[str, _brick_settings.Entry]]:
    """Return the declared settings of the package's ``defaults.toml`` (read once)."""
    with resources.as_file(resources.files(__package__) / DEFAULTS_FILE) as path:
        return _brick_settings.read_defaults(path)


def _checked(settings: Mapping) -> dict[str, Any]:
    """Return a copy of ``settings`` once every section it holds is accepted."""
    out = copy.deepcopy(dict(settings))
    if COMMON in out:
        run_arguments(out)
    if CELLPOSE in out:
        cellpose_settings(out)
    live_limits(out)
    return out


__all__ = [
    "CELLPOSE",
    "CELLPOSE_CHOICES",
    "COMMON",
    "DEFAULTS_FILE",
    "LIVE",
    "cellpose_settings",
    "default_settings",
    "limit_sections",
    "limit_help",
    "live_limits",
    "load_settings",
    "request_parameters",
    "run_arguments",
    "save_settings",
    "settings_text",
    "update_settings",
    "write_settings",
]
