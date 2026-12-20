"""The consumer manifest ``morphobricks_consumer.toml``: bytes in, phases and errors out.

Spec ADR 0009 (accepted 3 December 2026), *The file*. A consumer (the next app: MorphoFeature,
OpticalFlow3D, ...) declares in this small TOML file which image dimensions it admits, so that
preprocessing refuses a mismatch early, naming the consumer. A manifest only **narrows**: it adds
refusals, never lifts one, and never replaces the consumer's own runtime refusal.

The file is validated in the phases of experiment-v1 section 6, stopping after the first phase
that reports an error and reporting every error of that phase, each with its table path and the
offending value (AQ13):

1. *Decode*: ``E_FILE_ENCODING``, ``E_TOML_SYNTAX``, ``E_DUPLICATE_KEY`` (the description
   reader's own decoder, :func:`.description_read.decode`).
2. *Header*: ``E_SCHEMA_ID``, ``E_SCHEMA_VERSION_MISSING``, ``E_SCHEMA_VERSION_UNSUPPORTED``,
   ``E_TYPE``.
3. *Structure*: ``E_UNKNOWN_FIELD``, ``E_MISSING_FIELD``, ``E_TYPE``, ``E_TEXT_EMPTY``,
   ``E_ENUM``, ``E_VALUE_RANGE``, for every table, ``[snapshot]`` and its members included.
   Types are exact: a boolean is never an integer and an integer never a boolean.
4. *Identity*: the ``consumer`` ID is a Token (``E_ID_TEXT``, ``E_ID_SYNTAX``) in NFC
   (``E_ID_NOT_NFC``, never normalized).
5. *Semantics*: ``E_DUPLICATE_VALUE``, then ``E_CONSUMER_RULE_CONTRADICTION``.

These are the file rules only. Whether preprocessing can apply a valid file now (its
``[snapshot]``) is decided at discovery (:mod:`.consumer_discovery`), not here.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .description_read import decode
from .description_rules import TOKEN, label_refused

FILENAME = "morphobricks_consumer.toml"
"""The file a consumer package ships beside its ``__init__.py`` (ADR 0009, CM1)."""
SCHEMA_ID = "morphobricks-consumer"
SCHEMA_VERSION = 1
MAX_BYTES = 1024 * 1024
"""The largest consumer manifest read (ADR 0009, *Safe file reading*: 1 MiB)."""

VOLUME_VALUES = ("none", "planes", "volumes")
CALIBRATION_AXES = ("x", "y", "z")
BOOLEAN_RULES = ("multichannel_support", "rgb_support", "time_support", "mixed_volume_support")
DIMENSION_KEYS = (
    "multichannel_support",
    "rgb_support",
    "time_support",
    "volume_support",
    "mixed_volume_support",
    "requires_calibration",
    "min_channels",
    "max_channels",
)
"""The closed field set of ``[dimensions]``, in the ADR's order; the last two are optional."""
TOP_KEYS = ("schema", "schema_version", "consumer", "display_name", "dimensions", "snapshot")
SNAPSHOT_KEYS = ("entry_point_group", "member_file", "derives", "members")
MEMBER_KEYS = ("name", "distribution", "version", "value", "file_sha256")
DERIVABLE = ("rgb_support",)
"""The rules a ``[snapshot]`` may derive in v1."""

_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
_GROUP = re.compile(rf"{_IDENT}(?:\.{_IDENT})*")
MEMBER_VALUE = re.compile(rf"{_IDENT}(?:\.{_IDENT})*:{_IDENT}(?:\.{_IDENT})*")
"""A snapshot member's value: ``MODULE:ATTRIBUTE``, each one or more identifiers joined by ``.``."""
_MEMBER_FILE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]{0,254}")
_MEMBER_NAME = re.compile(r"[A-Za-z0-9_.\-]+")
_DISTRIBUTION = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_SHA256 = re.compile(r"[0-9a-f]{64}")

CONTRADICTION = "E_CONSUMER_RULE_CONTRADICTION"
UNSUPPORTED = "E_SCHEMA_VERSION_UNSUPPORTED"


