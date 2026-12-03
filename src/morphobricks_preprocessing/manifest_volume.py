"""What a run manifest of version 7 records about planes and volumes (Spec ADR 0010, VC1-VC5).

An included image is a **volume** when its confirmed ``Z`` role has more than one slice;
otherwise it is a **plane image** (a one-slice ``Z`` is a plane, ADR 0002 AR3). From version 7
every file entry records, besides ``axes`` and ``roles``:

- ``shape`` (one positive integer per axis letter, the sizes the image was read with), and from
  it and the roles, never from statistics rows (VC2): ``z_count``, ``t_count``, ``c_count``
  (the sizes of the confirmed ``Z``, ``T`` and ``C`` roles, 1 for an absent role);
- ``image_kind`` (``"plane"`` or ``"volume"``) and ``plane_statistics`` (``"computed"`` or
  ``"not_computed_volume"``, VZ2, VZ26): histograms, normalization and QC metrics are not
  computed for a volume;
- ``plane_count`` (the physical XYC planes, ``t_count × z_count``) and ``statistics_rows``
  (the rows it has in the histogram table: ``t_count`` for a plane image, 0 for a volume);
- ``pixel_sizes`` in the version 7 codec (:func:`manifest_sizes_to_data`, VC4): ``source``
  ``unknown`` where nothing gives a size, and the derived ``reason`` ``W_AXIS_UNCALIBRATED`` for an
  uncalibrated ``X`` or ``Y`` (any image) or ``Z`` of a volume.

The top-level ``checks`` (:func:`compute_checks`, VC5) and ``statistics_artifacts``
(:func:`artifacts_state`, VC1) are derived from the entries; the writer and the reader check
every field against the others (VC3) and refuse, never repair. Pure: no I/O.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from .length_units import _MICROMETERS
from .recorded_sizes import HEADER, PIXELS, SIZE_ROLES, STATED, RecordedSize

PLANE = "plane"
VOLUME = "volume"
IMAGE_KINDS = (PLANE, VOLUME)
COMPUTED = "computed"
NOT_COMPUTED_VOLUME = "not_computed_volume"
PLANE_STATISTICS = (COMPUTED, NOT_COMPUTED_VOLUME)
UNKNOWN = "unknown"
"""The version 7 source of a size nothing gives (a ``null`` source is refused in version 7)."""
SOURCES_V7 = (HEADER, STATED, PIXELS, UNKNOWN)
AXIS_UNCALIBRATED = "W_AXIS_UNCALIBRATED"
MIXED = "W_MIXED_PLANES_AND_VOLUMES"
ALL_VOLUMES = "all_volumes"
ARTIFACTS_COMPUTED = {"state": COMPUTED}
ARTIFACTS_NOT_COMPUTED = {"state": "not_computed", "reason": ALL_VOLUMES}
SIZE_KEYS = ("role", "value", "unit", "source", "reason")
CHECK_KEYS = ("code", "axis", "counts", "images", "places")
IMAGE_KEYS = ("fov_key", "path", "z_count", "source")
PLACE_LEVELS = ("condition", "biological_repeat", "imaging_unit", "run")
TIME_UNITS = frozenset(
    {
        "attosecond", "centisecond", "day", "decisecond", "exasecond", "femtosecond",
        "gigasecond", "hectosecond", "hour", "kilosecond", "megasecond", "microsecond",
        "millisecond", "minute", "nanosecond", "petasecond", "picosecond", "second",
        "terasecond", "yoctosecond", "yottasecond", "zeptosecond", "zettasecond",
    }
)  # fmt: skip
"""The OME-NGFF time unit names a ``T`` size may have."""


@dataclass(frozen=True)
class Acquisition:
    """The acquisition sizes of one image under its confirmed roles (VC2)."""

    shape: tuple[int, ...]
    z_count: int
    t_count: int
    c_count: int

    @property
    def image_kind(self) -> str:
        """``"volume"`` when the confirmed ``Z`` has more than one slice, else ``"plane"``."""
        return VOLUME if self.z_count > 1 else PLANE

    @property
    def plane_statistics(self) -> str:
        """``"not_computed_volume"`` for a volume, ``"computed"`` for a plane image (VZ2)."""
        return NOT_COMPUTED_VOLUME if self.image_kind == VOLUME else COMPUTED

    @property
    def plane_count(self) -> int:
        """The physical XYC planes, ``t_count × z_count``."""
        return self.t_count * self.z_count

    @property
    def statistics_rows(self) -> int:
        """The image's rows in the histogram table: ``t_count``, or 0 for a volume."""
        return 0 if self.image_kind == VOLUME else self.t_count


