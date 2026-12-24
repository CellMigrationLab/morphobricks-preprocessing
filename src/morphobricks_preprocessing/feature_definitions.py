"""The hash of a feature's definition, one rule for every brick that records one.

What a definition holds, and the refusal when it no longer matches its record, are the brick's.
The rule cannot change: every recorded hash depends on it.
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
