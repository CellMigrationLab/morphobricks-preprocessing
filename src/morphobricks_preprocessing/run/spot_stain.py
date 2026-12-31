"""In which channel the bright spots of a run's images are looked for.

Looking for them is most of the time the search for one field in two images takes, and images are
compared in one channel. So the first :data:`SAMPLE` images are searched in every channel; the one
with the best spots (:func:`..image_points.worth`) is then the only one searched. An image without
that channel is searched in all of its own.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace

from ..image_points import spots, worth
from ..manifest import FileEntry
from ..small_copy import SmallCopy

SAMPLE = 5
"""The number of images searched in every channel."""


class SpotStain:
    """The channel to look for bright spots in, chosen from the first images that are read.

    The choice depends on the images alone, not on how many are read at once: an image read before
    it was made has spots in every channel, and :meth:`only` drops those of the others. Only images
    of one plane are searched.
    """

    def __init__(self, entries: Mapping[str, FileEntry], to_read: Sequence[str]) -> None:
        planes = [path for path in to_read if entries[path].plane_count == 1]
        self.channels = {path: entries[path].channel_ids for path in planes}
        self.asked = set(planes[:SAMPLE])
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


__all__ = ["SpotStain"]
