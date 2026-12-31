"""The images a check names, beside a typical one: the figure of every check of single images.

:func:`pair_shots` plans the pictures of :class:`.image_checks_model.Flag` objects, so that a new
check of single images needs no figure of its own; :func:`pair_figure` draws them: the first image
and a typical one with one display range, then up to :data:`MORE` others, each with its score. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence

from ._report_text import texts
from .image_checks_model import Flag
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_model import PageInputs, Shot

say = texts("pair")

MORE = 10
"""Images shown after the first at most."""
SMALL = 220
"""Pixels on the long side of these."""


def flagged_channels(inputs: PageInputs, flag: Flag) -> tuple[str, ...]:
    """Return the channel a flag is about, or those of its image (a colour one): 1 or 3."""
    if flag.channel is not None:
        return (flag.channel,)
    entry = next(f for f in inputs.manifest.files if f.relative_path == flag.images[0])
    ids = tuple(entry.channel_ids)
    return ids if len(ids) == 3 else ids[:1]


def pair_shots(
    inputs: PageInputs, key: str, flags: Sequence[Flag], cut: float | None = None
) -> list[Shot]:
    """Return the pictures of ``flags``, called after ``key``; ``cut`` as in :class:`.Shot`.

    Those of one channel share their display range.
    """
    found = []
    for i, flag in enumerate(flags[: MORE + 1]):
        channels = flagged_channels(inputs, flag)
        group = f"{key}-{channels[0]}" if len(channels) == 1 else ""
        side = SMALL if i else Shot.side
        found.append(Shot(f"{key}-{i}", flag.images[0], channels, group, side=side, cut=cut))
        if not i and flag.typical is not None:
            found.append(Shot(f"{key}-typical", flag.typical, channels, group, cut=cut))
    return found


def pair_figure(
    inputs: PageInputs,
    key: str,
    found: Sequence[tuple[Flag, str]],
    how: str = "",
    calm: tuple[str, str] | None = None,
) -> tuple[str, str]:
    """Return the figure of :func:`pair_shots` and its legend; both empty without a picture.

    ``found`` are the flags, each with its score in words; ``how`` ends the text on how to read
    the figure. ``calm`` are the title of the figure and of its first image when no check names it.
    """
    if not found:
        return "", ""
    pictures, (first, score) = inputs.pictures, found[0]
    pair = [Shown(pictures.get(f"{key}-0"), calm[1] if calm else say("this"), score, not calm)]
    if first.typical is not None:
        pair.append(Shown(pictures.get(f"{key}-typical"), say("typical")))
    others = [
        Shown(pictures.get(f"{key}-{i}"), say("other", i=i + 1), score)
        for i, (_, score) in enumerate(found[1 : MORE + 1], 1)
    ]
    figure = gallery(pair, "two") + gallery(others, "small")
    beside = say("beside") if len(pair) > 1 else ""
    title = calm[0] if calm else say("titles")[0 if others else len(pair)]
    legend = pictures_legend(title, [*pair, *others], say("how", beside=beside, how=how).strip())
    return figure, legend


__all__ = ["MORE", "flagged_channels", "pair_figure", "pair_shots"]
