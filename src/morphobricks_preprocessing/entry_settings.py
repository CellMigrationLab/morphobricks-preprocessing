"""The settings of a brick's entry on a run folder (Spec ADR 0007 RE5, RE6 and revision R2).

ADR 0007's choices are ADR 0011's settings: one settings file (TOML, ``[common]`` and the
brick's sections) is what a person passes to a brick's entry and gets back in the output. This
module is the one reader every brick's entry uses:

- **The declaration.** A brick's ``defaults.toml`` (``default``, ``unit``, ``help``; ADR 0011)
  plus a static ``entry_settings.json`` keyed ``<section>.<key>`` with what the defaults file does
  not hold: ``type``, ``allowed`` (a list, or ``{"from_folder": <source>}``), ``required``
  (``"always"``, ``"never"`` or ``{"when": ...}``), ``affects_values`` and, for a fact the run
  records, ``recorded_fact`` (where it is read from; giving it is refused). Both key sets must be
  equal, except the Spec's closed-list keys, which may be declared in ``entry_settings.json``
  alone (:func:`read_declaration`).
- **The defaults**: a setting that has a default may be left out, and the default is then used
  and recorded as one (RE5 as amended on 26 December 2026). The Spec's defaults are a closed list
  (:data:`SPEC_DEFAULTS`): a ``default`` in ``entry_settings.json`` is allowed only on a row of
  that list, with its name, type and value (row E5); fiberfeatures alone has a default device
  (:data:`BRICK_DEFAULTS`). Every other default is ``defaults.toml``'s. A setting without a
  default is the person's choice, and is asked. So is one marked ``must_give`` where this run needs
  it: its default is only the usual value the refusal shows.
  :mod:`.entry_defaults` lists the defaults used.
- **The allowed values from the folder** (:func:`folder_values`), computed from ``RunInputs``
  without a pixel: ``channel_ids``, ``mask_ids`` (filtered by ``representation``),
  ``time_points``, ``rgb_units`` and ``fov_keys``.
- **The values and their sources** (:func:`resolve_settings`): ``given`` (a settings file read
  with ADR 0011's ``set_values``, nothing added), ``record`` (an earlier output's), ``spec_default``
  (with its citation), ``notebook_default`` (the device in the notebook card only), ``fixed``
  (one allowed value on this folder), ``brick_default`` (``defaults.toml``'s) or
  ``execution_default`` (the same for an execution setting). Every problem of a given value is one
  ``ENTRY_SETTING_INVALID``; every required setting nothing gives, one
  ``ENTRY_SETTING_MISSING`` (:mod:`.entry_errors`).
- **The file to fill** (:func:`settings_template`): what ``<brick> settings -o FILE --run-folder
  RUN`` writes: every default written out, the Spec defaults with their citation, and a
  ``"<CHOOSE: ...>"`` placeholder (inside a list for a list setting) listing the allowed values
  for each required setting with no
  default.
"""

from __future__ import annotations

import json
import os
import warnings
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from types import MappingProxyType

from . import _brick_settings as brick_settings
from .entry_declaration import BRICK_DEFAULTS as BRICK_DEFAULTS
from .entry_declaration import FOLDER_SOURCES as FOLDER_SOURCES
from .entry_declaration import SPEC_DEFAULTS as SPEC_DEFAULTS
from .entry_declaration import TYPES as TYPES
from .entry_declaration import DeclarationError as DeclarationError
from .entry_declaration import EntryDeclaration as EntryDeclaration
from .entry_declaration import SettingDeclaration as SettingDeclaration
from .entry_declaration import SpecDefault as SpecDefault
from .entry_declaration import read_declaration as read_declaration
from .entry_errors import (
    InvalidSetting,
    MissingSetting,
    entry_setting_invalid,
    entry_setting_missing,
    recorded_fact,
)
from .mask_rules import NO_MASKS_FIX

PLACEHOLDER = "<CHOOSE:"
"""A settings value starting with this is a placeholder: the setting is still missing."""

