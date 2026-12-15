"""What a version 7 run manifest records about planes and volumes (Spec ADR 0010, VC1-VC4).

An included image is a **volume** when its confirmed ``Z`` role has more than one slice; any
other image is a **plane image** (a one-slice ``Z`` is a plane, ADR 0002 AR3). Every file entry
records, besides ``axes`` and ``roles``:

- ``shape`` (one positive integer per axis letter, the sizes the image was read with) and, from
  it and the roles, never from histogram rows (VC2): ``z_count``, ``t_count`` and ``c_count``
  (the sizes of the confirmed ``Z``, ``T`` and ``C`` roles, 1 for an absent role);
- ``image_kind`` (``"plane"`` or ``"volume"``) and ``plane_statistics`` (``"computed"``, or
  ``"not_computed_volume"``: no histogram, normalization or QC metric of a volume, VZ2);
- ``plane_count`` (the physical XYC planes, ``t_count × z_count``) and ``statistics_rows`` (its
  rows in the histogram table: ``t_count`` for a plane image, 0 for a volume);
- ``pixel_sizes`` in the version 7 codec (VC4): the source ``unknown`` where nothing gives a
  size, and the derived ``reason`` ``W_AXIS_UNCALIBRATED``. The conversion and projection records
  keep their own codec (:mod:`.recorded_sizes`), byte for byte.

The top-level ``statistics_artifacts`` (VC1) and ``z_handling`` (VZ32) are derived from the
entries and the projection; ``checks`` is :mod:`.manifest_checks`. The writer and the reader
check every field against the others (VC3) and refuse, never repair. Pure: no I/O.

This module is the record. The run still refuses every Z-stack before it reads a pixel
(``z_stack_not_supported``), so every run published today holds plane images only.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from .length_units import SPACE_UNITS
from .recorded_sizes import HEADER, PIXELS, SIZE_ROLES, STATED, RecordedSize, positive_number
from .tiff_size_values import TIME_NAMES

PLANE = "plane"
VOLUME = "volume"
COMPUTED = "computed"
NOT_COMPUTED_VOLUME = "not_computed_volume"
UNKNOWN = "unknown"
"""The version 7 source of a size nothing gives (a ``null`` source is refused in version 7)."""
AXIS_UNCALIBRATED = "W_AXIS_UNCALIBRATED"
ARTIFACTS_COMPUTED = {"state": COMPUTED}
ARTIFACTS_NOT_COMPUTED = {"state": "not_computed", "reason": "all_volumes"}
KEPT = "kept"
PROJECTED = "projected"
SIZE_KEYS = ("role", "value", "unit", "source", "reason")
DERIVED_KEYS = (
    "z_count",
    "t_count",
    "c_count",
    "image_kind",
    "plane_statistics",
    "plane_count",
    "statistics_rows",
)
"""The entry fields ``shape`` and ``roles`` give (VC2, VC3)."""


@dataclass(frozen=True)
class Acquisition:
    """The acquisition sizes of one image under its confirmed roles (VC2)."""

    shape: tuple[int, ...]
    z_count: int
    t_count: int
    c_count: int

    @property
    def volume(self) -> bool:
        """True when the confirmed ``Z`` has more than one slice."""
        return self.z_count > 1

    @property
    def image_kind(self) -> str:
        """``"volume"`` or ``"plane"``."""
        return VOLUME if self.volume else PLANE

    @property
    def plane_statistics(self) -> str:
        """``"not_computed_volume"`` for a volume, ``"computed"`` for a plane image (VZ2)."""
        return NOT_COMPUTED_VOLUME if self.volume else COMPUTED

    @property
    def plane_count(self) -> int:
        """The physical XYC planes, ``t_count × z_count``."""
        return self.t_count * self.z_count

    @property
    def statistics_rows(self) -> int:
        """The image's rows in the histogram table: ``t_count``, or 0 for a volume."""
        return 0 if self.volume else self.t_count

    def fields(self) -> dict[str, object]:
        """Return :data:`DERIVED_KEYS` with their values."""
        return {key: getattr(self, key) for key in DERIVED_KEYS}


