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
  The number of workers and the memory cap are one choice, laid over the one shown as the
  command line lays its options over a file (:func:`.run_request.layered_workers`).
- **Save settings** writes the widgets' settings (:func:`.run_request.save_run_settings`); an
  existing file is never replaced. The number of workers and the memory cap are written only
  once you chose them (the default cap is this computer's), and the bin count when it is not
  the pixel type's default, when you chose it, or when it resets another count the earlier
  run recorded.

The run itself goes through the same resolver: :meth:`_RunSettingsFile._run_request` gives it
every value the widgets show, but the workers and the cap only once you chose them: until
then the run plans its own default (review br blocker 1).
"""

from __future__ import annotations

import html
from dataclasses import replace
from pathlib import Path
from typing import Any

import ipywidgets as widgets
from morphobricks_normalization.dtypes import MAX_BIN_COUNT

from . import notebook_style as ui
from .dataset_run import PreprocessingPlan
from .notebook_options import RUN_DEFAULTS, WORKER_OPTIONS
from .run_request import (
    AUTO,
    HISTOGRAM_KEYS,
    INTENSITY_KEYS,
    LIMIT_KEYS,
    RunRequest,
    cap_text,
    given_settings,
    layered_workers,
    replaced_workers,
    resolve_run_request,
    save_run_settings,
    settings_workers,
)

SETTINGS_FILE_HELP = (
    "A settings file (TOML) holds the run's settings, to keep beside the results or to run the "
    "same way from Python (<b>preprocess_dataset(plan, settings=FILE)</b>) or the command "
    "line (<b>run --settings FILE</b>). <b>Load settings</b> changes only the settings the "
    "file names; the others stay as shown (the earlier run's, or the defaults). <b>Save "
    "settings</b> never replaces an existing file."
)
IMAGE_BANK_HELP = (
    "The whole images with the outlines of the objects in one place, so that other programs can show "
    "and measure your cells without opening the originals. It takes about as much disk space as "
    "your images; once ticked, <b>What will happen</b> says how much. Your images are not "
    "changed. Tick it once your masks are registered."
)
_OFFERED_WORKERS = tuple(value for _, value in WORKER_OPTIONS)
INTENT_KEYS = frozenset({"verify_content", *HISTOGRAM_KEYS, *INTENSITY_KEYS, *LIMIT_KEYS})
"""The keys of a loaded file kept as the user's intent as they are (``exclude`` is no key)."""


class _RunSettingsFile:
    """Step 7's *Load settings* and *Save settings*, and the run request of the widgets."""

    def _build_image_bank(self) -> list[widgets.Widget]:
        """Build the choice of the image bank, off unless the user ticks it; return the widgets."""
        self.image_bank = widgets.Checkbox(
            value=RUN_DEFAULTS["image_bank"],
            description="Also write the image bank (a second copy of your images)",
            indent=False,
            layout=widgets.Layout(width="99%"),
        )
        self.image_bank.observe(lambda _: self._settings_edited(), names="value")
        return [widgets.HTML("<b>Image bank</b>"), self.image_bank, ui.help_text(IMAGE_BANK_HELP)]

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
        """Return the ``common`` values the run is given: every widget but the default workers.

        The number of images read at once and the memory cap are given only once the user
        chose them (or loaded them): until then the run plans its own default under its lock,
        on the images it still has to read, with the memory available when it starts
        (:func:`.run.workers.default_workers`, review br blocker 1). What step 7 shows until
        then is a preview of that default.
        """
        histogram = self._histogram_settings()  # ValueError for quantiles that cannot be used
        intensity = self.run_checks.settings()
        conflict = getattr(self, "_bins_conflict", None)
        if conflict is not None:
            raise ValueError(
                f"The bin count {conflict} chosen earlier does not suit the pixel type of the "
                f"images checked now ({self.bins.min} to {self.bins.max}): choose the bin "
                "count again (or tick the recommended settings)."
            )
        values = {
            "mode": self.mode.value,
            "verify_content": self.verify_content.value,
            "memory_limit": self._memory_limit(),
            "image_bank": self.image_bank.value,
            "bin_count": self.bins.value,
            **{key: getattr(histogram, key) for key in HISTOGRAM_KEYS},
            **{key: getattr(intensity, key) for key in INTENSITY_KEYS},
            **self.run_checks.report_limits.settings().to_dict(),
        }
        return values | self._workers_given()

    def _workers_given(self) -> dict[str, Any]:
        """Return the user's own ``workers`` (and ``max_ram`` with Auto, 0: no cap), or {}."""
        if not self._workers_chosen:
            return {}
        values: dict[str, Any] = {"workers": self.workers.value}
        if self.workers.value == AUTO:
            # Exact: a whole number of bytes over 2**30 is a float that multiplies back exactly
            # (below 2**53 bytes; the field's maximum is 2**46), so a loaded cap round-trips.
            values["max_ram"] = round(self.max_ram_gib.value * 2**30)  # 0: no cap
        return values

    def _run_request(self, plan: PreprocessingPlan) -> RunRequest:
        """Return the run request of the widgets, with this press's options."""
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
            values = self._widget_settings()  # the default workers and cap are not written
            if not self._bins_to_save(values["bin_count"]):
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

    def _bins_to_save(self, bins: int) -> bool:
        """Return True when the saved file must name the bin count.

        Always when it is not the pixel type's default; and when it is the default but chosen
        (edited or loaded) or the earlier run recorded another count for this pixel type: left
        out, the file would keep that recorded count wherever it is run (review br blocker 2).
        """
        if bins != getattr(self, "_default_bins", None):
            return True
        if getattr(self, "_bins_chosen", None) is not None:
            return True
        if getattr(self, "_bins_default_chosen", False):
            return True  # the user's "recommended", over any count recorded (review bw B1)
        recorded = self._recorded_bins()
        return recorded is not None and recorded != bins

    # The bin count the user chose (review br blocker 2) ------------------------------------

    def _init_bins_intent(self) -> None:
        """Start noting the bin count the user chooses (edited or loaded)."""
        self._bins_chosen: int | None = None
        """The user's bin count: a new check keeps it when the pixel type takes it."""
        self._bins_default_chosen = False
        """The user ticked "recommended": the pixel type's default, kept (review bw B1)."""
        self._bins_conflict: int | None = None
        """A chosen bin count the pixel type checked since cannot take: the run waits."""
        self._setting_bins = False
        self.bins.observe(lambda change: self._bins_edited(change["new"]), names="value")

    def _bins_for_type(self, low: int, top: int) -> None:
        """Set the bin count limits of a checked pixel type: the user's count, else its default.

        A bin count the user chose is kept when this pixel type takes it; when it does not,
        the run waits until a bin count is chosen again, naming it: a check never replaces the
        user's choice silently.
        """
        chosen = self._bins_chosen
        fits = chosen is not None and low <= chosen <= top
        self._setting_bins = True
        try:
            self.bins.min, self.bins.max = 1, MAX_BIN_COUNT  # never clipped on the way
            self.bins.value = chosen if fits else self._default_bins
            self.bins.min, self.bins.max = low, top
        finally:
            self._setting_bins = False
        self._bins_conflict = chosen if chosen is not None and not fits else None
        if self._bins_conflict is not None:
            self.bins_hint.value += ui.status(
                "warn",
                html.escape(
                    f"The bin count you chose ({chosen}) does not suit these images ({low} to "
                    f"{top}): choose one again before the run."
                ),
            )

    def _set_bins(self, value: int) -> None:
        """Show ``value`` as the bin count, not as the user's own choice."""
        self._setting_bins = True
        try:
            self.bins.value = value
        finally:
            self._setting_bins = False

    def _bins_edited(self, value: int) -> None:
        """Note the user's own bin count: a new check keeps it."""
        if not self._setting_bins:
            self._bins_chosen = value
            self._bins_conflict = None
            self._bins_default_chosen = False

    # Load -------------------------------------------------------------------------------------

    def load_run_settings(self) -> dict[str, Any] | None:
        """Show the settings the file names; return them, or None when refused."""
        path = self._settings_file()
        try:
            given = given_settings(path)
            current = self._workers_given()
            named = layered_workers(current, given)
            workers = settings_workers(named.get("workers"), named.get("max_ram"))
            self._check_shown(given, workers[0])
        except (ValueError, OSError) as exc:
            self._settings_file_refused("The settings were not loaded; nothing changed.", exc)
            return None
        self._show_given(given, workers)
        named = ", ".join(sorted(given)) or "none"
        lines = [html.escape(f"{path}: {named}.")]
        lines += [html.escape(line) for line in _replaced_lines(current, given)]
        lines.append("The other settings stay as shown (the earlier run's, or the defaults).")
        self.settings_file_status.value = ui.status("ok", "Settings loaded.", lines)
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
        # min_central_bins has no widget, but "recommended" sets it back too (decision 79, cb).
        advanced = {
            "memory_limit",
            "bin_count",
            "histogram_range",
            "robust_quantiles",
            "min_central_bins",
        }
        if advanced & given.keys():
            self.recommended.value = False  # ticking it would set them back
        if "mode" in given:
            self.mode.value = given["mode"]
        if "verify_content" in given:
            self.verify_content.value = given["verify_content"]
        if "image_bank" in given:
            self.image_bank.value = given["image_bank"]
        if "memory_limit" in given:
            self.memory_gib.value = given["memory_limit"] / 2**30  # exact (see _workers_given)
        if "bin_count" in given:
            self._set_bins(given["bin_count"])
            self._bins_chosen = given["bin_count"]  # kept by a new check (review br B2)
            self._bins_conflict = None
            self._bins_default_chosen = False
        if "histogram_range" in given:
            self.histogram_range.value = given["histogram_range"]
        if "robust_quantiles" in given:
            self.robust_low.value, self.robust_high.value = given["robust_quantiles"]
        if "min_central_bins" in given:
            self._histogram_base = replace(
                self._histogram_base, min_central_bins=given["min_central_bins"]
            )
        limits = (*INTENSITY_KEYS, *LIMIT_KEYS)
        if checks := {key: given[key] for key in limits if key in given}:
            self.run_checks.report_limits.use_given(checks)
            self.run_checks.use_given(checks)  # never raises, whatever a box holds
        if "workers" in given or "max_ram" in given:
            self._show_workers(*workers)
        self._note_given(given)
        self._settings_edited()

    def _note_given(self, given: dict[str, Any]) -> None:
        """Note each setting the file names as the user's own (review bw, blocker B1).

        Also one equal to the value shown: loaded, it is the user's choice, kept when the values
        shown are worked out again (another output folder, a run published in between).
        """
        for key, value in given.items():
            if key == "memory_limit":
                self._intent[key] = value / 2**30  # as the widget shows it (exact)
            elif key == "robust_quantiles":
                self._intent[key] = tuple(value)
            elif key in INTENT_KEYS:
                self._intent[key] = value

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


def _replaced_lines(current: dict[str, Any], given: dict[str, Any]) -> list[str]:
    """Say which of the user's workers or cap a loaded file replaced (owner decision 55)."""
    lines = []
    for key in replaced_workers(current, given):
        if key == "workers":
            lines.append(f"workers {current['workers']} → Auto (the file sets max_ram)")
        else:
            shown = cap_text(current["max_ram"])
            number = given["workers"]
            lines.append(f"memory cap {shown} → not used (the file sets workers {number})")
    return lines


__all__ = ["SETTINGS_FILE_HELP", "_RunSettingsFile"]
