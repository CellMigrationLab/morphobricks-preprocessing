"""How much of each image is saturated, on the report page (design ``html-report.md`` section 3b).

The recorded share of pixels at the highest value the pixel type holds, of every image, also when
it is under the limit of the warning: "no warning" is then never read as "no saturated pixel", or
as "not looked at". Pure: the shares are normalization's (:class:`ImageSummary`).
"""

from __future__ import annotations

from morphobricks_normalization.issues import SATURATED_IMAGE

from .camera_limit import BELOW, LEAST_PIXELS, PILE
from .image_type import RGB
from .intensity import SATURATED_SIGNAL
from .report_kit import esc, table_html
from .report_page_model import Action, PageInputs
from .signal_checks import FIELD
from .validation import plural

LISTED = 10
"""Images the card names at most."""
SHOWN = 500
"""Rows of the table at most; the histogram table has them all."""


GLASS = (
    "These are colour images: bare, white glass can be at the highest value in all three colours, "
    "which says nothing about the stains. Where one colour has a larger share than the others, "
    "some pixels are at it in some colours only: tinted glass, or a strong stain whose colour is "
    "cut off. No image is flagged for either."
)


def _fewer_bits(inputs: PageInputs) -> str:
    """Return what is said wherever the page speaks of the highest value a file can hold."""
    kept = " (not in the Z-stacks)" if inputs.stacks != type(inputs.stacks)() else ""
    return (
        "A camera with fewer bits than the files saturates below that value (a 12-bit camera at "
        "4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these "
        f"values multiplied to fill 16 bits{kept}. Look at the highest value of each channel in "
        "Fiji too."
    )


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


def _of_signal(inputs: PageInputs) -> dict[tuple[str, str], tuple[float, float | None]]:
    """Return the recorded share of the image that is signal, and the saturated share of it."""
    recorded = ((inputs.run_report or {}).get(FIELD) or {}).get("saturation") or {}
    return {
        (i["image"], i["channel"]): (i["signal_fraction"], i["saturated_signal_fraction"])
        for i in recorded.get("images", ())
    }


def percent(share: float) -> str:
    """Return a share as a percentage that is 0 only when nothing is saturated."""
    if share == 0:
        return "0 %"
    if share >= 0.995:
        return "100 %" if share == 1 else "more than 99 %"
    return "less than 0.001 %" if share < 1e-5 else f"{100 * share:.2g} %"


def saturation_line(inputs: PageInputs) -> str:
    """Return the most saturated image in one sentence; empty when no share is known."""
    found, unknown = _shares(inputs)
    if not found or inputs.manifest.image_type == RGB:  # the glass: nothing about the stain
        return ""
    share, path, channel = found[0]
    if share == 0:
        text = "No pixel is at the highest value the files can hold"
        if unknown:
            text += f", in the {len(found)} of {len(found) + unknown} image channels where this "
            text += "can be told"
        return f"{text}. {_fewer_bits(inputs)}"
    most = percent(share) if share < 1e-5 else f"at most {percent(share)}"
    text = (
        f"Saturated pixels: {most} of an image ({path.rsplit('/', 1)[-1]}, "
        f"{channel}{_all_times(inputs, path)})"
    )
    signal = [(s, key) for key, (_, s) in _of_signal(inputs).items() if s is not None]
    if not signal:
        return f"{text}."
    most, (image, name) = max(signal, key=lambda found: (found[0], found[1]))
    if (image, name) == (path, channel):
        return f"{text}, {percent(most)} of its signal."
    return f"{text}, and {percent(most)} of the signal ({image.rsplit('/', 1)[-1]}, {name})."


def _all_times(inputs: PageInputs, path: str) -> str:
    """Return that a movie's share is of all its time points; empty for any other image."""
    times = next((f.t_count for f in inputs.manifest.files if f.relative_path == path), 1)
    return f"; its {times} time points together, one alone can have more" if times > 1 else ""


