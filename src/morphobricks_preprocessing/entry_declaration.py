"""A brick's entry declaration and the Spec's closed list of defaults (Spec ADR 0007 R2, RE5).

Moved from :mod:`.entry_settings`, which reads settings against it. A declaration is the brick's
ADR 0011 ``defaults.toml`` (``default``, ``unit``, ``help``) plus a static ``entry_settings.json``
keyed ``<section>.<key>`` with what the defaults file does not hold (``type``, ``allowed``,
``required``, ``affects_values``, ``recorded_fact``). The two key sets are equal, except the
closed-list keys, which ``entry_settings.json`` may declare alone; a ``default`` in it is allowed
only on a row of :data:`SPEC_DEFAULTS` (row E5). Its one key that is not a setting,
``inspection``, is the brick's inspection inventory (Spec ADR 0015 I1a,
:mod:`.inspection_inventory`), declared with the setting ``common.inspection`` and only with it.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

from . import _brick_settings as brick_settings
from .inspection_inventory import INSPECTION_KEY, SETTING_KEY, InventoryError
from .inspection_inventory import InspectionInventory as InspectionInventory
from .inspection_inventory import check_setting as check_inspection_setting
from .inspection_inventory import read_inventory as read_inventory

TYPES = ("string", "integer", "number", "boolean", "list", "table", "fov_subset")
"""The declaration types; a ``list`` may name its items as ``list[<type>]``."""
FOLDER_SOURCES = ("channel_ids", "mask_ids", "time_points", "rgb_units", "fov_keys")
"""The ``from_folder`` sources the reader computes from ``RunInputs`` without a pixel."""


@dataclass(frozen=True)
class SpecDefault:
    """One row of the Spec's closed list of defaults (ADR 0007 "Spec defaults").

    Attributes
    ----------
    name, type
        The setting's name (its key in any section) and declaration type.
    value
        The default; None for the device, which is the notebook's (``notebook_default``).
    citation
        The Spec text that defines it.
    """

    name: str
    type: str
    value: object
    citation: str


SPEC_DEFAULTS = MappingProxyType(
    {
        row.name: row
        for row in (
            SpecDefault("execution_route", "string", "whole_plane", "ADR 0004 EW7, EW10"),
            SpecDefault("scoring_unit", "string", "repeat_group", "ADR 0002 AR6"),
            SpecDefault("device", "string", None, "ADR 0002 AR9 (the notebook card only)"),
            SpecDefault("fov_subset", "fov_subset", "all", "ADR 0002 AR12"),
            SpecDefault(
                "keep_border_objects",
                "boolean",
                False,
                "ADR 0007 revision R1 (owner decision of 30 November 2026); ADR 0012 FP9",
            ),
            SpecDefault(
                "inspection",
                "string",
                "thumbnails",
                "ADR 0015 I2 (accepted by the owner on 6 December 2026)",
            ),
        )
    }
)
"""The closed list: only these may fill a setting nobody gave. Anything else is asked."""


class DeclarationError(ValueError):
    """A brick's declaration is malformed (a brick test finds it; row E5)."""


@dataclass(frozen=True)
class SettingDeclaration:
    """One declared setting of a brick's entry.

    Attributes
    ----------
    key
        ``<section>.<name>``.
    type
        One of :data:`TYPES` (``list[...]`` for a list of one type).
    allowed
        A static tuple of values, or None.
    from_folder
        A :data:`FOLDER_SOURCES` name the allowed values are computed from, or None.
    representation
        For ``mask_ids``: the representation the masks must have, or None for any.
    required
        ``"always"``, ``"never"``, or ``{"when": {"setting": key, "equals": value}}`` or
        ``{"when": {"folder": "rgb_units"}}`` (the folder has RGB units).
    affects_values
        True for a setting in the identity; False only for an execution setting proven
        byte-neutral (RE7).
    spec_default
        The closed-list row, when the declaration names one.
    recorded_fact
        Where the run records it, for a fact refused as a setting; None otherwise.
    help, unit
        From ``defaults.toml`` (or the declaration for a closed-list key it alone declares).
    brick_default
        ``defaults.toml``'s default, information only (never applied); absent when it has none.
    has_brick_default
        Whether ``defaults.toml`` declares one.
    """

    key: str
    type: str
    allowed: tuple | None = None
    from_folder: str | None = None
    representation: str | None = None
    required: object = "always"
    affects_values: bool = True
    spec_default: SpecDefault | None = None
    recorded_fact: str | None = None
    help: str = ""
    unit: str = ""
    brick_default: object = None
    has_brick_default: bool = False

    @property
    def section(self) -> str:
        """The settings section."""
        return self.key.split(".", 1)[0]

    @property
    def name(self) -> str:
        """The setting's name within its section."""
        return self.key.split(".", 1)[1]


