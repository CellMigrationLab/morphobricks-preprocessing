"""The report page's first card: what the experiment is (design ``html-report.md`` section 3b).

- :func:`experiment_card`: the size of the images, the channels in the order of the file, the
  highest share of saturated pixels, one row per condition with its repeats, images, outlines per
  image and flagged images, and one line on what can be compared;
- :func:`names_card`: asks for channel names when the IDs are only numbers;
- :func:`channels_overview`: one image in each of its channels.

Counts and recorded values only; conditions are listed, never tested. Pure.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from statistics import median

from .description_rules import SINGLE
from .image_type import RGB
from .intensity import IMAGE_CODES, IMAGE_INTENSITY_OUTLIER
from .manifest_volume import VOLUME
from .outline_checks import Counts
from .report_kit import esc, table_html
from .report_limits import ReportLimits
from .report_page_data import pixels_line
from .report_page_design import (
    NO_CONDITION,
    channel_orders,
    named,
    picture_html,
    repeats_question,
    short_comparison,
    shown_repeats,
)
from .report_page_front import in_named_series, quality_gap, series_facts
from .report_page_illumination import light_short
from .report_page_imaging import (
    backgrounds,
    condition_names,
    in_text,
    planes_compared,
    setting_facts,
    settings_apart,
    unmeasured,
)
from .report_page_masks import mask_facts
from .report_page_model import Action, PageInputs, Shot
from .report_page_objects import count_text, object_counts, stack_counts
from .report_page_outlines import (
    doubtful_images,
    limit_text,
    missing_outlines,
    missing_title,
    never_checked,
    row_marks,
    uncovered_line,
)
from .report_page_repeats import outlier_groups
from .report_page_saturation import glass_line, saturation_line
from .report_page_size import size_text
from .validation import plural

ID = "experiment"
_NUMBERED = re.compile(r"(?:ch|c|channel)?[ _-]?\d+", re.IGNORECASE)
"""A channel ID that says only which channel it is, not what it shows."""


def flagged_images(inputs: PageInputs) -> set[str]:
    """Return the images a check flagged, without the time points only unlike their repeat."""
    intensity = inputs.findings.intensity
    warnings = () if intensity is None else intensity.warnings
    moving = in_named_series(inputs)
    return {
        item
        for i in warnings
        if i.code in IMAGE_CODES
        for item in i.items
        if i.code != IMAGE_INTENSITY_OUTLIER or item not in moving
    }


def _marks(limits: ReportLimits) -> str:
    """Return what the column on the outlines says and does not say."""
    return (
        "The last column is about the outlines only: a condition with “no warning” there can still "
        "have a card below on something else, such as its background. Many outlines may be missing "
        f"where the bright stain covers much more of the image than the outlines. "
        f"{limit_text(limits)} Not checked: too few images could be used."
    )


def _spread(values: Sequence[float]) -> str:
    """Return ``middle (lowest to highest)`` of counts; one value alone when all are equal."""
    if not values:
        return "no mask"
    low, high = min(values), max(values)
    text = count_text(median(values))
    return text if low == high else f"{text} ({count_text(low)} to {count_text(high)})"


def _table(inputs: PageInputs, counts: Sequence[Counts]) -> str:
    """Return one row per condition."""
    files, repeats = inputs.manifest.files, shown_repeats(inputs)
    checked = any(f.image_kind != VOLUME for f in files) and inputs.findings.intensity is not None
    flagged, names, rows = flagged_images(inputs), condition_names(inputs), []
    marks = row_marks(inputs, [c.name for c in counts])
    for condition in sorted({f.labels[0] for f in files}):
        mine = [f for f in files if f.labels[0] == condition]
        paths = [f.relative_path for f in mine]
        rows.append(
            (
                f"all images ({NO_CONDITION})"
                if condition == SINGLE
                else names.get(condition, condition),
                repeats[condition],
                len(mine),
                *(_spread([c.objects[p] for p in paths if p in c.objects]) for c in counts),
                "not checked" if not checked else sum(p in flagged for p in paths),
                *([marks[condition]] if marks else []),
            )
        )
    headers = (
        "condition",
        "biological repeats",
        "images",
        *(f"{c.name} per image" for c in counts),
        "images flagged",
    )
    numeric = range(1, len(headers))
    table = table_html((*headers, *(["outlines"] if marks else [])), rows, numeric=numeric)
    never = named(never_checked(inputs, [c.name for c in counts]))
    note = _marks(inputs.limits) + (f" Not checked in any condition: {never}." if never else "")
    return table + (f'<p class="note">{esc(note)}</p>' if marks else "")


def _facts(inputs: PageInputs) -> list[str]:
    """Return the images' size, their channels in stored order and the most saturated image."""
    count = plural(len(inputs.manifest.files), "image")
    found = [f"{count}. {size_text(inputs)}".rstrip()]
    if line := pixels_line(inputs.manifest.files):
        found.append(line)
    orders = channel_orders(inputs)
    if len(orders) == 1:
        ids = orders[0]
        found.append(
            f"One channel: {ids[0]}."
            if len(ids) == 1
            else f"Colour images, with the channels {', '.join(ids)}."
            if inputs.manifest.image_type == RGB
            else f"{len(ids)} channels, in the order of the file (as Fiji shows them): "
            + ", ".join(f"{i} {c}" for i, c in enumerate(ids, 1))
            + ". Elsewhere on this page the order can differ."
        )
    else:
        found.append(
            f"The channels, or their order, differ between images ({len(orders)} lists): see "
            "“Are the stains in the right order?”."
        )
    if not inputs.masks.files:
        found.append("No mask is recorded in this run.")
    found += series_facts(inputs) + setting_facts(inputs)
    if glass := glass_line(inputs):
        found.append(glass)
    if saturated := saturation_line(inputs):
        found.append(saturated)
    return found


