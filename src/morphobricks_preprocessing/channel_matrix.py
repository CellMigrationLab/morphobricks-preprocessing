"""*Tag channels*: which units one list of tags may fill, and what contradicts it (pure).

- **Units** are in the layout (:func:`layout_group`) when they have the channel count of the
  first eligible unit in folder order; the others are tagged on their own.
- **A contradiction is refused, never prefilled.** A unit whose header names are in another
  order or are other names (a name saying another label than the row's, or a name that is not
  the first unit's at that C index) is not filled: it is listed with the contradiction
  (:func:`differences`). Nothing is reordered or guessed.

Nothing here reads a file or a widget.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from .channel_labels import UnitLayout, header_label
from .description_identity import header_name_matches
from .draft_answers import ChannelAnswer, UnitKey


@dataclass(frozen=True)
class Difference:
    """One C index where a unit's header name contradicts the layout's row."""

    index: int
    name: str
    said: str
    """What contradicts: the label the name says, or the first unit's name at that index."""
    tag: str | None


def apart_reason(layout: UnitLayout) -> str:
    """Return why a tag-able, non-colour unit cannot be in a layout at all ("" when it can)."""
    if not layout.uniform:
        return "its images do not all have one header"
    return ""


def eligible(layout: UnitLayout, colour: Collection[UnitKey]) -> bool:
    """Return True when a unit can be filled from another: tag-able, not colour, one header."""
    return (
        layout.usable and not layout.rgb and layout.key not in colour and not apart_reason(layout)
    )


def layout_group(
    ordered: Sequence[UnitLayout], colour: Collection[UnitKey], own: Collection[UnitKey] = ()
) -> tuple[UnitLayout, ...]:
    """Return the units of the layout, led by its first unit (``ordered`` in folder order).

    They have the channel count of the first eligible unit; colour units and those the user
    tagged on their own (``own``) are left out.
    """
    units = [u for u in ordered if eligible(u, colour)]
    return tuple(u for u in units if u.channels == units[0].channels and u.key not in own)


def name_label(
    name: str | None, labels: Collection[str], channels: Mapping[str, ChannelAnswer]
) -> str | None:
    """Return the label a raw header name says: equal to it exactly, or a saved alias of it.

    The exact rule is :func:`.channel_labels.header_label`; an alias is a header name saved for
    a label (its ``header_names``). None when the name says no label, or says two.
    """
    if not name:
        return None
    exact = header_label(name, labels)
    if exact is not None:
        return exact
    found = [
        k
        for k in labels
        if header_name_matches(name, channels.get(k, ChannelAnswer()).header_names or ())
    ]
    return found[0] if len(found) == 1 else None


def differences(
    layout: UnitLayout,
    tags: Sequence[str | None],
    lead: UnitLayout,
    labels: Collection[str],
    channels: Mapping[str, ChannelAnswer],
) -> tuple[Difference, ...]:
    """Return the C indices where a unit's header contradicts the layout's row ``tags``.

    A header name contradicts when it says another label than the row's (:func:`name_label`),
    or says none and is not the first unit's (``lead``) header name at that C index: other
    names, or the same names in another order. A C index without a name, or not tagged in the
    row, contradicts nothing.
    """
    out = []
    for index, tag in enumerate(tags):
        name = layout.name(index)
        if not name or tag is None:
            continue
        said = name_label(name, labels, channels)
        if said is not None:
            if said != tag:
                out.append(Difference(index, name, f"is {said}", tag))
        elif name != lead.name(index):
            first = lead.name(index)
            what = f"the first unit's is ‘{first}’" if first else "the first unit's has no name"
            out.append(Difference(index, name, what, tag))
    return tuple(out)


def difference_text(found: Difference) -> str:
    """Return one contradiction in words (plain text)."""
    row = found.tag or "untagged"
    return f"C{found.index}: header ‘{found.name}’ {found.said}, the row says {row}"


__all__ = [
    "Difference",
    "apart_reason",
    "difference_text",
    "differences",
    "eligible",
    "layout_group",
    "name_label",
]
