"""A brick's declared inspection inventory and the files it expects (Spec ADR 0015 I1, I1a, I2).

Each brick declares, statically, in its ``entry_settings.json``, an ``inspection`` block beside
its settings (owner answer 4 of 6 December 2026): the transforms and regions it reports and the
settings under which each is written. The written ``inspection/`` is checked against this
declaration (IC1), not against ``inspection.json``, so a missing thumbnail is a failure, not a
smaller list. This module reads the block and computes, for one image key, the files it
expects; it reads and writes no file (contract §24).

**The block.** A JSON object keyed by the transform's name (``[a-z][a-z0-9_]*``), each row an
object of :data:`ROW_FIELDS`:

- ``kind`` (required): ``"channel"`` (one image, coloured by its ``colour_scale``),
  ``"overlay"`` (regions drawn over the input) or ``"classes"`` (a class image);
- ``per_channel``: true for one file per channel of the image key (``input``), else one file;
- ``settings``: the declared setting keys the transform depends on (recorded in its
  ``transform``);
- ``when``: ``{"setting": "<section>.<key>", "equals": value}``: written only when that setting
  has that value (the form of a setting's ``required``);
- ``full``: true for a transform ``inspection = "full"`` also writes at full resolution (the
  stain map, a derived region, a class image; never a fibre map, owner answer 5);
- ``help``: one sentence.

**The setting.** ``[common] inspection`` (:data:`MODES`), the same in every brick, declared
``type = "string"``, ``allowed = ["thumbnails", "none", "full"]``, ``affects_values = false``
(the files are auxiliary, outside the identity: ADR 0007 RE7 as amended) and the closed list's
default ``"thumbnails"`` with its citation (:func:`check_setting`). A brick that declares the
setting declares the block, and the reverse.

**Files of one image key** (:func:`expected_files`), relative to its folder
(:meth:`ImageKey.folder`): ``<name>.png``, or ``<name>.<channel ID>.png`` for each channel of a
``per_channel`` row, for every row whose ``when`` holds; ``inspection.json`` beside them; with
``"full"``, also ``full/<name>[.<channel ID>].ome.tif`` for each such row with ``full``. With
``"none"``, nothing (no ``inspection/`` folder).
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

INSPECTION_KEY = "inspection"
"""The block's key in ``entry_settings.json`` and the setting's name (``common.inspection``)."""
SETTING_KEY = "common.inspection"
"""The setting, in ``[common]`` in every brick (ADR 0015 I2, ADR 0011)."""
THUMBNAILS, NONE, FULL = "thumbnails", "none", "full"
MODES = (THUMBNAILS, NONE, FULL)
"""The values of ``inspection``, in the ADR's order; ``"thumbnails"`` is the Spec default."""
KINDS = ("channel", "overlay", "classes")
"""What a transform's thumbnail is (:mod:`.inspection_render`'s three renderings)."""
ROW_FIELDS = frozenset({"kind", "per_channel", "settings", "when", "full", "help"})
"""The fields of one row of the block."""
FOLDER = "inspection"
"""The folder of the inspection files in an output (``<output>/inspection/``)."""
RECORD_FILENAME = "inspection.json"
"""The record beside the thumbnails of one image key (ADR 0015 I1)."""
FULL_FOLDER = "full"
"""The folder of the full-resolution files of one image key (``inspection = "full"``)."""
PNG_SUFFIX, FULL_SUFFIX = ".png", ".ome.tif"
_NAME = re.compile(r"[a-z][a-z0-9_]*")


class InventoryError(ValueError):
    """A malformed inspection block or setting declaration (a brick's own test finds it)."""


@dataclass(frozen=True)
class InventoryRow:
    """One declared transform or region of a brick's inspection inventory.

    Attributes
    ----------
    name
        The transform's name: the file's stem and ``transform.name`` in ``inspection.json``.
    kind
        One of :data:`KINDS`.
    per_channel
        One file per channel of the image key.
    settings
        The declared setting keys it depends on, in the order declared.
    when
        ``(setting key, value)``: written only when the setting has that value; or None.
    full
        Also written at full resolution under ``inspection = "full"``.
    help
        One sentence.
    """

    name: str
    kind: str
    per_channel: bool = False
    settings: tuple[str, ...] = ()
    when: tuple[str, object] | None = None
    full: bool = False
    help: str = ""

    def applies(self, values: Mapping[str, object]) -> bool:
        """Return True when the row is written with these setting values."""
        return self.when is None or values.get(self.when[0]) == self.when[1]


