"""Which finding of the report page may come from which other one: the cause goes first.

One cause can give several findings: a copied image is unlike the others of its repeat, and its mask
does not fit. Every finding stays; one that another may explain names it, with a link
(:func:`causes_first`). :data:`CAUSES` is the only list of such pairs. A pair counts only where both
name the same image, time point, or mask and condition. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from morphobricks_normalization.issues import REPEAT_INTENSITY_SHIFT

from .image_groups import UNLIKE
from .intensity import SATURATED_SIGNAL, TISSUE_MOSTLY_LOST
from .report_page_model import Action
from .report_page_one_image import ONE_IMAGE

CAUSES = (
    # the cause, what may come from it, and the part of ``About`` in which both must agree
    ("same_image_twice", "outlines_may_not_match", "images"),
    ("same_image_twice", UNLIKE, "pairs"),  # an image and its repeat
    ("same_pixels_twice", UNLIKE, "pairs"),
    ("image_less_sharp", UNLIKE, "images"),
    ("image_channels_exchanged", UNLIKE, "images"),
    (TISSUE_MOSTLY_LOST, UNLIKE, "images"),
    (SATURATED_SIGNAL, UNLIKE, "images"),
    *((code, ONE_IMAGE, "images") for code in (SATURATED_SIGNAL, UNLIKE, "image_less_sharp")),
    (
        "possible_channel_swap",
        REPEAT_INTENSITY_SHIFT,
        "pairs",
    ),  # a repeat exchanged in half of it or more, and a channel
    ("ambiguous_channel_swap", REPEAT_INTENSITY_SHIFT, "pairs"),
    ("outlines_may_not_match", "outlines_without_partner", "pairs"),  # an image and its mask
    ("outlines_missing", "outlines_without_partner", "pairs"),  # a mask and a condition
    ("mask_without_outline", "outlines_without_partner", "pairs"),
    ("mask_without_outline", "outline_number_unlike_others", "images"),
    ("dark_time_point", "time_points_without_outline", "pairs"),  # an image and a time point
    ("dark_slice", "time_points_without_outline", "pairs"),
)
"""The codes (``About.code``) of a cause and of its consequence; never in a circle."""


def _in_both(cause: Action, card: Action) -> tuple[str, ...]:
    """Return the images or masks for which ``card`` may come from ``cause``; none: it does not."""
    a, b = cause.about, card.about
    both = [
        set(getattr(a, part)) & set(getattr(b, part))
        for first, then, part in CAUSES
        if (a.code, b.code) == (first, then)
    ]
    return tuple(sorted({x if isinstance(x, str) else x[0] for found in both for x in found}))


def causes_first(found: Sequence[Action]) -> list[Action]:
    """Return all the cards, each after those it may come from and naming them (``causes``).

    The order stays otherwise.
    """
    causes = [
        {i: both for i, c in enumerate(found) if (both := _in_both(c, card))} for card in found
    ]
    order: list[int] = []

    def place(i: int) -> None:
        for j in causes[i]:
            place(j)
        if i not in order:
            order.append(i)

    for i in range(len(found)):
        place(i)
    return [
        replace(
            found[i],
            causes=tuple(sorted((order.index(j) + 1, both) for j, both in causes[i].items())),
        )
        for i in order
    ]


__all__ = ["CAUSES", "causes_first"]
