"""The user's consumer pick and the app's bundled manifests (Spec ADR 0009, *The choice*).

A :class:`ConsumerRequest` is what a route was given: the consumer ID to check (``consumer``,
the command line's ``--consumer ID``), or the explicit *No consumer check* (``no_consumer``,
``--no-consumer``), and the LabConstrictor app's bundled manifests (``consumer_manifests``,
``--consumer-manifest ID=PATH``). It is never a recorded input and never an ADR 0011 setting:
a run without a pick checks nothing, whatever an earlier run recorded.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePath

BundledManifests = Sequence[tuple[str, object]]
"""A LabConstrictor app's bundled consumer manifests: ``(ID, path)`` pairs, never a mapping."""


@dataclass(frozen=True)
class ConsumerRequest:
    """The user's pick and the app's bundled manifests.

    Attributes
    ----------
    consumer
        The consumer ID to check, matched exactly (case-sensitive); None: no consumer check.
    no_consumer
        The explicit *No consumer check*; exclusive with ``consumer``.
    manifests
        The LabConstrictor app's bundled manifests, ``(ID, path)`` pairs (a list of pairs; a
        mapping is refused, it cannot hold one ID twice).

    Raises
    ------
    ValueError
        For both a consumer and ``no_consumer``.
    TypeError
        For a consumer that is not text, or bundles that are not ``(ID, path)`` pairs.
    """

    consumer: str | None = None
    no_consumer: bool = False
    manifests: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if self.consumer is not None and type(self.consumer) is not str:
            raise TypeError(f"consumer is a consumer ID (text); got {self.consumer!r}")
        if self.no_consumer is not True and self.no_consumer is not False:
            raise TypeError("no_consumer is True or False")
        if self.consumer is not None and self.no_consumer:
            raise ValueError("Name a consumer or no consumer check, not both.")
        object.__setattr__(self, "manifests", tuple(bundle_declarations(self.manifests)))


def bundle_declarations(bundles: object) -> list[tuple[str, str]]:
    """Return bundle declarations as ``(ID, path text)`` pairs, or raise ``TypeError``.

    A mapping is refused: it cannot hold one ID twice (ADR 0009, review M2).
    """
    if isinstance(bundles, Mapping | str | bytes):
        raise TypeError(
            "consumer_manifests is a list of (ID, path) pairs, never a mapping: a mapping "
            "cannot hold one ID twice"
        )
    out = []
    for item in bundles:
        if not isinstance(item, tuple | list) or len(item) != 2 or type(item[0]) is not str:
            raise TypeError(f"a consumer manifest is declared as (ID, path); got {item!r}")
        path = item[1]
        out.append((item[0], path if isinstance(path, str) else str(PurePath(path))))
    return out


def request_from(
    consumer: str | None = None,
    consumer_manifests: BundledManifests = (),
    *,
    no_consumer: bool = False,
) -> ConsumerRequest | None:
    """Return the request a Python caller's keywords make; None for the default (nothing)."""
    if consumer is None and not no_consumer and not consumer_manifests:
        return None
    return ConsumerRequest(consumer, no_consumer, consumer_manifests)  # a mapping refused (M3)


__all__ = ["BundledManifests", "ConsumerRequest", "bundle_declarations", "request_from"]
