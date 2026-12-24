"""The hash of a feature's definition, one rule for every brick that records one.

A brick records a version and a SHA-256 for each feature and refuses to write a manifest when the
definition no longer matches its record. What a definition holds, and the refusal, are the
brick's; how it is hashed is here (owner decision of 24 December 2026: shared functions live in
the Spec, preprocessing or normalization). The rule cannot change: every recorded hash depends on
it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from enum import Enum


def definition_sha256(content: Mapping[str, object]) -> str:
    """Return the SHA-256 of ``content`` as canonical JSON.

    Sorted keys, compact, UTF-8 without escapes; a tuple is written as a list and an enum member
    as its value.

    Parameters
    ----------
    content
        The fields that decide what the feature's columns hold, by name.

    Raises
    ------
    TypeError
        For a value JSON cannot hold.
    """
    text = json.dumps(
        content, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=_enum_value
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _enum_value(value: object) -> object:
    """Return an enum member's value; refuse anything else JSON cannot hold."""
    if isinstance(value, Enum):
        return value.value
    raise TypeError(f"a definition cannot hold a {type(value).__name__}")