def _one_line(inputs: PageInputs, counts: Sequence[Counts], cards: Sequence[Action]) -> str:
    """Return the experiment in one line: what can be compared, then every problem found.

    ``cards`` are the page's: those with a few words of their own (:attr:`.Action.short`) add
    them, and the line ends with how many there are, so it never sounds better than the page.
    """
    flagged, said = len(flagged_images(inputs)), [short_comparison(inputs)]
    if apart := [in_text(name) for name in settings_apart(inputs)]:
        verb = "differ" if apart[1:] or apart[0].endswith("s") else "differs"
        said.append(f"{named(apart)} {verb} between the conditions")
    if differ := backgrounds(inputs):
        said.append(f"the background of {named([b.channel for b in differ])} differs between "
                    "conditions")  # fmt: skip
    if missing := missing_outlines(inputs, [c.name for c in counts]):
        said.append(missing_title(inputs, missing).replace("Many", "many", 1))
    if astray := doubtful_images(inputs):
        said.append(f"{plural(len(astray), 'image')} whose outlines may not match")
    said += [card.short for card in cards if card.short]
    if light := light_short(inputs):
        said.append(light)
    planes = any(f.image_kind != VOLUME for f in inputs.manifest.files)
    if inputs.findings.intensity is not None and planes:
        groups, small = outlier_groups(inputs.findings.intensity)
        alone = (
            " (too few images to compare them with each other)"
            if not flagged and groups and small == groups
            else ""
        )
        said.append(f"{plural(flagged, 'image') if flagged else 'no image'} flagged{alone}")
    if gap := quality_gap(inputs):
        said.append(gap.split(":")[0].replace("Image", "image", 1))
    if unmeasured(inputs):
        said.append(
            "brightness of the Z-stacks not compared"
            if planes_compared(inputs)
            else "brightness not compared between the conditions"
        )
    if cards:
        said.append(f"{plural(len(cards), 'thing')} to look at in all, listed below")
    return "; ".join(said)


