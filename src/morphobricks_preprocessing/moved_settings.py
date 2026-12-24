"""Settings that a new version of a brick keeps in another place (Spec ADR 0013).

A brick gives its table of names, ``{"old section.key": "new section.key"}``, once::

    MOVED = MovedSettings({"run.seed": "entry.seed"}, hint="`brick settings -o FILE` writes one.")

A settings file, a mapping or a ``--set`` that still uses an old name is refused, never read in
part or ignored: :meth:`MovedSettings.problems` names every old key with the line to write. The
record of an earlier output is different: nobody can correct it, and it must describe the same run
as before, so its keys are read under their new names (:meth:`MovedSettings.renamed`).
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import _brick_settings as brick_settings
from .entry_errors import InvalidSetting, entry_setting_invalid
from .entry_record import ENTRY_FILENAME
from .shell_words import by_hand_text, quote_word

ENTRY = "entry"


@dataclass(frozen=True)
class MovedSettings:
    """The keys of a brick's settings that moved, and how to refuse or read their old names.

    Attributes
    ----------
    moved
        Each old ``<section>.<key>`` and its new one.
    hint
        A sentence naming the command that writes a new settings file, added to the last problem
        of a file or mapping.
    kept
        Old sections the brick still has: there only the keys of ``moved`` are refused. A section
        that ``moved`` also names as a new place is one already.
    unrecorded
        Settings, by their new names, that earlier outputs did not record and what they were.
    """

    moved: Mapping[str, str]
    hint: str
    kept: Sequence[str] = ()
    unrecorded: Mapping[str, object] = field(default_factory=dict)

    def problems(self, source: object, *, command_line: bool = False) -> list[InvalidSetting]:
        """Return one problem for each old key of a settings file or mapping: the line to write.

        A file that cannot be read has none here: the reader that follows refuses it. For an
        output's ``settings_used.toml`` the last problem adds that the folder itself can be given.
        ``command_line`` says the keys came from ``--set``: the fix is then the ``--set`` to write.
        """
        settings, output = _written(source)
        still = {*self.kept, *(new.split(".", 1)[0] for new in self.moved.values())}
        found: list[InvalidSetting] = []
        for section in dict.fromkeys(old.split(".", 1)[0] for old in self.moved):
            part = settings.get(section)
            if isinstance(part, Mapping) and part:
                names = [k for k in part if section not in still or f"{section}.{k}" in self.moved]
                found += [self._problem(section, k, part[k], command_line) for k in names]
            elif section in settings and section not in still:
                reason = f"the section [{section}] is now [{ENTRY}]"
                found.append(InvalidSetting(section, reason, f"Rename or remove [{section}]."))
        if found and not command_line:
            again = f" To repeat the run of {output}, give that folder as the settings instead of "
            fix = f"{found[-1].fix} {self.hint}{f'{again}this file.' if output else ''}"
            found[-1] = replace(found[-1], fix=fix)
        return found

    def _problem(self, section: str, key: str, value: object, command_line: bool) -> InvalidSetting:
        """Return the problem of one old key: its new place, or that it is no setting."""
        old = f"{section}.{key}"
        new = self.moved.get(old)
        if new is None:
            keys = ", ".join(k.split(".", 1)[1] for k in self.moved if k.startswith(f"{section}."))
            fix = f"Remove it. The keys of [{section}] were {keys}."
            return InvalidSetting(old, "it is not a setting", fix)
        table, name = new.split(".", 1)
        if command_line:
            fix = _write_set(new, value)
        elif isinstance(value, list) and value and all(isinstance(v, Mapping) for v in value):
            fix = f"Write each [[{old}]] table as [[{new}]]."
        else:
            fix = f"Write `{name} = {_toml(value)}` in [{table}]."
        return InvalidSetting(old, f"{key} is now {new}", fix)

    def refuse(self, source: object, *, command_line: bool = False) -> None:
        """Raise ``ENTRY_SETTING_INVALID`` with every problem of :meth:`problems`, if any."""
        found = self.problems(source, command_line=command_line)
        if found:
            raise entry_setting_invalid(found)

    @staticmethod
    def message(problems: Sequence[InvalidSetting]) -> str:
        """Return the problems as text, a line for each key, for a brick's own settings error."""
        return "\n".join(f"{p.key}: {p.reason}. {p.fix}" for p in problems)

    def renamed(self, recorded: Mapping[str, object]) -> dict[str, object]:
        """Return an earlier output's settings (``<section>.<key>`` -> value) by today's names."""
        return {**self.unrecorded, **{self.moved.get(k, k): v for k, v in recorded.items()}}

    def renamed_sections(self, settings: Mapping[str, object]) -> dict[str, object]:
        """Return :meth:`renamed` for settings shaped like a file, ``{section: {key: value}}``."""
        out = {k: v for k, v in settings.items() if not isinstance(v, Mapping)}  # settings_version
        tables = {k: v for k, v in settings.items() if k not in out}
        flat = {f"{section}.{k}": v for section, part in tables.items() for k, v in part.items()}
        for name, value in self.renamed(flat).items():
            section, key = name.split(".", 1)
            out.setdefault(section, {})[key] = value
        return out


def _written(source: object) -> tuple[Mapping, str]:
    """Return what a settings file or mapping holds, and the entry output the file is in, or ""."""
    if isinstance(source, Mapping):
        return source, ""
    if not isinstance(source, str | os.PathLike) or not Path(source).is_file():
        return {}, ""
    folder = Path(source).parent
    output = str(folder) if (folder / ENTRY_FILENAME).is_file() else ""
    try:
        return brick_settings._read(source), output
    except (OSError, ValueError):  # fallback: the reader that follows says why
        return {}, output


def _write_set(name: str, value: object) -> str:
    """Return the advice to write ``--set NAME=VALUE``, quoted for this system's shell.

    No quoting keeps a double quote as it is in both Windows shells, so there each text is a TOML
    literal string (``'parquet'``) when it can be one: ``--set "entry.format='parquet'"``.
    """
    text = _toml(value)
    if os.name == "nt" and "'" not in text and "\\" not in text:  # no escape: the same text
        text = text.replace('"', "'")
    word = f"{name}={text}"
    return f"Write --set {quote_word(word)} instead.{by_hand_text(word)}"


def _toml(value: object) -> str:
    """Return ``value`` as TOML writes it on one line; as text what a settings file cannot hold."""
    try:
        return brick_settings._toml_value(value, "")
    except brick_settings.SettingsError:
        return str(value)
