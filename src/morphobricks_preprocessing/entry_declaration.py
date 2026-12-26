"""A brick's entry declaration and the Spec's closed list of defaults (Spec ADR 0007 R2, RE5).

Moved from :mod:`.entry_settings`, which reads settings against it. A declaration is the brick's
ADR 0011 ``defaults.toml`` (``default``, ``unit``, ``help``) plus a static ``entry_settings.json``
keyed ``<section>.<key>`` with what the defaults file does not hold (``type``, ``allowed``,
``required``, ``affects_values``, ``recorded_fact``). The two key sets are equal, except the
closed-list keys, which ``entry_settings.json`` may declare alone; a ``default`` in it is allowed
only on a row of :data:`SPEC_DEFAULTS` (row E5), and every other default stands in
``defaults.toml``. A setting without a default is the person's choice. So is one marked
``must_give``: its default is only the usual value a refusal shows. Beside the settings,
one key is not ``<section>.<key>``: the ``inspection`` inventory (Spec ADR 0015 I1a,
:mod:`.inspection_inventory`), declared together with the ``common.inspection`` setting.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

from . import _brick_settings as brick_settings
from .inspection_inventory import BLOCK as INSPECTION_BLOCK
from .inspection_inventory import SETTING_KEY as INSPECTION_KEY
from .inspection_inventory import InventoryError, InventoryItem, check_setting, read_inventory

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
            SpecDefault("inspection", "string", "thumbnails", "ADR 0015 I2"),
            SpecDefault("design", "string", "paired", "ADR 0017 UD2"),
            SpecDefault("format", "string", "parquet", "ADR 0007 A15"),
        )
    }
)
"""The closed list: the defaults the Spec defines, the same in every brick that declares them."""

BRICK_DEFAULTS = MappingProxyType(
    {
        ("fiberfeatures", "device"): SpecDefault(
            "device",
            "string",
            "cuda",
            "ADR 0002 AR9, default device cuda (owner decision of 15 December 2026)",
        ),
    }
)
"""The closed list's rows of one brick alone, by brick ID and setting name; each replaces the
row of that name in :data:`SPEC_DEFAULTS` for that brick."""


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
        ``"always"``, ``"never"``, or ``{"when": {"setting": key, "equals": value}}``,
        ``{"when": {"setting": key, "contains": value}}`` (a list setting has the value; #616) or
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
        ``defaults.toml``'s default, used when the setting is left out; None when it has none.
    has_brick_default
        Whether ``defaults.toml`` declares one.
    must_give
        True for a setting that is asked although it has a default, where ``required`` holds: its
        value fits one study and would mislead in another. The default is then the usual value the
        refusal shows. Where the setting is not required, its default is used as any other.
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
    must_give: bool = False

    @property
    def section(self) -> str:
        """The settings section."""
        return self.key.split(".", 1)[0]

    @property
    def name(self) -> str:
        """The setting's name within its section."""
        return self.key.split(".", 1)[1]

    @property
    def usual_text(self) -> str:
        """The default of a ``must_give`` setting, with its unit, as a refusal shows it, or ``""``."""
        if not self.must_give:
            return ""
        unit = "" if self.unit in ("", "1") else f" {self.unit}"
        return f"{json.dumps(self.brick_default)}{unit}"


@dataclass(frozen=True)
class EntryDeclaration:
    """A brick's entry declaration: its ``brick_id``, settings and inspection inventory.

    ``settings`` are by key; ``inspection`` by picture name, empty for a brick that declares no
    ``common.inspection``.
    """

    brick: str
    settings: Mapping[str, SettingDeclaration]
    defaults: Mapping = field(default_factory=dict, repr=False)
    inspection: Mapping[str, InventoryItem] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "settings", MappingProxyType(dict(self.settings)))
        object.__setattr__(self, "inspection", MappingProxyType(dict(self.inspection)))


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
    | {"help", "unit", "must_give"}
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


def _spec_default(brick: str, key: str, item: Mapping, kind: str) -> SpecDefault | None:
    """Return the closed-list row a declared default names, or refuse it (row E5)."""
    if "default" not in item and "spec" not in item:
        return None
    name = key.split(".", 1)[1]
    spec = BRICK_DEFAULTS.get((brick, name), SPEC_DEFAULTS.get(name))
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


def _declared(brick: str, key: str, item: Mapping, entry: object) -> SettingDeclaration:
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
    spec = _spec_default(brick, key, item, kind)
    if spec is not None and spec.value == "cuda" and set(allowed or ()) != {"cpu", "cuda"}:
        raise DeclarationError(f"{key}: a default cuda needs allowed ['cpu', 'cuda']")
    fact = item.get("recorded_fact")
    if fact is not None and not isinstance(fact, str):
        raise DeclarationError(f"{key}: recorded_fact is not where the run records it")
    must_give = item.get("must_give", False)
    if not isinstance(must_give, bool):
        raise DeclarationError(f"{key}: must_give is not true or false")
    own_default = entry is not None and entry.has_default
    if must_give and (not own_default or spec is not None or fact is not None):
        raise DeclarationError(
            f"{key}: must_give needs a default in defaults.toml (the usual value a refusal shows), "
            "and is not for a Spec default or a recorded fact"
        )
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
        brick_default=entry.default if own_default else None,
        has_brick_default=own_default,
        must_give=must_give,
    )


def _condition_ok(required: object) -> bool:
    """Return True for a ``when`` on a setting's value or on a folder source."""
    if not isinstance(required, Mapping) or set(required) != {"when"}:
        return False
    when = required["when"]
    if not isinstance(when, Mapping):
        return False
    return set(when) in ({"setting", "equals"}, {"setting", "contains"}) or (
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
        be in ``entry_settings.json`` alone), a default not on the Spec's closed list, or an
        ``inspection`` inventory without the ``common.inspection`` setting (or the reverse), a
        malformed one, or that setting declared otherwise than in every brick (ADR 0015 I2).
    """
    try:
        table = brick_settings.read_defaults(defaults)
    except brick_settings.SettingsError as exc:
        raise DeclarationError(f"defaults.toml: {exc}") from exc
    data = dict(_read_json(entry_settings))
    block = data.pop(INSPECTION_BLOCK, None)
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
        settings[key] = _declared(brick, key, data[key], table.get(section, {}).get(name))
    _check_contains(settings)
    return EntryDeclaration(brick, settings, table, _inventory(block, data))


def _check_contains(settings: Mapping[str, SettingDeclaration]) -> None:
    """Refuse a ``contains`` on anything but a declared list setting: it could never hold."""
    for key, declared in settings.items():
        when = declared.required["when"] if isinstance(declared.required, Mapping) else {}
        of = settings.get(when.get("setting"))
        if "contains" in when and (of is None or not of.type.startswith("list[")):
            raise DeclarationError(
                f"{key}: required when {when['setting']} contains a value, "
                "but that is no declared list setting"
            )


def _inventory(block: object, data: Mapping) -> Mapping[str, InventoryItem]:
    """Return the checked inspection inventory, refusing it without the setting or the reverse."""
    if block is None and INSPECTION_KEY not in data:
        return {}
    if block is None:
        raise DeclarationError(
            f"{INSPECTION_KEY} is declared without an inspection inventory (ADR 0015 I1a)"
        )
    try:
        if INSPECTION_KEY in data:
            check_setting(data[INSPECTION_KEY])
        return read_inventory(block, sorted(data), FOLDER_SOURCES)
    except InventoryError as exc:
        raise DeclarationError(str(exc)) from exc
