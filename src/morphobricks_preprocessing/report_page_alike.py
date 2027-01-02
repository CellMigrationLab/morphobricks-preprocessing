"""The report page's sections on the repeats of each condition and on the conditions of a repeat.

:func:`alike_part`: how far the repeats of each condition differ (a map), then in the details every
image in each measure, the pooled distributions and the comparisons. :func:`conditions_part`: how
far the conditions differ within each repeat, then how each was imaged and its intensity. Only
differences between repeats are judged, and no test is made. Pure.
"""

from __future__ import annotations

from morphobricks_normalization.issues import REPEAT_SHIFT_NOT_ASSESSABLE

from ._report_text import texts
from .image_checks import image_checks, not_checked_texts
from .report_kit import folded, list_html, note_html
from .report_page_design import by_reason, in_conditions, left_out_note, named, undescribed_repeats
from .report_page_imaging import backgrounds, condition_names, imaging_table, setting_facts
from .report_page_model import PageInputs, Part
from .report_page_one_image import of_named_images, one_image_text, own_differences, own_shifts
from .report_page_plots import Figures
from .report_page_repeat_map import Compared, compared, condition_map, largest_ratio, repeat_map
from .report_page_repeats import (
    comparisons_table,
    fold_text,
    limit_text,
    measures_note,
    not_assessed_table,
)
from .report_page_strips import conditions_overview, repeat_strips
from .report_page_svg import fold_map

say = texts("alike")

ABOUT_ALIKE = 1.05
"""Largest fold between repeats up to which they are said to have about the same intensity."""


def alike_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the map of the repeats, and every value behind it."""
    intensity, facts = inputs.findings.intensity, []
    if intensity is None or not intensity.summaries:
        return Part(lead=(say("lead"),))
    details = repeat_strips(inputs, figures)
    left_out = left_out_note(inputs)
    details += note_html(left_out) if left_out else ""
    limit = intensity.settings.repeat_fold_limit
    details += note_html(
        say(
            "how",
            intensity=measures_note(intensity),
            limit=limit_text(limit),
            default=type(intensity.settings)().repeat_fold_limit,
        )
    )
    if not undescribed_repeats(inputs):  # else section 1 asks what the repeats are
        few = sorted(c for c, _ in intensity.conditions_with_few_repeats())
        details += note_html(say("one_repeat", names=", ".join(few))) if few else ""
        notes = [i for i in intensity.notes if i.code == REPEAT_SHIFT_NOT_ASSESSABLE]
        if len(few) < len(
            {s.condition for s in intensity.summaries}
        ):  # else the line above says it
            details += list_html(by_reason(inputs, [i.message for i in notes]))
    if why := "; ".join(not_checked_texts(image_checks(inputs).repeats_less_sharp)):
        details += note_html(say("sharpness_not", why=why))
    details += not_assessed_table(intensity)
    explained = of_named_images(inputs)
    more = comparisons_table(inputs, intensity, explained)
    if shown := fold_map(inputs, intensity, explained=explained):
        more = f"<h3>{say('by_channel')}</h3>{shown}{more}"
    details += folded(say("comparisons"), more) if more else ""
    without, most_text = one_image_text(inputs), ""
    if ratios := [c for c in intensity.comparisons if c.fold is not None]:
        most = max(ratios, key=lambda c: c.fold)
        condition = inputs.condition(most.condition)
        fold = fold_text(most, limit)
        far = say("largest", fold=fold, channel=most.channel, condition=condition)
        most_text = say("with_it", fold=fold, channel=most.channel, condition=condition)
        if not without and most not in own_differences(inputs):  # else their finding says it
            facts.append(say("about_alike") if most.fold < ABOUT_ALIKE else far)
    sharp = image_checks(inputs).repeats_less_sharp.flags
    alone = without and not (own_shifts(inputs) or own_differences(inputs) or sharp)
    clear = f"{without} {most_text}".strip() if alone else ""  # else in the details
    details = (note_html(without) if without and not alone else "") + details
    shown = repeat_map(inputs)
    return Part(tuple(facts), shown, details=details, clear=clear, lead=(say("lead"),))


def _with_controls(inputs: PageInputs, how: Compared) -> str:
    """Return each control with the conditions compared with it, in words; empty without one."""
    found: dict[str, dict[str, None]] = {}
    for (condition, _), others in how.against.items():
        found.setdefault(others[0][0], {})[inputs.condition(condition)] = None
    return "; ".join(
        say("with_control", names=in_conditions([*names]), control=inputs.condition(control))
        for control, names in found.items()
    )


def conditions_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the map of the conditions within each repeat, and how each was imaged."""
    how = compared(inputs)
    told = say("conditions", one=how.one, other=how.other, pairs=_with_controls(inputs, how))
    details, answer, lead = "", [], ()
    if how.against:
        lead = (told[{"control": "lead_control", "pair": "lead_pair"}.get(how.name, "lead")],)
    clear, shown = " ".join(setting_facts(inputs)), ""
    if imaging := imaging_table(inputs, condition_names(inputs)):
        details += f"<h3>{told['imaging']}</h3>{imaging}"
    intensity = inputs.findings.intensity
    if intensity is not None and intensity.summaries:
        details += folded(told["by_repeat"], conditions_overview(inputs))
        shown = condition_map(inputs)
        if most := largest_ratio(inputs):
            channel, measure, where, ratio = most
            said = say(
                "largest_between", channel=channel, measure=measure, where=where, ratio=ratio
            )
            answer.append(said)
    if differ := [b.channel for b in backgrounds(inputs)]:
        answer.append(say("background", channels=named(differ)))
    return Part(tuple(answer), shown, details=details, clear=clear, lead=lead)


__all__ = ["alike_part", "conditions_part"]
