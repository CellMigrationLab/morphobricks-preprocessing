"""The report page's sections on single images: focus, saturation, images unlike the others, copies.

Each function returns the :class:`.report_page_model.Part` of one section. The images a check names
are drawn by :mod:`.report_page_pair`, the same way in every one. Pure.
"""

from __future__ import annotations

from morphobricks_normalization.issues import (
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    SATURATION_NOT_ASSESSABLE,
)

from ._report_text import texts
from .image_checks import beside_text, image_checks
from .intensity import describe_settings
from .manifest_volume import VOLUME
from .report_kit import list_html, note_html
from .report_page_findings import flagged_measures, shared_shifts
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_image_checks import flag_table, stands_out_table, zero_text
from .report_page_listed import smaller_text
from .report_page_measures import measures_html
from .report_page_model import PageInputs, Part
from .report_page_pair import pair_figure
from .report_page_plots import Figures
from .report_page_repeats import measures_note
from .report_page_saturation import glass_line, saturation_html, saturation_line
from .report_page_shots import check_flags, cut_flags, sharp_flags, twice_shots
from .report_page_svg import image_map

say = texts("images")


def _messages(inputs: PageInputs, code: str) -> list[str]:
    """Return what the check of brightness noted under ``code``."""
    intensity = inputs.findings.intensity
    return [i.message for i in (intensity.notes if intensity else ()) if i.code == code]


def focus_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the least sharp image beside a typical one, also when it is sharp enough."""
    checks = image_checks(inputs)
    calm = None if checks.less_sharp.flags else say("least_sharp")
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
    return Part(saturation_line(inputs), *pair, details)


def unlike_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the images unlike the others of their repeat, then every image in one map."""
    intensity, details = inputs.findings.intensity, ""
    planes = any(f.image_kind != VOLUME for f in inputs.manifest.files)
    if intensity is None or not planes:
        return Part(details=measures_html(inputs, figures, sharpness=False))
    flags = check_flags(inputs, image_checks(inputs).unlike)
    pair = pair_figure(inputs, "unlike", flags, measures_note(intensity))
    shifts, named = shared_shifts(inputs, intensity), {flag.images[0] for flag, _ in flags}
    reading = say("map_how"), say("map_assumes")
    first = shifts[0].channel if shifts else None
    measured = flagged_measures(intensity, shifts)
    details += image_map(inputs, intensity, measured, first, named, reading)
    if table := stands_out_table(inputs):
        details += f"<h3>{say('stands_out')}</h3>{note_html(say('stands_out_note'))}{table}"
    if smaller := smaller_text(inputs.findings.smaller, inputs.limits):
        details += note_html(smaller)
    details += list_html(_messages(inputs, IMAGE_OUTLIER_NOT_ASSESSABLE), say("no_verdict"))
    details += note_html(say("limits_used", limits=describe_settings(intensity.settings)))
    answer = beside_text(image_checks(inputs).unlike) if flags else ""
    return Part(answer, *pair, details + measures_html(inputs, figures, sharpness=False))


def twice_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the images that are there twice, side by side."""
    items = [
        Shown(inputs.pictures.get(shot.key), shot.path.rpartition("/")[0] or say("top"), said)
        for _, score, pair in twice_shots(inputs)
        for shot, said in zip(pair, (score, ""), strict=True)
    ]
    legend = pictures_legend(say("twice"), items, say("twice_how"))
    return Part("", gallery(items, "two"), legend)


__all__ = ["bright_part", "focus_part", "twice_part", "unlike_part"]
