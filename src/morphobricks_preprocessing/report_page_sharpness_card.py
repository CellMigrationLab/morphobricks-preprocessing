"""What the report page says about images less sharp than the others.

They are found by :mod:`.report_page_sharpness`. :func:`sharpness_card` names them, each beside a
typical image; :func:`sharpness_text` says how many images were compared and how many were not,
never that an image is good. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence

from .image_type import RGB
from .manifest_volume import VOLUME
from .report_kit import esc
from .report_page_depth import first_rows
from .report_page_design import picture_html
from .report_page_front import over_time
from .report_page_model import ALL_IMAGES, NO_REPEATS, About, Action, PageInputs
from .report_page_objects import percent_text
from .report_page_sharpness import LessSharp, compared
from .validation import plural

LESS_SHARP = "image_less_sharp"
"""The code of the finding (contract section 9.5)."""


def _where(inputs: PageInputs, path: str) -> str:
    """Return the condition and repeat of an image, those that somebody described."""
    condition, repeat = next(
        f.labels[:2] for f in inputs.manifest.files if f.relative_path == path
    )  # fmt: skip
    names = (inputs.condition(condition), inputs.repeat(condition, repeat))
    return ", ".join(name for name in names if name not in (ALL_IMAGES, NO_REPEATS))


def _pairs_html(inputs: PageInputs, found: Sequence[LessSharp]) -> str:
    """Return the images with a picture, each beside a typical one of its group."""
    pairs = []
    for index, item in enumerate(found):
        this = inputs.pictures.get(f"sharp-{index}-this")
        if this is None:
            break
        channel, share = item.shares[0]
        name = item.path if len(found) == 1 else item.path.rsplit("/", 1)[-1]
        lines = (_where(inputs, item.path), f"{channel}: {percent_text(share)} of the usual detail")
        typical = inputs.pictures.get(f"sharp-{index}-typical")
        pairs.append(
            f'<div class="pair"><p><strong>{esc(name)}</strong><br>'
            f"{'<br>'.join(esc(line) for line in lines if line)}</p>"
            f'<div class="pictures two">{picture_html(this, "this image", channel, True)}'
            f"{picture_html(typical, 'a typical one', channel)}</div></div>"
        )
    return f'<div class="pairs">{"".join(pairs)}</div>' if pairs else ""


def sharpness_card(inputs: PageInputs) -> list[Action]:
    """Return the card on images less sharp than the others of their group; none without any."""
    found, _ = compared(inputs)
    if not found:
        return []
    images = plural(len(found), "image")
    title = f"{images} {'looks' if len(found) == 1 else 'look'} less sharp than the others"
    rows = [
        (f.path, ", ".join(f"{channel} {percent_text(share)}" for channel, share in f.shares))
        for f in found
    ]
    limit = percent_text(inputs.limits.sharpness_limit)
    return [
        Action(
            "check",
            title,
            f"{'It shows' if len(found) == 1 else 'They show'} less fine detail than the other "
            "images of the same channel, condition and repeat. A blurred image gives this. Few "
            "cells or a weak stain can give the same. Nothing was left out.",
            (
                "Look at the image, beside another one of its repeat and at full size: is it "
                "blurred?",
                "If it is blurred, decide whether you can use it for what you want to measure. "
                "If it is sharp, keep it.",
            ),
            _pairs_html(inputs, found)
            + '<p class="figure-legend">The two images of a pair have one grey range. Of a large '
            "image, the middle is shown.</p>"
            + first_rows(("image", "fine detail, of a typical image"), rows, range(0))
            + f'<p class="note">Named below {limit} (setting sharpness_limit). This limit is '
            "provisional. A slight blur is often not found.</p>",
            ("images",),
            title,
            about=About(
                LESS_SHARP,
                images=tuple(f.path for f in found),
                channels=tuple(channel for f in found for channel, _ in f.shares),
            ),
        )
    ]


def sharpness_text(inputs: PageInputs) -> str:
    """Return what the comparison of sharpness looked at."""
    if inputs.manifest.image_type == RGB:
        return "not checked in colour images."
    intensity = inputs.findings.intensity
    if intensity is None or inputs.qc_rows is None:
        return "not checked: the measures of the images are not available."
    found, judged = compared(inputs)
    left = len(inputs.manifest.files) - judged
    text = ""
    if judged:
        said = f"{plural(len(found), 'image')} to look at" if found else "none found"
        text = (
            f"{said}, of {plural(judged, 'image')} compared, in one channel or more, with the "
            "others of the same channel, condition and repeat. A slight blur, or one that most of "
            "these images share, is not found. "
        )
    if left:
        text += (
            f"{plural(left, 'image')} not checked: this needs {intensity.settings.min_images} "
            "images or more of one channel, condition and repeat that show some structure."
        )
        stacks = any(f.image_kind == VOLUME for f in inputs.manifest.files)
        kinds = [
            kind
            for kind, there in (("time points", over_time(inputs)), ("Z-stacks", stacks))
            if there
        ]
        text += f" Not compared: {' and '.join(kinds)}." if kinds else ""
    return text.rstrip()


__all__ = ["LESS_SHARP", "sharpness_card", "sharpness_text"]