def acquisition(shape: Sequence[int], roles: Sequence[str | None]) -> Acquisition:
    """Return the sizes of the confirmed ``Z``, ``T`` and ``C`` roles (1 when absent).

    Raises
    ------
    ValueError
        When ``shape`` is not one positive integer (never a boolean) per role.
    """
    sizes = tuple(shape)
    if len(sizes) != len(roles) or not all(_positive_int(n) for n in sizes):
        raise ValueError(f"the shape {list(sizes)!r} is not one positive integer per axis")
    lengths = dict(zip(roles, sizes, strict=True))
    return Acquisition(sizes, lengths.get("Z", 1), lengths.get("T", 1), lengths.get("C", 1))


def _positive_int(value: object) -> bool:
    """Return True for a positive ``int`` that is not a boolean."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def check_entry_sizes(path: str, recorded: Mapping[str, object], found: Acquisition) -> None:
    """Refuse an entry whose recorded sizes are not the ones its shape and roles give (VC3).

    ``recorded`` holds the entry's ``z_count``, ``t_count``, ``c_count``, ``image_kind``,
    ``plane_statistics``, ``plane_count`` and ``statistics_rows`` as written.

    Raises
    ------
    ValueError
        Naming the image and the first field that disagrees.
    """
    expected = {
        "z_count": found.z_count,
        "t_count": found.t_count,
        "c_count": found.c_count,
        "image_kind": found.image_kind,
        "plane_statistics": found.plane_statistics,
        "plane_count": found.plane_count,
        "statistics_rows": found.statistics_rows,
    }
    for key, value in expected.items():
        given = recorded.get(key)
        if isinstance(given, bool) or type(given) is not type(value) or given != value:
            raise ValueError(
                f"the entry of {path!r} records {key} = {given!r}, but its shape and roles give "
                f"{value!r}"
            )


# The calibration codec of version 7 (VC4) --------------------------------------------------


def size_reason(role: str, source: str | None, volume: bool) -> str | None:
    """Return the derived ``reason`` of one size: ``W_AXIS_UNCALIBRATED`` or None (VZ18, I3)."""
    uncalibrated = source in (None, UNKNOWN, PIXELS)
    if role in ("X", "Y") and uncalibrated:
        return AXIS_UNCALIBRATED
    if role == "Z" and volume and uncalibrated:
        return AXIS_UNCALIBRATED
    return None


def _check_size(item: Mapping, volume: bool) -> None:
    """Refuse one version 7 size that is not exactly one row of VC4's matrix."""
    if not isinstance(item, Mapping) or tuple(sorted(item)) != tuple(sorted(SIZE_KEYS)):
        raise ValueError(f"the pixel size {item!r} does not hold exactly {', '.join(SIZE_KEYS)}")
    role, value, unit, source = item["role"], item["value"], item["unit"], item["source"]
    if role not in SIZE_ROLES or source not in SOURCES_V7:
        raise ValueError(f"the pixel size {dict(item)!r} has an unknown role or source")
    if source in (HEADER, STATED):
        family = role != "T"
        if not _positive(value) or not _unit_of(unit, family):
            raise ValueError(
                f"the pixel size {dict(item)!r} needs a positive finite value and a supported "
                f"{'length' if family else 'time'} unit with the source {source}"
            )
        if source == STATED and role == "T":
            raise ValueError(f"the pixel size {dict(item)!r}: a time step is never stated")
    elif value is not None or unit is not None:
        raise ValueError(f"the pixel size {dict(item)!r} has a value or unit with {source}")
    elif source == PIXELS and role == "T":
        raise ValueError(f"the pixel size {dict(item)!r}: a time step is never pixels")
    if item["reason"] != size_reason(role, source, volume):
        raise ValueError(
            f"the pixel size {dict(item)!r} records the reason {item['reason']!r}; its source "
            f"gives {size_reason(role, source, volume)!r}"
        )


