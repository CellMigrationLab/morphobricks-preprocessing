"""The report page's sections on single images: focus, saturation, images unlike the others, copies.

Each function returns the :class:`.report_page_model.Part` of one section. The images a check names
are drawn by :mod:`.report_page_pair`, the same way in every one. Pure.
"""

from __future__ import annotations

import cmath
import math
from collections import Counter
from collections.abc import Collection

from morphobricks_normalization.issues import (
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    SATURATION_NOT_ASSESSABLE,
)

from ._report_text import texts
from .image_checks import beside_text, image_checks
from .image_checks_model import Flag
from .image_type import RGB
from .intensity import describe_settings
from .manifest_volume import VOLUME
from .report_kit import list_html, note_html
from .report_page_design import (
    by_reason,
    named_projections,
    planes_projected,
    sample_text,
    short_names,
)
from .report_page_design import named as listed
from .report_page_findings import flagged_measures, shared_shifts
from .report_page_gallery import Shown, gallery, names_more, pictures_legend
from .report_page_image_checks import flag_table, stands_out_table, zero_images, zero_text
from .report_page_listed import smaller_text
from .report_page_measures import measures_html
from .report_page_model import ALL_IMAGES, NO_REPEATS, PageInputs, Part
from .report_page_pair import pair_figure
from .report_page_plots import Figures
from .report_page_repeats import measures_note
from .report_page_saturation import glass_line, saturated, saturation_html, saturation_line
from .report_page_shots import check_flags, cut_flags, sharp_flags, twice_flags, twice_shots
from .report_page_svg import image_map
from .size_checks import role_size
from .stack_sum import summed

say = texts("images")

WHOLE = 0.9
"""Two images share this part of a field or more: the whole one, so no edge is drawn on them."""


def _messages(inputs: PageInputs, code: str) -> list[str]:
    """Return what the check of brightness noted under ``code``."""
    intensity = inputs.findings.intensity
    notes = intensity.notes if intensity else ()
    return by_reason(inputs, [i.message for i in notes if i.code == code])


def focus_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the least sharp image beside a typical one, also when it is sharp enough."""
    checks = image_checks(inputs)
    calm = "" if checks.less_sharp.flags else say("least_sharp")
    pair = pair_figure(inputs, "focus", sharp_flags(inputs), calm=calm)
    details = ""
    if table := flag_table(inputs, checks.less_sharp_in_one_channel):
        details = f"<h3>{say('one_channel')}</h3>"
        details += note_html(beside_text(checks.less_sharp_in_one_channel)) + table
    details += measures_html(inputs, figures, sharpness=True)
    several = any(len(f.channel_ids) > 1 for f in inputs.manifest.files)
    answer = beside_text(checks.less_sharp) if checks.less_sharp.checked and several else ""
    return Part(answer, *pair, details)


def bright_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the image cut off most, its cut pixels in colour, and every image's share."""
    flags, _ = cut_flags(inputs)
    pair = pair_figure(inputs, "bright", flags, say("cut_pixels"))
    lines = [glass_line(inputs), say("zeros", said=zero_text(inputs))]
    lines += _messages(inputs, SATURATION_NOT_ASSESSABLE)
    details = list_html([line for line in lines if line]) + saturation_html(inputs)
    answer = saturation_line(inputs)
    if named_projections(inputs) or any(n > 1 for n in planes_projected(inputs)):
        answer += f" {say('of_projection')}"
    if len(saturated(inputs)) and zero_images(inputs):
        answer += f" {say('both_ends')}"
    return Part(answer.strip(), *pair, details)


def _one_well(inputs: PageInputs, paths: Collection[str]) -> str:
    """Return the well or dish that holds half of the images named or more; "" without one."""
    of = Counter(f.labels for f in inputs.manifest.files if f.relative_path in paths)
    labels, n = of.most_common(1)[0] if of else (None, 0)
    if n < 2 or 2 * n < len(paths) or len(of) < 2 and len(paths) < 3:
        return ""
    return say("one_well", n=n, total=len(paths), place=", ".join(inputs.place(labels)))