GIVEN, RECORD, SPEC_DEFAULT, NOTEBOOK_DEFAULT, FIXED, BRICK_DEFAULT, EXECUTION_DEFAULT = (
    "given",
    "record",
    "spec_default",
    "notebook_default",
    "fixed",
    "brick_default",
    "execution_default",
)
FITTED, OFF = "fitted", "off"
DEFAULTED = (SPEC_DEFAULT, NOTEBOOK_DEFAULT, BRICK_DEFAULT, EXECUTION_DEFAULT)
"""The sources of a value that nobody gave and a default filled."""
SOURCES = (GIVEN, RECORD, FIXED, *DEFAULTED, FITTED, OFF)
"""Where a recorded setting's value came from (ADR 0007 "The choice declaration");
``brick_default`` is ``defaults.toml``'s default of a setting that was left out (in the identity,
as a given value is); ``execution_default`` the same for an execution setting (``affects_values``
false, RE7), which is never in the identity. ``fitted`` (a value the brick
fitted, under its own key beside the value as given) and ``off`` (a setting off by default and
left out of the settings file, recorded as ``{"value": None, "source": "off"}``) are ADR 0007
A2 and A5: a brick records them itself (:func:`resolve_settings` never gives them), with
``affects_values`` true, since both are in the identity."""


def folder_values(inputs: object, source: str, representation: str | None = None) -> tuple:
    """Return the allowed values of a ``from_folder`` source, from ``RunInputs`` (no pixel).

    ``channel_ids``: every channel ID the run's units have, in first-seen order;
    ``mask_ids``: the description's mask IDs (of ``representation`` when given), sorted;
    ``time_points``: ``0`` to the largest T of the run minus 1; ``rgb_units``: the
    ``condition/biological_repeat/technical_repeat`` of each RGB unit, sorted; ``fov_keys``: the
    run's FOV keys, each a list of four strings, in ``RunInputs.fovs()`` order.
    """
    if source not in FOLDER_SOURCES:
        raise ValueError(f"{source!r} is not one of {FOLDER_SOURCES}")
    fovs = inputs.fovs()
    if source == "channel_ids":
        return tuple(dict.fromkeys(c for fov in fovs for c in fov.channel_ids or ()))
    if source == "mask_ids":
        masks = inputs.description().masks
        return tuple(
            sorted(
                mask_id
                for mask_id, mask in masks.items()
                if representation is None or mask.representation == representation
            )
        )
    if source == "time_points":
        return tuple(range(max((fov.t_count for fov in fovs), default=0)))
    if source == "rgb_units":
        return tuple(sorted({"/".join(fov.key[:3]) for fov in fovs if fov.image_type == "rgb"}))
    return tuple(list(fov.key) for fov in fovs)


def _type_problem(declared: SettingDeclaration, value: object) -> str | None:
    """Return why ``value`` is not of the declared type, or None."""
    kind = declared.type

    def scalar(item: object, name: str) -> bool:
        if name == "string":
            return isinstance(item, str)
        if name == "boolean":
            return isinstance(item, bool)
        if name == "integer":
            return isinstance(item, int) and not isinstance(item, bool)
        return isinstance(item, int | float) and not isinstance(item, bool)  # number

    if kind == "table":
        ok = isinstance(value, Mapping)
    elif kind == "list":
        ok = isinstance(value, list)
    elif kind.startswith("list["):
        ok = isinstance(value, list) and all(scalar(item, kind[5:-1]) for item in value)
    elif kind == "fov_subset":
        ok = value == "all" or (
            isinstance(value, list)
            and bool(value)
            and all(
                isinstance(key, list) and len(key) == 4 and all(isinstance(p, str) for p in key)
                for key in value
            )
        )
    else:
        ok = scalar(value, kind)
    return None if ok else f"{value!r} is not of type {kind}"


def _allowed(declared: SettingDeclaration, inputs: object | None) -> tuple | None:
    """Return the setting's allowed values (static, or from the folder), or None for any."""
    if declared.allowed is not None:
        return declared.allowed
    if declared.from_folder is None or inputs is None:
        return None
    return folder_values(inputs, declared.from_folder, declared.representation)


