"""Verifying a consumer manifest's ``[snapshot]`` (Spec ADR 0009, *Derived rules*, O4).

A consumer whose rule depends on the plug-ins installed beside it (MorphoFeature's
``rgb_support``: true if any installed provider declares it) lists, in ``[snapshot]``, the
members it derived the rule from. Preprocessing **verifies** that list every time the consumer
is discovered; it never parses a member file and never recomputes the derived value:

1. the entry points of the snapshot's group are listed with the metadata reader only
   (:mod:`.consumer_metadata`), and duplicate declarations are refused **before** anything is
   compared (``E_CONSUMER_ENTRY_POINT``: twice in one distribution, or one name in two);
2. each member is located by the **member locator**: its value must be ``MODULE:ATTRIBUTE``
   (``E_CONSUMER_ENTRY_POINT``); the first component of ``MODULE`` is its top-level package
   ``P``, and ``P/<member_file>`` and ``P/__init__.py`` are protected files of the declaring
   distribution's inventory (:mod:`.consumer_inventory`; ``E_CONSUMER_SOURCE_UNSAFE``); the
   member file's bytes are hashed;
3. the installed members, keyed by their unique name, are compared both ways with the written
   ones on ``(name, distribution, version, value, file_sha256)``: any difference is
   ``E_CONSUMER_SNAPSHOT_STALE`` naming every added, removed and changed member.

A metadata entry not read as a distribution that declares the group is an unsupported source
(``E_CONSUMER_SOURCE_UNSAFE``). A verified snapshot yields its members, sorted by name, which
the record's ``snapshot_members_sha256`` and the check's fingerprint bind.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from .consumer_files import UnsafeFile
from .consumer_inventory import Inventories
from .consumer_manifest import MEMBER_VALUE
from .consumer_metadata import Declaration, Distribution, Scan

ENTRY_POINT = "E_CONSUMER_ENTRY_POINT"
SOURCE_UNSAFE = "E_CONSUMER_SOURCE_UNSAFE"
SNAPSHOT_STALE = "E_CONSUMER_SNAPSHOT_STALE"
IDENTITY = ("name", "distribution", "version", "value", "file_sha256")
"""A member's identity, in the order a ``[[snapshot.members]]`` table writes it."""


@dataclass(frozen=True)
class Verified:
    """A snapshot's verification: its members when verified (else None) and every reason."""

    members: tuple[dict[str, str], ...] | None
    reasons: tuple[str, ...] = ()


def verify(
    snapshot: Mapping[str, object],
    found: Scan,
    inventories: Inventories,
    ambiguous: Mapping[str, Sequence[Path]],
) -> Verified:
    """Verify a ``[snapshot]`` against the installed members of its group.

    Verified members only from a complete scan: with any unknown source the snapshot is not
    verified (``members`` None), the reasons known kept (ChatGPT fc M2).

    Parameters
    ----------
    snapshot
        The valid ``[snapshot]`` table.
    found
        The metadata reader's scan.
    inventories
        The read distributions' inventories.
    ambiguous
        The ``*.dist-info`` folders of each normalized distribution name found more than once.
    """
    group, member_file = snapshot["entry_point_group"], snapshot["member_file"]
    by_name: dict[str, list[tuple[Distribution, Declaration]]] = {}
    for distribution in found.distributions:
        for declared in distribution.declared(group):
            by_name.setdefault(declared.name, []).append((distribution, declared))
    reasons, installed, refused = [], {}, set()
    for name, declarations in sorted(by_name.items()):
        why = _duplicate(name, declarations)
        if why is None:
            distribution, declared = declarations[0]
            why, member = _located(distribution, declared, member_file, inventories, ambiguous)
            installed[name] = member
        if why is not None:
            reasons.append(why)
            refused.add(name)
            installed.pop(name, None)
    for entry in found.not_read:
        names = sorted({d.name for d in entry.declarations if d.group == group})
        if names:
            reasons.append(
                f"{SOURCE_UNSAFE}: unsupported metadata source {entry.path} declares the "
                f"members {', '.join(names)} of {group}"
            )
            refused.update(names)
    written = {member["name"]: dict(member) for member in snapshot["members"]}
    stale = _differences(written, installed, refused)
    if stale:
        reasons.append(f"{SNAPSHOT_STALE}: the [snapshot] of {group} is stale: {'; '.join(stale)}")
    # An incomplete search proves no snapshot: a source not read may hold a member (fc M2).
    reasons += [f"{SOURCE_UNSAFE}: members not all known: {why}" for why in found.unknown]
    if reasons:
        return Verified(None, tuple(reasons))
    return Verified(tuple(installed[name] for name in sorted(installed)))


def _duplicate(name: str, declarations: Sequence[tuple[Distribution, Declaration]]) -> str | None:
    """Return the refusal of a member name declared more than once, naming every declaration."""
    if len(declarations) < 2:
        return None
    where = "; ".join(
        f"{d.name} {d.version} ({d.path}/entry_points.txt line {declared.line})"
        for d, declared in declarations
    )
    if len({d.path for d, _ in declarations}) == 1:
        why = "is declared more than once in one distribution"
    else:
        why = "is a provider ID declared by more than one distribution"
    return f"{ENTRY_POINT}: member {name} {why}: {where}"


def _located(
    distribution: Distribution,
    declared: Declaration,
    member_file: str,
    inventories: Inventories,
    ambiguous: Mapping[str, Sequence[Path]],
) -> tuple[str | None, dict[str, str] | None]:
    """Locate one member without importing it; return its refusal or its identity."""
    name, value = declared.name, declared.value
    if not MEMBER_VALUE.fullmatch(value):
        return f"{ENTRY_POINT}: member {name}: {value!r} is not MODULE:ATTRIBUTE", None
    if distribution.problem:
        return f"{SOURCE_UNSAFE}: member {name}: {distribution.problem}", None
    places = ambiguous.get(distribution.name, ())
    if len(places) > 1:
        where = ", ".join(str(place) for place in places)
        why = f"ambiguous distribution {distribution.name}: {where}"
        return f"{SOURCE_UNSAFE}: member {name}: {why}", None
    package = value.partition(":")[0].split(".")[0]
    try:
        wanted = (f"{package}/{member_file}", f"{package}/__init__.py")
        data = inventories.read(distribution, wanted)
    except UnsafeFile as exc:
        return f"{SOURCE_UNSAFE}: member {name}: {exc}", None
    except OSError as exc:
        return f"{SOURCE_UNSAFE}: member {name}: {exc.filename}: {exc.strerror or exc}", None
    member = {
        "name": name,
        "distribution": distribution.name,
        "version": distribution.version,
        "value": value,
        "file_sha256": hashlib.sha256(data[0]).hexdigest(),
    }
    return None, member


def _differences(
    written: Mapping[str, Mapping[str, str]],
    installed: Mapping[str, Mapping[str, str]],
    refused: set[str],
) -> list[str]:
    """Return every added, removed and changed member, by name (refused names excluded)."""
    out = []
    for name in sorted((set(written) | set(installed)) - refused):
        if name not in written:
            member = installed[name]
            out.append(f"added {name} ({member['distribution']} {member['version']})")
        elif name not in installed:
            out.append(f"removed {name}")
        else:
            changed = [
                f"{key} {written[name][key]!r} written, {installed[name][key]!r} installed"
                for key in IDENTITY
                if written[name][key] != installed[name][key]
            ]
            if changed:
                out.append(f"changed {name}: {', '.join(changed)}")
    return out


__all__ = ["IDENTITY", "Verified", "verify"]