def unlike_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the images unlike the others of their repeat, then every image in one map."""
    intensity, details = inputs.findings.intensity, ""
    planes = any(f.image_kind != VOLUME for f in inputs.manifest.files)
    if intensity is None or not (planes or summed(inputs.run_report)):
        return Part(details=measures_html(inputs, figures, sharpness=False))
    flags = check_flags(inputs, image_checks(inputs).unlike)
    pair = pair_figure(inputs, "unlike", flags, measures_note(intensity))
    shifts, named = shared_shifts(inputs, intensity), {flag.images[0] for flag, _ in flags}
    reading = say("map_how"), say("map_assumes")
    first = flags[0][0].channel if flags else None
    measured = flagged_measures(intensity, shifts)
    checked = named if named or image_checks(inputs).unlike.checked else None
    details += image_map(inputs, intensity, measured, first, checked, reading)
    if table := stands_out_table(inputs):
        details += f"<h3>{say('stands_out')}</h3>{note_html(say('stands_out_note'))}{table}"
    if smaller := smaller_text(inputs.findings.smaller, inputs.limits):
        details += note_html(smaller)
    if loose := {sample_text(inputs, path) for path in image_checks(inputs).unlike.loose}:
        details += note_html(say("no_standard", where=listed(sorted(loose))))
    details += list_html(_messages(inputs, IMAGE_OUTLIER_NOT_ASSESSABLE), say("no_verdict"))
    details += note_html(say("limits_used", limits=describe_settings(intensity.settings)))
    answer = beside_text(image_checks(inputs).unlike) if flags else ""
    answer = f"{answer} {_one_well(inputs, named)}".strip()
    details += measures_html(inputs, figures, sharpness=False)
    if inputs.manifest.image_type == RGB:  # the page has no section on the focus
        details += measures_html(inputs, figures, sharpness=True)
    return Part(answer, *pair, details)


def _edges(inputs: PageInputs, flag: Flag) -> tuple[tuple, tuple]:
    """Return on each image of a pair the edge of the other, where only a part is in both."""
    of = {f.relative_path: role_size(f.shape, f.roles) for f in inputs.manifest.files
          if f.relative_path in flag.images}  # fmt: skip
    if flag.spots is None or flag.spots["share"] >= WHOLE and len({*of.values()}) == 1:
        return (), ()
    degrees, x, y = flag.spots["onto"]
    turn, start = cmath.rect(1, math.radians(degrees)), complex(x, y)
    (high, wide), (other_high, other_wide) = (of[path] for path in flag.images)

    def corners(high: int, wide: int) -> list[complex]:
        return [0j, complex(wide, 0), complex(wide, high), complex(0, high)]

    on_first = [(p - start) / turn for p in corners(other_high, other_wide)]
    on_second = [p * turn + start for p in corners(high, wide)]
    return (
        tuple((p.real / wide, p.imag / high) for p in on_first),
        tuple((p.real / other_wide, p.imag / other_high) for p in on_second),
    )


def _place(inputs: PageInputs, path: str) -> str:
    """Return the condition, the repeat, the well or dish and the name of an image of a pair."""
    labels = next(f.labels for f in inputs.manifest.files if f.relative_path == path)
    place = [p for p in inputs.place(labels) if p not in (ALL_IMAGES, NO_REPEATS)]
    return ", ".join([*place, *short_names(inputs, [path])])


def twice_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the images that are there twice, side by side."""
    items = [
        Shown(inputs.pictures.get(shot.key), _place(inputs, shot.path), said, edge=edge)
        for flag, score, pair in twice_shots(inputs)
        for shot, said, edge in zip(pair, (score, ""), _edges(inputs, flag), strict=True)
    ]  # fmt: skip
    checks = image_checks(inputs)
    every = sum(len(r.flags) for r in (checks.same_file, checks.same_pixels, checks.same_field))
    how = say("twice_how") + (say("twice_edge") if any(i.edge for i in items) else "")
    title = say("twice", n=len(items) // 2)
    seen = {flag.channel for flag, *_ in twice_shots(inputs) if flag.spots and flag.channel}
    title += say("twice_compared", channels=listed(sorted(seen))) if seen else ""
    field = checks.same_field
    details = note_html(beside_text(field)) if field.checked else ""
    figure = gallery(items, "two")
    if 0 < len(items) < 2 * every:
        rest = [" = ".join(flag.images) for flag in twice_flags(inputs)[len(items) // 2 :]]
        figure += names_more(say("twice_some", shown=len(items) // 2, total=every), rest)
    return Part("", figure, pictures_legend(title, items, how), details)


__all__ = ["bright_part", "focus_part", "twice_part", "unlike_part"]
