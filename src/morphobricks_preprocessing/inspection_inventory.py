"""The ``inspection`` setting and a brick's declared inspection inventory (Spec ADR 0015 I1a, I2).

Pure: no file is read or written here.

- **The setting** (I2): ``[common] inspection = "thumbnails" | "none" | "full"``, the same in
  every brick, declared in ``entry_settings.json`` exactly as :data:`SETTING_DECLARATION` (a
  Spec default, ``affects_values`` false: inspection files are auxiliary outputs, outside the
  identity; ADR 0007 RE7 as amended).
- **The inventory** (I1a): the ``inspection`` block of ``entry_settings.json``, one entry per
  picture the brick shows, keyed by the brick's name for it::

      "inspection": {
        "input": {"kind": "input", "channels": {"from_folder": "channel_ids"}},
        "stain_map": {"kind": "transform", "settings": ["common.stain_preset"], "full": true},
        "tissue": {"kind": "region", "when": {"setting": "run.use_mask", "equals": true}}
      }

  ``kind`` is one of :data:`KINDS`; ``settings`` the declared settings the picture depends on
  (written into ``inspection.json``); ``when`` (optional) the condition under which it is
  written, in the grammar of a setting's ``required`` (``{"setting": k, "equals": v}`` or
  ``{"folder": source}``); ``channels`` (optional) one picture per channel, the channels of a
  setting (``{"setting": k}``, a string or a list of strings) or the image's own channel IDs
  (``{"from_folder": "channel_ids"}``); ``full`` (optional, false) whether ``"full"`` also
  writes it at full resolution (never the input, ADR 0015 I2).
- **The expected files** (:func:`expected_files`): from the inventory, the settings and the
  image's channels, the exact files of one image key; ADR 0015 IC1 compares the written folder
  with them, so a missing picture is a failure, not a smaller list.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

SETTING_KEY = "common.inspection"
"""The setting's key (ADR 0015 I2, ADR 0013: a shared setting goes in ``[common]``)."""
THUMBNAILS, NONE, FULL = "thumbnails", "none", "full"
MODES = (THUMBNAILS, NONE, FULL)
"""The setting's values; :data:`THUMBNAILS` is the Spec default."""
SPEC_CITATION = "ADR 0015 I2"
"""The citation of the closed-list row (``entry_declaration.SPEC_DEFAULTS``)."""
SETTING_DECLARATION = {
    "type": "string",
    "allowed": list(MODES),
    "affects_values": False,
    "default": THUMBNAILS,
    "spec": SPEC_CITATION,
}
"""What every brick declares for :data:`SETTING_KEY` in ``entry_settings.json``, field for field
(``help`` and ``unit`` aside)."""
BLOCK = "inspection"
"""The ``entry_settings.json`` key of the inventory (owner answer 4 of 6 December 2026)."""
INPUT, TRANSFORM, REGION, CLASSES = "input", "transform", "region", "classes"
KINDS = (INPUT, TRANSFORM, REGION, CLASSES)
"""The input as read; a transformed image the brick measured (stain map, normalised channel,
fibre map); a mask or derived region (zone, ring, patch grid), drawn over the input; a class
image."""
FILE = "inspection.json"
"""The record of an inspection folder, at its root."""
FULL_FOLDER = "full"
"""The sub-folder of an image key holding its full-resolution files (``"full"`` only)."""
THUMBNAIL_SUFFIX, FULL_SUFFIX = ".png", ".ome.tif"

_ITEM = re.compile(r"[a-z][a-z0-9_]*\Z")
_PART = re.compile(r"[A-Za-z0-9(][A-Za-z0-9._+() -]*\Z")
_FIELDS = frozenset({"kind", "settings", "when", "channels", "full"})
_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"} | {f"{d}{n}" for d in ("COM", "LPT") for n in range(1, 10)}
)
"""Windows device names: no file or folder may be called so, whatever its extension."""
MAX_NAME_BYTES = 255
"""The longest file or folder name, in UTF-8 bytes, that the common file systems hold."""


class InventoryError(ValueError):
    """A malformed inventory, or a name that cannot be a file name."""


@dataclass(frozen=True)
class InventoryItem:
    """One declared picture of a brick's inspection outputs.

    Attributes
    ----------
    name
        The brick's name for it (``inspection.json``'s ``transform.name``): lower-case letters,
        digits and ``_``.
    kind
        One of :data:`KINDS`.
    settings
        The declared settings it depends on, sorted.
    when
        The condition under which it is written, or None (always).
    channels
        ``{"setting": key}``, ``{"from_folder": "channel_ids"}`` or None (one picture).
    full
        Whether ``"full"`` also writes it at full resolution.
    """

    name: str
    kind: str
    settings: tuple[str, ...] = ()
    when: Mapping | None = None
    channels: Mapping | None = None
    full: bool = False