def experiment_card(inputs: PageInputs, cards: Sequence[Action] = ()) -> str:
    """Return the first card of the page; ``cards`` are what the page asks to look at."""
    counts, deep = object_counts(inputs)[0], stack_counts(inputs)
    body = "<ul>" + "".join(f"<li>{esc(line)}</li>" for line in _facts(inputs)) + "</ul>"
    body += _table(inputs, [*counts, *deep])
    if counts:
        movie = (
            " A movie counts as the middle value of its time points."
            if any(c.in_time for c in counts)
            else ""
        )
        only_cores = {c.name for c in counts} <= set(inputs.masks.cores)
        missed = "A core without a number" if only_cores else "A cell without an outline"
        body += (
            f'<p class="note">{esc(named([c.name for c in counts]))} per image: the outlines in '
            f"the mask files, as the middle image (lowest to highest). {missed} "
            f"is not counted.{movie}</p>"
        )
    elif inputs.masks.files and inputs.masks.relationships is None:
        body += '<p class="note">Run the mask step to see the number of cells per image.</p>'
    if deep:
        body += (
            f'<p class="note">{esc(named([c.name for c in deep]))} per image: the different labels '
            "in the whole Z-stack, as the middle image (lowest to highest). This is the number of "
            "objects only if a label keeps its number from slice to slice.</p>"
        )
    uncovered = uncovered_line(inputs, [c.name for c in counts])
    if facts := [*mask_facts(inputs), *([uncovered] if uncovered else [])]:
        body += "<h3>Masks</h3><ul>" + "".join(f"<li>{esc(line)}</li>" for line in facts) + "</ul>"
    line = _one_line(inputs, counts, cards)
    body += f"<p><strong>In one line:</strong> {esc(line)}.</p>"
    if question := repeats_question(inputs):
        body += f"<p><strong>{esc(question)}</strong></p>"
    return f'<section class="card" id="{ID}"><h2>The experiment</h2>{body}</section>'


def names_card(inputs: PageInputs) -> list[Action]:
    """Return the card asking what the channels show; none when a name says it."""
    declared = {} if inputs.description is None else inputs.description.channels
    ids = list(dict.fromkeys(c for order in channel_orders(inputs) for c in order))
    unnamed = [
        c
        for c in ids
        if _NUMBERED.fullmatch(c) and not (c in declared and declared[c].display_name)
    ]
    if not unnamed:
        return []
    return [
        Action(
            "know",
            f"Name the channels: {named(unnamed)} {'say' if len(unnamed) > 1 else 'says'} "
            "nothing about the stain",
            "With names, you and your colleagues can judge each stain on this page and in every "
            "later analysis.",
            (
                "Look up the stain of each channel, in the order of the file.",
                "In the notebook, open this experiment again. On Channels (step 3) click Change "
                "the labels, type each stain in its “shown as” box and confirm the list. Then use "
                "Check and save (step 6).",
                f"The saved labels ({', '.join(unnamed)}) stay in the tables. To have the stains "
                "there too, describe the experiment again into a new output folder.",
                "Run preprocessing again. No pixel value changes.",
            ),
        )
    ]


def channels_overview(inputs: PageInputs, shots: Sequence[Shot]) -> tuple[str, str, str, str]:
    """Return ``(anchor, title, intro, body)`` of one image in each of its channels."""
    pictures = "".join(
        picture_html(inputs.pictures.get(s.key), f"{i}. {s.channels[0]}")
        for i, s in enumerate(shots, 1)
    )
    title = "Every channel of one image"
    intro = (
        "One example image in each of its channels, in the order of the file. Each picture has "
        "its own display range, so a weak stain can look as bright as a strong one."
    )
    if shots:
        entry = next(f for f in inputs.manifest.files if f.relative_path == shots[0].path)
        if len(entry.channel_ids) > len(shots):
            intro += f" The first {len(shots)} of {len(entry.channel_ids)} channels."
    return "channels", title, intro, f'<div class="pictures">{pictures}</div>' if pictures else ""


__all__ = ["channels_overview", "experiment_card", "flagged_images", "names_card"]