@dataclass(frozen=True)
class ConsumerIssue:
    """One file error: its code, table path and the offending value (None when absent)."""

    code: str
    path: str
    value: object = None

    def text(self) -> str:
        """Return the error as one line: code, path and value."""
        shown = "" if self.value is None else f" = {self.value!r}"
        return f"{self.code} at {self.path}{shown}"


@dataclass(frozen=True)
class ConsumerManifest:
    """A valid consumer manifest, as read (never normalized).

    ``dimensions`` holds the ``[dimensions]`` table exactly: the four booleans,
    ``volume_support``, ``requires_calibration`` (as written) and ``min_channels`` and
    ``max_channels`` only when the file declares them. ``snapshot`` is the ``[snapshot]`` table
    or None.
    """

    consumer: str
    display_name: str
    dimensions: Mapping[str, object]
    snapshot: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "dimensions", MappingProxyType(dict(self.dimensions)))


@dataclass(frozen=True)
class ManifestReading:
    """The outcome of reading one consumer manifest's bytes.

    ``phase`` is the phase that reported ``errors`` (1 to 5), or 5 for a valid file;
    ``sha256`` is the SHA-256 of the exact bytes read; ``manifest`` is None unless the file is
    valid.
    """

    sha256: str
    phase: int
    errors: tuple[ConsumerIssue, ...]
    manifest: ConsumerManifest | None = None

    @property
    def ok(self) -> bool:
        """True when the file has no error."""
        return not self.errors


def read_manifest_bytes(data: bytes) -> ManifestReading:
    """Validate a consumer manifest's exact bytes in the five phases of ADR 0009.

    Parameters
    ----------
    data
        The file's bytes, read once (never decoded text, so a byte-order mark reaches phase 1).

    Returns
    -------
    ManifestReading
        Every error of the first phase that found any; ``manifest`` set for a valid file.
    """
    sha = hashlib.sha256(data).hexdigest()
    doc, decoded = decode(data)
    if doc is None:
        errors = tuple(ConsumerIssue(str(i.code), i.path, i.value) for i in decoded.items)
        return ManifestReading(sha, 1, errors)
    for phase, check in ((2, _header), (3, _structure), (4, _identity), (5, _semantics)):
        errors = tuple(check(doc))
        if errors:
            return ManifestReading(sha, phase, errors)
    dimensions = {k: doc["dimensions"][k] for k in DIMENSION_KEYS if k in doc["dimensions"]}
    manifest = ConsumerManifest(
        doc["consumer"], doc["display_name"], dimensions, doc.get("snapshot")
    )
    return ManifestReading(sha, 5, (), manifest)


def _header(doc: Mapping[str, object]) -> list[ConsumerIssue]:
    """Phase 2: ``schema`` and ``schema_version``, exact types, version 1 only.

    A boolean ``schema_version`` is ``E_TYPE``, never version 1; a missing or unsupported
    version stops the validation.
    """
    rules = (
        ("schema", str, SCHEMA_ID, "E_SCHEMA_ID", "E_SCHEMA_ID"),
        (
            "schema_version",
            int,
            SCHEMA_VERSION,
            "E_SCHEMA_VERSION_MISSING",
            "E_SCHEMA_VERSION_UNSUPPORTED",
        ),
    )
    out = []
    for key, kind, expected, absent, other in rules:
        value = doc.get(key)
        code = absent if key not in doc else "E_TYPE" if type(value) is not kind else other
        if key not in doc or value != expected or type(value) is not kind:
            out.append(ConsumerIssue(code, key, value))
    return out


def _closed(
    table: Mapping[str, object], path: str, keys: tuple[str, ...], required: tuple[str, ...]
) -> list[ConsumerIssue]:
    """Return the unknown and missing fields of one closed table."""
    prefix = f"{path}." if path else ""
    out = [ConsumerIssue("E_UNKNOWN_FIELD", prefix + k) for k in table if k not in keys]
    out += [ConsumerIssue("E_MISSING_FIELD", prefix + k) for k in required if k not in table]
    return out


def _text(value: object, path: str, *, empty: bool = False) -> list[ConsumerIssue]:
    """Return ``E_TYPE`` for a value that is not text (``E_TEXT_EMPTY`` for ``""`` if refused)."""
    if type(value) is not str:
        return [ConsumerIssue("E_TYPE", path, value)]
    if not empty and value == "":
        return [ConsumerIssue("E_TEXT_EMPTY", path, value)]
    return []


