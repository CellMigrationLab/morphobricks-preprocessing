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

Amended 21 December 2026 (owner answers D1, D3 and iu-S2; ADR 0011): :func:`parse_set` is the one
``--set SECTION.KEY=VALUE`` parser, strict TOML, refusing with ``ENTRY_SETTING_INVALID``;
:func:`replay_settings` replays a run's checked settings record with the overrides on top, for a
new output folder that :func:`write_replay` records; :func:`write_atomic` and
:func:`write_via_temp` are the one atomic writer, giving a new file the umask mode.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import stat
import tempfile
import threading
import tomllib
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

SETTINGS_VERSION = 1

_UMASK_LOCK = threading.Lock()
"""Serialises reading the umask by setting it, the only portable way to read it."""
COMMON = "common"
_ENTRY_KEYS = {"default", "unit", "help"}
SETTING_INVALID = "ENTRY_SETTING_INVALID"
"""The refusal code of a ``--set`` item or replay that cannot be applied (ADR 0007 R2)."""
REPLAY_VERSION = 1
REPLAY_RECORD = "settings_replay.json"
"""The file a replayed run's output holds: its parent run and the overrides (iu-S2)."""


class SettingsError(ValueError):
    """A defaults file or a settings file that does not follow ADR 0011; nothing is changed."""


class SetError(SettingsError):
    """``--set`` items or a replay refused (``ENTRY_SETTING_INVALID``); ``problems`` names each."""

    code = SETTING_INVALID

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems = list(problems)
        super().__init__(f"{SETTING_INVALID}: " + "; ".join(self.problems))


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

    The text is read back before it replaces anything: what is written is what loads. The file
    keeps the mode of the file it replaces; a new file gets the mode a plain ``open()`` gives,
    ``0666`` without the umask (:func:`_give_mode`), not the owner-only mode of a temporary file.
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
    return write_atomic(path, text)


def write_atomic(path: str | os.PathLike, data: str | bytes, *, sync: bool = False) -> Path:
    """Write ``data`` (text as UTF-8, written as given, or bytes) to ``path`` atomically.

    The one atomic writer of every brick (owner answer D3, 21 December 2026): a temporary file in
    the same folder replaces ``path``, so a reader sees the old file or the new one, never a part;
    on any failure the old file is left as it was and no temporary file remains. A new file gets
    the mode a plain ``open()`` gives (:func:`output_mode`), never the temporary file's 0600.
    ``sync`` flushes the file and its folder to disk before returning.
    """
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    return write_via_temp(path, lambda temporary: temporary.write_bytes(raw), sync=sync)


def write_via_temp(
    path: str | os.PathLike, writer: Callable[[Path], object], *, sync: bool = False
) -> Path:
    """Call ``writer(temporary)``, then move the temporary file onto ``path`` atomically.

    For writers that take a path (Parquet, CSV, TIFF): the temporary file is in ``path``'s folder
    and ends with ``path``'s suffix. Mode, failure and ``sync`` as :func:`write_atomic`.
    """
    path = Path(path)
    fd, name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=f".tmp{path.suffix}"
    )
    os.close(fd)
    temporary = Path(name)
    try:
        writer(temporary)
        if os.name == "posix":
            os.chmod(temporary, output_mode(path))
        if sync:
            _fsync(temporary)
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    if sync and os.name == "posix":
        _fsync(path.parent)
    return path


def output_mode(target: str | os.PathLike) -> int:
    """Return the mode a file written to ``target`` gets (POSIX permission bits).

    An existing ``target`` keeps the mode the user set; a new file gets ``0666`` without the
    process's umask, the mode of a plain ``open()`` (D3: never owner-only because of a temporary).
    """
    try:
        return stat.S_IMODE(os.stat(target).st_mode)
    except OSError:  # no such file (or a link to none): a new file
        return 0o666 & ~_umask()


def _fsync(path: Path) -> None:
    """Flush ``path`` (a file, or a folder on POSIX) to disk."""
    fd = os.open(path, os.O_RDONLY if path.is_dir() else os.O_RDWR)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _umask() -> int:
    """Return the process's umask, reading it without changing it where the system can.

    Linux gives it in ``/proc/self/status``. Elsewhere it is read by setting it, under a lock;
    while it is set it is the most restrictive one, so a file another thread creates meanwhile is
    never more readable than asked.
    """
    try:
        with open("/proc/self/status", encoding="ascii") as status:
            for line in status:
                if line.startswith("Umask:"):
                    return int(line.split()[1], 8)
    except (OSError, ValueError, IndexError):
        pass
    with _UMASK_LOCK:
        umask = os.umask(0o077)
        os.umask(umask)
    return umask


def _set_item(item: str) -> tuple[tuple[str, ...], object]:
    """Return the key path and value of one ``--set`` item, read as strict TOML."""
    key_text, equals, value_text = item.partition("=") if isinstance(item, str) else ("", "", "")
    try:
        keys, path = tomllib.loads(f"{key_text} = 0"), []
        while isinstance(keys, dict) and len(keys) == 1:
            path.append(next(iter(keys)))
            keys = keys[path[-1]]
    except tomllib.TOMLDecodeError:
        keys = None
    if not equals or keys != 0 or isinstance(keys, bool):
        raise ValueError("is not SECTION.KEY=VALUE with a TOML dotted key")
    if len(path) < 2:
        raise ValueError(f"{key_text.strip()!r} names no section: write SECTION.KEY")
    try:
        value = tomllib.loads(f"v = {value_text}")
        problem = "" if list(value) == ["v"] else "more than one value"
    except tomllib.TOMLDecodeError as exc:
        problem = str(exc)
    if problem:
        raise ValueError(
            f"{value_text.strip()!r} is not a TOML value ({problem}); quote text, as in "
            f"--set '{key_text.strip()}=\"{value_text.strip()}\"'"
        )
    return tuple(path), value["v"]