def _value_problem(
    declared: SettingDeclaration, value: object, allowed: tuple | None
) -> str | None:
    """Return why a given value is refused (type, then allowed values), or None."""
    if declared.from_folder == "channel_ids" and value == "all":
        return None  # every channel ID the description gives the units (ADR 0007), any type
    problem = _type_problem(declared, value)
    if problem is not None or allowed is None:
        return problem
    if declared.type == "fov_subset":
        if value == "all":
            return None
        unknown = [key for key in value if key not in allowed]
        return None if not unknown else f"{unknown[0]!r} is not a FOV key of this run"
    items = value if isinstance(value, list) else [value]
    outside = [item for item in items if item not in allowed]
    if outside and not allowed and declared.from_folder == "mask_ids":
        kind = f" declared as {declared.representation}" if declared.representation else ""
        return f"{outside[0]!r} cannot be used: this run has no masks{kind}"
    if outside:
        return f"{outside[0]!r} is not one of {_shown_values(allowed)}"
    return None


def _shown_values(allowed: Sequence) -> str:
    """Return allowed values as ``a | b | c``."""
    return " | ".join(json.dumps(v) if not isinstance(v, str) else v for v in allowed)


def _single(allowed: Sequence | None, declared: SettingDeclaration) -> bool:
    """Return True when the folder allows exactly one value of a string or integer setting."""
    return allowed is not None and len(allowed) == 1 and declared.type in ("string", "integer")


def _required(declared: SettingDeclaration, values: Mapping, inputs: object | None) -> bool:
    """Return whether a setting is required on this folder with these values."""
    if declared.required in ("always", "never"):
        return declared.required == "always"
    when = declared.required["when"]
    if "contains" in when:  # a list setting; one without a value contains nothing
        value = values.get(when["setting"])
        return isinstance(value, (list, tuple)) and when["contains"] in value
    if "setting" in when:
        return values.get(when["setting"]) == when["equals"]
    return inputs is not None and bool(folder_values(inputs, when["folder"]))


@dataclass(frozen=True)
class EntrySettings:
    """The settings of one entry run: each value and where it came from.

    Attributes
    ----------
    brick
        The brick's ID.
    values
        ``<section>.<key>`` -> value, for every setting that has one.
    sources
        ``<section>.<key>`` -> one of :data:`SOURCES`.
    device_default
        ``{"declared": "cuda", "reason": ...}`` when nobody named a device and the default
        ``cuda`` was replaced by ``cpu`` (ADR 0002 AR9), for the record's
        ``execution.device_default``; None otherwise. Not in the identity.
    """

    brick: str
    values: Mapping[str, object]
    sources: Mapping[str, str]
    declaration: EntryDeclaration = field(repr=False, compare=False)
    device_default: Mapping[str, str] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))
        if self.device_default is not None:
            frozen = MappingProxyType(dict(self.device_default))
            object.__setattr__(self, "device_default", frozen)

    def record(self) -> dict[str, dict[str, object]]:
        """Return the run record's ``settings`` part: every key's value and source.

        A ``spec_default`` carries its citation; a ``given`` value equal to ``defaults.toml``'s
        default carries ``equals_default`` (information only, ADR 0007 R2).
        """
        found: dict[str, dict[str, object]] = {}
        for key in sorted(self.values):
            declared = self.declaration.settings[key]
            entry: dict[str, object] = {"value": self.values[key], "source": self.sources[key]}
            if self.sources[key] == SPEC_DEFAULT:
                entry["spec"] = declared.spec_default.citation
            if self.sources[key] == GIVEN and declared.has_brick_default:
                entry["equals_default"] = self.values[key] == declared.brick_default
            entry["affects_values"] = declared.affects_values
            found[key] = entry
        return found

    def identity(self) -> dict[str, object]:
        """Return the settings in the identity: those with ``affects_values`` true (RE10)."""
        return {
            key: value
            for key, value in sorted(self.values.items())
            if self.declaration.settings[key].affects_values
        }

    def as_settings(self) -> dict[str, dict[str, object]]:
        """Return the values as ADR 0011 settings (``{section: {key: value}}``), for the file."""
        sections: dict[str, dict[str, object]] = {}
        for key, value in sorted(self.values.items()):
            section, name = key.split(".", 1)
            sections.setdefault(section, {})[name] = value
        return sections


