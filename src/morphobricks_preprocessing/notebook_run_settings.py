"""Step 7's settings file: *Load settings* and *Save settings* (owner decision of 7 December 2026).

The same ADR 0011 settings file the other routes read: ``preprocess_dataset(settings=FILE)`` and
``morphobricks-preprocessing run --settings FILE``. One rule for all three
(:mod:`.run_request`): a key the file names wins, then the earlier run's recorded value, then
the default.

- **Load settings** reads the file with :func:`.run_request.given_settings` and sets only the
  widgets of the keys it names; the others keep what they show (the earlier run's values, or
  the defaults: :mod:`.notebook_prefill`). A value the widgets cannot show exactly (a number of
  workers other than 1, 2, 4, 8 or Auto, a size outside a field's range) is refused, naming
  it, and nothing is changed.
- **Save settings** writes the widgets' settings (:func:`.run_request.save_run_settings`); an
  existing file is never replaced. The number of workers and the memory cap are written only
  once you changed them (the default cap is this computer's), and the bin count only when it
  is not the pixel type's default.

The run itself goes through the same resolver: :meth:`_RunSettingsFile._run_request` gives it
every value the widgets show.
"""

from __future__ import annotations

import html
from dataclasses import replace
from pathlib import Path
from typing import Any

import ipywidgets as widgets

from . import notebook_style as ui
from .dataset_run import PreprocessingPlan
from .notebook_options import WORKER_OPTIONS
from .run_request import (
    AUTO,
    HISTOGRAM_KEYS,
    INTENSITY_KEYS,
    RunRequest,
    given_settings,
    resolve_run_request,
    save_run_settings,
    settings_workers,
)

SETTINGS_FILE_HELP = (
    "A settings file (TOML) holds the run's settings, to keep beside the results or to run the "
    "same way from Python (<code>preprocess_dataset(plan, settings=FILE)</code>) or the command "
    "line (<code>run --settings FILE</code>). <b>Load settings</b> changes only the settings the "
    "file names; the others stay as shown (the earlier run's, or the defaults). <b>Save "
    "settings</b> never replaces an existing file."
)
_OFFERED_WORKERS = tuple(value for _, value in WORKER_OPTIONS)


