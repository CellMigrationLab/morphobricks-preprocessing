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

from ._report_text import texts
from .description_rules import SINGLE
from .image_type import RGB
from .intensity import IMAGE_CODES, IMAGE_INTENSITY_OUTLIER
from .manifest_volume import VOLUME
from .outline_checks import Counts
from .report_kit import esc, folded, list_html, note_html, reading_html, table_html
from .report_page_data import pixels_line
from .report_page_design import (
    NO_CONDITION,
    channel_orders,
    condition_text,
    named,
    repeats_question,
    short_comparison,
    shown_repeats,
)
from .report_page_front import in_named_series, not_looked_at, quality_gap, series_facts
from .report_page_gallery import Shown, gallery, pictures_legend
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
from .report_page_model import Action, Overview, PageInputs, Shot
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

say = texts("summary")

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


def _spread(values: Sequence[float]) -> str:
    """Return ``middle (lowest to highest)`` of counts; one value alone when all are equal."""
    if not values:
        return say("no_mask")
    low, high = min(values), max(values)
    text = count_text(median(values))
    return text if low == high else f"{text} ({count_text(low)} to {count_text(high)})"


def _table(inputs: PageInputs, counts: Sequence[Counts]) -> tuple[str, str]:
    """Return one row per condition, and how to read its column on outlines (empty without)."""
    files, repeats = inputs.manifest.files, shown_repeats(inputs)
    checked = any(f.image_kind != VOLUME for f in files) and inputs.findings.intensity is not None
    flagged, names, rows = flagged_images(inputs), condition_names(inputs), []
    marks = row_marks(inputs, [c.name for c in counts])
    for condition in sorted({f.labels[0] for f in files}):
        mine = [f for f in files if f.labels[0] == condition]
        paths = [f.relative_path for f in mine]
        rows.append(
            (
                say("no_condition", no_condition=NO_CONDITION)
                if condition == SINGLE
                else names.get(condition, condition),
                repeats[condition],
                len(mine),
                *(_spread([c.objects[p] for p in paths if p in c.objects]) for c in counts),
                say("unchecked") if not checked else sum(p in flagged for p in paths),
                *([marks[condition]] if marks else []),
            )
        )
    headers = (
        "condition",
        say("biological_repeats"),
        "images",
        *(say("per_image", name=c.name) for c in counts),
        say("images_flagged"),
    )
    numeric = range(1, len(headers))
    table = table_html((*headers, *(["outlines"] if marks else [])), rows, numeric=numeric)
    if not marks:
        return table, ""
    never = named(never_checked(inputs, [c.name for c in counts]))
    note = say("last_column") + (say("never_checked", never=never) if never else "")
    return table + note_html(note), say("outline_limits", limits=limit_text(inputs.limits))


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
            say("one_channel", ids=ids[0])
            if len(ids) == 1
            else say("colour_images_channels", ids=", ".join(ids))
            if inputs.manifest.image_type == RGB
            else say("channels", n=len(ids))
            + ", ".join(f"{i} {c}" for i, c in enumerate(ids, 1))
            + say("order_can_differ")
        )
    else:
        found.append(say("channels_differ", n=len(orders)))
    if not inputs.masks.files:
        found.append(say("no_mask_recorded_run"))
    found += series_facts(inputs) + setting_facts(inputs)
    if glass := glass_line(inputs):
        found.append(glass)
    if saturated := saturation_line(inputs):
        found.append(saturated)
    return found


