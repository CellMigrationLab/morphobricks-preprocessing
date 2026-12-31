"""In which channel the bright spots of a run's images are looked for.

Looking for them is most of the time the search for one field in two images takes, and images are
compared in one channel. So :data:`SAMPLE` images, spread over the conditions and repeats, are read
first and searched in every channel; the one with the best spots (:func:`..image_points.worth`) is
then the only one searched. An image without that channel is searched in all of its own.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from itertools import zip_longest

from ..image_points import spots, worth
from ..manifest import FileEntry
from ..small_copy import SmallCopy

SAMPLE = 8
"""The number of images searched in every channel."""


class SpotStain:
    """The channel to look for bright spots in, chosen from a sample of the images to read.

    The choice depends on the list of images alone, not on how many are read at once or which were
    staged: an image read before it was made has spots in every channel, and :meth:`only` drops
    those of the others. ``order`` is the order to read the images in, the sample first. Only images
    of one plane are searched.
    """

    def __init__(self, entries: Mapping[str, FileEntry], to_read: Sequence[str]) -> None:
        planes = [path for path in to_read if entries[path].plane_count == 1]
        self.channels = {path: entries[path].channel_ids for path in planes}
        sample = _spread({path: entries[path].labels for path in planes})
        self.asked = set(sample)
        self.order = [*sample, *(path for path in to_read if path not in self.asked)]
        self.number = Counter(name for names in self.channels.values() for name in names)
        self.worth = dict.fromkeys(sorted(self.number), 0.0)
        self.chosen: str | None = None

    def wanted(self, path: str) -> Collection[str]:
        """Return the channels to search an image in."""
        names = self.channels.get(path, ())
        return (self.chosen,) if self.chosen in names else names

    def seen(self, path: str, copies: Mapping[str, SmallCopy]) -> None:
        """Take note of an image that was read, resumed, or could not be read (no ``copies``)."""
        if path not in self.asked:
            return
        self.asked.remove(path)
        for name in self.worth.keys() & copies.keys():
            # A channel that few of the images have would leave the others uncompared.
            self.worth[name] += worth(copies[name].spots) * self.number[name]
        if not self.asked:
            self.chosen = max(self.worth, key=self.worth.__getitem__)

    def only(self, path: str, copies: Mapping[str, SmallCopy]) -> dict[str, SmallCopy]:
        """Return the copies of an image with the spots of the channels it is searched in."""
        wanted = self.wanted(path)
        none = spots(None)
        return {n: c if n in wanted else replace(c, spots=none) for n, c in copies.items()}


def _spread(labels: Mapping[str, tuple[str, str, str]]) -> list[str]:
    """Return :data:`SAMPLE` images of different conditions, and of different repeats of them.

    ``labels`` are the condition, repeat and well by image. Conditions take turns, each from another
    repeat than the one before; of more conditions than images, some at equal steps.
    """
    places: dict[str, dict[str, list[str]]] = {}
    for path, (condition, repeat, _) in labels.items():
        places.setdefault(condition, {}).setdefault(repeat, []).append(path)
    turns = []
    for i, repeats in enumerate(places.values()):
        lists, start = list(repeats.values()), i % len(repeats)
        turns.append(_in_turn([*lists[start:], *lists[:start]]))
    if len(turns) > SAMPLE:
        turns = [turns[i * len(turns) // SAMPLE] for i in range(SAMPLE)]
    return _in_turn(turns)[:SAMPLE]


def _in_turn(lists: Iterable[Sequence[str]]) -> list[str]:
    """Return the first of each list, then the second of each, and so on."""
    return [item for row in zip_longest(*lists) for item in row if item is not None]


__all__ = ["SpotStain"]
