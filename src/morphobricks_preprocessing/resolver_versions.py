"""Which resolver contract versions a consumer accepts: a range within one major (R1).

Owner decision R1 (21 December 2026): a consumer of ``RunInputs.resolve_request`` accepts any
resolver contract version at or above its minimum **within the same major**. The major bumps
only for a breaking change, the minor for a compatible one, so a compatible resolver change no
longer breaks every brick at once (each held ``SUPPORTED_RESOLVER_VERSIONS = frozenset({5})``).
The package exports this module as the namespace ``morphobricks_preprocessing.resolver_versions``.

A version is written ``"MAJOR.MINOR"`` or ``(major, minor)``. A bare integer is a major with
minor 0: the integer :data:`.RESOLVER_VERSION` 5 (and ``provenance.resolver_version``, which
records the major) reads as 5.0, so code comparing them with ``{5}`` keeps working across minor
bumps. The installed version is :data:`.RESOLVER_CONTRACT_VERSION`.

A consumer checks it once, before it resolves a request, with :func:`resolver_supported`.
"""

from __future__ import annotations

import re

from .run_inputs_request import RESOLVER_CONTRACT_VERSION, RESOLVER_VERSION

__all__ = [
    "RESOLVER_CONTRACT_VERSION",
    "RESOLVER_VERSION",
    "resolver_supported",
    "resolver_version",
    "resolver_version_text",
]

ResolverVersion = str | int | tuple[int, int]
"""A resolver contract version as written: ``"5.1"``, ``(5, 1)`` or a major alone, ``5``."""

_TEXT = re.compile(r"(0|[1-9][0-9]*)(?:\.(0|[1-9][0-9]*))?")


def resolver_version(version: ResolverVersion) -> tuple[int, int]:
    """Return a resolver contract version as ``(major, minor)``; a bare major has minor 0.

    Parameters
    ----------
    version
        ``"5.1"``, ``"5"``, ``(5, 1)`` or the integer ``5`` (read as 5.0).

    Raises
    ------
    ValueError
        For anything else: a float (``5.10`` and ``5.1`` cannot be told apart), a boolean, a
        negative number, text with a sign, spaces, leading zeros or more than two parts.
    """
    if type(version) is int and version >= 0:
        return version, 0
    if isinstance(version, tuple) and len(version) == 2:
        if all(type(part) is int and part >= 0 for part in version):
            return version[0], version[1]
    if isinstance(version, str):
        found = _TEXT.fullmatch(version)
        if found:
            return int(found.group(1)), int(found.group(2) or 0)
    raise ValueError(
        f"{version!r} is not a resolver contract version: write it as 'MAJOR.MINOR' (for "
        "example '5.0'), as (major, minor), or as the integer major."
    )


def resolver_version_text(version: ResolverVersion) -> str:
    """Return a resolver contract version as ``"MAJOR.MINOR"`` (``5`` gives ``"5.0"``)."""
    major, minor = resolver_version(version)
    return f"{major}.{minor}"


def resolver_supported(
    minimum: ResolverVersion, found: ResolverVersion = RESOLVER_CONTRACT_VERSION
) -> bool:
    """Return True when ``found`` is ``minimum`` or a later minor of the same major (R1).

    Parameters
    ----------
    minimum
        The oldest resolver contract version the consumer accepts.
    found
        The resolver's version; by default the installed one (:data:`.RESOLVER_CONTRACT_VERSION`).

    Raises
    ------
    ValueError
        If either is not a version (:func:`resolver_version`).
    """
    wanted, have = resolver_version(minimum), resolver_version(found)
    return have[0] == wanted[0] and have[1] >= wanted[1]