@dataclass(frozen=True)
class InspectionInventory:
    """A brick's declared inspection inventory: its rows, by name, in the order declared."""

    rows: Mapping[str, InventoryRow]

    def __post_init__(self) -> None:
        object.__setattr__(self, "rows", MappingProxyType(dict(self.rows)))


@dataclass(frozen=True)
class ImageKey:
    """One image key of the run: its FOV key, plus ``t`` and ``z`` when the brick measures planes.

    Attributes
    ----------
    fov_key
        ``(condition, biological_repeat, technical_repeat, position_id)``, as the run gives it.
    t, z
        The plane's time point and Z index, or None when the brick does not measure planes.
    """

    fov_key: tuple[str, str, str, str]
    t: int | None = None
    z: int | None = None

    def __post_init__(self) -> None:
        key = tuple(self.fov_key)
        if len(key) != 4 or not all(_safe_part(part) for part in key):
            raise InventoryError(
                f"an image key is the run's FOV key, four names usable as folders, not {key!r}"
            )
        object.__setattr__(self, "fov_key", key)
        for axis, index in (("t", self.t), ("z", self.z)):
            if index is not None and (
                not isinstance(index, int) or isinstance(index, bool) or index < 0
            ):
                raise InventoryError(f"{axis} is a plane index (an integer from 0), not {index!r}")

    @property
    def folder(self) -> str:
        """The folder, relative to ``inspection/``: the FOV key's parts, then ``t<T>``, ``z<Z>``."""
        parts = list(self.fov_key)
        parts += [f"t{self.t}"] if self.t is not None else []
        parts += [f"z{self.z}"] if self.z is not None else []
        return "/".join(parts)

    def record(self) -> dict[str, object]:
        """Return the image key as ``inspection.json`` records it."""
        return {"fov_key": list(self.fov_key), "t": self.t, "z": self.z}


def _safe_part(part: object) -> bool:
    """Return True for a FOV-key part usable as one folder name (the run's names are)."""
    return (
        isinstance(part, str)
        and part not in ("", ".", "..")
        and part == part.strip()
        and not any(c in part for c in '/\\:*?"<>|\0')
    )


def _row(name: str, item: object, settings: Collection[str]) -> InventoryRow:
    """Return one checked row of the block."""
    if not _NAME.fullmatch(name):
        raise InventoryError(f"inspection.{name}: a transform's name matches [a-z][a-z0-9_]*")
    if not isinstance(item, Mapping) or set(item) - ROW_FIELDS:
        extra = sorted(set(item) - ROW_FIELDS) if isinstance(item, Mapping) else []
        raise InventoryError(f"inspection.{name}: not an object of {sorted(ROW_FIELDS)} ({extra})")
    if item.get("kind") not in KINDS:
        raise InventoryError(f"inspection.{name}: kind {item.get('kind')!r} is not one of {KINDS}")
    flags = {field: item.get(field, False) for field in ("per_channel", "full")}
    if not all(isinstance(value, bool) for value in flags.values()):
        raise InventoryError(f"inspection.{name}: per_channel and full are true or false")
    depends = item.get("settings", [])
    if not isinstance(depends, list) or not all(isinstance(k, str) for k in depends):
        raise InventoryError(f"inspection.{name}: settings is a list of setting keys")
    unknown = [key for key in depends if key not in settings]
    if unknown or len(set(depends)) != len(depends):
        raise InventoryError(f"inspection.{name}: settings names undeclared or repeated {unknown}")
    when = item.get("when")
    if when is not None:
        if not isinstance(when, Mapping) or set(when) != {"setting", "equals"}:
            raise InventoryError(f'inspection.{name}: when is {{"setting": key, "equals": value}}')
        if when["setting"] not in settings:
            raise InventoryError(f"inspection.{name}: when names undeclared {when['setting']!r}")
        when = (when["setting"], when["equals"])
    if not isinstance(item.get("help", ""), str):
        raise InventoryError(f"inspection.{name}: help is one sentence (text)")
    return InventoryRow(
        name, item["kind"], flags["per_channel"], tuple(depends), when, flags["full"],
        str(item.get("help", "")),
    )  # fmt: skip


