"""How much of each image is saturated, on the report page (design ``html-report.md`` section 3b).

The recorded share of pixels at the highest value the pixel type holds, of every image, also when
it is under the limit of the warning: "no warning" is then never read as "no saturated pixel", or
as "not looked at". Pure: the shares are normalization's (:class:`ImageSummary`).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from statistics import median

import numpy as np
from morphobricks_normalization.issues import SATURATED_IMAGE

from ._report_text import texts
from .camera_limit import BELOW, LEAST_PIXELS, PILE
from .image_type import RGB
from .intensity import SATURATED_SIGNAL
from .manifest_files import FileEntry
from .report_kit import list_html, note_html, table_html
from .report_page_decided import Decided
from .report_page_design import named, short_names
from .report_page_model import About, Action, PageInputs
from .signal_checks import FIELD, recorded_tissue
from .size_checks import role_size
from .stack_sum import summed
from .validation import plural

say = texts("saturation")

LISTED = 10
"""Images the card names at most."""
SHOWN = 500
"""Rows of the table at most; the histogram table has them all."""


GLASS = say("glass")
WHITE = 200
"""Level of the empty glass (of 255) from which it is called white."""


def _shares(inputs: PageInputs) -> tuple[list[tuple[float, str, str]], int]:
    """Return ``(share, image, channel)``, the largest first, and how many are not known.

    Nothing of Z-stacks: no pixel of a sum is at the highest value, and each slice is counted.
    """
    intensity, found, unknown = inputs.findings.intensity, [], 0
    if summed(inputs.run_report):
        return [], 0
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


def _most_first(inputs: PageInputs, found: list[tuple[float, str, str]]) -> list[tuple]:
    """Return the rows of :func:`_shares`, the largest share of the signal first, where judged."""
    of = _of_signal(inputs)
    return sorted(found, key=lambda f: -(of.get(f[1:], (0.0, None))[1] or 0.0))


def most_saturated(inputs: PageInputs) -> tuple[str, str, float, float | None] | None:
    """Return the image and channel with most of its signal saturated; None when none is.

    As ``(image, channel, share of the image, share of its signal)``. Not of colour images, whose
    empty glass is at the highest value.
    """
    found = [] if inputs.manifest.image_type == RGB else _shares(inputs)[0]
    if not found or found[0][0] == 0:
        return None
    share, path, channel = _most_first(inputs, found)[0]
    return path, channel, share, _of_signal(inputs).get((path, channel), (0.0, None))[1]


def deciding_shares(inputs: PageInputs) -> list[tuple[str, dict[str, Decided], float]]:
    """Return what decides, in percent, by image: of its signal, then of all its pixels.

    Each as ``(key of the plot, values, limit)``, of the channel with the largest share. Nothing
    for colour images, which no limit is for.
    """
    intensity, shares = inputs.findings.intensity, _shares(inputs)[0]
    if intensity is None or inputs.manifest.image_type == RGB or not shares:
        return []
    of = _of_signal(inputs)  # recorded of the images with saturated pixels only
    signal = [(of.get((p, c), (0.0, None))[1] if s else 0.0, p, c) for s, p, c in shares]
    signal = [found for found in signal if found[0] is not None]
    found = []
    for key, code, values, limit in (
        ("signal", SATURATED_SIGNAL, signal, inputs.limits.saturated_signal_limit),
        ("whole", SATURATED_IMAGE, shares, intensity.settings.saturation_limit),
    ):
        named = {p for i in intensity.warnings if i.code == code for p in i.items}
        most: dict[str, tuple[float, str]] = {}
        for share, path, channel in values:
            most[path] = max(most.get(path, (-1.0, "")), (share, channel))
        decided = {p: Decided(100 * v, c, p in named) for p, (v, c) in most.items()}
        found.append((key, decided, 100 * limit))
    return found


def percent(share: float) -> str:
    """Return a share as a percentage that is 0 only when nothing is saturated."""
    if share == 0:
        return "0 %"
    if share >= 0.995:
        return "100 %" if share == 1 else say("more_99")
    return say("less_0_001") if share < 1e-5 else f"{100 * share:.2g} %"


def _whole(value: float) -> str:
    """Return a pixel value: whole numbers in full, others with 6 digits."""
    return f"{value:,.0f}" if value == int(value) else f"{value:.6g}"


def highest_line(inputs: PageInputs) -> str:
    """Return the highest value of each channel in one sentence; empty when not known."""
    found = inputs.groups.highest
    if not found:
        return ""
    of = {s.dtype for s in inputs.findings.intensity.summaries} if inputs.findings.intensity else ()
    most = [np.iinfo(d).max for d in of if np.dtype(d).kind in "iu"]
    limit = say("of_the_most", most=most[0]) if len(of) == len(most) == 1 else ""
    return say(
        "highest_value", named=named([f"{h.channel} {_whole(h.value)}" for h in found]), limit=limit
    )


def _piled(inputs: PageInputs) -> str:
    """Return at which values of a camera pixels pile up, and where; empty when at none."""
    found = inputs.groups.limits
    if not found:
        return ""
    values = " and ".join(f"{limit:,}" for limit in sorted({f.limit for f in found}))
    return say(
        "piled",
        values=values,
        n=len({f.path for f in found}),
        sorted=named(sorted({f.channel for f in found})),
    )


def _glass(inputs: PageInputs) -> dict[str, Mapping[str, float]]:
    """Return the recorded level of the empty glass, by image and colour, where it was found."""
    images = {f.relative_path: f.channel_ids for f in inputs.manifest.files}
    known = recorded_tissue((inputs.run_report or {}).get(FIELD), images)
    return {p: t.glass for p, t in known.items() if t.glass_found is True}


def grey_glass(inputs: PageInputs) -> str:
    """Return that the empty glass is not white, for the section on tissue; else empty."""
    usual = [
        median(values)
        for values in zip(*(g.values() for g in _glass(inputs).values()), strict=True)
    ]
    if not usual or min(usual) >= WHITE:
        return ""
    return say("glass_grey", low=min(usual), high=max(usual))


def glass_line(inputs: PageInputs) -> str:
    """Return the recorded level of the empty glass of a bright-field run; else empty."""
    if inputs.manifest.image_type != RGB or not (levels := _glass(inputs)):
        return ""
    images = inputs.manifest.files
    ids = [c for c in ("R", "G", "B") if all(c in g for g in levels.values())]
    middle = ", ".join(f"{c} {median(g[c] for g in levels.values()):.0f}" for c in ids)
    text = say("glass_level", middle=middle)
    if len(levels) > 1:
        lowest = min(sorted(levels), key=lambda p: min(levels[p].values()))
        name = lowest.rsplit("/", 1)[-1]
        text += say("glass_lowest", values=min(levels[lowest].values()), name=name)
    if (without := len(images) - len(levels)) > 0:
        text += say("glass_not_known", without=without)
    return say("glass_pictures", text=text)


def saturation_line(inputs: PageInputs) -> str:
    """Return the most saturated image in one sentence; empty when no share is known."""
    found, unknown = _shares(inputs)
    if not found or inputs.manifest.image_type == RGB:  # the glass: nothing about the stain
        return ""
    if found[0][0] == 0:
        if piled := _piled(inputs):
            return piled
        text = say("none") if unknown == 0 else ""
        if unknown:
            text = say("none_where", n=len(found), total=len(found) + unknown)
        return f"{text} {highest_line(inputs)}".strip()
    signal = any(s for _, s in _of_signal(inputs).values())
    whole, path, channel = _most_first(inputs, found)[0]
    share = _of_signal(inputs).get((path, channel), (0.0, None))[1] if signal else whole
    entry = next(f for f in inputs.manifest.files if f.relative_path == path)
    text = say(
        "most_saturated",
        most=percent(share),
        of=say("of_what")[signal],
        image=short_names(inputs, [path])[0],
        channel=channel,
        n=_pixels(entry, whole),
        all_times=say("times_together", times=entry.t_count) if entry.t_count > 1 else "",
    )
    text += say(
        "limits",
        signal=percent(inputs.limits.saturated_signal_limit),
        image=percent(inputs.findings.intensity.settings.saturation_limit),
    )
    return f"{text} {_piled(inputs)}".rstrip()


def _pixels(entry: FileEntry, share: float) -> int:
    """Return how many pixels of one channel ``share`` is, over all slices and time points."""
    height, width = role_size(entry.shape, entry.roles)
    return round(share * height * width * entry.z_count * entry.t_count)


def saturation_html(inputs: PageInputs) -> str:
    """Return the table of the saturated share of every image and channel, the largest first."""
    found, unknown = _shares(inputs)
    if not found:
        return ""
    some = [f for f in found if f[0] > 0]
    note = say("share_image")
    if inputs.manifest.image_type != RGB:
        note += say("share_small_stain")
    signal = _of_signal(inputs)
    note += say("share_signal") if signal else ". "
    note += (
        say("every_channel")
        if len(some) == len(found)
        else say("others_none", n=len(found) - len(some), found=len(found))
        if some
        else say("none_at_all", n=len(found))
    )
    if inputs.manifest.image_type == RGB:
        note += f" {GLASS if some else ''}".rstrip()
    else:
        kept = say("not_z_stacks") if inputs.stacks != type(inputs.stacks)() else ""
        note += f" {say('camera_note', kept=kept)}"
    if unknown:
        note += say("cannot_tell", unknown=unknown)
    body = f"<h3>{say('saturated_pixels_every_image')}</h3>"
    if some:
        rows = [
            (path, channel, percent(share), *_signal_cells(signal.get((path, channel))))
            for share, path, channel in _most_first(inputs, some)
        ]
        body += table_html(
            say("columns"),
            rows[:SHOWN],
            numeric=(2, 3, 4),
            total=len(rows),
            where="discovery_report.json" if signal else "plane_histograms.parquet",
        )
    return body + note_html(note)


def range_table(inputs: PageInputs) -> str:
    """Return how much of the range of the files each channel uses.

    In the usual image, by its high percentile, and up to the highest value of all. Never judged.
    The range is that of the pixel type; empty for decimal numbers.
    """
    dtype = np.dtype(inputs.manifest.dtype)
    if inputs.manifest.image_type == RGB or not inputs.groups.highest or dtype.kind not in "iu":
        return ""
    most = np.iinfo(dtype).max
    intensity, high = inputs.findings.intensity, defaultdict(list)
    for s in intensity.summaries if intensity is not None else ():
        for channel, value in zip(s.channels, s.p_high, strict=True):
            if value is not None:
                high[channel].append(value)
    usual = {c: f"{100 * median(values) / most:.3g} %" for c, values in high.items()}
    rows = [
        (h.channel, usual.get(h.channel, "-"), f"{100 * h.value / most:.3g} %", _whole(h.value),
         "-" if h.pixels is None else f"{h.pixels:,}", h.path)
        for h in inputs.groups.highest
    ]  # fmt: skip
    percentile = intensity.high_percentile if intensity is not None else 0
    note = say("range_note", most=int(most), percentile=percentile)
    table = table_html(say("range_columns"), rows, numeric=(1, 2, 3, 4))
    return f"<h3>{say('range_title')}</h3>{note_html(note)}{table}"


def saturated(inputs: PageInputs) -> list[tuple[float, str, str, float, float | None]]:
    """Return the image channels either saturation check names, the largest share first.

    Each as ``(share judged, image, channel, share of the image, share of its signal)``.
    """
    intensity = inputs.findings.intensity
    codes = {SATURATED_IMAGE, SATURATED_SIGNAL}
    warnings = () if intensity is None else intensity.warnings
    named = {(path, i.channel) for i in warnings if i.code in codes for path in i.items}
    signal, lines = _of_signal(inputs), []
    for share, path, channel in _shares(inputs)[0]:
        if (path, channel) in named:
            of_signal = signal.get((path, channel), (0.0, None))[1]
            lines.append((share if of_signal is None else of_signal, path, channel, share,
                          of_signal))  # fmt: skip
    return sorted(lines, key=lambda line: (-line[0], line[1], line[2]))


def share_text(share: float, of_signal: float | None, short: bool = False) -> str:
    """Return how much of an image is saturated, in words; ``short``: of its signal only."""
    if of_signal is None:
        return say("whole_image", share=percent(share))
    signal = say("of_signal", of_signal=percent(of_signal))
    return signal if short else f"{signal}, {say('whole_image', share=percent(share))}"


def saturation_card(inputs: PageInputs) -> list[Action]:
    """Return one finding for the images either saturation check names; none without any."""
    lines = saturated(inputs)
    if not lines:
        return []
    items = [f"{path}, {channel}: {share_text(*of)}" for _, path, channel, *of in lines[:LISTED]]
    more = len(lines) - LISTED
    items += [say("more_in_table", more=more)] if more > 0 else []
    paths, entries = (
        {line[1] for line in lines},
        {f.relative_path: f for f in inputs.manifest.files},
    )
    images = plural(len(paths), "image")
    pixels = sum(_pixels(entries[path], share) for _, path, _, share, _ in lines if path in entries)
    return [
        Action(
            **say("card", images=images, n=pixels),
            body=list_html(items),
            about=About(
                SATURATED_SIGNAL,
                images=tuple(line[1] for line in lines),
                channels=tuple(line[2] for line in lines),
            ),
        )
    ]


def camera_card(inputs: PageInputs) -> list[Action]:
    """Return the card on images cut off at a camera's highest value; none without any."""
    found = inputs.groups.limits
    if not found:
        return []
    images = plural(len({f.path for f in found}), "image")
    named = " and ".join(f"{limit:,}" for limit in sorted({f.limit for f in found}))
    items = [
        f"{f.path}, {f.channel}: {plural(f.pixels, 'pixel')} at {f.limit:,}" for f in found[:LISTED]
    ]
    more = len(found) - LISTED
    items += [say("more", more=more)] if more > 0 else []
    return [
        Action(
            **say("camera", named=named, images=images),
            body=list_html(
                items,
                note=say("camera_note_limits", least_pixels=LEAST_PIXELS, pile=PILE, below=BELOW),
            ),
            about=About(
                "cut_at_camera_limit",
                images=tuple(f.path for f in found),
                channels=tuple(f.channel for f in found),
            ),
        )
    ]


def _signal_cells(found: tuple[float, float | None] | None) -> tuple[str, str]:
    """Return the two cells about an image channel's signal; "-" where it was not measured."""
    if found is None:
        return "-", "-"
    above, share = found
    return say("not_judged") if share is None else percent(share), percent(above)


__all__ = [
    "camera_card",
    "deciding_shares",
    "glass_line",
    "grey_glass",
    "highest_line",
    "most_saturated",
    "range_table",
    "saturated",
    "saturation_card",
    "saturation_html",
    "saturation_line",
    "share_text",
]