def _found(inputs: PageInputs, counts: Sequence[Counts], cards: Sequence[Action]) -> str:
    """Return every problem found in a few words, of the page's ``cards`` and besides them."""
    flagged, said = len(flagged_images(inputs)), []
    if apart := [in_text(name) for name in settings_apart(inputs)]:
        verb = "differ" if apart[1:] or apart[0].endswith("s") else "differs"
        said.append(say("differ_between_conditions", apart=named(apart), verb=verb))
    if differ := named([b.channel for b in backgrounds(inputs)]):
        said.append(say("background_differs", channel=differ))
    if missing := missing_outlines(inputs, [c.name for c in counts]):
        said.append(missing_title(inputs, missing).replace("Many", "many", 1))
    if astray := doubtful_images(inputs):
        said.append(say("outlines_astray", n=len(astray)))
    said += [card.short for card in cards if card.short]
    if light := light_short(inputs):
        said.append(light)
    planes = any(f.image_kind != VOLUME for f in inputs.manifest.files)
    if inputs.findings.intensity is not None and planes:
        groups, small = outlier_groups(inputs.findings.intensity)
        alone = say("too_few_to_compare") if not flagged and groups and small == groups else ""
        said.append(f"{plural(flagged, 'image') if flagged else say('no_image')} flagged{alone}")
    if gap := quality_gap(inputs):
        said.append(gap.split(":")[0].replace("Image", "image", 1))
    if unmeasured(inputs):
        said.append(
            say("brightness_z_stacks_not")
            if planes_compared(inputs)
            else say("brightness_not_compared_between")
        )
    return "; ".join(said)


def experiment_card(inputs: PageInputs, cards: Sequence[Action] = ()) -> str:
    """Return the first card of the page; ``cards`` are what the page asks to look at."""
    counts, deep = object_counts(inputs)[0], stack_counts(inputs)
    if cards:
        apart = say("what_not_checked") if quality_gap(inputs) else ""
        todo = say("things_to_look_at", n=len(cards), apart=apart)
    else:
        apart = say("some_not_made") if quality_gap(inputs) or not_looked_at(inputs) else ""
        todo = say("nothing_to_look_at", apart=apart)
    body = f"<p>{say('answer', comparison=esc(short_comparison(inputs)), todo=todo)}</p>"
    body += list_html(_facts(inputs))
    table, outlines = _table(inputs, [*counts, *deep])
    body, how = body + table, []
    if counts:
        film = say("films_counted") if any(c.in_time for c in counts) else ""
        only_cores = {c.name for c in counts} <= set(inputs.masks.cores)
        missed = say("core_without_number") if only_cores else say("missed_object")
        name = named([c.name for c in counts])
        how.append(say("how_counted", name=name, missed=missed, film=film))
    elif inputs.masks.files and inputs.masks.relationships is None:
        body += note_html(say("run_mask_step"))
    if deep:
        how.append(say("how_counted_stacks", name=named([c.name for c in deep])))
    if uncovered := uncovered_line(inputs, [c.name for c in counts]):
        body += f"<p>{esc(uncovered)}</p>"
    more = list_html(mask_facts(inputs), "Masks")
    if found := _found(inputs, counts, cards):
        more = f"<p>{say('found', found=esc(found))}</p>{more}"
    if question := repeats_question(inputs):
        body += f"<p><strong>{esc(question)}</strong></p>"
    if outlines:
        how.append(outlines)
    how.append(say("how_flagged"))
    body += folded(say("more"), more) if more else ""
    body += reading_html(" ".join(how), say("counts_assume") if counts or deep else "")
    return f'<section class="card" id="{ID}"><h2>{say("experiment")}</h2>{body}</section>'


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
            **say(
                "name_channels",
                unnamed=named(unnamed),
                n=len(unnamed),
                labels=", ".join(unnamed),
            ),
        )
    ]


def channels_overview(inputs: PageInputs, shots: Sequence[Shot]) -> Overview | None:
    """Return the card with one image in each of its channels; None without a picture."""
    items = [
        Shown(inputs.pictures.get(s.key), f"{i}. {s.channels[0]}") for i, s in enumerate(shots, 1)
    ]
    if not (pictures := gallery(items)):
        return None
    entry = next(f for f in inputs.manifest.files if f.relative_path == shots[0].path)
    answer = say("channels_answer")
    if len(entry.channel_ids) > len(shots):
        answer += say("channels_left_out", n=len(shots), channel_ids=len(entry.channel_ids))
    name = condition_text(inputs, entry.labels[0])
    legend = pictures_legend(say("channels_legend", name=name), items, say("channels_how"))
    return Overview("channels", say("channels_title"), answer, pictures + legend)


__all__ = ["channels_overview", "experiment_card", "flagged_images", "names_card"]
