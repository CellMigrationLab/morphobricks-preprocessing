"""MorphoBricks brick settings, version 1 (ADR 0011): one way to read, edit, save and pass settings.

This file is the **reference copy**. Each brick vendors it byte for byte as
``src/<package>/_brick_settings.py`` and pins it by its git blob ID (ADR 0011 "Vendoring"); it uses
the standard library only (Python 3.11+, ``tomllib``) and never imports a brick.

Two files, two shapes:

- **The defaults file** a brick ships as package data (for example ``defaults.toml``). One table
  per setting, ``[<section>.<key>]``, with ``help`` (a non-empty string), ``unit`` (a string; ``""``
  for text, switches and structured values, ``"1"`` for a dimensionless number) and, unless the
  setting is off by default, ``default``. Section ``common`` holds what every request shares; other
  sections are named by the brick (a model, a mode, a length unit). ``settings_version = 1`` at the
  top. :func:`read_defaults` reads it.
- **A settings file** a person edits: ``settings_version = 1``, then ``[common]`` and any section
  with plain ``key = value`` lines. It may keep only the values it changes.
  :func:`load_settings` merges it onto the defaults and refuses an unknown section or key.
  :func:`save_settings` writes the whole effective settings back (TOML, or JSON by suffix).

:func:`update_settings` is the "modify" step: changes merged into loaded settings, with the same
refusals. :func:`request_parameters` gives the flat parameters of one request (``common``
overlaid with the request's section): the same values whether the brick runs alone or through
MorphoFeature.
The brick's own configuration object (a dataclass) still validates every value; this module
checks only the structure.
"""

from __future__ import annotations

import copy
import json
import math
import os
import tempfile
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

SETTINGS_VERSION = 1
COMMON = "common"
_ENTRY_KEYS = {"default", "unit", "help"}


class SettingsError(ValueError):
    """A defaults file or a settings file that does not follow ADR 0011; nothing is changed."""


@dataclass(frozen=True)
class Entry:
    """One declared setting: its default (``has_default`` False: off by default), unit and help."""

    default: object
    unit: str
    help: str
    has_default: bool


def _read(source: str | os.PathLike | Mapping) -> dict:
    """Return a mapping from a TOML or JSON file (by suffix) or a copy of a mapping."""
    if isinstance(source, Mapping):
        return copy.deepcopy(dict(source))
    path = Path(source)
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text) if path.suffix.lower() == ".json" else tomllib.loads(text)
    except (ValueError, tomllib.TOMLDecodeError) as exc:
        raise SettingsError(f"{path} cannot be read: {exc}") from exc
    if not isinstance(data, dict):
        raise SettingsError(f"{path} must hold a table at the top level")
    return data


def _version(data: Mapping, where: str) -> None:
    """Refuse a ``settings_version`` other than this module's (a missing one is version 1)."""
    version = data.get("settings_version", SETTINGS_VERSION)
    if version != SETTINGS_VERSION or isinstance(version, bool):
        raise SettingsError(f"{where}: settings_version {version!r} is not {SETTINGS_VERSION}")


def read_defaults(source: str | os.PathLike | Mapping) -> dict[str, dict[str, Entry]]:
    """Return ``{section: {key: Entry}}`` from a brick's defaults file.

    Raises
    ------
    SettingsError
        No ``common`` section, a setting that is not a table, a table with keys other than
        ``default``, ``unit`` and ``help``, an empty or missing ``help``, or a ``unit`` that is
        not a string.
    """
    data = _read(source)
    _version(data, "defaults")
    sections = {k: v for k, v in data.items() if k != "settings_version"}
    if COMMON not in sections:
        raise SettingsError("defaults: there is no [common] section")
    out: dict[str, dict[str, Entry]] = {}
    for section, table in sections.items():
        if not isinstance(table, dict):
            raise SettingsError(f"defaults: [{section}] is not a section")
        out[section] = {}
        for key, entry in table.items():
            where = f"defaults: {section}.{key}"
            if not isinstance(entry, dict):
                raise SettingsError(f"{where} must be a table with default, unit and help")
            extra = sorted(set(entry) - _ENTRY_KEYS)
            if extra:
                raise SettingsError(f"{where} has unknown keys {extra}")
            if not isinstance(entry.get("help"), str) or not entry["help"].strip():
                raise SettingsError(f"{where} needs a non-empty help")
            if not isinstance(entry.get("unit"), str):
                raise SettingsError(f'{where} needs a unit (a string; "" when none applies)')
            out[section][key] = Entry(
                entry.get("default"), entry["unit"], entry["help"], "default" in entry
            )
    return out


