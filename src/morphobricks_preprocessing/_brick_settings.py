"""MorphoBricks brick settings, version 1 (ADR 0011): one way to read, edit, save and pass settings.

The **reference copy**: each brick vendors it byte for byte as ``src/<package>/_brick_settings.py``
and pins its git blob ID. Standard library only (Python 3.11+); it never imports a brick.

- **The defaults file** a brick ships: one table per setting, ``[<section>.<key>]``, with ``help``,
  ``unit`` (``""`` when none applies, ``"1"`` for a dimensionless number) and, unless the setting is
  off by default, ``default``. ``common`` holds what requests share.
- **A settings file** a person edits: sections of ``key = value`` lines, at least those it changes.
- The brick's own configuration object validates every value; this module checks the structure.
"""

from __future__ import annotations

import contextlib
import copy
import json
import math
import os
import re
import stat
import tempfile
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

SETTINGS_VERSION = 1
COMMON = "common"
_ENTRY_KEYS = {"default", "unit", "help"}
SETTING_INVALID = "ENTRY_SETTING_INVALID"  # a --set item that cannot be applied


class SettingsError(ValueError):
    """A defaults file or a settings file that does not follow ADR 0011; nothing is changed."""


class SetError(SettingsError):
    """``--set`` items refused (``ENTRY_SETTING_INVALID``); ``problems`` names each."""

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
    return _parse(path.read_bytes(), path)


def _parse(raw: bytes, path: Path) -> dict:
    """Return the mapping ``raw`` holds, read as TOML or JSON by ``path``'s suffix."""
    try:
        text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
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

    Refused: no ``common``, and a setting that is not a table of ``default``, ``unit``, ``help``.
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
    """Return ``common`` and ``sections`` (all when None) at their defaults, if they have one."""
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


def _merge(base: object, override: object, default: object, where: str) -> object:
    """Return ``override`` merged onto ``base``: mappings key by key, anything else replaced.

    A ``default`` with keys refuses other keys; an empty one or none (a channel map) takes any.
    """
    if isinstance(base, dict) and isinstance(override, Mapping):
        merged, known = copy.deepcopy(base), default if isinstance(default, Mapping) else {}
        for key, value in override.items():
            if known and key not in {**known, **base}:
                held = sorted({**known, **base})
                raise SettingsError(f"{where}.{key} is not a known key; known: {held}")
            merged[key] = _merge(base.get(key), value, known.get(key), f"{where}.{key}")
        return merged
    return copy.deepcopy(override)


def load_settings(
    source: str | os.PathLike | Mapping,
    defaults: Mapping[str, Mapping[str, Entry]],
    sections: Iterable[str] | None = None,
) -> dict:
    """Return ``source`` (a settings file or a mapping) merged onto the defaults.

    It holds ``common``, ``sections`` (all when None) and every section the source sets.
    """
    data = _read(source)
    _version(data, "settings")
    given = [k for k in data if k != "settings_version"]
    wanted = list(dict.fromkeys([*(defaults if sections is None else sections), *given]))
    return update_settings(default_settings(defaults, wanted), data, defaults)


