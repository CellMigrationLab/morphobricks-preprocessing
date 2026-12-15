"""A version 7 run manifest is closed: nothing unknown, nothing missing (Spec ADR 0010 VC15).

A published manifest version names one field set and is never extended, so a key this version
does not write is refused instead of ignored, at every level. The rule is the writer's own: the
manifest read is written again in memory, and the first difference is the refusal
(:func:`closed_problem`). A key written only when it applies (``masks``, ``projection``, ...) is
then known when it is there and absent otherwise, never null. The entries the reader keeps as
they are written (``masks``, the description's ``masks`` and ``records``) have their keys here.
Versions 6 and 5 are read as written (:mod:`.manifest_versions`). Pure: no I/O.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from types import NoneType

from .inventory import INVENTORY_KEY
from .manifest_versions import RERUN
from .records_file import check_records, encode_record

MASKS = {"folder": (str, NoneType), "types": list, "files": list}
"""The keys of ``masks`` with the type of each value."""
MASK_FILE = {
    **dict.fromkeys(("image", "type", "path", "source", "axes", "roles", "axes_from"), str),
    **dict.fromkeys(("size", "mtime_ns"), int),
    "shape": list,
}
"""The keys of each of its ``files``; an OME-Zarr label image also has its inventory's."""
MASK_STATE = {
    **dict.fromkeys(("source_type", "representation", "status"), str),
    **dict.fromkeys(("images_with_masks", "images"), int),
    "files": list,
}
"""The keys of each mask of ``experiment_description.masks``; its files also have ``status``."""
NEWER = (
    "The run was made by a newer version of preprocessing, or the file was changed. Update "
    f"morphobricks-preprocessing to read this run as it is. Otherwise: {RERUN}"
)
"""The fix of a key this version does not know."""


def recorded_small_copies(value: object) -> None:
    """Refuse a ``small_copies`` other than null, the only value this version writes and knows."""
    if value is not None:
        raise ValueError("its small_copies is not null, the only value this version knows")


def closed_problem(recorded: Mapping, written: Mapping) -> str | None:
    """Return why a version 7 manifest is not closed, with the fix, or None when it is.

    Parameters
    ----------
    recorded
        The manifest's JSON data, as read.
    written
        The same manifest as the writer writes it.
    """
    found = next(_differences(recorded, written, ""), None) or next(_kept(recorded), None)
    if found is None:
        return None
    where, what, fix = found
    return f"The run manifest {what.format(where)}. {fix}"


def _unknown(where: str) -> tuple[str, str, str]:
    return where, "holds {}, which this version of preprocessing does not know", NEWER


def _missing(where: str) -> tuple[str, str, str]:
    return where, "has no {}, which every version 7 manifest records", RERUN


def _keys(found: Mapping, known: frozenset[str], where: str) -> Iterator[tuple[str, str, str]]:
    """Yield each unknown key of one object, then each missing one."""
    yield from (_unknown(_at(where, key)) for key in sorted(set(found) - known))
    yield from (_missing(_at(where, key)) for key in sorted(known - set(found)))


def _at(where: str, key: str) -> str:
    return f"{where}.{key}" if where else key


def _differences(found: object, known: object, where: str) -> Iterator[tuple[str, str, str]]:
    """Yield each place where the data read is not what the writer writes for it."""
    if isinstance(found, dict) and isinstance(known, dict):
        yield from _keys(found, frozenset(known), where)
        for key in (key for key in found if key in known):
            yield from _differences(found[key], known[key], _at(where, key))
    elif isinstance(found, list) and isinstance(known, list) and len(found) == len(known):
        for index, (one, other) in enumerate(zip(found, known, strict=True)):
            yield from _differences(one, other, f"{where}[{index}]")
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
    masks = data.get("masks")
    if masks is not None:
        yield from _shape(masks, MASKS, "masks")
        yield from _mask_files(masks["files"], MASK_FILE, "masks.files")
    described = data["experiment_description"]
    for name, state in sorted(described["masks"].items()):
        where = f"experiment_description.masks.{name}"
        yield from _shape(state, MASK_STATE, where)
        yield from _mask_files(state["files"], {**MASK_FILE, "status": str}, f"{where}.files")
    for index, record in enumerate(described["records"]):
        if check_records(encode_record(record))[1]:
            where = f"experiment_description.records[{index}]"
            yield where, "holds {}, which is not a record of a description's changes", NEWER


def _mask_files(files: list, keys: Mapping, where: str) -> Iterator[tuple[str, str, str]]:
    for index, entry in enumerate(files):
        optional = {INVENTORY_KEY: str} if INVENTORY_KEY in entry else {}
        yield from _shape(entry, {**keys, **optional}, f"{where}[{index}]")


def _shape(found: object, keys: Mapping, where: str) -> Iterator[tuple[str, str, str]]:
    """Yield each unknown or missing key of one object, then each value of another type."""
    if not isinstance(found, dict):
        yield where, f"records {{}} = {_shown(found)}, which is not an object", RERUN
        return
    yield from _keys(found, frozenset(keys), where)
    for key, kind in keys.items():
        if type(found[key]) not in (kind if isinstance(kind, tuple) else (kind,)):
            yield _at(where, key), f"records {{}} = {_shown(found[key])}, of another type", RERUN