def _structure(doc: Mapping[str, object]) -> list[ConsumerIssue]:
    """Phase 3: closed field sets, exact types, enumerations and ranges, every table."""
    required = ("schema", "schema_version", "consumer", "display_name", "dimensions")
    out = _closed(doc, "", TOP_KEYS, required)
    if "consumer" in doc:
        out += _text(doc["consumer"], "consumer", empty=True)  # "" is the Token rule's
    if "display_name" in doc:
        # Only spaces is empty, as the checked record refuses it (one predicate; fc M3).
        shown = doc["display_name"]
        blank = type(shown) is str and shown != "" and not shown.strip()
        out += [ConsumerIssue("E_TEXT_EMPTY", "display_name", shown)] if blank else []
        out += _text(shown, "display_name")
    if "dimensions" in doc:
        out += _dimensions(doc["dimensions"])
    if "snapshot" in doc:
        out += _snapshot(doc["snapshot"])
    return out


def _dimensions(table: object) -> list[ConsumerIssue]:
    """Return the structure errors of ``[dimensions]``."""
    if not isinstance(table, dict):
        return [ConsumerIssue("E_TYPE", "dimensions", table)]
    out = _closed(table, "dimensions", DIMENSION_KEYS, DIMENSION_KEYS[:6])
    for key in BOOLEAN_RULES:
        if key in table and type(table[key]) is not bool:
            out.append(ConsumerIssue("E_TYPE", f"dimensions.{key}", table[key]))
    volume = table.get("volume_support")
    if "volume_support" in table and type(volume) is not str:
        out.append(ConsumerIssue("E_TYPE", "dimensions.volume_support", volume))
    elif "volume_support" in table and volume not in VOLUME_VALUES:
        out.append(ConsumerIssue("E_ENUM", "dimensions.volume_support", volume))
    if "requires_calibration" in table:
        out += _axes(table["requires_calibration"])
    for key in ("min_channels", "max_channels"):
        value = table.get(key)
        if key in table and type(value) is not int:
            out.append(ConsumerIssue("E_TYPE", f"dimensions.{key}", value))
        elif key in table and value < 1:
            out.append(ConsumerIssue("E_VALUE_RANGE", f"dimensions.{key}", value))
    return out


def _axes(value: object) -> list[ConsumerIssue]:
    """Return the structure errors of ``requires_calibration`` (may be empty)."""
    return _enumerated(value, "dimensions.requires_calibration", CALIBRATION_AXES, "E_ENUM")


def _enumerated(
    value: object, path: str, allowed: tuple[str, ...], outside: str
) -> list[ConsumerIssue]:
    """Return ``E_TYPE`` for a non-list or non-text element, ``outside`` for another text."""
    if not isinstance(value, list):
        return [ConsumerIssue("E_TYPE", path, value)]
    found = [(i, item) for i, item in enumerate(value) if item not in allowed]
    return [
        ConsumerIssue("E_TYPE" if type(item) is not str else outside, f"{path}[{i}]", item)
        for i, item in found
    ]


def _snapshot(table: object) -> list[ConsumerIssue]:
    """Return the structure errors of ``[snapshot]`` and its member tables."""
    if not isinstance(table, dict):
        return [ConsumerIssue("E_TYPE", "snapshot", table)]
    out = _closed(table, "snapshot", SNAPSHOT_KEYS, SNAPSHOT_KEYS)
    out += _grammar(table, "snapshot", "entry_point_group", _GROUP)
    out += _grammar(table, "snapshot", "member_file", _MEMBER_FILE)
    member_file = table.get("member_file")
    if type(member_file) is str and member_file.endswith("."):
        out.append(ConsumerIssue("E_VALUE_RANGE", "snapshot.member_file", member_file))
    if "derives" in table:
        out += _derives(table["derives"])
    if "members" in table:
        members = table["members"]
        if not isinstance(members, list):
            return [*out, ConsumerIssue("E_TYPE", "snapshot.members", members)]
        for index, member in enumerate(members):
            out += _member(member, f"snapshot.members[{index}]")
    return out