def update_settings(
    settings: Mapping, changes: Mapping, defaults: Mapping[str, Mapping[str, Entry]]
) -> dict:
    """Return ``settings`` with ``changes`` merged in (the "modify" step), leaving ``settings``.

    ``changes`` may name a section ``settings`` does not hold yet. An unknown section, key or nested
    key is refused by name, and nothing is changed.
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
        if out.get(section) is None:
            out[section] = default_settings(defaults, [section])[section]
        merged, known = dict(out[section]), defaults[section]
        out[section] = merged
        for key, value in table.items():
            if key not in known:
                raise SettingsError(f"{section}.{key} is not a setting; known: {sorted(known)}")
            merged[key] = _merge(merged.get(key), value, known[key].default, f"{section}.{key}")
    return out


def set_values(
    source: str | os.PathLike | Mapping, defaults: Mapping[str, Mapping[str, Entry]]
) -> dict:
    """Return only the values ``source`` sets, checked like :func:`load_settings`; no default."""
    data = _read(source)
    _version(data, "settings")
    empty = {section: {} for section in data if section != "settings_version"}
    return update_settings(empty, data, defaults)


def request_parameters(settings: Mapping, section: str | None = None) -> dict:
    """Return the flat parameters of one request: ``common`` overlaid with ``section``."""
    if section is not None and section not in settings:
        raise SettingsError(f"the settings have no section {section!r}")
    return copy.deepcopy({**settings.get(COMMON, {}), **(settings[section] if section else {})})


def _toml_value(value: object, where: str) -> str:
    """Return ``value`` as a TOML value (mappings as inline tables); refuse what TOML can't hold."""
    if isinstance(value, (bool, int, str)):
        return json.dumps(value, ensure_ascii=False)  # TOML writes these three as JSON does
    if isinstance(value, float):
        if not math.isfinite(value):
            raise SettingsError(f"{where} = {value!r} cannot be written")
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_toml_value(v, where) for v in value) + "]"
    if isinstance(value, Mapping):
        items = [f"{_toml_key(k)} = {_toml_value(v, f'{where}.{k}')}" for k, v in value.items()]
        return "{" + ", ".join(items) + "}"
    if value is None:
        raise SettingsError(
            f"{where} is None: TOML has no null; save as .json, or leave the key out (the default)"
        )
    raise SettingsError(f"{where} = {value!r} ({type(value).__name__}) cannot be written to a file")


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
        lines += [f"{_toml_key(k)} = {_toml_value(v, f'{section}.{k}')}" for k, v in table.items()]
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

    The text is read back before it replaces anything: what is written is what loads. Mode and
    failure as :func:`write_atomic`.
    """
    path = Path(path)
    expected = {"settings_version": SETTINGS_VERSION, **_plain(settings)}
    if path.suffix.lower() == ".json":
        try:
            text = json.dumps(expected, indent=2) + "\n"
        except TypeError as exc:
            raise SettingsError(f"the settings cannot be written: {exc}") from exc
        back = json.loads(text)
    else:
        text = dumps(settings)
        back = tomllib.loads(text)
    if back != expected:
        raise SettingsError("the settings do not read back as written; nothing was saved")
    return write_atomic(path, text)


def write_atomic(path: str | os.PathLike, data: str | bytes, *, sync: bool = False) -> Path:
    """Write ``data`` (text as UTF-8, written as given, or bytes) to ``path`` atomically.

    The one atomic writer of every brick (ADR 0011, D3): a temporary file in the same folder
    replaces ``path``; on a failure the old file stays and no temporary file remains. The file gets
    :func:`output_mode`; where the system refuses to set a mode it is written all the same (0600).
    ``sync`` flushes the file, and after the replace its folder: an error there leaves the new file.
    """
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    return write_via_temp(path, lambda temporary: temporary.write_bytes(raw), sync=sync)


def write_via_temp(
    path: str | os.PathLike, writer: Callable[[Path], object], *, sync: bool = False
) -> Path:
    """Call ``writer(temporary)``, then move the temporary file onto ``path`` atomically.

    For writers that take a path (Parquet, CSV, TIFF): the temporary file ends with ``path``'s
    suffix. Mode, failure and ``sync`` as :func:`write_atomic`.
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
            try:
                mode = output_mode(path)
                os.chmod(temporary, mode)
            except OSError:  # vfat, exFAT and some network mounts refuse it: the content counts
                pass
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
    """Return a written file's mode: an existing ``target``'s own, else 0666 less the umask."""
    try:
        return stat.S_IMODE(os.stat(target).st_mode)
    except OSError:  # no such file (or a link to none): a new file
        return 0o666 & ~_umask(Path(target).parent)


