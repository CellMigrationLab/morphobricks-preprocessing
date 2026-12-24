"""The limits of the checks of single images, and of uneven light with few images.

Read by :mod:`.report_page_image_checks`, :mod:`.zero_cut` and :mod:`.illumination`.

All provisional (owner decision of 24 December 2026): chosen on the few sets at hand, with few
real faults in them. They decide only which image the page asks to look at: no table, warning
code, exit code or exclusion depends on them. Pure.
"""

from __future__ import annotations

FOCUS_SHARE = 0.5
"""A channel is less sharp when its recorded sharpness is below this share of its group's middle."""
FOCUS_CHANNELS = 2
"""An image is named when at least this many of its channels are, in the same measure."""
FOCUS_GROUP = 5
"""Images a group needs at least: one condition, biological repeat, channel and image size."""
ZERO_SHARE = 0.01
"""A channel is cut off when at least this share of its pixels is exactly 0."""
ZERO_FILLED = 0.01
"""The zeros of a plane were filled in when the next value it holds has fewer pixels than this
share of them: a signal cut off at 0 also has many pixels just above it, a mask or a border not."""

LIGHT_FEWEST = 10
"""Images from which uneven light is judged; fixed shadows, and the usual limit, from 30."""
LIGHT_CORNER = 0.70
"""With fewer than 30 images, light is uneven when a corner is under this share of the centre."""
LIGHT_CANNOT_TELL = 0.25
"""And under this share the sample itself lies in the middle: the light cannot be told from it."""