@dataclass(frozen=True)
class EntryDeclaration:
    """A brick's entry declaration: its ``brick_id``, every setting by key, its inspection.

    ``inspection`` is the declared inspection inventory (Spec ADR 0015 I1a), or None for a
    brick that declares no ``common.inspection``.
    """

    brick: str
    settings: Mapping[str, SettingDeclaration]
    defaults: Mapping = field(default_factory=dict, repr=False)
    inspection: InspectionInventory | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "settings", MappingProxyType(dict(self.settings)))


def _read_json(source: str | os.PathLike | bytes | Mapping) -> Mapping:
    """Return the declaration file's JSON object (a mapping is taken as read)."""
    if isinstance(source, Mapping):
        return source
    data = source if isinstance(source, bytes) else Path(source).read_bytes()
    try:
        found = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise DeclarationError(f"entry_settings.json is not UTF-8 JSON: {exc}") from exc
    if not isinstance(found, dict):
        raise DeclarationError("entry_settings.json is not a JSON object")
    return found


def _type_ok(kind: object) -> bool:
    """Return True for a declaration type of :data:`TYPES`."""
    if not isinstance(kind, str):
        return False
    if kind.startswith("list[") and kind.endswith("]"):
        return kind[5:-1] in ("string", "integer", "number", "boolean")
    return kind in TYPES


_FIELDS = frozenset(
    {"type", "allowed", "required", "affects_values", "default", "spec", "recorded_fact"}
    | {"help", "unit"}
)
"""The fields of one setting in ``entry_settings.json``."""


def _allowed_field(key: str, allowed: object) -> tuple[tuple | None, str | None, str | None]:
    """Return ``(static values, folder source, representation)`` of an ``allowed`` field."""
    if isinstance(allowed, Mapping):
        source, representation = allowed.get("from_folder"), allowed.get("representation")
        if source not in FOLDER_SOURCES or set(allowed) - {"from_folder", "representation"}:
            raise DeclarationError(f"{key}: allowed {dict(allowed)!r} is not a folder source")
        return None, source, representation
    if allowed is None:
        return None, None, None
    if not isinstance(allowed, list) or not allowed:
        raise DeclarationError(f"{key}: allowed is not a non-empty list or a folder source")
    return tuple(allowed), None, None


def _spec_default(key: str, item: Mapping, kind: str) -> SpecDefault | None:
    """Return the closed-list row a declared default names, or refuse it (row E5)."""
    if "default" not in item and "spec" not in item:
        return None
    spec = SPEC_DEFAULTS.get(key.split(".", 1)[1])
    if (
        spec is None
        or spec.type != kind
        or item.get("default", spec.value) != spec.value
        or item.get("spec") != spec.citation
    ):
        raise DeclarationError(
            f"{key}: a default is allowed only on a row of the Spec's closed list, with its "
            f"name, type, value and citation (ADR 0007 row E5): {sorted(SPEC_DEFAULTS)}"
        )
    return spec


def _declared(key: str, item: Mapping, entry: object) -> SettingDeclaration:
    """Return one setting's declaration, checked; ``entry`` is its defaults.toml Entry or None."""
    if not isinstance(item, Mapping) or set(item) - _FIELDS:
        extra = sorted(set(item) - _FIELDS) if isinstance(item, Mapping) else []
        raise DeclarationError(f"{key}: not an object of {sorted(_FIELDS)} (also {extra})")
    kind = item.get("type")
    if not _type_ok(kind):
        raise DeclarationError(f"{key}: type {kind!r} is not one of {TYPES} or list[...]")
    allowed, source, representation = _allowed_field(key, item.get("allowed"))
    required = item.get("required", "always")
    if required not in ("always", "never") and not _condition_ok(required):
        raise DeclarationError(f"{key}: required {required!r} is not always, never or a when")
    affects = item.get("affects_values", True)
    if not isinstance(affects, bool):
        raise DeclarationError(f"{key}: affects_values is not true or false")
    spec = _spec_default(key, item, kind)
    fact = item.get("recorded_fact")
    if fact is not None and not isinstance(fact, str):
        raise DeclarationError(f"{key}: recorded_fact is not where the run records it")
    return SettingDeclaration(
        key=key,
        type=kind,
        allowed=allowed,
        from_folder=source,
        representation=representation,
        required=required,
        affects_values=affects,
        spec_default=spec,
        recorded_fact=fact,
        help=entry.help if entry is not None else str(item.get("help", "")),
        unit=entry.unit if entry is not None else str(item.get("unit", "")),
        brick_default=entry.default if entry is not None and entry.has_default else None,
        has_brick_default=bool(entry is not None and entry.has_default),
    )