def _when_ok(when: object, keys: frozenset[str], folder_sources: Sequence[str]) -> bool:
    """Return True for a ``when`` on a declared setting's value or on a folder source."""
    if not isinstance(when, Mapping):
        return False
    if set(when) == {"setting", "equals"}:
        return when["setting"] in keys
    return set(when) == {"folder"} and when["folder"] in folder_sources


def _channels_ok(channels: object, keys: frozenset[str]) -> bool:
    """Return True for one picture per channel of a declared setting or of the image."""
    if not isinstance(channels, Mapping) or len(channels) != 1:
        return False
    if "setting" in channels:
        return channels["setting"] in keys
    return channels.get("from_folder") == "channel_ids"


def _item(
    name: object, item: object, keys: frozenset[str], sources: Sequence[str]
) -> InventoryItem:
    """Return one checked inventory entry."""
    if not isinstance(name, str) or not _ITEM.match(name):
        raise InventoryError(f"inspection: {name!r} is not a name of lower-case letters, digits, _")
    if not isinstance(item, Mapping) or set(item) - _FIELDS:
        extra = sorted(set(item) - _FIELDS) if isinstance(item, Mapping) else []
        raise InventoryError(f"inspection.{name}: not an object of {sorted(_FIELDS)} ({extra})")
    kind = item.get("kind")
    if kind not in KINDS:
        raise InventoryError(f"inspection.{name}: kind {kind!r} is not one of {KINDS}")
    settings = item.get("settings", [])
    if not isinstance(settings, list) or any(key not in keys for key in settings):
        raise InventoryError(f"inspection.{name}: settings {settings!r} are not declared settings")
    when = item.get("when")
    if when is not None and not _when_ok(when, keys, sources):
        raise InventoryError(f"inspection.{name}: when {when!r} is not on a declared setting")
    channels = item.get("channels")
    if channels is not None and not _channels_ok(channels, keys):
        raise InventoryError(
            f"inspection.{name}: channels {channels!r} is neither {{'setting': <declared key>}} "
            "nor {'from_folder': 'channel_ids'}"
        )
    full = item.get("full", False)
    if not isinstance(full, bool) or (full and kind == INPUT):
        raise InventoryError(
            f"inspection.{name}: full is true or false, and never true on an input"
        )
    return InventoryItem(name, kind, tuple(sorted(set(settings))), when, channels, full)


def read_inventory(
    block: object, keys: Sequence[str], folder_sources: Sequence[str]
) -> Mapping[str, InventoryItem]:
    """Return a brick's checked inventory, by name.

    Parameters
    ----------
    block
        The ``inspection`` value of ``entry_settings.json``: a non-empty object.
    keys
        The brick's declared setting keys; :data:`SETTING_KEY` must be one of them.
    folder_sources
        The ``from_folder`` sources a ``when`` may name.

    Raises
    ------
    InventoryError
        For a malformed block or entry, or a brick that declares no :data:`SETTING_KEY`.
    """
    known = frozenset(keys)
    if SETTING_KEY not in known:
        raise InventoryError(f"an inspection inventory needs the setting {SETTING_KEY}")
    if not isinstance(block, Mapping) or not block:
        raise InventoryError("inspection is not a non-empty object of the pictures the brick shows")
    return {name: _item(name, block[name], known, folder_sources) for name in sorted(block)}


def check_setting(field: object) -> None:
    """Refuse a declaration of :data:`SETTING_KEY` other than :data:`SETTING_DECLARATION`.

    Raises
    ------
    InventoryError
        When a field differs (``help`` and ``unit`` are the brick's own).
    """
    found = {k: v for k, v in dict(field).items() if k not in ("help", "unit")}
    found.setdefault("affects_values", True)
    if found != SETTING_DECLARATION:
        raise InventoryError(
            f"{SETTING_KEY} is declared as {SETTING_DECLARATION} in every brick (ADR 0015 I2), "
            f"not {found}"
        )


