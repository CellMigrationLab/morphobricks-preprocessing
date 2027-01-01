"""The four phases of the folder check and how their progress is told (Stage 1 design, card 2).

:func:`.preflight` reports ``progress(phase, done, total, path)`` while it works; the headers
phase counts its images, the others are one step each.
"""

from __future__ import annotations

PHASES = ("folders", "headers", "masks", "acquisitions")
"""The phases of the check, in order: the folder walk, one header per image, the masks found
and paired, and the acquisitions (calibration, dataset consistency, axis suggestion)."""

CONTENTS = "contents"
"""The run's phase after the check, in a ``verify_content`` run: each image's content SHA-256,
one whole read of every image before the first pixel is read (reported as
``("contents", done, total, path)`` to :attr:`.modes.RunMode.checking`; not a phase of the
folder check, so not in :data:`PHASES`)."""

PICTURES = "pictures"
"""The run's last phase, after the images are read: each picture of its report page (reported as
:data:`CONTENTS` is)."""

OUTLINES = "outlines"
"""Before :data:`PICTURES`: each image whose masks are compared with its channels, for its report
page (reported as :data:`CONTENTS` is)."""

BANK = "bank"
"""After the results are published, with the option ``image_bank``: each image written to the image
bank (reported as :data:`CONTENTS` is)."""