def _positive(value: object) -> bool:
    """Return True for a positive, finite JSON number (a boolean or text is not one)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    return math.isfinite(value) and value > 0


def _unit_of(unit: object, length: bool) -> bool:
    """Return True when ``unit`` is a supported length (``length``) or time unit."""
    return isinstance(unit, str) and (unit in _MICROMETERS if length else unit in TIME_UNITS)


def manifest_sizes_to_data(sizes: Iterable[RecordedSize], volume: bool) -> list[dict]:
    """Return an entry's sizes in the version 7 codec, one per role, refusing a contradiction.

    The in-memory sizes keep the conversion record's form (a ``None`` source where nothing gives
    a size, no reason); the run manifest writes ``unknown`` and the derived ``reason``.
    """
    data = [
        {
            "role": s.role,
            "value": s.value,
            "unit": s.unit,
            "source": UNKNOWN if s.source is None else s.source,
            "reason": size_reason(s.role, s.source, volume),
        }
        for s in sizes
    ]
    manifest_sizes_from_data(data, volume)  # the writer refuses what the reader would refuse
    return data


def manifest_sizes_from_data(data: object, volume: bool) -> tuple[RecordedSize, ...]:
    """Read an entry's version 7 sizes into the in-memory form (``unknown`` as a None source).

    Raises
    ------
    ValueError
        Not a list of one size per role in the order ``X``, ``Y``, ``Z``, ``T``, a size that is
        not exactly one row of VC4's matrix, or a ``reason`` other than the derived one.
    """
    roles = (
        [i.get("role") for i in data if isinstance(i, Mapping)] if isinstance(data, list) else []
    )
    if not isinstance(data, list) or roles != list(SIZE_ROLES) or len(roles) != len(data):
        raise ValueError(f"the pixel sizes {data!r} are not one size per role X, Y, Z, T")
    for item in data:
        _check_size(item, volume)
    return tuple(
        RecordedSize(
            i["role"],
            None if i["value"] is None else float(i["value"]),
            i["unit"],
            None if i["source"] == UNKNOWN else i["source"],
        )
        for i in data
    )


def size_view(sizes: Iterable[RecordedSize], volume: bool) -> dict[str, RecordedSize]:
    """Return the sizes as ``RunInputs.pixel_sizes`` gives them: ``unknown`` and the reason."""
    return {
        s.role: replace(
            s,
            source=UNKNOWN if s.source is None else s.source,
            reason=size_reason(s.role, s.source, volume),
        )
        for s in sizes
    }


# The statistics artifacts (VC1) -------------------------------------------------------------


def artifacts_state(kinds: Iterable[str]) -> dict:
    """Return ``statistics_artifacts`` for the included images' kinds (VC1, VZ29)."""
    kinds = list(kinds)
    if kinds and all(kind == VOLUME for kind in kinds):
        return dict(ARTIFACTS_NOT_COMPUTED)
    return dict(ARTIFACTS_COMPUTED)


def check_artifacts(value: object, kinds: Iterable[str]) -> dict:
    """Refuse a ``statistics_artifacts`` that is not the state the entries give (VC1)."""
    expected = artifacts_state(kinds)
    if value != expected or type(value) is not dict:
        raise ValueError(
            f"statistics_artifacts is {value!r}, but the image entries give {expected!r}"
        )
    return expected


# The run's checks (VC5) ---------------------------------------------------------------------


@dataclass(frozen=True)
class CheckedImage:
    """What :func:`compute_checks` reads of one included image.

    ``fov_key`` holds the source labels and the position ID; ``unit`` the canonical
    ``(condition ID, repeat group, technical repeat ID)`` of its imaging unit.
    """

    fov_key: tuple[str, str, str, str]
    path: str
    z_count: int
    sizes: tuple[RecordedSize, ...]
    unit: tuple[str, str, str]

    @property
    def volume(self) -> bool:
        """True for a volume."""
        return self.z_count > 1


