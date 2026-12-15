"""The run manifest's ``consumer_check`` record and the candidate-state fingerprint.

Spec ADR 0009, *The record* and *What a check is bound to*. The record has exactly two forms,
read strictly (a closed field set per form, every field typed; anything else is refused, never
dropped):

- **checked**, exactly nine keys: ``consumer``, ``display_name``, ``schema_version`` (the
  integer 1), ``manifest_sha256``, ``sources``, ``dimensions`` (the checked file's
  ``[dimensions]`` copied exactly), ``snapshot_members_sha256`` (the SHA-256 of the canonical
  JSON of the verified ``[snapshot]`` members; null without ``[snapshot]``),
  ``state_sha256`` (the fingerprint checked) and ``outcome`` (always ``"passed"``: a refused
  check publishes nothing);
- **unchecked**, exactly ``{"consumer": null, "available": [...]}``: no consumer was named, and
  the available IDs are listed, sorted (owner answer O1).

The record is provenance only: no consumer reads it in v1 (owner answer O5), and it is never a
recorded input (a later run without a pick checks nothing, whatever this record holds).

The fingerprint ``state_sha256`` is the SHA-256 of the canonical JSON (sorted keys, no
whitespace, ASCII escapes) of the consumer, the manifest's SHA-256, its sources, the verified
snapshot members (sorted by name; null without ``[snapshot]``), every included image (FOV key,
path, header fingerprint, confirmed roles and sizes, confirmed image type, spatial
calibration), the excluded paths and ``calibration.csv``'s SHA-256: a check is valid for that
exact state only.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence

from .consumer_manifest import (
    BOOLEAN_RULES,
    CALIBRATION_AXES,
    DIMENSION_KEYS,
    VOLUME_VALUES,
    token_issues,
)
from .consumer_rules import ImageFacts

KEY = "consumer_check"
"""The run manifest's key (manifest version 7)."""
CHECKED_KEYS = (
    "consumer",
    "display_name",
    "schema_version",
    "manifest_sha256",
    "sources",
    "dimensions",
    "snapshot_members_sha256",
    "state_sha256",
    "outcome",
)
PASSED = "passed"
_SHA256 = re.compile(r"[0-9a-f]{64}")


def normalized_distribution(name: str) -> str:
    """Return a distribution name in normalized form: lower case, runs of ``-_.`` as ``-``."""
    out, dash = [], False
    for char in name.lower():
        if char in "-_.":
            dash = True
            continue
        if dash and out:
            out.append("-")
        dash = False
        out.append(char)
    return "".join(out)


class ConsumerRecordError(ValueError):
    """A ``consumer_check`` that is not one of the two exact forms."""


def canonical_sha256(value: object) -> str:
    """Return the SHA-256 of a value's canonical JSON (ADR 0004 EW11: sorted, compact, ASCII)."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def image_object(image: ImageFacts) -> dict[str, object]:
    """Return one included image's object of the fingerprint."""
    return {
        "fov": image.fov,
        "path": image.path,
        "header": dict(image.header),
        "roles": dict(image.roles),
        "image_type": image.image_type,
        "pixel_sizes": [dict(size) for size in image.pixel_sizes],
    }


def members_sha256(members: Sequence[Mapping[str, str]] | None) -> str | None:
    """Return ``snapshot_members_sha256``: the canonical JSON's SHA-256; None without members.

    ``members`` are the verified ``[snapshot]`` members, sorted by name, each ``{name,
    distribution, version, value, file_sha256}`` (ADR 0009, *The record*).
    """
    return None if members is None else canonical_sha256(_members(members))


def _members(members: Sequence[Mapping[str, str]] | None) -> list[dict[str, str]] | None:
    """Return the members as plain objects sorted by name, or None."""
    if members is None:
        return None
    return [dict(member) for member in sorted(members, key=lambda member: member["name"])]


