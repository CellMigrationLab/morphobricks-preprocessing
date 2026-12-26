"""What a brick's entry returns (Spec ADR 0007 "The entry contract").

Moved from :mod:`.entry_record`, which returns it for a reused output and re-exports it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .entry_defaults import defaults_text


@dataclass(frozen=True)
class EntryResult:
    """What a brick's entry returns (ADR 0007 "The entry contract").

    Attributes
    ----------
    output
        The output folder.
    reused
        True when an equal output was reused: nothing computed, nothing written.
    record
        The output's record, read-only.
    """

    output: Path
    reused: bool
    record: Mapping[str, object]

    def __post_init__(self) -> None:
        object.__setattr__(self, "record", _frozen(self.record))

    def defaults_text(self) -> str:
        """Return the list of the defaults this run used, as ``check`` prints it (``""``: none)."""
        return defaults_text(self.record.get("settings", {}))


def _frozen(value: object) -> object:
    """Return ``value`` with every mapping read-only and every list a tuple."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: _frozen(v) for k, v in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_frozen(v) for v in value)
    return value