def read_inventory(block: object, settings: Collection[str]) -> InspectionInventory:
    """Return a brick's inspection inventory from its ``entry_settings.json`` block.

    Parameters
    ----------
    block
        The ``inspection`` value of ``entry_settings.json``.
    settings
        The keys the declaration declares (``<section>.<key>``): ``settings`` and ``when`` may
        name only those.

    Raises
    ------
    InventoryError
        For a block that is not a non-empty object of rows, or a malformed row.
    """
    if not isinstance(block, Mapping) or not block:
        raise InventoryError("inspection is an object of the transforms the brick reports")
    if len({name.casefold() for name in block}) != len(block):
        raise InventoryError("inspection: two transforms' names differ only in case")
    return InspectionInventory({name: _row(name, block[name], settings) for name in block})


def check_setting(item: Mapping[str, object], citation: str) -> None:
    """Refuse a ``common.inspection`` declaration that is not the one setting of ADR 0015 I2.

    It is ``type = "string"``, ``allowed = ["thumbnails", "none", "full"]``, ``affects_values =
    false`` and the closed list's ``default = "thumbnails"`` with ``spec`` its citation.
    """
    wanted = {
        "type": "string",
        "allowed": list(MODES),
        "affects_values": False,
        "default": THUMBNAILS,
        "spec": citation,
    }
    found = {field: item.get(field) for field in wanted}
    if found != wanted:
        raise InventoryError(
            f"{SETTING_KEY} is the same in every brick (Spec ADR 0015 I2): {wanted}, not {found}"
        )


def _names(row: InventoryRow, channels: Sequence[str], suffix: str) -> list[str]:
    """Return a row's file names with ``suffix``: one, or one per channel."""
    if not row.per_channel:
        return [row.name + suffix]
    return [f"{row.name}.{channel}{suffix}" for channel in channels]


def check_mode(mode: object) -> str:
    """Return ``mode`` when it is one of :data:`MODES`, else refuse it."""
    if mode not in MODES:
        raise InventoryError(f"inspection is one of {' | '.join(MODES)}, not {mode!r}")
    return str(mode)


def expected_files(
    inventory: InspectionInventory,
    values: Mapping[str, object],
    channels: Sequence[str],
    mode: str,
) -> tuple[str, ...]:
    """Return the files of one image key's folder, sorted (module docstring), ``()`` for none.

    Parameters
    ----------
    inventory
        The brick's (:func:`read_inventory`).
    values
        The run's settings (``<section>.<key>`` -> value), for ``when``.
    channels
        The channel IDs of the image key, in the run's order, for ``per_channel`` rows.
    mode
        The ``inspection`` value.

    Raises
    ------
    InventoryError
        For a mode not in :data:`MODES`, channel IDs repeated or differing only in case, or
        no channel for a ``per_channel`` row that applies.
    """
    mode = check_mode(mode)
    if mode == NONE:
        return ()
    channels = tuple(channels)
    if len({c.casefold() for c in channels}) != len(channels):
        raise InventoryError(f"channel IDs repeated or differing only in case: {list(channels)}")
    found = [RECORD_FILENAME]
    for row in inventory.rows.values():
        if not row.applies(values):
            continue
        if row.per_channel and not channels:
            raise InventoryError(f"{row.name} is written per channel, and no channel is given")
        found += _names(row, channels, PNG_SUFFIX)
        if mode == FULL and row.full:
            found += [f"{FULL_FOLDER}/{name}" for name in _names(row, channels, FULL_SUFFIX)]
    return tuple(sorted(found))