def state_sha256(
    consumer: str,
    manifest_sha256: str,
    sources: Sequence[Mapping[str, str]],
    images: Iterable[ImageFacts],
    excluded: Iterable[str],
    calibration_csv_sha256: str | None,
    snapshot_members: Sequence[Mapping[str, str]] | None = None,
) -> str:
    """Return the candidate-state fingerprint a check is bound to.

    ``sources`` are the record's source objects in the record's order; ``snapshot_members``
    the verified ``[snapshot]`` members (sorted by name), null without ``[snapshot]``.
    """
    ordered = sorted(images, key=lambda image: (image.fov, image.path))
    return canonical_sha256(
        {
            "consumer": consumer,
            "manifest_sha256": manifest_sha256,
            "sources": [dict(source) for source in sources],
            "snapshot_members": _members(snapshot_members),
            "images": [image_object(image) for image in ordered],
            "excluded": sorted(excluded),
            "calibration_csv_sha256": calibration_csv_sha256,
        }
    )


def checked_record(
    consumer: str,
    display_name: str,
    manifest_sha256: str,
    sources: Sequence[Mapping[str, str]],
    dimensions: Mapping[str, object],
    state: str,
    snapshot_members: Sequence[Mapping[str, str]] | None = None,
) -> dict[str, object]:
    """Return the checked form of the record (the check passed for ``state``)."""
    record = {
        "consumer": consumer,
        "display_name": display_name,
        "schema_version": 1,
        "manifest_sha256": manifest_sha256,
        "sources": [dict(source) for source in sources],
        "dimensions": {k: _copied(dimensions[k]) for k in DIMENSION_KEYS if k in dimensions},
        "snapshot_members_sha256": members_sha256(snapshot_members),
        "state_sha256": state,
        "outcome": PASSED,
    }
    return recorded_consumer_check(record)


def unchecked_record(available: Iterable[str]) -> dict[str, object]:
    """Return the unchecked form: no consumer named, the available IDs sorted (O1)."""
    return recorded_consumer_check({"consumer": None, "available": sorted(available)})


def _copied(value: object) -> object:
    """Return a ``[dimensions]`` value as written (a list copied)."""
    return list(value) if isinstance(value, list | tuple) else value


def recorded_consumer_check(value: object) -> dict[str, object]:
    """Return a ``consumer_check`` read strictly, or raise :class:`ConsumerRecordError`.

    Exactly one of the two forms, with a closed field set and exact types.
    """
    if not isinstance(value, dict):
        raise ConsumerRecordError(f"consumer_check is not a JSON object: {value!r}")
    if value.get("consumer", "") is None:
        _unchecked(value)
        return {"consumer": None, "available": list(value["available"])}
    _checked(value)
    return {key: value[key] for key in CHECKED_KEYS}


def _unchecked(value: Mapping[str, object]) -> None:
    """Refuse an unchecked form that is not exactly ``{"consumer": null, "available": [...]}``."""
    if set(value) != {"consumer", "available"}:
        raise ConsumerRecordError(
            f"an unchecked consumer_check has exactly consumer and available; found {sorted(value)}"
        )
    available = value["available"]
    if not isinstance(available, list) or any(type(item) is not str for item in available):
        raise ConsumerRecordError("consumer_check.available is a list of consumer IDs")
    if any(token_issues(item, "available") for item in available):
        raise ConsumerRecordError("consumer_check.available lists an ID that is not a Token")
    if available != sorted(set(available)):
        raise ConsumerRecordError("consumer_check.available is unique and sorted")


def _checked(value: Mapping[str, object]) -> None:
    """Refuse a checked form that is not exactly the nine keys with their types."""
    if set(value) != set(CHECKED_KEYS):
        raise ConsumerRecordError(
            f"a checked consumer_check has exactly the keys {', '.join(CHECKED_KEYS)}; found "
            f"{', '.join(sorted(value))}"
        )
    consumer = value["consumer"]
    if type(consumer) is not str or token_issues(consumer, "consumer"):
        raise ConsumerRecordError(f"consumer_check.consumer is not a Token: {consumer!r}")
    name = value["display_name"]
    if type(name) is not str or not name.strip():
        raise ConsumerRecordError("consumer_check.display_name is text, not empty or only spaces")
    if type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise ConsumerRecordError("consumer_check.schema_version is the integer 1")
    for key in ("manifest_sha256", "state_sha256"):
        if not _is_sha(value[key]):
            raise ConsumerRecordError(f"consumer_check.{key} is a SHA-256 (64 lower-case hex)")
    members = value["snapshot_members_sha256"]
    if members is not None and not _is_sha(members):
        raise ConsumerRecordError("consumer_check.snapshot_members_sha256 is a SHA-256 or null")
    if value["outcome"] != PASSED:
        raise ConsumerRecordError('consumer_check.outcome is "passed": a refused check publishes')
    _sources(value["sources"])
    _dimensions(value["dimensions"])