def saturation_html(inputs: PageInputs) -> str:
    """Return the table of the saturated share of every image and channel, the largest first."""
    found, unknown = _shares(inputs)
    if not found:
        return ""
    some = [f for f in found if f[0] > 0]
    note = (
        "The share of all pixels of the image that are at the highest value the files can hold, "
        "the empty background included"
    )
    if inputs.manifest.image_type != RGB:
        note += (
            ". Where a stain covers little of the image, the share of the stain itself is larger"
        )
    signal = _of_signal(inputs)
    note += (
        ": the share of the signal, the pixels above the image's own threshold (Otsu). It is not "
        "judged where less than 0.1 % of the image is signal. "
        if signal
        else ". "
    )
    note += (
        "Every image channel measured has some."
        if len(some) == len(found)
        else f"The other {len(found) - len(some):,} of {len(found):,} image channels have none."
        if some
        else f"None of the {len(found):,} image channels has one."
    )
    if inputs.manifest.image_type == RGB:
        note += f" {GLASS if some else ''}".rstrip()
    else:
        note += f" {_fewer_bits(inputs)}"
    if unknown:
        note += f" In {unknown:,} it cannot be told (decimal numbers, or no pixel value)."
    body = "<h3>Saturated pixels in every image</h3>"
    if some:
        rows = [
            (path, channel, percent(share), *_signal_cells(signal.get((path, channel))))
            for share, path, channel in some
        ]
        body += table_html(
            (
                "image",
                "channel",
                "saturated, of the image",
                "saturated, of its signal",
                "signal, of the image",
            ),
            rows[:SHOWN],
            numeric=(2, 3, 4),
            total=len(rows),
            where="discovery_report.json" if signal else "plane_histograms.parquet",
        )
    return body + f'<p class="note">{esc(note)}</p>'


def saturation_card(inputs: PageInputs) -> list[Action]:
    """Return one card for the images either saturation check names; none without any."""
    intensity = inputs.findings.intensity
    codes = {SATURATED_IMAGE, SATURATED_SIGNAL}
    warnings = () if intensity is None else intensity.warnings
    named = {(path, i.channel) for i in warnings if i.code in codes for path in i.items}
    if not named:
        return []
    signal, lines = _of_signal(inputs), []
    for share, path, channel in _shares(inputs)[0]:
        if (path, channel) in named:
            of_signal = signal.get((path, channel), (0.0, None))[1]
            lines.append((share if of_signal is None else of_signal, path, channel, share,
                          of_signal))  # fmt: skip
    lines.sort(key=lambda line: (-line[0], line[1], line[2]))
    items = "".join(
        f"<li>{esc(path)}, {esc(channel)}: "
        + ("" if of_signal is None else f"{percent(of_signal)} of the signal, ")
        + f"{percent(share)} of the whole image</li>"
        for _, path, channel, share, of_signal in lines[:LISTED]
    )
    more = len(lines) - LISTED
    items += f"<li>and {more} more, in the table under “Images to check”</li>" if more > 0 else ""
    images = plural(len({path for path, _ in named}), "image")
    return [
        Action(
            "check",
            f"Saturated signal in {images}",
            "Many of the brightest pixels are at the highest value the files can hold, so their "
            "true brightness is lost. The signal is what is brighter than the image's own "
            "threshold; the empty background is left out.",
            (
                "Do not compare how bright this stain is in these images. Shape and position can "
                "still be measured.",
                "If you image again: lower the exposure or the laser power until no pixel is at "
                "the highest value.",
            ),
            f"<ul>{items}</ul>",
            ("images",),
        )
    ]


def camera_card(inputs: PageInputs) -> list[Action]:
    """Return the card on images cut off at a camera's highest value; none without any."""
    found = inputs.groups.limits
    if not found:
        return []
    images = plural(len({f.path for f in found}), "image")
    named = " and ".join(f"{limit:,}" for limit in sorted({f.limit for f in found}))
    items = "".join(
        f"<li>{esc(f.path)}, {esc(f.channel)}: {plural(f.pixels, 'pixel')} at {f.limit:,}</li>"
        for f in found[:LISTED]
    )
    more = len(found) - LISTED
    items += f"<li>and {more} more</li>" if more > 0 else ""
    return [
        Action(
            "check",
            f"Brightness may be cut off at {named} in {images}",
            f"The highest value there is exactly {named}, the highest a 10-, 12- or 14-bit camera "
            "gives, and pixels pile up at it. Their true brightness is then lost, although the "
            "files could hold higher values.",
            (
                "Look up how many bits the camera had: 1,023 is 10 bits, 4,095 is 12, 16,383 is "
                "14 (65,472, 65,520 and 65,532 where the values were multiplied to fill 16 bits).",
                "If it is the camera's limit, do not compare how bright this stain is in these "
                "images. Shape and position can still be measured.",
                "If you image again: lower the exposure or the laser power.",
            ),
            f'<ul>{items}</ul><p class="note">Named when the highest value of a plane is one of '
            f"these, with {LEAST_PIXELS} pixels or more at it and more than {PILE} times the mean "
            f"number at each of the {BELOW} values below. These limits are provisional. Images "
            "kept as Z-stacks are not looked at.</p>",
            ("images",),
            f"{images} may be cut off at the highest value of the camera",
        )
    ]


def _signal_cells(found: tuple[float, float | None] | None) -> tuple[str, str]:
    """Return the two cells about an image channel's signal; "-" where it was not measured."""
    if found is None:
        return "-", "-"
    above, share = found
    return "not judged" if share is None else percent(share), percent(above)


__all__ = ["camera_card", "saturation_card", "saturation_html", "saturation_line"]
