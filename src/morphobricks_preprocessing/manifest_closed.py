"""A version 8 or 7 run manifest is closed: nothing unknown, nothing missing (Spec ADR 0010 VC15).

A published manifest version names one field set and is never extended, so a key this version
does not write is refused instead of ignored, at every level. The rule is the writer's own: the
manifest read is written again in memory, and the first difference is the refusal
(:func:`closed_problem`). What the writer takes from the installed software instead of the run
(``library_version``, the keys of :data:`LIBRARY_KEYS`) is never compared: a run stays readable
after an update. A key written only when it applies (``masks``, ``projection``, ...) is
then known when it is there and absent otherwise, never null. The entries the reader keeps as
they are written (``masks``, the description's ``masks`` and ``records``) have their keys here.
Versions 6 and 5 are read as written (:mod:`.manifest_versions`). Pure: no I/O.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import fields
from itertools import chain
from types import NoneType

import morphobricks_normalization
from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings, RangeCheck

from .description_rules import REPRESENTATIONS
from .image_qc import QC_VERSION, qc_settings
from .inventory import INVENTORY_KEY
from .manifest_versions import CONTENT_KEY, MANIFEST_VERSION, RERUN
from .records_file import check_records, encode_record

_OWN_RANGE_KEYS = ("relative_path", "plane_id", "channel")
"""The keys of a ``narrow_histogram_ranges`` entry that preprocessing adds itself."""
LIBRARY_KEYS = {
    "histogram": ("library_version", "histogram_range", "robust_quantiles", "min_central_bins"),
    "intensity_checks": (
        "library_version",
        "outlier_limit",
        "saturation_limit",
        "min_images",
        "repeat_fold_limit",
    ),
    "narrow_histogram_ranges": (
        *_OWN_RANGE_KEYS,
        "histogram_range",
        "central_percentiles",
        "central_bins",
        "robust_quantiles",
        "robust_limits",
        "outside_robust_count",
        "robust_central_bins",
        "min_central_bins",
    ),
}
"""The keys version 7 has in the entries morphobricks-normalization writes: never the installed
version's, so a run stays readable when that package gains a setting."""
ROLES = frozenset("TZYX")
MASKS = {"folder": (str, NoneType), "types": list, "files": list}
"""The keys of ``masks``, each with its type or the values it can have."""
MASK_FILE = {
    **dict.fromkeys(("image", "type", "path", "axes", "roles"), str),
    "source": frozenset({"folder", "ome-zarr"}),
    "axes_from": frozenset({"header", "stated"}),
    **dict.fromkeys(("size", "mtime_ns"), int),
    "shape": list,
}
"""The same for each of its ``files``; an OME-Zarr label image also has its inventory's."""
STATUS = frozenset({"checked", "not yet checked"})
MASK_STATE = {
    "source_type": str,
    "representation": frozenset(REPRESENTATIONS),
    "status": STATUS,
    **dict.fromkeys(("images_with_masks", "images"), int),
    "files": list,
}
"""The same for each mask of ``experiment_description.masks``; its files have a ``status`` too."""
NEWER = (
    "The run was made by a newer version of preprocessing, or the file was changed. Update "
    f"morphobricks-preprocessing to read this run as it is. Otherwise: {RERUN}"
)
"""The fix of a key this version does not know."""


def normalization_misfit() -> str | None:
    """Say why the installed normalization's manifest keys are not version 7's, or None.

    It names each key added or gone. A run made with such a package would be refused when it is
    opened, and leaving an added key out would hide a setting that shaped its numbers.
    """
    installed = {
        "histogram": HistogramSettings().to_dict(),
        "intensity_checks": IntensityCheckSettings().to_dict(),
        "narrow_histogram_ranges": [*_OWN_RANGE_KEYS, *(f.name for f in fields(RangeCheck))],
    }
    found = []
    for entry, known in LIBRARY_KEYS.items():
        found += [f"{entry}.{key} is new" for key in sorted(set(installed[entry]) - set(known))]
        found += [f"{entry}.{key} is gone" for key in sorted(set(known) - set(installed[entry]))]
    if not found:
        return None
    return (
        f"The installed morphobricks-normalization {morphobricks_normalization.__version__} does "
        f"not fit this version of preprocessing ({', '.join(found)})."
    )