def given_values(
    declaration: EntryDeclaration, source: str | os.PathLike | Mapping | None
) -> tuple[dict[str, object], list[InvalidSetting]]:
    """Return the values a settings file sets (``<section>.<key>`` -> value) and its problems.

    The file is read with ADR 0011's ``set_values`` against the brick's defaults (no default
    added); a key ``defaults.toml`` does not hold but the declaration does (a closed-list key)
    is taken as written. A structure refusal (``SettingsError``) is one problem with its message.
    """
    if source is None:
        return {}, []
    data = source if isinstance(source, Mapping) else None
    if data is None:
        try:
            data = brick_settings._read(source)
        except brick_settings.SettingsError as exc:
            return {}, [InvalidSetting("settings", str(exc), "Correct the settings file.")]
    extra: dict[str, object] = {}
    kept: dict[str, object] = {}
    for section, entries in data.items():
        if section == "settings_version" or not isinstance(entries, Mapping):
            kept[section] = entries
            continue
        known = declaration.defaults.get(section, {})
        kept[section] = {k: v for k, v in entries.items() if k in known}
        for name, value in entries.items():
            if name not in known:
                extra[f"{section}.{name}"] = value
    names = {f"{s}.{k}" for s, keys in declaration.defaults.items() for k in keys}
    known = ", ".join(sorted(names | set(declaration.settings)))
    problems = [
        InvalidSetting(key, "not a setting of this brick", f"Remove it, or use one of: {known}.")
        for key in sorted(extra)
        if key not in declaration.settings
    ]
    try:
        found = brick_settings.set_values(kept, declaration.defaults)
    except brick_settings.SettingsError as exc:
        return {}, [*problems, InvalidSetting("settings", str(exc), "Correct the settings file.")]
    values = {f"{s}.{k}": v for s, entries in found.items() for k, v in entries.items()}
    values.update({key: value for key, value in extra.items() if key in declaration.settings})
    return values, problems


def _fix_conditional(
    pending: list[SettingDeclaration],
    given: Mapping[str, object],
    values: dict[str, object],
    sources: dict[str, str],
    inputs: object | None,
) -> None:
    """Fix each pending setting that is required only `when` a value holds, once it holds.

    An optional setting (`never`) is never fixed: it is not asked, so one allowed value on this
    folder must not switch it on (ADR 0007: a choice with one allowed value "is not asked: it is
    recorded with source `fixed`"). Repeats until nothing changes, as a fixed value can make
    another setting required.
    """
    changed = True
    while changed:
        changed = False
        for declared in list(pending):
            allowed = _allowed(declared, inputs)
            if (
                declared.key not in given
                and declared.required != "never"
                and _single(allowed, declared)
                and _required(declared, values, inputs)
            ):
                values[declared.key], sources[declared.key] = allowed[0], FIXED
                pending.remove(declared)
                changed = True


def _default_source(declared: SettingDeclaration, allowed: tuple | None) -> str | None:
    """Return the source ``defaults.toml``'s default fills a left-out setting with, or None.

    None without a default, and for one this folder does not allow: the setting is then asked.
    """
    if not declared.has_brick_default:
        return None
    if _value_problem(declared, declared.brick_default, allowed) is not None:
        return None
    return BRICK_DEFAULT if declared.affects_values else EXECUTION_DEFAULT


def _fill_not_needed(
    pending: Sequence[SettingDeclaration],
    given: Mapping[str, object],
    values: dict[str, object],
    sources: dict[str, str],
    inputs: object | None,
) -> None:
    """Give each left-out ``must_give`` setting its default where this run does not need it.

    Nothing reads it there, and the short file keeps the identity of the full one.
    """
    for declared in pending:
        if not declared.must_give or declared.key in given or _required(declared, values, inputs):
            continue
        if (source := _default_source(declared, _allowed(declared, inputs))) is not None:
            values[declared.key] = deepcopy(declared.brick_default)
            sources[declared.key] = source


def _placeholder(value: object) -> bool:
    """Return True for a ``"<CHOOSE: ...>"`` text still to fill."""
    return isinstance(value, str) and value.startswith(PLACEHOLDER)