def compute_checks(images: Iterable[CheckedImage]) -> list[dict]:
    """Return the run's ``checks``: derived from the entries, sorted by code then axis (VC5).

    One run-level ``W_AXIS_UNCALIBRATED`` when any entry carries the reason (owner answer of
    2 December 2026, VZ30): ``counts`` gives, per axis that has any, how many images lack it,
    ``images`` every such image once (its per-axis sources are its ``pixel_sizes``, which say
    ``unknown`` or ``pixels``). One ``W_MIXED_PLANES_AND_VOLUMES`` when the run holds both
    kinds (every image, the counts, and every condition, biological repeat and imaging unit
    holding both, then the run; VZ4, VZ8, VZ19: warned, never refused). Images sorted by FOV
    key then path.
    """
    ordered = sorted(images, key=lambda i: (i.fov_key, i.path))
    found = []
    lacking = {
        image.path: {
            s.role.lower() for s in image.sizes if size_reason(s.role, s.source, image.volume)
        }
        for image in ordered
    }
    counts = {
        axis: sum(1 for axes in lacking.values() if axis in axes)
        for axis in ("x", "y", "z")
        if any(axis in axes for axes in lacking.values())
    }
    if counts:
        found.append(
            {
                "code": AXIS_UNCALIBRATED,
                "axis": None,
                "counts": counts,
                "images": [_image(i, None) for i in ordered if lacking[i.path]],
                "places": [],
            }
        )
    volumes = sum(1 for i in ordered if i.volume)
    if 0 < volumes < len(ordered):
        found.append(
            {
                "code": MIXED,
                "axis": None,
                "counts": {"planes": len(ordered) - volumes, "volumes": volumes},
                "images": [_image(i, None) for i in ordered],
                "places": _mixed_places(ordered),
            }
        )
    return sorted(found, key=lambda c: (c["code"], c["axis"] is not None, c["axis"] or ""))


def _image(image: CheckedImage, source: str | None) -> dict:
    """Return one image of a ``checks`` object."""
    return {
        "fov_key": list(image.fov_key),
        "path": image.path,
        "z_count": image.z_count,
        "source": source,
    }


def _mixed_places(images: Sequence[CheckedImage]) -> list[dict]:
    """Return every condition, biological repeat and imaging unit holding both kinds, then run."""
    levels: dict[str, Callable[[CheckedImage], tuple[str, ...]]] = {
        "condition": lambda i: (i.unit[0],),
        "biological_repeat": lambda i: (i.unit[1],),
        "imaging_unit": lambda i: i.unit,
    }
    places = []
    for level, key in levels.items():
        kinds: dict[tuple[str, ...], set[bool]] = {}
        for image in images:
            kinds.setdefault(key(image), set()).add(image.volume)
        places.extend({"level": level, "key": list(k)} for k in sorted(kinds) if len(kinds[k]) == 2)
    return [*places, {"level": "run", "key": []}]


def check_checks_shape(value: object) -> list[dict]:
    """Refuse a ``checks`` value that is not a list of closed objects (VC5's shape, P68).

    Its content is compared with :func:`compute_checks` where the description is known
    (``RunInputs.open``); here each object is checked on its own.
    """
    if not isinstance(value, list):
        raise ValueError(f"checks must be a list, not {value!r}")
    for item in value:
        if not isinstance(item, dict) or sorted(item) != sorted(CHECK_KEYS):
            raise ValueError(f"the check {item!r} does not hold exactly {', '.join(CHECK_KEYS)}")
        if item["code"] not in (AXIS_UNCALIBRATED, MIXED) or not isinstance(item["images"], list):
            raise ValueError(f"the check {item!r} has an unknown code or no list of images")
        for image in item["images"]:
            if not isinstance(image, dict) or sorted(image) != sorted(IMAGE_KEYS):
                raise ValueError(f"the image {image!r} of a check is not {', '.join(IMAGE_KEYS)}")
        if not isinstance(item["places"], list) or any(
            not isinstance(p, dict)
            or sorted(p) != ["key", "level"]
            or p["level"] not in PLACE_LEVELS
            for p in item["places"]
        ):
            raise ValueError(f"the places of the check {item!r} are malformed")
    return value


