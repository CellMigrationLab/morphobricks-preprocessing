"""Which channel a mask follows, and the images in which it follows none (report page only).

For one mask and one channel of an image, :func:`separation` compares the pixels inside the
outlines with all the others: of 100 random pairs of one pixel inside and one outside, in how many
is the inside one the brighter? 50 is no difference; 100 (or 0) is a complete one. Only the order
of the values counts, so gain, offset and bit depth do not matter.

- :meth:`Follows.channels` ranks the channels of one mask over the run, the strongest contrast
  first: the channel its outlines are drawn on.
- :meth:`Follows.astray` names the images in which a mask follows no channel although it does in
  at least half of the others. It is something to look at, never a verdict: no exit code, warning
  code, table or exclusion depends on it.

Measured by the report page on the reduced pixels its pictures use
(:func:`.report_page_pictures.read_follows`). Pure: arrays in, numbers out.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from statistics import median

import numpy as np

FOLLOWS = 0.6
"""From this separation on (80 of 100 pairs) a mask follows a channel."""
NONE = 0.25
"""Below this separation in every channel (62 of 100 pairs) it follows none.

In the public JUMP set, 82 % of the nucleus, nucleolus and mitochondria masks put on another image
stay below it, and none of the right ones does (design ``html-report.md`` section 7)."""
CROWDED = 0.85
"""From this share of the image inside the outlines on, too little is left outside to say that a
mask follows no channel: between cells that fill the image, the background is as bright as they."""
LEVELS = 65_536
"""Steps between the lowest and the highest value of an image when its values are ranked."""
WITHIN = 4096
"""Source pixels compared on each side of the middle of a larger plane at most."""
LEAST = 50
"""Reduced pixels inside, and outside, at least: with fewer, nothing is compared."""


@dataclass(frozen=True)
class Separation:
    """One mask against one channel of one image.

    ``value`` goes from -1 (every pixel inside is dimmer) over 0 (no difference) to 1 (every one
    is brighter); ``inside`` and ``outside`` are the mean intensities.
    """

    value: float
    inside: float
    outside: float

    @property
    def pairs(self) -> int:
        """Of 100 random pairs of pixels, those whose inside pixel is the brighter one."""
        return round(50 * (self.value + 1))


def ranked(values: np.ndarray) -> np.ndarray:
    """Return each value's rank among the finite ones, from 0, equal values sharing one.

    Made once per channel for all its masks. Counted, not sorted: values within one of
    :data:`LEVELS` equal steps between the lowest and the highest count as equal. A value that is
    not a finite number has rank NaN.
    """
    values = np.asarray(values, dtype=np.float64)
    finite = np.isfinite(values)
    ranks = np.full(values.shape, np.nan)
    known = values[finite]
    if known.size == 0:
        return ranks
    low, high = float(known.min()), float(known.max())
    step = (LEVELS - 1) / (high - low) if high > low else 0.0
    levels = np.rint((known - low) * step).astype(np.intp)
    counts = np.bincount(levels, minlength=LEVELS)
    ranks[finite] = (np.cumsum(counts) - (counts + 1) / 2)[levels]
    return ranks


def separation(
    values: np.ndarray, inside: np.ndarray, ranks: np.ndarray | None = None
) -> Separation | None:
    """Return how the finite ``values`` inside differ from the others; None with too few.

    ``value`` is ``2 P(inside > outside) + P(equal) - 1`` (the rank-biserial correlation, from the
    ranks as in the Mann-Whitney U). ``ranks`` are :func:`ranked` of the same values, when known.
    """
    ranks = ranked(values) if ranks is None else ranks
    kept = np.isfinite(ranks)
    first, second = kept & inside, kept & ~inside
    here, others = int(np.count_nonzero(first)), int(np.count_nonzero(second))
    if min(here, others) < LEAST:
        return None
    above = float(ranks[first].sum()) - here * (here - 1) / 2
    value = 2 * above / (here * others) - 1.0
    return Separation(value, float(values[first].mean()), float(values[second].mean()))


@dataclass(frozen=True)
class ImageFollow:
    """What one mask follows in one image: its separation in each channel compared."""

    mask_id: str
    path: str
    channels: Mapping[str, Separation]
    covered: float
    """The share of the pixels compared that is inside the outlines."""

    @property
    def strongest(self) -> tuple[str, Separation]:
        """The channel with the strongest contrast, brighter or dimmer (ties: the first ID)."""
        return max(sorted(self.channels.items()), key=lambda c: abs(c[1].value))


@dataclass(frozen=True)
class Follows:
    """Every mask compared with every channel of its images.

    ``images`` is how many images have a mask, ``compared`` in how many a mask was compared (one
    without any outline cannot be; large runs: an even sample, see
    :data:`.report_page_pictures.FOLLOW_IMAGES`). In a large run most images are compared with
    the channel their mask follows only, and with every one where it does not follow that one.
    """

    found: tuple[ImageFollow, ...] = ()
    images: int = 0
    compared: int = 0

    @cached_property
    def _by_mask(self) -> dict[str, list[ImageFollow]]:
        """The images of each mask, by path."""
        masks: dict[str, list[ImageFollow]] = {}
        for f in sorted(self.found, key=lambda f: (f.mask_id, f.path)):
            masks.setdefault(f.mask_id, []).append(f)
        return masks

    def of(self, mask_id: str) -> list[ImageFollow]:
        """Return the images one mask was compared in, by path."""
        return self._by_mask.get(mask_id, [])

    def channels(self, mask_id: str) -> list[tuple[str, float]]:
        """Return ``(channel, middle strength over the images)``, the strongest first.

        A channel that fewer than half of the images have comes after the others. The images of
        :meth:`astray` are left out: a wrong mask file does not say what the mask follows.
        """
        wrong = {i.path for i in self.astray() if i.mask_id == mask_id}
        images = [i for i in self.of(mask_id) if i.path not in wrong]
        found: dict[str, list[float]] = {}
        for image in images:
            for channel, s in image.channels.items():
                found.setdefault(channel, []).append(abs(s.value))
        ranked = sorted(
            found.items(), key=lambda c: (2 * len(c[1]) < len(images), -median(c[1]), c[0])
        )
        return [(channel, median(values)) for channel, values in ranked]

    def channel(self, mask_id: str, among: Sequence[str]) -> str | None:
        """Return the first of :meth:`channels` that is ``among`` an image's; None without one."""
        return next((c for c, _ in self.channels(mask_id) if c in among), None)

    def weakest(self, mask_id: str) -> list[ImageFollow]:
        """Return the images of one mask, the one it follows least first, in its own channel."""
        order = [c for c, _ in self.channels(mask_id)]

        def strength(image: ImageFollow) -> float:
            return abs(image.channels[next(c for c in order if c in image.channels)].value)

        return sorted(self.of(mask_id), key=lambda i: (strength(i), i.path))

    def astray(self) -> list[ImageFollow]:
        """Return the images in which a mask follows no channel although it follows one elsewhere.

        Every channel is below :data:`NONE` here, and the strongest channel of at least half of
        the mask's other images reaches :data:`FOLLOWS`. By image, then mask. Those of
        :meth:`crowded` are left out.
        """
        return [i for i in self._without_channel if i.covered < CROWDED]

    def crowded(self) -> list[ImageFollow]:
        """Return those that would be astray, but have outlines over almost the whole image."""
        return [i for i in self._without_channel if i.covered >= CROWDED]

    @cached_property
    def _without_channel(self) -> list[ImageFollow]:
        found = []
        for images in self._by_mask.values():
            strong = {i.path for i in images if abs(i.strongest[1].value) >= FOLLOWS}
            for image in images:
                others = len(images) - 1  # an image below NONE is never among the strong ones
                if abs(image.strongest[1].value) < NONE and others and 2 * len(strong) >= others:
                    found.append(image)
        return sorted(found, key=lambda i: (i.path, i.mask_id))


__all__ = [
    "CROWDED",
    "FOLLOWS",
    "LEAST",
    "LEVELS",
    "NONE",
    "WITHIN",
    "Follows",
    "ImageFollow",
    "Separation",
    "ranked",
    "separation",
]