def resolve_settings(
    declaration: EntryDeclaration,
    settings: str | os.PathLike | Mapping | None = None,
    *,
    inputs: object | None = None,
    recorded: Mapping[str, object] | None = None,
    notebook_device: str | None = None,
    cuda_problem: Callable[[], str | None] | None = None,
) -> EntrySettings:
    """Return the entry's settings: the values given, then what else may fill one, else refuse.

    Parameters
    ----------
    declaration
        The brick's (:func:`read_declaration`).
    settings
        The settings file the person passed (path or ADR 0011 mapping), or None.
    inputs
        The opened run (``RunInputs``), for the allowed values from the folder.
    recorded
        An earlier output's settings (``<section>.<key>`` -> value), source ``record``.
    notebook_device
        The notebook card's device (``"cpu"`` or ``"cuda"``); None outside the notebook. Not
        used by a brick with a default device.
    cuda_problem
        Returns why the brick's library (or this route) cannot compute on the GPU, None when it
        can. Needed by a brick whose default device is ``cuda``, and called, once, only when
        nobody named a device: ``cpu`` is then used where the GPU is not usable, with
        :attr:`EntrySettings.device_default` and an :class:`EntryDeviceWarning`. A device that was
        named is never replaced: the brick refuses a ``cuda`` it cannot use.

    Raises
    ------
    EntryError
        ``ENTRY_SETTING_INVALID`` listing every problem of a given value (checked first), else
        ``ENTRY_SETTING_MISSING`` listing every required setting that nothing gives and
        that has no default or is marked ``must_give`` (a ``"<CHOOSE: ...>"`` left in the file is
        one, whatever its default).
    """
    given, problems = given_values(declaration, settings)
    values: dict[str, object] = {}
    sources: dict[str, str] = {}
    pending: list[SettingDeclaration] = []
    for key, declared in declaration.settings.items():
        allowed = _allowed(declared, inputs)
        if key in given:
            value = given[key]
            listed = declared.type.startswith("list") and isinstance(value, list)
            unfilled = [_placeholder(item) for item in (value if listed else [value])]
            if unfilled and all(unfilled):
                pending.append(declared)
                continue
            if declared.recorded_fact is not None:
                problems.append(recorded_fact(key, declared.recorded_fact))
                continue
            if any(unfilled):
                reason = f'"{PLACEHOLDER} ...>" stands beside other values in the list'
                problems.append(InvalidSetting(key, reason, "Remove the placeholder."))
                continue
            problem = _value_problem(declared, value, allowed)
            if problem is not None:
                no_masks = allowed == () and declared.from_folder == "mask_ids"
                fix = f"{NO_MASKS_FIX}." if no_masks else "Give one of the allowed values."
                problems.append(InvalidSetting(key, problem, fix))
                continue
            values[key], sources[key] = value, GIVEN
        elif declared.recorded_fact is not None:
            continue
        elif recorded is not None and key in recorded:
            values[key], sources[key] = recorded[key], RECORD
        elif declared.spec_default is not None and declared.spec_default.value is not None:
            values[key], sources[key] = declared.spec_default.value, SPEC_DEFAULT
        elif declared.name == "device" and notebook_device is not None:
            values[key], sources[key] = notebook_device, NOTEBOOK_DEFAULT
        elif _single(allowed, declared) and declared.required == "always":
            values[key], sources[key] = allowed[0], FIXED
        elif not declared.must_give and (source := _default_source(declared, allowed)) is not None:
            values[key], sources[key] = deepcopy(declared.brick_default), source
        else:
            pending.append(declared)
    if problems:
        raise entry_setting_invalid(problems)
    replaced = _settle_device(declaration, values, sources, cuda_problem)  # conditions read it
    _fix_conditional(pending, given, values, sources, inputs)
    _fill_not_needed(pending, given, values, sources, inputs)
    missing = [
        MissingSetting(d.key, _allowed_text(d, inputs), d.help, d.usual_text)
        for d in pending
        if _required(d, values, inputs)
    ]
    if missing:
        raise entry_setting_missing(declaration.brick, missing)
    return EntrySettings(declaration.brick, values, sources, declaration, replaced)


class EntryDeviceWarning(UserWarning):
    """Nobody named a device, and the CPU is used in place of the default GPU."""


def device_line(reason: str) -> str:
    """Return the sentence that says the CPU is used in place of a default ``cuda``."""
    return f"No device was chosen and the GPU cannot be used, so the CPU is used: {reason}"