def acquisition(shape: object, roles: Sequence[str | None]) -> Acquisition:
    """Return the sizes of the confirmed ``Z``, ``T`` and ``C`` roles (1 when absent).

    Raises
    ------
    ValueError
        When ``shape`` is not one positive integer (never a boolean) per role.
    """
    sizes = tuple(shape) if isinstance(shape, list | tuple) else ()
    if len(sizes) != len(roles) or not all(type(n) is int and n > 0 for n in sizes):
        raise ValueError(f"the shape {shape!r} is not one positive whole number per axis")
    lengths = dict(zip(roles, sizes, strict=True))
    return Acquisition(sizes, lengths.get("Z", 1), lengths.get("T", 1), lengths.get("C", 1))


def check_entry_sizes(
    path: str, recorded: Mapping[str, object], found: Acquisition, channel_ids: Sequence[str]
) -> None:
    """Refuse an entry whose recorded sizes are not the ones its shape and roles give (VC3).

    ``recorded`` holds :data:`DERIVED_KEYS` as written; ``channel_ids`` the image's recorded
    channels, one per channel its shape gives.

    Raises
    ------
    KeyError
        For a missing field: the manifest is incomplete.
    ValueError
        Naming the image and the first field that disagrees.
    """
    for key, value in found.fields().items():
        given = recorded[key]
        if type(given) is not type(value) or given != value:
            raise ValueError(
                f"the entry of {path!r} records {key} = {given!r}, but its shape and roles give "
                f"{value!r}"
            )
    if len(channel_ids) != found.c_count:
        raise ValueError(
            f"the entry of {path!r} has {found.c_count} channels by its shape and roles, but "
            f"{len(channel_ids)} channel IDs ({', '.join(channel_ids)})"
        )


# The calibration codec of version 7 (VC4) --------------------------------------------------


def size_reason(role: str, source: str | None, volume: bool) -> str | None:
    """Return the derived ``reason`` of one size: ``W_AXIS_UNCALIBRATED`` or None (VZ18, VZ24).

    For ``X`` and ``Y`` of any image and for ``Z`` of a volume, when nothing gives a length
    (``unknown``) or the user stated ``pixels``. Never for the ``Z`` of a plane image, nor ``T``.
    """
    concerned = role in ("X", "Y") or (role == "Z" and volume)
    return AXIS_UNCALIBRATED if concerned and source in (None, UNKNOWN, PIXELS) else None


def _check_size(item: Mapping, volume: bool, roles: Collection[str | None]) -> None:
    """Refuse one version 7 size that is not exactly one row of VC4's matrix."""
    if sorted(item) != sorted(SIZE_KEYS):
        raise ValueError(f"the pixel size {item!r} does not hold exactly {', '.join(SIZE_KEYS)}")
    role, value, unit, source = item["role"], item["value"], item["unit"], item["source"]
    if source not in (HEADER, STATED, PIXELS, UNKNOWN):
        raise ValueError(f"the pixel size {item!r} has an unknown source")
    if source != UNKNOWN and role not in roles:
        raise ValueError(f"the pixel size {item!r} is of an axis the image does not have")
    if role == "T" and source in (STATED, PIXELS):
        raise ValueError(f"the pixel size {item!r}: a time step is never stated")
    if source in (HEADER, STATED):
        family = TIME_NAMES if role == "T" else SPACE_UNITS
        if not positive_number(value) or unit not in family:
            raise ValueError(
                f"the pixel size {item!r} is not a positive, finite number with a "
                f"{'time' if role == 'T' else 'length'} unit"
            )
    elif value is not None or unit is not None:
        raise ValueError(
            f"the pixel size {item!r} has a value or a unit, but its source is {source}"
        )
    reason = size_reason(role, source, volume)
    if item["reason"] != reason:
        raise ValueError(f"the pixel size {item!r} must have the reason {reason!r}")


def manifest_sizes_to_data(
    sizes: Iterable[RecordedSize], volume: bool, roles: Collection[str | None]
) -> list[dict]:
    """Return an entry's sizes in the version 7 codec, refusing what the reader would refuse.

    The in-memory sizes keep the conversion record's form (a ``None`` source where nothing gives
    a size); the manifest writes ``unknown`` and the derived ``reason``.

    Parameters
    ----------
    sizes
        One size per role of :data:`.recorded_sizes.SIZE_ROLES`, in that order.
    volume
        Whether the image is a volume.
    roles
        The image's confirmed roles: an axis it does not have is ``unknown``.
    """
    data = [
        {
            **s.to_dict(),
            "source": s.source or UNKNOWN,
            "reason": size_reason(s.role, s.source, volume),
        }
        for s in sizes
    ]
    manifest_sizes_from_data(data, volume, roles)
    return data