# The run report's texts (VZ4, VZ12) ----------------------------------------------------------

MORPHOFEATURE_REFUSES = (
    "MorphoFeature refuses this run as it stands: split it into two experiments, or project the "
    "stacks"
)
"""The mixed-run warning's text (Spec ADR 0010 VZ4); the report's, not the manifest's."""


def mixed_texts(
    paths: Sequence[str], volumes: Mapping[str, int], places: Sequence[str] | None = None
) -> tuple[str, str]:
    """Return the mixed-run warning's message and fix (VZ4, VZ19; checking and informing).

    The counts of plane images and volumes, the volumes, every place holding both (the run's
    canonical places when given, else the image folders: condition, biological repeat, imaging
    unit, then the run), what it means downstream, and the fix. It never blocks.
    """
    if places is None:
        places = _folder_places(paths, volumes)
    shown = "; ".join(f"{p} ({n} Z planes)" for p, n in list(volumes.items())[:5])
    more = f"; and {len(volumes) - 5} more" if len(volumes) > 5 else ""
    message = (
        f"This run mixes {len(paths) - len(volumes)} plane image(s) and {len(volumes)} "
        f"volume(s) (Z-stacks): {shown}{more}. Places holding both: {', '.join(places)}. "
        "Preprocessing describes and publishes it (nothing is refused here), but tools that "
        "need one kind per run refuse it: "
        + MORPHOFEATURE_REFUSES
        + " (W_MIXED_PLANES_AND_VOLUMES)."
    )
    return message, "Split it into two experiments (planes, volumes), or project the stacks."


def _folder_places(paths: Sequence[str], volumes: Mapping[str, int]) -> list[str]:
    """Return the folders holding both kinds, by level, then the run (before the description)."""
    levels = {
        "condition": lambda p: p.split("/")[:1],
        "biological_repeat": lambda p: p.split("/")[:2],
        "imaging_unit": lambda p: p.split("/")[:-1],
    }
    places = []
    for level, key in levels.items():
        kinds: dict[str, set[bool]] = {}
        for path in paths:
            kinds.setdefault("/".join(key(path)), set()).add(path in volumes)
        places.extend(f"{level} {k}" for k in sorted(kinds) if len(kinds[k]) == 2)
    return [*places, "run"]


STATE_THE_STEP = "State the step in calibration.csv and run again."
"""The calibration warning's fix (Spec ADR 0010 VZ12)."""


def check_texts(check: Mapping) -> tuple[str, str]:
    """Return the run report's message and fix of one ``checks`` object."""
    if check["code"] == MIXED:
        images = check["images"]
        volumes = {i["path"]: i["z_count"] for i in images if i["z_count"] > 1}
        places = [f"{p['level']} {'/'.join(p['key'])}".rstrip() for p in check["places"]]
        return mixed_texts([i["path"] for i in images], volumes, places)
    lacking = ", ".join(f"{axis} in {n} image(s)" for axis, n in check["counts"].items())
    message = (
        f"Some steps have no length in a unit (unknown, or stated as pixels): {lacking}. Each "
        "image's pixel sizes record which, with W_AXIS_UNCALIBRATED. Nothing is guessed and "
        "nothing is blocked; a tool that needs a step refuses these images (W_AXIS_UNCALIBRATED)."
    )
    return message, STATE_THE_STEP


