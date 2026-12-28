"""The channel list beside the names in the image headers: is it the same order.

A channel ID is the user's, so a list whose IDs differ from the header names is accepted. When the
headers name the **listed channels at other places**, the list is probably in the wrong order, and
every value of these channels would be another channel's. :func:`header_order_issues` says so, as a
warning (the user may know better than the header). ``describe``, ``check``, ``run`` and the
notebook's *Check and save* all call it, and :func:`agreement` is their one sentence on what the
headers say. Only headers are used; nothing is reordered.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Iterator, Sequence
from difflib import get_close_matches

from .description import Description
from .description_identity import nfc
from .discovery import DiscoveryResult
from .metadata import TiffMetadata
from .physical_check import declared_units, discovered_units
from .rgb_override import RGB
from .shell_words import quote_word
from .validation import ValidationIssue, agree, plural, warning

CHANNEL_ORDER_DIFFERS = "channel_order_differs_from_header"
CHANNEL_NOT_IN_HEADER = "channel_name_not_in_header"
_CORRECT = (
    "before the description is published, describe again with it; after that, correct the "
    "channels in the notebook, or describe into a new output folder."
)

Named = tuple[tuple[str, ...], tuple[str | None, ...]]
"""The channel IDs of an image's unit and the names in its header, both in stored order."""


_SIGN = re.compile(r"\+|-(?!\w)")
"""A sign that is part of a marker's name (``CD4+``, ``CD4-``), not a separator (``Alexa-488``)."""


def _key(name: str | None) -> str:
    """Return a name without case, spaces and punctuation, to compare an ID with a header name.

    The sign of a marker stays, however a header writes the minus: ``CD4-`` is not ``CD4``.
    """
    text = nfc(name or "").casefold().replace("\u2212", "-").replace("\u2013", "-")
    signs = {found.start() for found in _SIGN.finditer(text)}
    return "".join(c for i, c in enumerate(text) if c.isalnum() or i in signs)


def order_in_header(channels: Sequence[str], names: Sequence[str | None]) -> list[str] | None:
    """Return the listed channels in the header's order, when that is another order.

    None when no header name is that of a channel listed at another place. A place whose header
    name is no listed channel holds ``"?"``.
    """
    listed = {_key(channel): channel for channel in channels}
    if len(listed) < len(channels):  # IDs that differ only in punctuation: no loose comparison
        listed = {channel: channel for channel in channels}
        found = [listed.get(name, "?") for name in names]
    else:
        found = [listed.get(_key(name), "?") for name in names]
    moved = any(there not in ("?", here) for here, there in zip(channels, found, strict=False))
    return found if moved else None


def _named_images(
    description: Description,
    discovery: DiscoveryResult,
    metadata: Iterable[TiffMetadata],
    excluded: Collection[str],
) -> Iterator[tuple[str, Named]]:
    """Yield each image to analyse with its unit's channels and its header's names (not RGB)."""
    metas = {m.relative_path: m for m in metadata if m.readable}
    declared = declared_units(description)
    for key, paths in sorted(discovered_units(discovery, excluded).items(), key=repr):
        if key not in declared or declared[key][1].image_type == RGB:
            continue
        for path in paths:
            if path in metas:
                names = tuple(metas[path].raw_channel_names)
                yield path, (tuple(declared[key][1].channels), names)


def header_order_issues(
    description: Description,
    discovery: DiscoveryResult,
    metadata: Iterable[TiffMetadata],
    excluded: Collection[str] = (),
) -> list[ValidationIssue]:
    """Warn when the headers name the listed channels in another order.

    Parameters
    ----------
    description
        The description, published or about to be.
    discovery, metadata
        The folder walk and the image headers.
    excluded
        The images left out.

    Returns
    -------
    list of ValidationIssue
        One warning ``channel_order_differs_from_header`` per channel list and header order, with
        its images; it proposes the header's order when the names are the same set, and never
        when the header gives two channels the same name.
    """
    groups: dict[Named, list[str]] = {}
    for path, named in _named_images(description, discovery, metadata, excluded):
        if order_in_header(*named) is not None:
            groups.setdefault(named, []).append(path)
    return [_issue(named, paths) for named, paths in groups.items()]


_GENERIC = re.compile(r"(channel|ch|c)?[\s:_-]*\d+([\s:_-]+\d+)*", re.IGNORECASE)
"""A header name that only numbers the channel (``Channel 1``, ``Channel:0:0``, ``C1``)."""


