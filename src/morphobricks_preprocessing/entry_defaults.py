"""The defaults an entry used: what ``check`` lists, and their marks in ``settings_used.toml``.

A setting that has a default may be left out of the settings (Spec ADR 0007 RE5, as amended on 26
December 2026). The run then says so in three places, each from the ``settings`` part of its
record (``<section>.<key>`` -> ``value`` and ``source``; :meth:`.EntrySettings.record`): the
record itself, the list ``check`` prints (:func:`defaults_text`, which
``EntryResult.defaults_text()`` gives for a run) and ``settings_used.toml``
(:func:`settings_used_text`). Every brick prints and writes these two texts; none keeps its own.
"""

from __future__ import annotations

import textwrap
from collections.abc import Mapping

from . import _brick_settings as brick_settings
from .entry_settings import DEFAULTED, FITTED, OFF

_WIDTH, _LONGEST = 100, 40
"""The width of a line of the list, and of the longest value it writes out."""
_SPACE = "\0"
"""Stands for the spaces inside ``key = value``, so that a line never breaks there."""
_MARK = "  # default"
_HEAD = '# "default" marks a setting that was left out: the program\'s default was used.\n'


def _sections(settings: Mapping[str, Mapping[str, object]], sources: tuple | None) -> dict:
    """Return ``{section: {key: value}}`` of the settings with one of ``sources`` (None: any)."""
    found: dict[str, dict[str, object]] = {}
    for key, entry in settings.items():
        if entry["source"] in (FITTED, OFF) or (sources and entry["source"] not in sources):
            continue
        section, name = key.split(".", 1)
        found.setdefault(section, {})[name] = entry["value"]
    return found


def _short(value: object, key: str) -> tuple[str, bool]:
    """Return a value as a settings file writes it, or its size when long; and whether it was."""
    text = brick_settings._toml_value(value, key)  # noqa: SLF001 (the vendored writer)
    if len(text) <= _LONGEST or not isinstance(value, Mapping | list | tuple):
        return text, False
    size = f"{len(value)} values"
    return (f"{{{size}}}" if isinstance(value, Mapping) else f"[{size}]"), True


def defaults_text(settings: Mapping[str, Mapping[str, object]]) -> str:
    """Return the defaults a run uses, one short paragraph per section; ``""`` when it uses none.

    Parameters
    ----------
    settings
        The ``settings`` part of the run's record.

    Returns
    -------
    str
        For example::

            3 settings were left out, so their defaults are used. To change one, write it in the
            settings file.
              [common] edge_fraction = 0.3, n_simulations = 199
              [entry] format = "parquet"
    """
    used = _sections(settings, DEFAULTED)
    count = sum(map(len, used.values()))
    if not count:
        return ""
    said = "setting was left out, so its default is used"
    if count > 1:
        said = "settings were left out, so their defaults are used"
    lines = [f"{count} {said}. To change one, write it in the settings file."]
    shortened = False
    for section, entries in used.items():
        items = []
        for name, value in entries.items():
            text, cut = _short(value, f"{section}.{name}")
            shortened |= cut
            items.append(f"{name} = {text}".replace(" ", _SPACE))
        lines += textwrap.wrap(
            f"[{section}] {', '.join(items)}",
            _WIDTH,
            initial_indent="  ",
            subsequent_indent="    ",
            break_long_words=False,
            break_on_hyphens=False,
        )
    if shortened:
        lines.append("  Long values are shortened here: settings -o FILE writes them in full.")
    return "\n".join(lines).replace(_SPACE, " ")


def settings_used_text(settings: Mapping[str, Mapping[str, object]]) -> str:
    """Return the text of ``settings_used.toml``: every value used, each default marked as one.

    The values are those of ``EntrySettings.as_settings()``; the marks are comments, so the file
    is an ordinary settings file. ``settings`` is the ``settings`` part of the run's record; a
    fitted value and a setting that is off are no lines of the file.

    Raises
    ------
    ValueError
        A ``SettingsError`` for a value TOML cannot hold.
    """
    lines, section = [], ""
    marked = False
    for line in brick_settings.dumps(_sections(settings, None)).splitlines():
        if line.startswith("["):
            section = line.strip("[]").strip('"')
        elif section and " = " in line:
            key = f"{section}.{line.split(' = ', 1)[0].strip(chr(34))}"
            if settings[key]["source"] in DEFAULTED:
                line, marked = f"{line}{_MARK}", True
        lines.append(line)
    return (_HEAD if marked else "") + "\n".join(lines) + "\n"