def uncalibrated_axes(
    sizes: Mapping[str, Iterable[RecordedSize]], volumes: Iterable[str]
) -> dict[str, list[tuple[str, str]]]:
    """Return, per axis ``x``, ``y``, ``z``, every image whose step carries the reason, with source.

    For the Axes step's calibration card, as soon as the roles are confirmed (Spec ADR 0010:
    the user meets an unknown step early; it blocks nothing). ``volumes`` are the images whose
    confirmed ``Z`` has more than one slice: a plane image's ``Z`` is never listed (I3).
    """
    volume = set(volumes)
    found: dict[str, list[tuple[str, str]]] = {}
    for path, recorded in sorted(sizes.items()):
        for s in recorded:
            if s.role in ("X", "Y", "Z") and size_reason(s.role, s.source, path in volume):
                found.setdefault(s.role.lower(), []).append((path, s.source or UNKNOWN))
    return {axis: found[axis] for axis in ("x", "y", "z") if axis in found}


# The keep/project choice (owner answer of 2 December 2026, VZ32) -----------------------------

KEPT = "kept"
PROJECTED = "projected"


def z_handling(kinds: Iterable[str], projection_method: str | None) -> str | dict | None:
    """Return the run's ``z_handling``: ``{"projected": method}``, ``"kept"`` or None.

    ``{"projected": method}`` for a run on projected copies; ``"kept"`` for a run holding
    volumes (which the run accepts only on the user's explicit choice); None when there was no
    Z-stack to choose for.
    """
    if projection_method is not None:
        return {PROJECTED: projection_method}
    return KEPT if any(kind == VOLUME for kind in kinds) else None


def check_z_handling(value: object, kinds: Iterable[str], projection_method: str | None) -> None:
    """Refuse a ``z_handling`` that is not the one the entries and the projection give."""
    expected = z_handling(kinds, projection_method)
    if value != expected or type(value) is not type(expected):
        raise ValueError(
            f"z_handling is {value!r}, but the entries and projection give {expected!r}"
        )


# The version 7 record of a manifest (VC1, VC5, VZ32) -----------------------------------------

V7_KEYS = ("checks", "statistics_artifacts", "z_handling")


def volume_record(data: Mapping, version: str, *, current: bool) -> dict:
    """Return ``checks``, ``statistics_artifacts`` and ``z_handling`` as read.

    Required in the current version, absent (None) before it; held by an older one: refused.
    """
    if not current:
        stray = [key for key in V7_KEYS if key in data]
        if stray:
            raise ValueError(
                f"the manifest says version {version} but holds {', '.join(stray)}, which only "
                "a version 7 manifest records"
            )
        return dict.fromkeys(V7_KEYS)
    found = {key: data[key] for key in V7_KEYS}
    found["checks"] = tuple(check_checks_shape(found["checks"]))
    return found


def volume_record_data(manifest: object) -> dict:
    """Return the version 7 keys a manifest writes.

    ``image_qc`` (null without a QC table, VC1), ``checks``, ``statistics_artifacts`` and
    ``z_handling``.
    """
    from .image_qc_record import KEY, recorded_image_qc

    return {
        KEY: recorded_image_qc(manifest.image_qc),
        "checks": [dict(check) for check in check_checks_shape(list(manifest.checks or ()))],
        "statistics_artifacts": dict(manifest.statistics_artifacts or {}),
        "z_handling": manifest.z_handling,
    }


def check_volume_record(manifest: object) -> None:
    """Refuse a version 7 record that disagrees with the entries, digests, QC or projection.

    ``statistics_artifacts`` must be the state the entries give: in ``computed`` both table
    digests and ``image_qc`` are recorded, in ``not_computed`` all three are null (VC1);
    ``z_handling`` must be the one the entries and the projection give (VZ32).
    """
    kinds = [f.image_kind for f in manifest.files]
    check_z_handling(manifest.z_handling, kinds, (manifest.projection or {}).get("method"))
    state = check_artifacts(manifest.statistics_artifacts, kinds)
    digests = (manifest.histogram_table_sha256, manifest.histogram_table_content_sha256)
    if state == ARTIFACTS_COMPUTED:
        wrong = None in digests or manifest.image_qc is None
    else:
        wrong = digests != (None, None) or manifest.image_qc is not None
    if wrong:
        raise ValueError(
            f"statistics_artifacts is {state!r}, but the histogram table digests or image_qc "
            "say otherwise: with every image a volume, no table is written and both digests "
            "and image_qc are null; otherwise all three are recorded"
        )
