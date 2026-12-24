"""What the bricks share to refuse a settings file that still names an old place (Spec ADR 0013).

Each brick keeps its own table of moved keys and its own texts. The two parts that were the same
code in several bricks are here (owner decision of 24 December 2026: shared functions live in the
Spec, preprocessing or normalization): reading what a person gave, and the channel key renamed in
every entry.
"""

from __future__ import annotations

import json
import os
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path

from .entry_errors import InvalidSetting
from .entry_publish import ENTRY_FILENAME

OLD_CHANNELS = "channels"
"""The old name of ``common.channel_ids``."""


def written_settings(source: object) -> tuple[Mapping[str, object], str]:
    """Return ``(what a settings file or mapping holds, the output folder it is in, or "")``.

    The folder is given only for a file beside an entry's record (``settings_used.toml`` of an
    earlier output), which can be passed as the settings instead. A source that is no file, or a
    file that cannot be read, gives nothing here: the reader that follows refuses it.

    Parameters
    ----------
    source
        What the person gave as settings: a mapping, or the path of a TOML or JSON file.
    """
    if isinstance(source, Mapping):
        return source, ""
    if not isinstance(source, str | os.PathLike) or not Path(source).is_file():
        return {}, ""
    path = Path(source)
    replay = str(path.parent) if (path.parent / ENTRY_FILENAME).is_file() else ""
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text) if path.suffix.lower() == ".json" else tomllib.loads(text)
    except (OSError, ValueError):
        return {}, replay
    return (data, replay) if isinstance(data, Mapping) else ({}, replay)


def renamed_channels_problems(
    settings: Mapping[str, object], fix: Callable[[object], str]
) -> list[InvalidSetting]:
    """Return the refusal of ``channels`` in ``[common]`` or ``[entry]``: it is ``channel_ids``.

    Parameters
    ----------
    settings
        The sections as given.
    fix
        The brick's text of the line to write, from the value given under the old name.
    """
    return [
        InvalidSetting(
            f"{section}.{OLD_CHANNELS}",
            f"{OLD_CHANNELS} is now channel_ids, in [common]",
            fix(part[OLD_CHANNELS]),
        )
        for section in ("common", "entry")
        if isinstance(part := settings.get(section), Mapping) and OLD_CHANNELS in part
    ]