def _settle_device(
    declaration: EntryDeclaration,
    values: dict[str, object],
    sources: Mapping[str, str],
    cuda_problem: Callable[[], str | None] | None,
) -> dict[str, str] | None:
    """Put ``cpu`` in place of a default ``cuda`` that cannot be used; return what was replaced."""
    for key, value in values.items():
        declared = declaration.settings[key]
        if declared.name != "device" or sources[key] != SPEC_DEFAULT or value != "cuda":
            continue
        if cuda_problem is None:
            raise ValueError(f"{key} is cuda by default: resolve_settings needs cuda_problem")
        reason = cuda_problem()
        if reason is None:
            return None
        values[key] = "cpu"
        warnings.warn(device_line(reason), EntryDeviceWarning, stacklevel=3)
        return {"declared": "cuda", "reason": reason}
    return None


def _allowed_text(declared: SettingDeclaration, inputs: object | None) -> tuple[str, ...]:
    """Return the allowed values as a refusal or placeholder lists them."""
    allowed = _allowed(declared, inputs)
    if allowed is None:
        return ()
    if declared.from_folder == "channel_ids":
        allowed = (*allowed, "all")
    return tuple(v if isinstance(v, str) else json.dumps(v) for v in allowed)


def _to_choose(declared: SettingDeclaration, inputs: object | None) -> tuple[object, bool]:
    """Return the placeholder (inside a list for a list) and whether "all" may replace it."""
    choices = _allowed_text(declared, inputs)
    listed = declared.type.startswith("list")
    whole = bool(listed and choices and declared.from_folder == "channel_ids")
    if whole:
        choices = choices[:-1]  # "all", the whole value and never an item
    text = f"{PLACEHOLDER} {' | '.join(choices) if choices else declared.help}>"
    return ([text] if listed else text), whole


def settings_template(
    declaration: EntryDeclaration,
    inputs: object | None = None,
    given: Mapping[str, object] | None = None,
) -> str:
    """Return the settings file to fill for this folder (``settings -o FILE --run-folder RUN``).

    Every setting: the value given, else ``defaults.toml``'s default written out, else the Spec
    default (its citation in a comment), else, when required, ``"<CHOOSE: a | b>"`` with the
    allowed values from the folder; for a list setting it stands inside a list,
    ``["<CHOOSE: a | b>"]``, so writing an offered value in its place gives a list (``"all"``,
    which is not an item of a list, is then offered in a comment). A value in ``given`` is
    written as it is. Recorded facts are left out. A default device is a comment,
    never a value: a device that stands in a settings file was named (ADR 0002 AR9). The text is
    TOML that ADR 0011's ``load_settings`` reads; :func:`resolve_settings` refuses a placeholder
    left in it.
    """
    given = dict(given or {})
    sections: dict[str, dict[str, object]] = {}
    cited: dict[str, str] = {}
    every: set[str] = set()  # list settings that "all" may replace
    for key, declared in declaration.settings.items():
        if declared.recorded_fact is not None:
            continue
        allowed = _allowed(declared, inputs)
        if key in given:
            value = given[key]
        elif declared.spec_default is not None and declared.spec_default.value is not None:
            value = declared.spec_default.value
            cited[key] = declared.spec_default.citation
        elif declared.has_brick_default:
            value = declared.brick_default
        elif _single(allowed, declared) and declared.required == "always":
            value = allowed[0]
        elif declared.required != "never":
            value, whole = _to_choose(declared, inputs)
            if whole:
                every.add(key)
        else:
            continue
        sections.setdefault(declared.section, {})[declared.name] = value
    lines, section = [], None
    for line in brick_settings.dumps(sections).splitlines():
        if line.startswith("["):
            section = line.strip("[]").strip('"')
        elif section is not None and " = " in line:
            name = line.split(" = ", 1)[0].strip('"')
            key = f"{section}.{name}"
            if key in cited:
                line = f"{line}  # Spec default: {cited[key]}"
                if name == "device":
                    line = f"# {line}"
            elif key in every:
                line = f'{line}  # or, without the brackets: "all"'
        lines.append(line)
    return "\n".join(lines) + "\n"