def _is_sha(value: object) -> bool:
    """Return whether a value is exactly 64 lower-case hexadecimal digits."""
    return type(value) is str and bool(_SHA256.fullmatch(value))


def _sources(sources: object) -> None:
    """Refuse a source list that is empty, holds an unknown object, a duplicate or is unsorted."""
    if not isinstance(sources, list) or not sources:
        raise ConsumerRecordError("consumer_check.sources is a non-empty list")
    keys = []
    for source in sources:
        if not isinstance(source, dict):
            raise ConsumerRecordError(f"a consumer_check source is an object: {source!r}")
        if source.get("kind") == "package" and set(source) == {"kind", "distribution", "version"}:
            texts, key = (source["distribution"], source["version"]), (0, source["distribution"])
        elif source.get("kind") == "bundled" and set(source) == {"kind", "path"}:
            texts, key = (source["path"],), (1, source["path"])
        else:
            raise ConsumerRecordError(f"not a consumer_check source: {source!r}")
        if any(type(text) is not str or not text for text in texts):
            raise ConsumerRecordError(f"a consumer_check source holds empty text: {source!r}")
        if key[0] == 0 and texts[0] != normalized_distribution(texts[0]):
            raise ConsumerRecordError(
                f"a consumer_check package source names its normalized distribution: {source!r}"
            )
        keys.append((key, texts))
    if keys != sorted(set(keys)):
        raise ConsumerRecordError("consumer_check.sources are unique, package before bundled")


def _dimensions(dimensions: object) -> None:
    """Refuse a ``dimensions`` copy that is not a valid ``[dimensions]`` table."""
    if not isinstance(dimensions, dict):
        raise ConsumerRecordError("consumer_check.dimensions is an object")
    unknown = set(dimensions) - set(DIMENSION_KEYS)
    missing = set(DIMENSION_KEYS[:6]) - set(dimensions)
    if unknown or missing:
        raise ConsumerRecordError(
            f"consumer_check.dimensions: unknown {sorted(unknown)}, missing {sorted(missing)}"
        )
    if any(type(dimensions[key]) is not bool for key in BOOLEAN_RULES):
        raise ConsumerRecordError("consumer_check.dimensions: the four rules are booleans")
    if dimensions["volume_support"] not in VOLUME_VALUES:
        raise ConsumerRecordError("consumer_check.dimensions.volume_support is none/planes/volumes")
    axes = dimensions["requires_calibration"]
    if not isinstance(axes, list) or any(a not in CALIBRATION_AXES for a in axes):
        raise ConsumerRecordError("consumer_check.dimensions.requires_calibration lists x, y, z")
    if len(set(axes)) != len(axes):
        raise ConsumerRecordError("consumer_check.dimensions.requires_calibration has duplicates")
    for key in ("min_channels", "max_channels"):
        if key in dimensions and (type(dimensions[key]) is not int or dimensions[key] < 1):
            raise ConsumerRecordError(f"consumer_check.dimensions.{key} is an integer >= 1")
    if _contradiction(dimensions):
        raise ConsumerRecordError("consumer_check.dimensions holds a rule contradiction")


def _contradiction(dimensions: Mapping[str, object]) -> bool:
    """Return whether the rules are one of the two contradictions of ADR 0009."""
    low, high = dimensions.get("min_channels"), dimensions.get("max_channels")
    none_admitted = (low is not None and high is not None and low > high) or (
        dimensions["multichannel_support"] is False and low is not None and low > 1
    )
    withdrawn = dimensions["mixed_volume_support"] and dimensions["volume_support"] == "none"
    return (dimensions["rgb_support"] is False and none_admitted) or withdrawn


__all__ = [
    "KEY",
    "ConsumerRecordError",
    "canonical_sha256",
    "checked_record",
    "image_object",
    "members_sha256",
    "normalized_distribution",
    "recorded_consumer_check",
    "state_sha256",
    "unchecked_record",
]
