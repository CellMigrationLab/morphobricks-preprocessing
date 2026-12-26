"""The notebook card "Run on a validated folder", the same in every brick (Spec ADR 0007).

One renderer, here in preprocessing (ADR 0007 question 6), built only from a brick's static
declaration (:class:`.entry_settings.EntryDeclaration`): every brick that depends on preprocessing
shows the same four steps.

1. **Folder.** The run folder is opened with ``RunInputs.open``; the card says "This run folder
   is validated: N images, M conditions, K biological repeats", or shows the refusal with its code
   and what to do. The output path (``<run folder>__<brick_id>`` next to it) is shown, editable.
2. **Settings.** One control per declared setting, its allowed values from the folder. A control
   left empty gives nothing: the brick's default is then used, when the setting has one (shown
   beside it), and *Check* lists every default used. No control is filled in, except a Spec
   default (shown with its citation) and the device, which takes the notebook's default (ADR 0002
   AR9) or, in a brick whose default device is ``cuda``, says so and gives none while it is left
   there. Facts the run records are not shown.
3. **Check, then Run.** *Check* calls the brick's entry with ``check=True``; *Run* stays
   disabled, with the reason beside it, until a check passes for the settings as they are. A
   reused output says "Already computed with the same inputs: reused".
4. **Save settings.** Writes the settings as an ADR 0011 settings file, for the same run from the
   command line (``--settings FILE``). An existing file is never replaced.

The brick gives its entry as ``run(run_folder, output, settings, check) -> EntryResult``, with
``settings`` an ADR 0011 mapping holding only the values set here; the card's
:attr:`EntryCard.notebook_device` is the device default it may record as ``notebook_default``.
"""

from __future__ import annotations

import html
import json
from collections.abc import Callable, Mapping
from pathlib import Path

import ipywidgets as widgets

from . import _brick_settings as brick_settings
from . import notebook_style as ui
from .entry_record import EntryResult, default_output
from .entry_settings import EntryDeclaration, SettingDeclaration, device_line, folder_values
from .notebook_render import blocked_line

Runner = Callable[[Path, Path, Mapping, bool], EntryResult]
_UNSET = "(choose)"
DEFAULT_CUDA = "default (cuda, or cpu without a usable GPU)"
"""The device control left at a default ``cuda``: the card then gives no device, so the default
is not taken for a named one (ADR 0002 AR9)."""


def _summary(inputs: object) -> str:
    """Return the validated folder's one line: images, conditions and biological repeats."""
    fovs = inputs.fovs()
    conditions = {fov.key[0] for fov in fovs}
    repeats = {fov.repeat_group for fov in fovs}
    return (
        f"This run folder is validated: {len(fovs)} images, {len(conditions)} conditions, "
        f"{len(repeats)} biological repeats"
    )


def _refusal(error: Exception) -> str:
    """Return a refusal's status card: its code and its message, which ends with the fix."""
    code = getattr(error, "code", None) or type(error).__name__
    return ui.status("error", f"Refused: {code}", [html.escape(str(error))], raw=True)


