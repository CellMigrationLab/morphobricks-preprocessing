"""The limits of the checks of single images, and of uneven light with few images.

Read by :mod:`.report_page_image_checks`, :mod:`.image_focus`, :mod:`.image_unlike`,
:mod:`.zero_cut` and :mod:`.illumination`.

All provisional (owner decision of 24 December 2026): chosen on the few sets at hand, with few
real faults in them. They decide only which image the page asks to look at: no table, warning
code, exit code or exclusion depends on them. Pure.
"""

from __future__ import annotations

ZERO_SHARE = 0.01
"""A channel is cut off when at least this share of its pixels is exactly 0."""
ZERO_FILLED = 0.01
"""The zeros of a plane were filled in when the next value it holds has fewer pixels than this
share of them: a signal cut off at 0 also has many pixels just above it, a mask or a border not."""

LEAST_STRUCTURE = 0.2
"""An image is compared in sharpness when its neighbour correlation falls by at least this from 1 to
16 pixels. Below, it shows almost nothing but noise or one even slope."""
LESS_SHARP_SHARE = 0.6
"""An image is less sharp under this share of the usual sharpness. On made-up copies no dimmer,
brighter or noisier image is named, and most of those blurred by 2 pixels or more are. Of 108 real
images blurred by 4 pixels, 96 % are under it in two channels or more (38 % at 0.5), and no ordinary
one of 1,240 of the same kind is."""

REPEAT_LESS_SHARP_SHARE = 0.5
"""A repeat is less sharp under this share of the usual repeat; an ordinary JUMP one had 0.6."""

UNLIKE_LIMIT = 3.0
"""An image is unlike the others above this many times the distance of the usual image
(:mod:`.image_unlike`). Chosen on two sets of microscopy images and tested on five others, with
faults made on purpose; of 2,016 images of one public set 3.8 % are named."""
UNLIKE_FEWEST = 4
"""Images of one condition and biological repeat from which each is compared with the others."""

FEWEST_ALONE = 10
"""Images from which a group is judged by its own spread where no other group of the run can lend
its own. With 5 images half of the ordinary ones would stand out: their spread is badly known."""

# The three limits below are not in the recorded settings of the light check: changing one needs a
# new `illumination.VERSION`, or an earlier run's values would be kept as if nothing had changed.
LIGHT_FEWEST = 10
"""Images from which uneven light is judged; fixed shadows, and the usual limit, from 30."""
LIGHT_CORNER = 0.70
"""With fewer than 30 images, light is uneven when a corner is under this share of the centre."""
LIGHT_CANNOT_TELL = 0.25
"""And under this share the sample itself lies in the middle: the light cannot be told from it."""