class _RunSettingsFile:
    """Step 7's *Load settings* and *Save settings*, and the run request of the widgets."""

    def _build_settings_file(self) -> list[widgets.Widget]:
        """Build the settings file's path, its two buttons and their status; return them."""
        self.settings_path = widgets.Text(
            placeholder="preprocessing.toml", description="Settings file", style={}
        )
        self.load_settings_button = ui.button("Load settings", style="info", icon="upload")
        self.save_settings_button = ui.button("Save settings", style="info", icon="save")
        self.settings_file_status = widgets.HTML()
        self.load_settings_button.on_click(lambda _: self.load_run_settings())
        self.save_settings_button.on_click(lambda _: self.save_run_settings())
        return [
            widgets.HTML("<b>Settings file</b>"),
            widgets.HBox(
                [self.settings_path, self.load_settings_button, self.save_settings_button]
            ),
            self.settings_file_status,
            ui.help_text(SETTINGS_FILE_HELP),
        ]

    def _settings_file(self) -> Path:
        return Path(ui.clean_path(self.settings_path.value) or "preprocessing.toml")

    # The values the widgets give ----------------------------------------------------------

    def _widget_settings(self) -> dict[str, Any]:
        """Return every ``common`` value the widgets show (what the run is given)."""
        histogram = self._histogram_settings()  # ValueError for quantiles that cannot be used
        intensity = self.run_checks.settings()
        values = {
            "mode": self.mode.value,
            "verify_content": self.verify_content.value,
            "workers": self.workers.value,
            "memory_limit": self._memory_limit(),
            "bin_count": self.bins.value,
            **{key: getattr(histogram, key) for key in HISTOGRAM_KEYS},
            **{key: getattr(intensity, key) for key in INTENSITY_KEYS},
        }
        if self.workers.value == AUTO:
            values["max_ram"] = round(self.max_ram_gib.value * 2**30)  # 0: no cap
        return values

    def _run_request(self, plan: PreprocessingPlan) -> RunRequest:
        """Return the run request of the widgets (every value given), with this press's options."""
        return resolve_run_request(
            plan,
            {"common": self._widget_settings()},
            checking=self._checking,
            memo=getattr(self, "_press_memo", None),  # cell 5's press (content_memo)
            expected=getattr(self, "_press_expected", None),  # its segmented images (bc B2)
        )

    # Save -------------------------------------------------------------------------------------

    def save_run_settings(self) -> Path | None:
        """Write the widgets' settings to the settings file; return it, or None when refused."""
        try:
            values = self._widget_settings()
            if not self._workers_chosen:  # the default cap is this computer's: not written
                values.pop("workers")
                values.pop("max_ram", None)
            if values["bin_count"] == getattr(self, "_default_bins", None):
                values.pop("bin_count")  # the pixel type's default, wherever the file is used
            path = save_run_settings(values, self._settings_file())
        except FileExistsError as exc:
            self._settings_file_refused("The settings were not saved.", exc)
            return None
        except (ValueError, OSError) as exc:
            self._settings_file_refused("The settings were not saved.", exc)
            return None
        self.settings_file_status.value = ui.status(
            "ok", "Settings saved.", [html.escape(str(path))]
        )
        return path

    # Load -------------------------------------------------------------------------------------

    def load_run_settings(self) -> dict[str, Any] | None:
        """Show the settings the file names; return them, or None when refused."""
        path = self._settings_file()
        try:
            given = given_settings(path)
            workers = settings_workers(given.get("workers"), given.get("max_ram"))
            self._check_shown(given, workers[0])
        except (ValueError, OSError) as exc:
            self._settings_file_refused("The settings were not loaded; nothing changed.", exc)
            return None
        self._show_given(given, workers)
        named = ", ".join(sorted(given)) or "none"
        self.settings_file_status.value = ui.status(
            "ok",
            "Settings loaded.",
            [
                html.escape(f"{path}: {named}."),
                "The other settings stay as shown (the earlier run's, or the defaults).",
            ],
        )
        return given

    def _check_shown(self, given: dict[str, Any], workers: object) -> None:
        """Refuse a value the widgets cannot show exactly (it would be clipped or rounded)."""
        if "workers" in given and workers is not None and workers not in _OFFERED_WORKERS:
            raise ValueError(
                f"workers = {workers!r}: the notebook offers 1, 2, 4, 8 or auto; use the "
                "command line or Python for another number"
            )
        bins = given.get("bin_count")
        if bins is not None and not self.bins.min <= bins <= self.bins.max:
            raise ValueError(
                f"bin_count = {bins}: this pixel type takes {self.bins.min} to {self.bins.max}"
            )
        limit = given.get("memory_limit")
        if limit is not None and not self.memory_gib.min <= limit / 2**30 <= self.memory_gib.max:
            raise ValueError(f"memory_limit = {limit} bytes is outside what the notebook offers")
        cap = given.get("max_ram")
        if cap is not None and cap / 2**30 > self.max_ram_gib.max:
            raise ValueError(f"max_ram = {cap} bytes is outside what the notebook offers")

    def _show_given(self, given: dict[str, Any], workers: tuple[object, object]) -> None:
        """Set the widgets of the keys ``given`` names; leave every other widget as it is."""
        advanced = {"memory_limit", "bin_count", "histogram_range", "robust_quantiles"}
        if advanced & given.keys():
            self.recommended.value = False  # ticking it would set them back
        if "mode" in given:
            self.mode.value = given["mode"]
        if "verify_content" in given:
            self.verify_content.value = given["verify_content"]
        if "memory_limit" in given:
            self.memory_gib.value = given["memory_limit"] / 2**30
        if "bin_count" in given:
            self.bins.value = given["bin_count"]
        if "histogram_range" in given:
            self.histogram_range.value = given["histogram_range"]
        if "robust_quantiles" in given:
            self.robust_low.value, self.robust_high.value = given["robust_quantiles"]
        if "min_central_bins" in given:
            self._histogram_base = replace(
                self._histogram_base, min_central_bins=given["min_central_bins"]
            )
        intensity = {key: given[key] for key in INTENSITY_KEYS if key in given}
        if intensity:
            self.run_checks.use(replace(self.run_checks.settings(), **intensity))
        if "workers" in given or "max_ram" in given:
            self._show_workers(*workers)
        self._settings_edited()

    def _show_workers(self, workers: object, max_ram: int | None) -> None:
        """Show the workers given: the default (None), Auto with or without a cap, or a number."""
        self._setting_workers = True
        try:
            if workers is None:  # the default: as the notebook starts
                self.workers.value = 1 if self._default_cap is None else AUTO
                self.max_ram_gib.value = self._default_cap or 0
            else:
                self.workers.value = workers
                self.max_ram_gib.value = 0 if max_ram is None else max_ram / 2**30
        finally:
            self._setting_workers = False
        self._workers_chosen = workers is not None
        self.workers_note.value = ""

    def _settings_file_refused(self, title: str, exc: Exception) -> None:
        self.settings_file_status.value = ui.status("error", title, [html.escape(str(exc))])


__all__ = ["SETTINGS_FILE_HELP", "_RunSettingsFile"]
