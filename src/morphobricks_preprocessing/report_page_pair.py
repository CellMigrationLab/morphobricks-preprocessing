"""The images a check names, beside a typical one: the figure of every check of single images.

:func:`pair_shots` plans the pictures of :class:`.image_checks_model.Flag` objects, so that a new
check of single images needs no figure of its own; :func:`pair_figure` draws them: the first image
and a typical one of its repeat with one display range, then up to :data:`MORE` others the same
way, each with its score. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from ._report_text import texts
from .image_checks import questions_text
from .image_checks_model import Flag
from .report_page_design import sample_text, short_names
from .report_page_gallery import Shown, gallery, names_more, pictures_legend
from .report_page_model import LARGE, PageInputs, Shot

say = texts("pair")

MORE = 10
"""Images shown after the first at most."""
SCORED = ("bright", "focus", "tissue")
"""Figures whose score is also for a figure legend: a value, not what the page thinks of it."""
SMALL = 220
"""Pixels on the long side of these."""


def flagged_channels(inputs: PageInputs, flag: Flag) -> tuple[str, ...]:
    """Return the channel a flag is about, or those of its image (a colour one): 1 or 3."""
    if flag.channel is not None:
        return (flag.channel,)
    entry = next(f for f in inputs.manifest.files if f.relative_path == flag.images[0])
    ids = tuple(entry.channel_ids)
    return ids if len(ids) == 3 else ids[:1]


def _leads(inputs: PageInputs, flags: Sequence[Flag]) -> dict[tuple, int]:
    """Return each typical image to show, by channels and path, with the first flag it is for."""
    found: dict[tuple, int] = {}
    for i, flag in enumerate(flags[: MORE + 1]):
        if flag.typical is not None:
            found.setdefault((flagged_channels(inputs, flag), flag.typical), i)
    return found


def _typical_key(key: str, index: int) -> str:
    """Return the key of the typical picture that flag ``index`` is the first to need."""
    return f"{key}-typical" + (f"-{index}" if index else "")


def pair_shots(
    inputs: PageInputs, key: str, flags: Sequence[Flag], cut: float | None = None
) -> list[Shot]:
    """Return the pictures of ``flags``, called after ``key``; ``cut`` as in :class:`.Shot`.

    Each image shares the display range of the typical one of its own repeat and channel, so that
    neither a very bright image nor a dim repeat makes the others dark or white.
    """
    found, leads = [], _leads(inputs, flags)
    for i, flag in enumerate(flags[: MORE + 1]):
        channels = flagged_channels(inputs, flag)
        lead = leads.get((channels, flag.typical))
        group = f"{key}-{channels[0]}-{lead}" if len(channels) == 1 else ""
        side, unit = SMALL if i else LARGE, f"{key}-{i}"
        found.append(Shot(unit, flag.images[0], channels, group, side=side, cut=cut, unit=unit))
        if lead == i and flag.typical is not None:
            name = _typical_key(key, i)
            typical = Shot(name, flag.typical, channels, group, side=side, cut=cut, unit=unit)
            found.append(replace(typical, lead=True))
    return found


def _nearness(inputs: PageInputs, flag: Flag) -> str:
    """Return where the typical image is from: the same ``repeat``, ``condition`` or ``other``."""
    of = {f.relative_path: f.labels for f in inputs.manifest.files}
    mine, its = of.get(flag.images[0]), of.get(flag.typical or "")
    if mine is None or its is None or mine[:2] == its[:2]:
        return "repeat"
    return "condition" if mine[0] == its[0] else "other"


def _sample(inputs: PageInputs, path: str, said: str = "") -> str:
    """Return which image a picture is of, for a figure legend: its place, its name, its score."""
    (name,) = short_names(inputs, [path])
    return ", ".join(part for part in (sample_text(inputs, path), name, said) if part)


def _flagged(inputs: PageInputs, key: str, at: int, flag: Flag, score: str, calm: str) -> Shown:
    """Return the picture of flag number ``at``, with its score under it."""
    asked = questions_text(flag) if at else ""
    said = _sample(inputs, flag.images[0], score if key in SCORED else "")
    title = say("other", i=at + 1) if at else calm or say("this")
    note, more = (asked, score) if asked and asked not in score else (score, "")
    picture = inputs.pictures.get(f"{key}-{at}")
    return Shown(picture, title, note, hot=not (calm or at), more=more, said=said)


def pair_figure(
    inputs: PageInputs,
    key: str,
    found: Sequence[tuple[Flag, str]],
    how: str = "",
    calm: str = "",
) -> tuple[str, str]:
    """Return the figure of :func:`pair_shots` and its legend; both empty without a picture.

    ``found`` are the flags, each with its score in words; ``how`` ends the text on how to read the
    figure. ``calm`` is the title of its first image when no check names it.
    """
    if not found:
        return "", ""
    leads = _leads(inputs, [flag for flag, _ in found])
    pair, others = [], []
    for i, (flag, score) in enumerate(found[: MORE + 1]):
        row = others if i else pair
        row.append(_flagged(inputs, key, i, flag, score, calm))
        if flag.typical and leads[flagged_channels(inputs, flag), flag.typical] == i:
            title = say("typical")[_nearness(inputs, flag)]
            picture = inputs.pictures.get(_typical_key(key, i))
            place = sample_text(inputs, flag.typical)
            said = _sample(inputs, flag.typical, say("compare"))
            row.append(Shown(picture, title, place, said=said))
    figure = gallery(pair, "two") + gallery(others, "small")
    if len(found) > MORE + 1:
        rest = [", ".join(flag.images) + f": {score}" for flag, score in found[MORE + 1 :]]
        figure += names_more(say("some_shown", shown=MORE + 1, total=len(found)), rest)
    beside = say("beside")[_nearness(inputs, found[0][0])] if len(pair) > 1 else ""
    title = calm or say("titles")[key]
    legend = pictures_legend(title, [*pair, *others], say("how", beside=beside, how=how).strip())
    return figure, legend


__all__ = ["MORE", "flagged_channels", "pair_figure", "pair_shots"]
