"""How much of each image is saturated, on the report page (design ``html-report.md`` section 3b).

The recorded share of pixels at the highest value the pixel type holds, of every image, also when
it is under the limit of the warning: "no warning" is then never read as "no saturated pixel", or
as "not looked at". Pure: the shares are normalization's (:class:`ImageSummary`).
"""

from __future__ import annotations

from .report_kit import esc, table_html
from .report_page_model import PageInputs

SHOWN = 500
"""Rows of the table at most; the histogram table has them all."""


FEWER_BITS = (
    "A camera with fewer bits than the files saturates below that value (a 12-bit camera at "
    "4,095), which is not seen here."
)
"""Said wherever the page speaks of the highest value a file can hold."""


def _shares(inputs: PageInputs) -> tuple[list[tuple[float, str, str]], int]:
    """Return ``(share, image, channel)``, the largest first, and how many are not known."""
    intensity, found, unknown = inputs.findings.intensity, [], 0
    for s in () if intensity is None else intensity.summaries:
        for channel, share in zip(s.channels, s.saturated_fraction, strict=True):
            if share is None:
                unknown += 1
            else:
                found.append((float(share), s.source_relative_path, channel))
    return sorted(found, key=lambda f: (-f[0], f[1], f[2])), unknown


def percent(share: float) -> str:
    """Return a share as a percentage that is 0 only when nothing is saturated."""
    if share == 0:
        return "0 %"
    return "less than 0.001 %" if share < 1e-5 else f"{100 * share:.2g} %"


def saturation_line(inputs: PageInputs) -> str:
    """Return the most saturated image in one sentence; empty when no share is known."""
    found, unknown = _shares(inputs)
    if not found:
        return ""
    share, path, channel = found[0]
    if share == 0:
        text = "No pixel is at the highest value the files can hold"
        if unknown:
            text += f", in the {len(found)} of {len(found) + unknown} image channels where this "
            text += "can be told"
        return f"{text}. {FEWER_BITS}"
    return (
        f"Saturated pixels: at most {percent(share)} of an image ({path.rsplit('/', 1)[-1]}, "
        f"{channel})."
    )


def saturation_html(inputs: PageInputs) -> str:
    """Return the table of the saturated share of every image and channel, the largest first."""
    found, unknown = _shares(inputs)
    if not found:
        return ""
    some = [f for f in found if f[0] > 0]
    note = (
        "The share of all pixels of the image that are at the highest value the files can hold, "
        "the empty background included. Where a stain covers little of the image, the share of "
        "the stain itself is larger. "
    )
    note += (
        f"The other {len(found) - len(some):,} of {len(found):,} image channels have none."
        if some
        else f"None of the {len(found):,} image channels has one."
    )
    if unknown:
        note += f" In {unknown:,} it cannot be told (decimal numbers, or no pixel value)."
    note += f" {FEWER_BITS}"
    body = "<h3>Saturated pixels in every image</h3>"
    if some:
        rows = [(path, channel, percent(share)) for share, path, channel in some]
        body += table_html(
            ("image", "channel", "saturated pixels"),
            rows[:SHOWN],
            numeric=(2,),
            total=len(rows),
            where="plane_histograms.parquet",
        )
    return body + f'<p class="note">{esc(note)}</p>'


__all__ = ["saturation_html", "saturation_line"]
