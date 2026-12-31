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
from .intensity import describe_settings
from .manifest_volume import VOLUME
from .report_kit import list_html, note_html
from .report_page_findings import flagged_measures, shared_shifts, standing_out
from .report_page_front import in_named_series
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_image_checks import twice_text, zero_text
from .report_page_listed import smaller_text
from .report_page_measures import measures_html
from .report_page_model import PageInputs, Part
from .report_page_pair import pair_figure
from .report_page_plots import Figures
from .report_page_repeats import measures_note
from .report_page_saturation import glass_line, saturation_html, saturation_line
from .report_page_shots import copy_shots, cut_flags, image_flags
from .report_page_svg import image_map

say = texts("images")


def _messages(inputs: PageInputs, code: str) -> list[str]:
    """Return what the check of brightness noted under ``code``."""
    intensity = inputs.findings.intensity
    return [i.message for i in (intensity.notes if intensity else ()) if i.code == code]


def focus_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the measures of sharpness: no check judges them yet."""
    return Part(details=measures_html(inputs, figures, sharpness=True))


def bright_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the image cut off most, its cut pixels in colour, and every image's share."""
    flags, _ = cut_flags(inputs)
    pair = pair_figure(inputs, "bright", flags, say("cut_pixels"))
    lines = [saturation_line(inputs), glass_line(inputs), say("zeros", said=zero_text(inputs))]
    lines += _messages(inputs, SATURATION_NOT_ASSESSABLE)
    details = list_html([line for line in lines if line]) + saturation_html(inputs)
    return Part("", *pair, details)


def unlike_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the images unlike the others of their repeat, then every image in one map."""
    intensity, details = inputs.findings.intensity, ""
    planes = any(f.image_kind != VOLUME for f in inputs.manifest.files)
    if intensity is None or not planes:
        return Part(details=measures_html(inputs, figures, sharpness=False))
    pair = pair_figure(inputs, "unlike", image_flags(inputs), measures_note(intensity))
    shifts, moving = shared_shifts(inputs, intensity), in_named_series(inputs)
    named = {i.path for i in standing_out(intensity)} - moving
    reading = say("map_how"), say("map_assumes")
    first = shifts[0].channel if shifts else None
    measured = flagged_measures(intensity, shifts)
    details += image_map(inputs, intensity, measured, first, named, reading)
    if smaller := smaller_text(inputs.findings.smaller, inputs.limits):
        details += note_html(smaller)
    details += list_html(_messages(inputs, IMAGE_OUTLIER_NOT_ASSESSABLE), say("no_verdict"))
    details += note_html(say("limits_used", limits=describe_settings(intensity.settings)))
    return Part("", *pair, details + measures_html(inputs, figures, sharpness=False))


def twice_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the images that are there twice, side by side."""
    items = [
        Shown(inputs.pictures.get(shot.key), shot.path.rpartition("/")[0] or say("top"))
        for pair in copy_shots(inputs)
        for shot in pair
    ]
    legend = pictures_legend(say("twice"), items, say("twice_how"))
    return Part("", gallery(items, "two"), legend, note_html(twice_text(inputs)))


__all__ = ["bright_part", "focus_part", "twice_part", "unlike_part"]
