"""Verifying a consumer manifest's ``[snapshot]`` (Spec ADR 0009, *Derived rules*, O4).

A consumer whose rule depends on the plug-ins installed beside it (MorphoFeature's
``rgb_support``: true if any installed provider declares it) lists, in ``[snapshot]``, the
members it derived the rule from. Preprocessing **verifies** that list every time the consumer
is discovered; it never parses a member file and never recomputes the derived value:

1. the entry points of the snapshot's group are listed (:mod:`.consumer_metadata`), and duplicate
   declarations are refused **before** anything is compared (``E_CONSUMER_ENTRY_POINT``: twice
   in one distribution, or one name in two);
2. each member's value must be ``MODULE:ATTRIBUTE`` (``E_CONSUMER_ENTRY_POINT``); the first
   component of ``MODULE`` is its top-level package ``P``, and ``P/<member_file>`` is read when
   the distribution's ``RECORD`` vouches for it (``E_CONSUMER_SOURCE_UNSAFE``) and hashed;
3. the installed members, keyed by their unique name, are compared both ways with the written
   ones on ``(name, distribution, version, value, file_sha256)``: any difference is
   ``E_CONSUMER_SNAPSHOT_STALE`` naming every added, removed and changed member.

A verified snapshot yields its members, sorted by name, which
the record's ``snapshot_members_sha256`` and the check's fingerprint bind.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib.metadata import EntryPoint

from .consumer_manifest import MEMBER_VALUE
from .consumer_metadata import Installed, Scan, UnsafeFile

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


def verify(snapshot: Mapping[str, object], found: Scan) -> Verified:
    """Verify a ``[snapshot]`` against the installed members of its group.

    Verified members only from a complete scan: with any unknown source the snapshot is not
    verified (``members`` None), the reasons known kept (ChatGPT fc M2).

    Parameters
    ----------
    snapshot
        The valid ``[snapshot]`` table.
    found
        The installed distributions.
    """
    group, member_file = snapshot["entry_point_group"], snapshot["member_file"]
    by_name: dict[str, list[tuple[Installed, EntryPoint]]] = {}
    for distribution in found.distributions:
        for declared in distribution.declared(group):
            by_name.setdefault(declared.name, []).append((distribution, declared))
    reasons, installed, refused = [], {}, set()
    for name, declarations in sorted(by_name.items()):
        why = _duplicate(name, declarations)
        if why is None:
            distribution, declared = declarations[0]
            why, member = _located(found, distribution, declared, member_file)
            installed[name] = member
        if why is not None:
            reasons.append(why)
            refused.add(name)
            installed.pop(name, None)
    written = {member["name"]: dict(member) for member in snapshot["members"]}
    stale = _differences(written, installed, refused)
    if stale:
        reasons.append(f"{SNAPSHOT_STALE}: the [snapshot] of {group} is stale: {'; '.join(stale)}")
    # An incomplete search proves no snapshot: a source not read may hold a member (fc M2).
    reasons += [f"{SOURCE_UNSAFE}: members not all known: {why}" for why in found.unknown]
    if reasons:
        return Verified(None, tuple(reasons))
    return Verified(tuple(installed[name] for name in sorted(installed)))


def _duplicate(name: str, declarations: Sequence[tuple[Installed, EntryPoint]]) -> str | None:
    """Return the refusal of a member name declared more than once, naming every declaration."""
    if len(declarations) < 2:
        return None
    where = "; ".join(d.text for d, _ in declarations)
    if len({id(d) for d, _ in declarations}) == 1:
        why = "is declared more than once in one distribution"
    else:
        why = "is a provider ID declared by more than one distribution"
    return f"{ENTRY_POINT}: member {name} {why}: {where}"


def _located(
    found: Scan, distribution: Installed, declared: EntryPoint, member_file: str
) -> tuple[str | None, dict[str, str] | None]:
    """Locate one member without importing it; return its refusal or its identity."""
    name, value = declared.name, declared.value
    if not MEMBER_VALUE.fullmatch(value):
        return f"{ENTRY_POINT}: member {name}: {value!r} is not MODULE:ATTRIBUTE", None
    if distribution.problem:
        return f"{SOURCE_UNSAFE}: member {name}: {distribution.problem}", None
    package = value.partition(":")[0].split(".")[0]
    try:
        data = found.read(distribution, package, member_file)
    except UnsafeFile as exc:
        return f"{SOURCE_UNSAFE}: member {name}: {exc}", None
    except OSError as exc:
        return f"{SOURCE_UNSAFE}: member {name}: {exc.filename}: {exc.strerror or exc}", None
    member = {
        "name": name,
        "distribution": distribution.name,
        "version": distribution.version,
        "value": value,
        "file_sha256": hashlib.sha256(data).hexdigest(),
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
