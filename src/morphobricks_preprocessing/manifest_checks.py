"""The run's recorded warnings: the version 7 manifest's ``checks`` (Spec ADR 0010 VC5).

``checks`` is derived from the included images' entries and their canonical identities, so that
a warning of the run is part of its record and not only of its report:

- ``W_AXIS_UNCALIBRATED`` (VZ18, VZ30): one object for the run when any image has a space axis
  without a length (``x`` or ``y`` on any image, ``z`` on a volume): how many images lack each
  axis, and every such image once;
- ``W_MIXED_PLANES_AND_VOLUMES`` (VZ4, VZ8, VZ19): one object when the run holds plane images
  and volumes: the counts, every image, and every condition, biological repeat and imaging unit
  holding both, then the run.

Neither blocks anything. The writer computes the list; the reader computes it again and refuses
any difference (:func:`.run_inputs_semantic.check_recorded_checks`). Pure: no I/O.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from .manifest_volume import AXIS_UNCALIBRATED, size_reason
from .recorded_sizes import RecordedSize
from .validation import agree, plural

MIXED = "W_MIXED_PLANES_AND_VOLUMES"
CODES = (AXIS_UNCALIBRATED, MIXED)
CHECK_KEYS = ("code", "axis", "counts", "images", "places")
IMAGE_KEYS = ("fov_key", "path", "z_count", "source")
PLACE_KEYS = ("level", "key")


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

    @property
    def uncalibrated(self) -> tuple[str, ...]:
        """The axes (``x``, ``y``, ``z``) whose size carries ``W_AXIS_UNCALIBRATED``."""
        return tuple(
            s.role.lower() for s in self.sizes if size_reason(s.role, s.source, self.volume)
        )


def compute_checks(images: Iterable[CheckedImage]) -> list[dict]:
    """Return the run's ``checks``, sorted by code, their images by FOV key then path."""
    ordered = sorted(images, key=lambda i: (i.fov_key, i.path))
    lacking = [image for image in ordered if image.uncalibrated]
    volumes = sum(image.volume for image in ordered)
    found = []
    if lacking:
        counts = {a: sum(a in i.uncalibrated for i in lacking) for a in ("x", "y", "z")}
        counts = {axis: n for axis, n in counts.items() if n}
        found.append(_check(AXIS_UNCALIBRATED, counts, lacking, []))
    if 0 < volumes < len(ordered):
        counts = {"planes": len(ordered) - volumes, "volumes": volumes}
        found.append(_check(MIXED, counts, ordered, _mixed_places(ordered)))
    return found


def _check(
    code: str, counts: dict[str, int], images: Sequence[CheckedImage], places: list[dict]
) -> dict:
    """Return one object of ``checks``; ``axis`` and each ``source`` are null (VZ30)."""
    listed = [
        {"fov_key": list(i.fov_key), "path": i.path, "z_count": i.z_count, "source": None}
        for i in images
    ]
    return {"code": code, "axis": None, "counts": counts, "images": listed, "places": places}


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
        places += [{"level": level, "key": list(k)} for k in sorted(kinds) if len(kinds[k]) == 2]
    return [*places, {"level": "run", "key": []}]


def uncalibrated_text(check: dict) -> tuple[str, str]:
    """Return the message and the fix of a ``W_AXIS_UNCALIBRATED`` object, for the run report.

    It says nothing of how the run ended: a run stopped by a later check reports it too.
    """
    images, counts = check["images"], {a.upper(): n for a, n in check["counts"].items()}
    axes = " and ".join(", ".join(counts).rsplit(", ", 1))
    if set(counts.values()) != {len(images)}:  # some images lack one axis only
        axes = f"at least one of {axes}"
    each = ", ".join(f"{axis}: {plural(n, 'image')}" for axis, n in counts.items())
    return (
        f"{plural(len(images), 'image')} {agree(images, 'has', 'have')} no pixel size in a length "
        f"unit such as micrometres along {axes} ({each}). Intensities are not affected, but "
        "lengths and areas in these images can only be given in pixels.",
        "If you know the size, state it on the notebook's pixel size card, with the calibrate "
        "command or in calibration.csv, then run preprocessing again. If pixels are enough, "
        "there is nothing to do.",
    )


def mixed_text(check: dict) -> tuple[str, str]:
    """Return the message and the fix of a ``W_MIXED_PLANES_AND_VOLUMES`` object (VZ31)."""
    counts = check["counts"]
    places = [
        f"{place['level'].replace('_', ' ')} {' / '.join(place['key'])}"
        for place in check["places"]
        if place["key"]
    ]
    where = f" Both kinds are in the same {'; '.join(places)}." if places else ""
    return (
        f"The run holds both {plural(counts['volumes'], 'volume')} (Z-stacks) and "
        f"{plural(counts['planes'], 'plane image')}.{where} Volumes have no histograms or QC "
        "metrics. Tools that need one kind per run, such as MorphoFeature, refuse this run as "
        "it stands.",
        "Split it into two experiments, or project the stacks (convert --project). If your next "
        "tool takes both kinds, there is nothing to do.",
    )


def recorded_checks(value: object) -> tuple[dict, ...]:
    """Return a recorded ``checks`` list, its closed shape checked (P68).

    Its content is compared with :func:`compute_checks` where the description is known
    (``RunInputs.open``); here each object is checked on its own.

    Raises
    ------
    ValueError
        For anything but a list of objects with exactly the keys of VC5, or an unknown code.
    """
    if not isinstance(value, list | tuple):
        raise ValueError(f"checks must be a list, not {value!r}")
    for item in value:
        _closed(item, CHECK_KEYS, "check")
        if item["code"] not in CODES:
            raise ValueError(f"the check {item!r} has an unknown code")
        for name, keys in (("images", IMAGE_KEYS), ("places", PLACE_KEYS)):
            if not isinstance(item[name], list):
                raise ValueError(f"the check {item!r} has no list of {name}")
            for part in item[name]:
                _closed(part, keys, f"entry of a check's {name}")
    return tuple(value)


def _closed(value: object, keys: Sequence[str], what: str) -> None:
    """Refuse anything but an object with exactly ``keys``."""
    if not isinstance(value, dict) or sorted(value) != sorted(keys):
        raise ValueError(f"the {what} {value!r} does not hold exactly {', '.join(keys)}")