def unknown_name_issues(
    description: Description,
    discovery: DiscoveryResult,
    metadata: Iterable[TiffMetadata],
    excluded: Collection[str] = (),
) -> list[ValidationIssue]:
    """Warn about listed channels that are nearly, but not, a name in the header: a typing error.

    A name unlike every header name is the user's own (``Actin`` where the header says ``GFP`` or
    ``Ch1-T1``) and gives no warning. A header name that another listed channel has is not
    compared, nor one that is a mere number (``Channel 1``). It never refuses.
    """
    unknown: dict[str, str] = {}
    for _, (channels, names) in _named_images(description, discovery, metadata, excluded):
        known = {_key(name) for name in names if name and not _GENERIC.fullmatch(name.strip())}
        left = sorted(known - {_key(channel) for channel in channels})
        for channel in channels:
            if _key(channel) not in known and get_close_matches(_key(channel), left, 1, 0.8):
                unknown.setdefault(channel, ", ".join(n or "(no name)" for n in names))
    if not unknown:
        return []
    listed = " / ".join(dict.fromkeys(unknown.values()))
    return [
        warning(
            CHANNEL_NOT_IN_HEADER,
            f"{', '.join(unknown)} {agree(unknown, 'is', 'are')} not among the channel names in "
            f"the image headers ({listed}).",
            (),
            f"If it is a typing error, use the right name: {_CORRECT} If it is your own name for "
            "the channel, nothing needs to be done.",
        )
    ]


def describe_warnings(
    description: Description,
    discovery: DiscoveryResult,
    metadata: Iterable[TiffMetadata],
    excluded: Collection[str] = (),
) -> list[ValidationIssue]:
    """Return what ``describe`` warns about the channel list: its order, then its names."""
    metadata = list(metadata)
    given = (description, discovery, metadata, excluded)
    return [*header_order_issues(*given), *unknown_name_issues(*given)]


def _issue(named: Named, paths: list[str]) -> ValidationIssue:
    """Return the warning for the images that name these channels in this order."""
    channels, names = named
    order = order_in_header(channels, names) or []
    same = sorted(order) == sorted(channels)
    known = [name for name in order if name != "?"]
    repeated = len(set(known)) < len(known)
    listed = ", ".join(name or "(no name)" for name in names)
    how = "the same channels in another order" if same else "some of them in another order"
    fix = f" (--channels {quote_word(','.join(order))})" if same else ""
    return warning(
        CHANNEL_ORDER_DIFFERS,
        f"The channels may be swapped. Your channel list is {', '.join(channels)}, but the "
        f"{agree(paths, 'header', 'headers')} "
        f"of {plural(len(paths), 'image')} {agree(paths, 'names', 'name')} "
        f"{'the same channel more than once' if repeated else how}: {listed}. Your list is used, "
        "so if it is in the wrong order, the values of each of these channels are another "
        "channel's.",
        paths,
        (
            "The header cannot give the right order, because it repeats a name: look it up where "
            f"the images were acquired. If your list is wrong, use the right order: {_CORRECT} "
            if repeated
            else f"If the header is right, use its order{fix}: {_CORRECT} "
        )
        + "If your list is right, nothing needs to be done.",
    )


def agreement(
    description: Description,
    discovery: DiscoveryResult,
    metadata: Iterable[TiffMetadata],
    excluded: Collection[str] = (),
) -> str:
    """Return one sentence: what the headers say about the channel list, never more than that."""
    found = [named for _, named in _named_images(description, discovery, metadata, excluded)]
    if any(order_in_header(*named) is not None for named in found):
        return "The number of channels agrees with the image headers, but not their order (below)."
    if not found:  # colour images: the header states the type and the three samples
        return "The channel list agrees with the image headers."
    unnamed = sum(1 for _, names in found if not any(names))
    if unnamed == len(found):
        return (
            "The image headers name no channel, so only the number of channels was checked: make "
            "sure that the order is right."
        )
    if unnamed or any(
        _key(channel) != _key(name)
        for channels, names in found
        for channel, name in zip(channels, names, strict=False)
    ):
        seen = dict.fromkeys(
            ", ".join(name or "(no name)" for name in names) for _, names in found if any(names)
        )
        some = f" {plural(unnamed, 'image')} {agree(range(unnamed), 'has', 'have')} no names."
        return (
            "The number of channels agrees with the image headers, which name them "
            f"{' / '.join(list(seen)[:3])}.{some if unnamed else ''} Make sure that your list is "
            "in this order."
        )
    return "The channel list agrees with the image headers."


__all__ = [
    "CHANNEL_NOT_IN_HEADER",
    "CHANNEL_ORDER_DIFFERS",
    "agreement",
    "describe_warnings",
    "header_order_issues",
    "order_in_header",
    "unknown_name_issues",
]