def recorded_small_copies(value: object) -> None:
    """Refuse a ``small_copies`` other than null, the only value this version writes and knows."""
    if value is not None:
        raise ValueError("its small_copies is not null, the only value this version knows")


def closed_problem(recorded: Mapping, written: Mapping) -> str | None:
    """Return why a version 8 or 7 manifest is not closed, with the fix, or None when it is.

    Parameters
    ----------
    recorded
        The manifest's JSON data, as read.
    written
        The same manifest as the writer writes it.
    """
    wanted = _as_run(recorded, written)
    found = next(chain(_differences(recorded, wanted, ""), _kept(recorded)), None)
    if found is None:
        return None
    where, what, fix = found
    return f"The run manifest {what.format(where)}. {fix}"


def _as_run(recorded: Mapping, written: Mapping) -> dict:
    """Return ``written`` with what comes from the installed normalization as the run has it."""
    settings = written["settings"]
    run_settings = recorded["settings"]
    name = "histogram"
    histogram = _library(run_settings[name], settings[name], LIBRARY_KEYS[name])
    checks, ranges = "intensity_checks", "narrow_histogram_ranges"
    limits = written[checks]
    return {
        **written,
        "settings": {**settings, name: histogram},
        checks: limits and _library(recorded[checks], limits, LIBRARY_KEYS[checks]),
        ranges: [
            {key: entry[key] for key in LIBRARY_KEYS[ranges] if key in entry}
            for entry in written[ranges]
        ],
    }


def _library(recorded: Mapping, written: Mapping, keys: tuple[str, ...]) -> dict:
    """Return one entry of normalization's with version 7's keys and the run's own version."""
    found = {key: written[key] for key in keys if key in written}
    version = recorded.get("library_version")
    if type(version) is str and version:
        found["library_version"] = version
    return found


def _unknown(where: str) -> tuple[str, str, str]:
    return where, "holds {}, which this version of preprocessing does not know", NEWER


def _missing(where: str) -> tuple[str, str, str]:
    return where, "has no {}, which every manifest of its version records", RERUN


def _keys(found: Mapping, known: frozenset[str], where: str) -> Iterator[tuple[str, str, str]]:
    """Yield each unknown key of one object, then each missing one."""
    yield from (_unknown(_at(where, key)) for key in sorted(set(found) - known))
    yield from (_missing(_at(where, key)) for key in sorted(known - set(found)))


def _at(where: str, key: str) -> str:
    return f"{where}.{key}" if where else key


_PLAIN = (str, int, bool, type(None))
"""The types whose equal values are the same JSON text (not floats: ``0.0`` and ``-0.0``)."""


def _differences(found: object, known: object, where: str) -> Iterator[tuple[str, str, str]]:
    """Yield each place where the data read is not what the writer writes for it."""
    if isinstance(found, dict) and isinstance(known, dict):
        yield from _keys(found, frozenset(known), where)
        for key in (key for key in found if key in known):
            yield from _differences(found[key], known[key], _at(where, key))
    elif isinstance(found, list) and isinstance(known, list) and len(found) == len(known):
        for index, (one, other) in enumerate(zip(found, known, strict=True)):
            yield from _differences(one, other, f"{where}[{index}]")
    elif type(found) is type(known) and type(found) in _PLAIN and found == known:
        return  # the same JSON text, without writing it: most values of a large manifest
    elif _text(found) != _text(known):  # as JSON text: 1, 1.0 and true are three values
        yield where, f"records {{}} = {_shown(found)}, where {_shown(known)} belongs", RERUN