def manifest_sizes_from_data(
    data: object, volume: bool, roles: Collection[str | None]
) -> tuple[RecordedSize, ...]:
    """Read an entry's version 7 sizes into the in-memory form (``unknown`` as a None source).

    Raises
    ------
    ValueError
        For anything but a list of one size per role in the order ``X``, ``Y``, ``Z``, ``T``,
        each exactly one row of VC4's matrix with its derived ``reason``.
    """
    items = data if isinstance(data, list) else [None]
    if [i.get("role") if isinstance(i, dict) else None for i in items] != list(SIZE_ROLES):
        raise ValueError(f"the pixel sizes {data!r} are not one size per role X, Y, Z, T")
    for item in items:
        _check_size(item, volume, roles)
    return tuple(
        RecordedSize(
            i["role"],
            None if i["value"] is None else float(i["value"]),
            i["unit"],
            None if i["source"] == UNKNOWN else i["source"],
        )
        for i in items
    )


def size_view(sizes: Iterable[RecordedSize], volume: bool) -> dict[str, RecordedSize]:
    """Return version 7 sizes by role as ``RunInputs.pixel_sizes`` gives them.

    ``unknown`` in place of None, with the ``reason``.
    """
    return {
        s.role: replace(s, source=s.source or UNKNOWN, reason=size_reason(s.role, s.source, volume))
        for s in sizes
    }


# What the run did with its images (VC1, VZ32) ------------------------------------------------


def artifacts_state(kinds: Iterable[str]) -> dict:
    """Return ``statistics_artifacts`` for the included images' kinds (VC1, VZ29)."""
    kinds = list(kinds)
    every = bool(kinds) and all(kind == VOLUME for kind in kinds)
    return dict(ARTIFACTS_NOT_COMPUTED if every else ARTIFACTS_COMPUTED)


def z_handling(kinds: Iterable[str], projection_method: str | None) -> str | dict | None:
    """Return the run's ``z_handling`` (VZ32).

    ``{"projected": method}`` for a run on projected copies, ``"kept"`` for a run holding
    volumes, None when there was no Z-stack to choose for.

    Raises
    ------
    ValueError
        For a volume in a run on projected copies: every projected copy is a plane image.
    """
    volumes = VOLUME in set(kinds)
    if projection_method is not None:
        if volumes:
            raise ValueError("the run is recorded as projected, but one of its images is a Z-stack")
        return {PROJECTED: projection_method}
    return KEPT if volumes else None


def check_run_record(
    files: Iterable[object],
    recorded: tuple[object, object],
    projection: Mapping | None,
    tables: tuple[object, object, object],
) -> None:
    """Refuse a run record that disagrees with the entries, the projection or the tables (VC3).

    Parameters
    ----------
    files
        The manifest's file entries (their ``image_kind``).
    recorded
        ``(statistics_artifacts, z_handling)`` as recorded.
    projection
        The manifest's ``projection``, or None.
    tables
        The two histogram table digests and ``image_qc``: all recorded when the statistics are
        ``computed``, all null when every image is a volume (no table is written, VC1).
    """
    kinds = [entry.image_kind for entry in files]
    expected = (artifacts_state(kinds), z_handling(kinds, (projection or {}).get("method")))
    for key, given, value in zip(
        ("statistics_artifacts", "z_handling"), recorded, expected, strict=True
    ):
        if given != value:
            raise ValueError(f"{key} is {given!r}, but the recorded images give {value!r}")
    if [table is None for table in tables] != [expected[0] != ARTIFACTS_COMPUTED] * 3:
        raise ValueError(
            f"statistics_artifacts is {expected[0]!r}, so both histogram table digests and "
            f"image_qc must be {'recorded' if expected[0] == ARTIFACTS_COMPUTED else 'null'}"
        )