def default_settings(
    defaults: Mapping[str, Mapping[str, Entry]], sections: Iterable[str] | None = None
) -> dict:
    """Return the settings of ``common`` and ``sections`` (all when None) at their defaults.

    A setting off by default (no ``default``) is left out; a settings file may still set it.
    """
    wanted = list(defaults) if sections is None else [COMMON, *[s for s in sections if s != COMMON]]
    unknown = [s for s in wanted if s not in defaults]
    if unknown:
        raise SettingsError(f"unknown sections {unknown}; known: {sorted(defaults)}")
    out: dict = {"settings_version": SETTINGS_VERSION}
    for section in wanted:
        out[section] = {
            k: copy.deepcopy(e.default) for k, e in defaults[section].items() if e.has_default
        }
    return out


def _merge(base: object, override: object, where: str) -> object:
    """Return ``override`` merged onto ``base``: mappings key by key, anything else replaced.

    A mapping default with keys refuses a key it does not have; an empty mapping default (a
    free-form mapping, such as a channel map) takes any keys.
    """
    if isinstance(base, dict) and isinstance(override, Mapping):
        merged = copy.deepcopy(base)
        for key, value in override.items():
            if base and key not in base:
                raise SettingsError(f"{where}.{key} is not a known key; known: {sorted(base)}")
            merged[key] = _merge(base.get(key), value, f"{where}.{key}") if key in base else value
        return merged
    return copy.deepcopy(override)


def load_settings(
    source: str | os.PathLike | Mapping,
    defaults: Mapping[str, Mapping[str, Entry]],
    sections: Iterable[str] | None = None,
) -> dict:
    """Return ``source`` (a settings file or a mapping) merged onto the defaults.

    The result holds ``common``, ``sections`` (all when None) and every section the source
    sets. An unknown section or key is refused, naming it; nothing is guessed or dropped.
    """
    data = _read(source)
    _version(data, "settings")
    given = [k for k in data if k != "settings_version"]
    unknown = [s for s in given if s not in defaults]
    if unknown:
        raise SettingsError(f"unknown sections {unknown}; known: {sorted(defaults)}")
    wanted = list(dict.fromkeys([*(defaults if sections is None else sections), *given]))
    out = default_settings(defaults, wanted)
    for section in given:
        if not isinstance(data[section], Mapping):
            raise SettingsError(f"[{section}] must be a section of key = value lines")
        for key, value in data[section].items():
            if key not in defaults[section]:
                raise SettingsError(
                    f"{section}.{key} is not a setting; known: {sorted(defaults[section])}"
                )
            out[section][key] = _merge(out[section].get(key), value, f"{section}.{key}")
    return out


def update_settings(
    settings: Mapping, changes: Mapping, defaults: Mapping[str, Mapping[str, Entry]]
) -> dict:
    """Return ``settings`` with ``changes`` merged in (the "modify" step), leaving ``settings``.

    ``changes`` has the shape of a settings file (``{section: {key: value}}``); it may name a
    section ``settings`` does not hold yet. The same refusals as :func:`load_settings`: an
    unknown section, key or nested key is named and nothing is changed.
    """
    _version(changes, "changes")
    out = copy.deepcopy(dict(settings))
    for section, table in changes.items():
        if section == "settings_version":
            continue
        if section not in defaults:
            raise SettingsError(f"unknown section {section!r}; known: {sorted(defaults)}")
        if not isinstance(table, Mapping):
            raise SettingsError(f"[{section}] must be a section of key = value lines")
        current = out.get(section)
        if current is None:
            current = default_settings(defaults, [section])[section]
        merged = copy.deepcopy(dict(current))
        for key, value in table.items():
            if key not in defaults[section]:
                raise SettingsError(
                    f"{section}.{key} is not a setting; known: {sorted(defaults[section])}"
                )
            merged[key] = _merge(merged.get(key), value, f"{section}.{key}")
        out[section] = merged
    return out