def _text(value: object) -> str:
    return json.dumps(value, sort_keys=True)


def _shown(value: object) -> str:
    """Return a value as short JSON text for a message, its braces kept as text."""
    text = json.dumps(value, ensure_ascii=False)
    short = text if len(text) <= 80 else f"{text[:80]}..."
    return short.replace("{", "{{").replace("}", "}}")


def _kept(data: Mapping) -> Iterator[tuple[str, str, str]]:
    """Yield what is wrong in the entries the reader keeps as they are written."""
    qc = data["image_qc"]
    if qc is not None and qc["qc_version"] == QC_VERSION:  # another version has its own settings
        yield from _differences(qc["settings"], qc_settings(), "image_qc.settings")
    masks = data.get("masks")
    if masks is not None:
        yield from _shape(masks, MASKS, "masks")
        if any(type(name) is not str for name in masks["types"]):
            yield "masks.types", _wrong(masks["types"], "not a list of names"), RERUN
        # Version 8 (#609): each mask's content SHA-256, exactly when the run verified content.
        hashed = data["settings"]["verify_content"] and data["manifest_version"] == MANIFEST_VERSION
        keys = {**MASK_FILE, CONTENT_KEY: str} if hashed else MASK_FILE
        yield from _mask_files(masks["files"], keys, "masks.files")
    described = data["experiment_description"]
    for name, state in sorted(described["masks"].items()):
        where = f"experiment_description.masks.{name}"
        yield from _shape(state, MASK_STATE, where)
        yield from _mask_files(state["files"], {**MASK_FILE, "status": STATUS}, f"{where}.files")
    for index, record in enumerate(described["records"]):
        if check_records(encode_record(record))[1]:
            where = f"experiment_description.records[{index}]"
            yield where, "holds {}, which is not a record of a description's changes", NEWER


def _mask_files(files: list, keys: Mapping, where: str) -> Iterator[tuple[str, str, str]]:
    """Yield what is wrong in each recorded mask file: its keys, its values, then its axes."""
    for index, entry in enumerate(files):
        one = f"{where}[{index}]"
        label = isinstance(entry, dict) and INVENTORY_KEY in entry
        yield from _shape(entry, {**keys, INVENTORY_KEY: str} if label else keys, one)
        shape, roles = entry["shape"], entry["roles"]
        if where == "masks.files" and not (entry["axes"] and roles):
            continue  # recorded without axes: RunInputs.open has its own refusal and advice
        if any(type(length) is not int or length < 1 for length in shape):
            yield f"{one}.shape", _wrong(shape, "not a list of whole numbers"), RERUN
        if not {"Y", "X"} <= set(roles) <= ROLES or len(set(roles)) != len(roles):
            yield f"{one}.roles", _wrong(roles, "not the roles of a mask's axes"), RERUN
        if not len(shape) == len(roles) == len(entry["axes"]):
            yield f"{one}.shape", _wrong(shape, "not one length for each axis"), RERUN


def _shape(found: object, keys: Mapping, where: str) -> Iterator[tuple[str, str, str]]:
    """Yield each unknown or missing key of one object, then each value of another type."""
    if not isinstance(found, dict):
        yield where, _wrong(found, "not an object"), RERUN
        return
    yield from _keys(found, frozenset(keys), where)
    for key, kind in keys.items():
        value = found[key]
        if isinstance(kind, frozenset):
            if type(value) is not str or value not in kind:
                why = f"not one of {', '.join(sorted(kind))}"
                yield _at(where, key), _wrong(value, why), RERUN
        elif type(value) not in (kind if isinstance(kind, tuple) else (kind,)):
            yield _at(where, key), _wrong(value, "of another type"), RERUN


def _wrong(value: object, why: str) -> str:
    return f"records {{}} = {_shown(value)}, which is {why}"