class EntryCard:
    """The card of one brick (see the module docstring).

    Parameters
    ----------
    declaration
        The brick's entry declaration.
    run
        The brick's entry, ``run(run_folder, output, settings, check) -> EntryResult``.
    notebook_device
        The notebook's default device (``"cpu"`` or ``"cuda"``), or None.
    open_run
        How a run folder is opened (``RunInputs.open`` by default; tests pass another).
    """

    def __init__(
        self,
        declaration: EntryDeclaration,
        run: Runner,
        *,
        notebook_device: str | None = None,
        open_run: Callable[[Path], object] | None = None,
    ) -> None:
        from .run_inputs import RunInputs

        self.declaration = declaration
        self.notebook_device = notebook_device
        self._run, self._open = run, open_run or RunInputs.open
        self._inputs = None
        self._checked: dict | None = None
        self.folder = widgets.Text(placeholder="the preprocessing output folder", layout=_wide())
        self.open_button = ui.button("Open the folder", style="info", icon="folder-open")
        self.folder_status = widgets.HTML()
        self.output = widgets.Text(placeholder="where the results go", layout=_wide())
        self.controls: dict[str, widgets.Widget] = {}
        self.settings_box = widgets.VBox()
        self.check_button = ui.button("Check", style="info", icon="check")
        self.run_button = ui.button("Run", style="success", icon="play", main=True)
        self.run_blocked = widgets.HTML()
        self.result = widgets.HTML()
        self.save_path = widgets.Text(placeholder="settings.toml", layout=_wide())
        self.save_button = ui.button("Save settings", style="info", icon="save")
        self.save_status = widgets.HTML()
        self.open_button.on_click(lambda _: self.open_folder())
        self.check_button.on_click(lambda _: self.check())
        self.run_button.on_click(lambda _: self.run())
        self.save_button.on_click(lambda _: self.save())
        self.output.observe(lambda _: self._changed(), names="value")
        self._changed()

    def widget(self) -> widgets.VBox:
        """Return the card."""
        return ui.card(
            f"Run {self.declaration.brick} on a validated folder",
            [
                ui.help_text("1. The preprocessing run folder (its output folder)."),
                widgets.HBox([self.folder, self.open_button]),
                self.folder_status,
                ui.help_text("Results are written here, next to the run folder."),
                self.output,
                ui.help_text(
                    "2. Settings. One left empty takes its default when it has one (Check lists "
                    "those); one without a default is asked."
                ),
                self.settings_box,
                ui.help_text("3. Check, then run."),
                self.check_button,
                self.run_button,
                self.run_blocked,
                self.result,
                ui.help_text("4. Save these settings, to run the same from the command line."),
                widgets.HBox([self.save_path, self.save_button]),
                self.save_status,
            ],
        )

    def open_folder(self) -> None:
        """Open the run folder: show its summary and its settings, or the refusal."""
        self._inputs, self.controls = None, {}
        folder = Path(ui.clean_path(self.folder.value))
        try:
            self._inputs = self._open(folder)
        except Exception as error:  # every refusal is shown, with its code
            self.folder_status.value = _refusal(error)
            self.settings_box.children = ()
            self._changed()
            return
        self.folder_status.value = ui.status("ok", _summary(self._inputs))
        self.output.value = str(default_output(folder, self.declaration.brick))
        self.controls = {
            key: self._control(declared)
            for key, declared in self.declaration.settings.items()
            if declared.recorded_fact is None
        }
        rows = []
        for key, control in self.controls.items():
            declared = self.declaration.settings[key]
            note = declared.help
            if declared.spec_default is not None and declared.spec_default.value is not None:
                note += f" Spec default: {declared.spec_default.citation}."
            elif declared.must_give:
                note += f" Usual value: {declared.usual_text}. Give it yourself."
            elif declared.has_brick_default:
                note += f" Default: {json.dumps(declared.brick_default)}."
            rows += [widgets.HTML(f"<b>{html.escape(key)}</b>"), control, ui.help_text(note)]
            control.observe(lambda _: self._changed(), names="value")
        self.settings_box.children = tuple(rows)
        self._changed()

    def _control(self, declared: SettingDeclaration) -> widgets.Widget:
        """Return one setting's control, empty unless a Spec or notebook default fills it."""
        allowed = declared.allowed
        if allowed is None and declared.from_folder is not None:
            allowed = folder_values(self._inputs, declared.from_folder, declared.representation)
        start, unset = _UNSET, _UNSET
        if _default_cuda(declared):
            unset = DEFAULT_CUDA
        elif declared.spec_default is not None and declared.spec_default.value is not None:
            start = declared.spec_default.value
        elif declared.name == "device" and self.notebook_device is not None:
            start = self.notebook_device
        if declared.type.startswith("list") and allowed is not None:
            options = [*map(str, allowed)] + (
                ["all"] if declared.from_folder == "channel_ids" else []
            )
            return widgets.SelectMultiple(options=options, value=(), layout=_wide())
        if declared.type == "boolean":
            allowed = (False, True)
        if allowed is not None and declared.type != "fov_subset":
            options = [(unset, _UNSET)] + [
                (json.dumps(v) if not isinstance(v, str) else v, v) for v in allowed
            ]
            return widgets.Dropdown(options=options, value=start, layout=_wide())
        return widgets.Text(value="" if start == _UNSET else json.dumps(start), layout=_wide())

    def settings(self) -> dict[str, dict[str, object]]:
        """Return the values set in the card as ADR 0011 settings (unset ones left out)."""
        found: dict[str, dict[str, object]] = {}
        for key, control in self.controls.items():
            declared = self.declaration.settings[key]
            value = control.value
            if isinstance(control, widgets.SelectMultiple):
                if not value:
                    continue
                value = "all" if "all" in value else list(value)
            elif isinstance(control, widgets.Text):
                if not value.strip():
                    continue
                try:
                    value = json.loads(value)
                except ValueError:
                    value = value.strip()  # text as typed; the entry refuses a wrong type
            elif value == _UNSET:
                continue
            found.setdefault(declared.section, {})[declared.name] = value
        return found

    def _target(self) -> tuple[Path, Path]:
        """Return the run folder and the output path as typed."""
        return Path(ui.clean_path(self.folder.value)), Path(ui.clean_path(self.output.value))

    def check(self) -> bool:
        """Call the brick's entry with ``check=True``; enable Run when it passes."""
        self._checked = None
        try:
            found = self._run(*self._target(), self.settings(), True)
        except Exception as error:  # the refusal, with its code
            self.result.value = _refusal(error)
            self._changed()
            return False
        self._checked = self.settings()
        done = "Already computed with the same inputs: reused." if found.reused else "Ready to run."
        lines = [done, *_device_line(found), *found.defaults_text().splitlines()]
        self.result.value = ui.status("ok", "Check passed", lines)
        self._changed()
        return True

    def run(self) -> EntryResult | None:
        """Run the brick's entry; show the output, or that it was reused."""
        try:
            found = self._run(*self._target(), self.settings(), False)
        except Exception as error:
            self.result.value = _refusal(error)
            return None
        if found.reused:
            text = "Already computed with the same inputs: reused."
        else:
            text = "Done."
        lines = [str(found.output), *_device_line(found)]  # ui.status escapes them
        self.result.value = ui.status("ok", text, lines)
        return found

    def save(self) -> Path | None:
        """Write the card's settings as a settings file; never replace an existing one."""
        path = Path(ui.clean_path(self.save_path.value) or "settings.toml")
        if path.exists() or path.is_symlink():  # a dangling link too: never written through
            self.save_status.value = ui.status("warn", f"{path} exists: give another file name.")
            return None
        path.write_text(brick_settings.dumps(self.settings()), encoding="utf-8", newline="\n")
        self.save_status.value = ui.status("ok", f"Saved {path}")
        return path

    def _changed(self) -> None:
        """Keep Run disabled, with its reason shown, until a check passed for these settings."""
        reasons = []
        if self._inputs is None:
            reasons.append("open a validated run folder first")
        elif self._checked is None or self._checked != self.settings():
            reasons.append("press Check for these settings first")
        self.run_button.disabled = bool(reasons)
        self.check_button.disabled = self._inputs is None
        self.run_blocked.value = blocked_line(reasons)


def _default_cuda(declared: SettingDeclaration) -> bool:
    """Return whether the setting is a device whose default is ``cuda``."""
    default = declared.spec_default
    return declared.name == "device" and default is not None and default.value == "cuda"


def _device_line(found: EntryResult | None) -> list[str]:
    """Return the line that says the CPU replaced a default ``cuda``, from the record, if it did."""
    record = getattr(found, "record", None) or {}
    replaced = record.get("execution", {}).get("device_default")
    return [device_line(replaced["reason"])] if replaced else []


def _wide() -> widgets.Layout:
    """Return the full-width layout of the notebook guidelines (99%)."""
    return widgets.Layout(width="99%")


def entry_card(
    declaration: EntryDeclaration, run: Runner, *, notebook_device: str | None = None
) -> widgets.VBox:
    """Return the card "Run on a validated folder" of a brick (see the module docstring)."""
    return EntryCard(declaration, run, notebook_device=notebook_device).widget()