def parse_set(items: Iterable[str]) -> dict:
    """Return the changes ``--set SECTION.KEY=VALUE`` items make, shaped like a settings file.

    The one ``--set`` parser (owner answer D1, 21 December 2026): each item is one TOML line, a
    dotted key of at least two parts (deeper parts name nested keys) and a TOML value. Text that
    is not TOML is refused, never taken as a string; no section is dropped or guessed. One
    :class:`SetError` names every bad item, a key set twice, and a key set whole and in part.
    """
    changes: dict = {}
    problems, claimed = [], {}
    for item in items:
        try:
            path, value = _set_item(item)
        except ValueError as exc:
            problems.append(f"--set {item!r}: {exc}")
            continue
        clash = [s for p, s in claimed.items() if p[: len(path)] == path[: len(p)]]
        if clash:
            problems.append(f"--set {item!r}: {'.'.join(path)} is also set by {clash[0]!r}")
            continue
        claimed[path] = item
        table = changes
        for key in path[:-1]:
            table = table.setdefault(key, {})
        table[path[-1]] = value
    if problems:
        raise SetError(problems)
    return changes


def apply_set(
    settings: Mapping, items: Iterable[str], defaults: Mapping[str, Mapping[str, Entry]]
) -> dict:
    """Return ``settings`` with the ``--set`` items on top, leaving ``settings`` and every file.

    :func:`parse_set`, then :func:`update_settings`; an unknown section or key is a
    :class:`SetError` too, so every ``--set`` refusal carries ``ENTRY_SETTING_INVALID``.
    """
    changes = parse_set(items)
    try:
        return update_settings(settings, changes, defaults)
    except SettingsError as exc:
        raise SetError([str(exc)]) from exc


@dataclass(frozen=True)
class Replay:
    """A run replayed with ``--set``: the settings to run and what :func:`write_replay` records."""

    settings: dict
    parent: Path
    record: Path
    output: Path
    text: str


def replay_settings(
    parent: str | os.PathLike,
    output: str | os.PathLike,
    items: Iterable[str],
    defaults: Mapping[str, Mapping[str, Entry]],
    *,
    record: str = "settings_used",
) -> Replay:
    """Return the parent run's checked settings with the ``--set`` items on top, for a new folder.

    The ``--set`` policy (owner answer iu-S2, 21 December 2026): the overrides go on the record
    the parent run wrote, ``<parent>/<record>.toml`` (else ``.json``), checked against the
    defaults; never on a file a person edits, and nothing in ``parent`` is written. ``output``
    must not exist yet, so no run is overwritten. Every refusal is a :class:`SetError`.
    """
    parent, output, items = Path(parent).absolute(), Path(output).absolute(), list(items)
    found = [parent / f"{record}{s}" for s in (".toml", ".json")]
    found = [path for path in found if path.is_file()]
    if not found:
        raise SetError([f"{parent} holds no {record}.toml or .json: --set replays a run's record"])
    if output.exists() or output.is_symlink() or output == parent:
        raise SetError([f"{output} exists: a replay writes a new output folder, never over a run"])
    try:
        checked = load_settings(found[0], defaults)
    except SettingsError as exc:
        raise SetError([f"the parent run's record {found[0]}: {exc}"]) from exc
    data = {
        "replay_version": REPLAY_VERSION,
        "parent_run": str(parent),
        "parent_record": found[0].name,
        "parent_record_sha256": hashlib.sha256(found[0].read_bytes()).hexdigest(),
        "overrides": items,
        "changes": _plain(parse_set(items)),
    }
    settings = apply_set(checked, items, defaults)
    try:
        text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    except (TypeError, ValueError) as exc:
        raise SetError([f"the overrides cannot be recorded as JSON: {exc}"]) from exc
    return Replay(settings, parent, found[0], output, text)


def write_replay(replay: Replay) -> Path:
    """Write ``<output>/settings_replay.json`` (the parent run and the overrides); return it.

    The brick calls it once it has made the new output folder; an existing record is refused.
    """
    target = replay.output / REPLAY_RECORD
    if target.exists() or target.is_symlink():
        raise SetError([f"{target} exists: a replay record is never written over a run"])
    return write_atomic(target, replay.text)


__all__ = [
    "COMMON",
    "REPLAY_RECORD",
    "REPLAY_VERSION",
    "SETTINGS_VERSION",
    "SETTING_INVALID",
    "Entry",
    "Replay",
    "SetError",
    "SettingsError",
    "apply_set",
    "default_settings",
    "dumps",
    "load_settings",
    "output_mode",
    "parse_set",
    "read_defaults",
    "replay_settings",
    "request_parameters",
    "save_settings",
    "set_values",
    "update_settings",
    "write_atomic",
    "write_replay",
    "write_via_temp",
]