def _grammar(
    table: Mapping[str, object], path: str, key: str, grammar: re.Pattern[str]
) -> list[ConsumerIssue]:
    """Return ``E_TYPE`` or ``E_VALUE_RANGE`` for a text field outside its grammar."""
    if key not in table:
        return []
    value = table[key]
    if type(value) is not str:
        return [ConsumerIssue("E_TYPE", f"{path}.{key}", value)]
    if not grammar.fullmatch(value):
        return [ConsumerIssue("E_VALUE_RANGE", f"{path}.{key}", value)]
    return []


def _derives(value: object) -> list[ConsumerIssue]:
    """Return the structure errors of ``snapshot.derives`` (non-empty, v1 values only)."""
    if value == []:
        return [ConsumerIssue("E_VALUE_RANGE", "snapshot.derives", value)]
    return _enumerated(value, "snapshot.derives", DERIVABLE, "E_VALUE_RANGE")


def _member(member: object, path: str) -> list[ConsumerIssue]:
    """Return the structure errors of one ``[[snapshot.members]]`` table."""
    if not isinstance(member, dict):
        return [ConsumerIssue("E_TYPE", path, member)]
    out = _closed(member, path, MEMBER_KEYS, MEMBER_KEYS)
    out += _grammar(member, path, "name", _MEMBER_NAME)
    out += _grammar(member, path, "distribution", _DISTRIBUTION)
    if "version" in member:
        out += _text(member["version"], f"{path}.version")
    out += _grammar(member, path, "value", MEMBER_VALUE)
    out += _grammar(member, path, "file_sha256", _SHA256)
    return out


def token_issues(value: str, path: str) -> list[ConsumerIssue]:
    """Return the Token rule's errors of an ID (experiment-v1 sections 3.2 and 3.3).

    Both independent rules (the Label rule, ``E_ID_TEXT``, and the regular expression,
    ``E_ID_SYNTAX``) and NFC (``E_ID_NOT_NFC``); nothing is trimmed or normalized.
    """
    out = []
    if label_refused(value):
        out.append(ConsumerIssue("E_ID_TEXT", path, value))
    if not TOKEN.fullmatch(value):
        out.append(ConsumerIssue("E_ID_SYNTAX", path, value))
    if unicodedata.normalize("NFC", value) != value:
        out.append(ConsumerIssue("E_ID_NOT_NFC", path, value))
    return out


def _identity(doc: Mapping[str, object]) -> list[ConsumerIssue]:
    """Phase 4: the ``consumer`` ID follows the Token rule set."""
    return token_issues(doc["consumer"], "consumer")


def _semantics(doc: Mapping[str, object]) -> list[ConsumerIssue]:
    """Phase 5: duplicate values, then the two contradictions of ``[dimensions]``."""
    dims = doc["dimensions"]
    out = _duplicates(dims["requires_calibration"], "dimensions.requires_calibration")
    snapshot = doc.get("snapshot")
    if snapshot is not None:
        out += _duplicates(snapshot["derives"], "snapshot.derives")
        names = [member["name"] for member in snapshot["members"]]
        out += _duplicates(names, "snapshot.members.name")
    low, high = dims.get("min_channels"), dims.get("max_channels")
    no_channel_image = (low is not None and high is not None and low > high) or (
        dims["multichannel_support"] is False and low is not None and low > 1
    )
    if dims["rgb_support"] is False and no_channel_image:  # admits no image of any type
        out.append(ConsumerIssue(CONTRADICTION, "dimensions", "admits no image"))
    if dims["mixed_volume_support"] is True and dims["volume_support"] == "none":
        out.append(
            ConsumerIssue(CONTRADICTION, "dimensions.mixed_volume_support", "volume_support none")
        )
    return out


def _duplicates(values: list, path: str) -> list[ConsumerIssue]:
    """Return ``E_DUPLICATE_VALUE`` once for each value listed more than once."""
    seen, out = set(), []
    for value in values:
        if value in seen and value not in {issue.value for issue in out}:
            out.append(ConsumerIssue("E_DUPLICATE_VALUE", path, value))
        seen.add(value)
    return out


__all__ = [
    "FILENAME",
    "MEMBER_VALUE",
    "SCHEMA_ID",
    "ConsumerIssue",
    "ConsumerManifest",
    "ManifestReading",
    "read_manifest_bytes",
    "token_issues",
]