def safe_part(text: object, what: str) -> str:
    """Return ``text`` when it can be one file or folder name on Linux, macOS and Windows.

    Raises
    ------
    InventoryError
        For anything but unaccented letters, digits, ``._+-``, spaces and parentheses, starting
        with a letter, a digit or ``(``; a name ending with a dot or a space, which Windows drops;
        a Windows device name (``CON``, ``NUL``, ``COM1``, ..., with or without an extension, in
        any case); or a name over :data:`MAX_NAME_BYTES` bytes.
    """
    if not isinstance(text, str) or not _PART.match(text):
        raise InventoryError(
            f"{what} {text!r} cannot be a file name: unaccented letters, digits, ._+-, spaces and "
            "parentheses only, starting with a letter, a digit or ("
        )
    if text.endswith((".", " ")):
        raise InventoryError(f"{what} {text!r} cannot be a file name: it ends with a dot or space")
    if text.split(".", 1)[0].rstrip(" ").upper() in _RESERVED:
        raise InventoryError(f"{what} {text!r} cannot be a file name: a Windows device name")
    if len(text.encode("utf-8")) > MAX_NAME_BYTES:
        raise InventoryError(f"{what} {text[:20]!r}... is over {MAX_NAME_BYTES} bytes")
    return text


def key_path(fov: Sequence[str], t: int | None = None, z: int | None = None) -> str:
    """Return the folder of one image key: its four FOV key parts, then ``t<t>`` and ``z<z>``.

    Raises
    ------
    InventoryError
        For a FOV key that is not four names, or a negative or non-integer plane index.
    """
    if not isinstance(fov, Sequence) or isinstance(fov, str) or len(fov) != 4:
        raise InventoryError(f"a FOV key is four names, not {fov!r}")
    parts = [safe_part(part, "FOV key part") for part in fov]
    for axis, index in (("t", t), ("z", z)):
        if index is None:
            continue
        if not isinstance(index, int) or isinstance(index, bool) or index < 0:
            raise InventoryError(f"{axis} is a plane index (0 or more), not {index!r}")
        parts.append(f"{axis}{index}")
    return "/".join(parts)


def holds(
    when: Mapping | None, values: Mapping[str, object], folder: Callable[[str], tuple]
) -> bool:
    """Return whether an item's ``when`` holds for these settings and this folder."""
    if when is None:
        return True
    if "setting" in when:
        return values.get(when["setting"]) == when["equals"]
    return bool(folder(when["folder"]))


def item_channels(
    item: InventoryItem, values: Mapping[str, object], image_channels: Sequence[str]
) -> tuple[str | None, ...]:
    """Return the channels of an item's pictures for one image: ``(None,)`` for one picture.

    Raises
    ------
    InventoryError
        For a channel setting that is not a string or a list of strings, or an unsafe name.
    """
    if item.channels is None:
        return (None,)
    if "setting" in item.channels:
        value = values.get(item.channels["setting"])
        found = [value] if isinstance(value, str) else value
        if not isinstance(found, list | tuple) or not all(isinstance(c, str) for c in found):
            raise InventoryError(
                f"inspection.{item.name}: {item.channels['setting']} = {value!r} names no channels"
            )
    else:
        found = list(image_channels)
    return tuple(safe_part(c, "channel ID") for c in dict.fromkeys(found))


def file_name(item: str, channel: str | None, suffix: str) -> str:
    """Return a picture's file name: ``<item>[.<channel>]<suffix>``."""
    return f"{item}{suffix}" if channel is None else f"{item}.{channel}{suffix}"


def expected_files(
    inventory: Mapping[str, InventoryItem],
    mode: str,
    values: Mapping[str, object],
    image_channels: Sequence[str],
    folder: Callable[[str], tuple],
) -> dict[str, tuple[str, str | None]]:
    """Return the files of one image key, relative to its folder, with their item and channel.

    ``"none"`` gives none; ``"thumbnails"`` one PNG per picture whose ``when`` holds;
    ``"full"`` also ``full/<name>.ome.tif`` for each such item declared ``full``.

    Raises
    ------
    InventoryError
        For another mode, or as :func:`item_channels`.
    """
    if mode not in MODES:
        raise InventoryError(f"{SETTING_KEY} is one of {MODES}, not {mode!r}")
    found: dict[str, tuple[str, str | None]] = {}
    if mode == NONE:
        return found
    for name, item in sorted(inventory.items()):
        if not holds(item.when, values, folder):
            continue
        for channel in item_channels(item, values, image_channels):
            found[file_name(name, channel, THUMBNAIL_SUFFIX)] = (name, channel)
            if mode == FULL and item.full:
                full = f"{FULL_FOLDER}/{file_name(name, channel, FULL_SUFFIX)}"
                found[full] = (name, channel)
    return dict(sorted(found.items()))