def _condition_ok(required: object) -> bool:
    """Return True for a ``when`` on a setting's value or on a folder source."""
    if not isinstance(required, Mapping) or set(required) != {"when"}:
        return False
    when = required["when"]
    if not isinstance(when, Mapping):
        return False
    return set(when) == {"setting", "equals"} or (
        set(when) == {"folder"} and when["folder"] in FOLDER_SOURCES
    )


def read_declaration(
    brick: str,
    defaults: str | os.PathLike | Mapping,
    entry_settings: str | os.PathLike | bytes | Mapping,
) -> EntryDeclaration:
    """Read a brick's entry declaration: its ``defaults.toml`` and ``entry_settings.json``.

    Parameters
    ----------
    brick
        The brick's ID (``cellpatcher``, ...), as messages and the output name use it.
    defaults
        The brick's ADR 0011 defaults file (path or mapping).
    entry_settings
        The static declaration (path, bytes or mapping), keyed ``<section>.<key>``.

    Raises
    ------
    DeclarationError
        For a malformed declaration, a key in one file and not the other (closed-list keys may
        be in ``entry_settings.json`` alone), or a default not on the Spec's closed list.
    """
    try:
        table = brick_settings.read_defaults(defaults)
    except brick_settings.SettingsError as exc:
        raise DeclarationError(f"defaults.toml: {exc}") from exc
    data = dict(_read_json(entry_settings))
    block = data.pop(INSPECTION_KEY, None)
    keys = {f"{section}.{name}" for section, entries in table.items() for name in entries}
    declared = set(data)
    malformed = sorted(key for key in declared if key.count(".") != 1 or "" in key.split("."))
    if malformed:
        raise DeclarationError(f"keys not <section>.<key>: {malformed}")
    alone = {key for key in declared - keys if key.split(".", 1)[1] not in SPEC_DEFAULTS}
    if keys - declared or alone:
        raise DeclarationError(
            "defaults.toml and entry_settings.json declare different settings: only in "
            f"defaults.toml {sorted(keys - declared)}, only in entry_settings.json {sorted(alone)}"
        )
    settings = {}
    for key in sorted(declared):
        section, name = key.split(".", 1)
        settings[key] = _declared(key, data[key], table.get(section, {}).get(name))
    return EntryDeclaration(brick, settings, table, _inspection(data, block))


def _inspection(data: Mapping, block: object) -> InspectionInventory | None:
    """Return the declared inspection inventory, refusing a setting without its block or reverse.

    The setting is ``common.inspection`` only, declared as ADR 0015 I2 says
    (:func:`.inspection_inventory.check_setting`).
    """
    elsewhere = sorted(
        key for key in data if key.split(".", 1)[1] == INSPECTION_KEY and key != SETTING_KEY
    )
    if elsewhere:
        raise DeclarationError(f"{elsewhere[0]}: the inspection setting is {SETTING_KEY} only")
    if (SETTING_KEY in data) != (block is not None):
        raise DeclarationError(
            f"{SETTING_KEY} and the inspection block are declared together (Spec ADR 0015 I1a): "
            f"the setting is {'' if SETTING_KEY in data else 'not '}declared, the block "
            f"{'is' if block is not None else 'is not'}"
        )
    if block is None:
        return None
    try:
        check_inspection_setting(data[SETTING_KEY], SPEC_DEFAULTS[INSPECTION_KEY].citation)
        return read_inventory(block, set(data))
    except InventoryError as exc:
        raise DeclarationError(str(exc)) from exc