def _fsync(path: Path) -> None:
    """Flush ``path`` (a file, or a folder on POSIX) to disk."""
    fd = os.open(path, os.O_RDONLY if path.is_dir() else os.O_RDWR)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _umask(folder: Path) -> int:
    """Return the process's umask, reading it without ever changing it.

    Linux gives it in ``/proc``; elsewhere an empty file made in ``folder`` shows it, else 0o077.
    """
    try:
        with open("/proc/self/status", encoding="ascii") as status:
            for line in status:
                if line.startswith("Umask:"):
                    return int(line.split()[1], 8)
    except (OSError, ValueError, IndexError):
        pass
    try:
        with tempfile.TemporaryDirectory(dir=folder, prefix=".mode.") as probe:
            fd = os.open(Path(probe) / "mode", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
            try:
                return 0o666 & ~stat.S_IMODE(os.fstat(fd).st_mode)
            finally:
                os.close(fd)
    except OSError:
        return 0o077


def _split_item(item: str) -> tuple[str, list[str], str]:
    """Return a ``--set`` item's key text, key path and value text.

    They part at the first ``=`` after a whole TOML key: a quoted part of the key may hold ``=``.
    A line break in the key is refused: it could open a table.
    """
    text = item if isinstance(item, str) else ""
    for end in (i for i, char in enumerate(text) if char == "="):
        try:
            keys, path = tomllib.loads(f"{text[:end]} = 0"), []
        except tomllib.TOMLDecodeError:
            continue  # inside a quoted key, or no key at all: refused below
        while isinstance(keys, dict) and len(keys) == 1:
            path.append(next(iter(keys)))
            keys = keys[path[-1]]
        if keys == 0 and "\n" not in text[:end]:
            return text[:end], path, text[end + 1 :]
        break
    raise ValueError("is not SECTION.KEY=VALUE with a TOML dotted key")


def _set_item(item: str) -> tuple[tuple[str, ...], object]:
    """Return the key path and value of one ``--set`` item, read as strict TOML."""
    key_text, path, value_text = _split_item(item)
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
    _toml_value(value["v"], ".".join(path))  # a date, nan or inf: no settings file can hold it
    return tuple(path), value["v"]


def parse_set(items: Iterable[str]) -> dict:
    """Return the changes ``--set SECTION.KEY=VALUE`` items make, shaped like a settings file.

    The one ``--set`` parser (ADR 0011, D1): a TOML dotted key of at least two parts, ``=`` and one
    TOML value. Text that is not TOML is refused, never taken as a string, and so is a value no
    settings file can hold (a date, ``nan``, ``inf``). One :class:`SetError` names every bad item, a
    key set twice, and a key set whole and in part.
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


def _as_given(settings: Mapping, given: Iterable[Mapping]) -> dict:
    """Return ``settings`` with only the keys, nested ones included, that ``given`` holds.

    For a run's record of what a person gave (CellPatcher's entry calls it).
    """
    out = {}
    for key, value in settings.items():
        held = [mapping[key] for mapping in given if key in mapping]
        if held and isinstance(value, Mapping):
            out[key] = _as_given(value, [v for v in held if isinstance(v, Mapping)])
        elif held:
            out[key] = value
    return out


@contextlib.contextmanager
def explain_misfit(program: str) -> Iterator[None]:
    """Say so when ``program`` fails to import from a preprocessing that does not fit it.

    ``with explain_misfit("<package>"):`` around its imports, or as a decorator. Only an ImportError
    that names preprocessing changes: its text is :func:`_misfit`'s, its cause the original error.
    """
    try:
        yield
    except ImportError as error:
        ours = (error.name or "").partition(".")[0] == "morphobricks_preprocessing"
        explained = isinstance(error.__cause__, ImportError)  # by the program that program called
        if not ours or explained or not (text := _misfit(program, error)):
            raise
        raise type(error)(text, name=error.name, path=error.path) from error


def _misfit(program: str, error: ImportError) -> str:
    """Return the sentence for ``error``; empty when what ``program`` requires is installed."""
    package = "morphobricks-preprocessing"
    own, dist = (next(iter(metadata.distributions(name=n)), None) for n in (program, package))
    lines = (own.requires if own else None) or []  # no record: it runs from a source folder
    found = [re.match(rf"{package}\b[^;]*@([^\s;#@/]+)", line) for line in lines]
    wanted = next((m[1] for m in found if m), "")  # a commit or a tag
    vcs = json.loads((dist and dist.read_text("direct_url.json")) or "{}").get("vcs_info", {})
    commit = vcs.get("commit_id", "")
    if wanted and wanted in (commit, vcs.get("requested_revision")):
        return ""  # a fault in the code, not in the environment
    short = wanted[:7] if re.fullmatch("[0-9a-f]{40}", wanted) else wanted
    needs = f"{package} at {short}" if wanted else f"another version of {package}"
    state = dist.version if dist else "an unknown version"
    state += f" (commit {commit[:7]}) is installed" if commit else " is installed"
    if isinstance(error, ModuleNotFoundError) and error.name == "morphobricks_preprocessing":
        needs, state = needs.removeprefix("another version of "), "it is not installed"
    return (
        f"{program} needs {needs}; {state}. The programs in this environment do not fit "
        "together: make a new environment and install them all again."
    )


# fmt: off
__all__ = [
    "COMMON", "SETTINGS_VERSION", "SETTING_INVALID", "Entry", "SetError", "SettingsError",
    "default_settings", "dumps", "explain_misfit", "load_settings", "output_mode", "parse_set",
    "read_defaults", "request_parameters", "save_settings", "set_values", "update_settings",
    "write_atomic", "write_via_temp",
]