def set_values(
    source: str | os.PathLike | Mapping, defaults: Mapping[str, Mapping[str, Entry]]
) -> dict:
    """Return only the values ``source`` sets, checked like :func:`load_settings`; no default added.

    What MorphoFeature passes (ADR 0011: only set values): every section, key and nested key is
    checked against the defaults, but a setting the source does not name stays absent.
    """
    data = _read(source)
    _version(data, "settings")
    empty = {section: {} for section in data if section != "settings_version"}
    return update_settings(empty, data, defaults)


def request_parameters(settings: Mapping, section: str | None = None) -> dict:
    """Return the flat parameters of one request: ``common`` overlaid with ``section``."""
    if section is not None and section not in settings:
        raise SettingsError(f"the settings have no section {section!r}")
    params = copy.deepcopy(dict(settings.get(COMMON, {})))
    params.update(copy.deepcopy(dict(settings.get(section, {})) if section else {}))
    return params


def _toml_value(value: object, where: str) -> str:
    """Return ``value`` as a TOML value (mappings as inline tables); refuse what TOML can't hold."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise SettingsError(f"{where} = {value!r} cannot be written")
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_toml_value(v, where) for v in value) + "]"
    if isinstance(value, Mapping):
        items = [f"{_toml_key(k)} = {_toml_value(v, f'{where}.{k}')}" for k, v in value.items()]
        return "{" + ", ".join(items) + "}"
    if value is None:
        raise SettingsError(
            f"{where} is None: TOML has no null. Save as .json, or leave the key out so the "
            "default applies (an explicit None is never dropped silently)"
        )
    kind = type(value).__name__
    raise SettingsError(f"{where} = {value!r} ({kind}) cannot be written to a file")


def _toml_key(key: object) -> str:
    """Return ``key`` bare when TOML allows it, else quoted."""
    text = str(key)
    if text and all(c.isascii() and (c.isalnum() or c in "-_") for c in text):
        return text
    return json.dumps(text, ensure_ascii=False)


def dumps(settings: Mapping) -> str:
    """Return ``settings`` as the text of a TOML settings file."""
    lines = [f"settings_version = {SETTINGS_VERSION}"]
    for section, table in settings.items():
        if section == "settings_version":
            continue
        lines += ["", f"[{_toml_key(section)}]"]
        for key, value in table.items():
            lines.append(f"{_toml_key(key)} = {_toml_value(value, f'{section}.{key}')}")
    return "\n".join(lines) + "\n"


def _plain(value: object) -> object:
    """Return ``value`` with tuples as lists and mappings as dicts (as a file reads them back)."""
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def save_settings(settings: Mapping, path: str | os.PathLike) -> Path:
    """Write ``settings`` whole (TOML, or JSON for a ``.json`` path), atomically; return the path.

    The text is read back before it replaces anything: what is written is what loads.
    """
    path = Path(path)
    plain = _plain(settings)
    if path.suffix.lower() == ".json":
        text = json.dumps({"settings_version": SETTINGS_VERSION, **plain}, indent=2) + "\n"
        back = json.loads(text)
    else:
        text = dumps(settings)
        back = tomllib.loads(text)
    expected = {"settings_version": SETTINGS_VERSION, **plain}
    if back != expected:
        raise SettingsError("the settings do not read back as written; nothing was saved")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


__all__ = [
    "COMMON",
    "SETTINGS_VERSION",
    "Entry",
    "SettingsError",
    "default_settings",
    "dumps",
    "load_settings",
    "read_defaults",
    "request_parameters",
    "save_settings",
    "set_values",
    "update_settings",
]
