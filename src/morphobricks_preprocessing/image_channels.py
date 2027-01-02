"""Two channels exchanged in a single image, as the channel check finds it (contract §14.1).

The well or dish is named by :mod:`.channel_identity` when the channels look exchanged over its
images together; here are the single images of the others. Pure.
"""

from __future__ import annotations

from .channel_identity_model import POSSIBLE_CHANNEL_SWAP
from .image_checks_model import CheckResult, Flag, result_of
from .image_groups import FILM, UNAVAILABLE, single_images
from .report_page_model import PageInputs

EXCHANGED = "image_channels_exchanged"
ONE_CHANNEL, NO_OTHERS = "one_channel", "no_images_elsewhere"


def exchanged_channels(inputs: PageInputs) -> CheckResult:
    """Return the images in which two channels look exchanged, one flag for each channel.

    The score of a flag is the share of the neighbours with the other channel's name.
    """
    files, identity = inputs.manifest.files, inputs.findings.identity
    images = [f.relative_path for f in files]
    if identity is None:
        return result_of(EXCHANGED, images, dict.fromkeys(images, UNAVAILABLE))
    reasons = {f.relative_path: ONE_CHANNEL if len(f.channel_ids) < 2 else NO_OTHERS for f in files}
    apart = single_images(files, inputs.manifest.image_type).items()
    reasons |= {path: reason for path, reason in apart if reason != FILM}
    reasons = {path: reason for path, reason in reasons.items() if path not in identity.judged}
    named = {f.unit for f in identity.findings if f.code == POSSIBLE_CHANNEL_SWAP}
    flags = [
        Flag((found.image,), channel, share, measure=other)
        for found in identity.images
        if found.unit not in named
        for channel, other, share in zip(
            found.channels, found.channels[::-1], found.shares, strict=True
        )
    ]
    return result_of(EXCHANGED, images, reasons, flags, identity.settings.exchanged)


__all__ = ["EXCHANGED", "exchanged_channels"]
