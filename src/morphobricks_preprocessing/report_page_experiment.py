"""The report page's sections on the experiment: images, files, channels and steps.

Each function returns the :class:`.report_page_model.Part` of one section, from what the run
recorded; what is wrong is said by the findings, not here. Pure.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import NamedTuple

from ._damaged_images import KEY as DAMAGED_KEY
from ._report_text import texts
from .discovery_report import left_out_lines
from .frame_intervals import interval_rows
from .image_type import RGB
from .report_kit import list_html, note_html, table_html
from .report_page_data import (
    calibration_table,
    declared_channels_html,
    dimensions_table,
    pixels_line,
    step_tables_html,
    technical_table,
)
from .report_page_design import (
    channel_orders,
    condition_text,
    control_card,
    design_text,
    messages_html,
    named,
    projection_headline,
    repeats_question,
    several_channels,
    shown_repeats,
    sort_issues,
    technical_repeats,
    undescribed_repeats,
)
from .report_page_example import NOT_MEASURED, REPRESENTATIVE, why_shown
from .report_page_front import series_facts, together_text
from .report_page_gallery import Shown, gallery, pictures_figure, pictures_legend
from .report_page_imaging import condition_names
from .report_page_legends import kind_of, selected
from .report_page_model import ALL_IMAGES, NO_REPEATS, PageInputs, Part, scrub
from .report_page_plots import Figures
from .report_page_shots import channel_shots, field_shots
from .report_page_size import data_facts, settled_codes, size_text
from .validation import plural
from .z_steps import z_step_rows

say = texts("experiment")

GRID = 8
"""Repeats with a column of their own at most: with more, a row gives their number."""
ROWS = 10
"""Rows of a table on the page itself at most; all of them are in the details."""


# What did I image? ---------------------------------------------------------------------------


def _channels_text(inputs: PageInputs) -> str:
    """Return the channels in the order of the file, or that the images differ in them."""
    orders = channel_orders(inputs)
    if len(orders) > 1:
        return say("channels_differ", n=len(orders))
    if inputs.manifest.image_type == RGB:
        return say("colour")
    return say("channels", n=len(orders[0]), ids=", ".join(orders[0]))


def _grid(inputs: PageInputs) -> str:
    """Return the images of each condition in each repeat, as a table."""
    counts: dict[str, Counter] = defaultdict(Counter)
    for f in inputs.manifest.files:
        counts[f.labels[0]][inputs.repeat(*f.labels[:2])] += 1
    repeats, names = sorted(set().union(*counts.values())), condition_names(inputs)
    rows = []
    for condition, of in sorted(counts.items()):
        name = names.get(condition) or condition_text(inputs, condition)
        if len(repeats) <= GRID:
            rows.append((name, *(of.get(r, "-") for r in repeats), of.total()))
        else:
            low, high = min(of.values()), max(of.values())
            each = f"{low}" if low == high else f"{low} to {high}"
            rows.append((name, len(of), each, of.total()))
    columns = repeats if len(repeats) <= GRID else say("grid_many")
    head = (say("condition"), *columns, say("images"))
    return table_html(head, rows, numeric=range(1, len(head)))


def _conditions_table(inputs: PageInputs) -> str:
    """Return each condition with what it is compared with and its wells or dishes."""
    files, names, repeats = inputs.manifest.files, condition_names(inputs), shown_repeats(inputs)
    described = {} if inputs.description is None else inputs.description.conditions
    folders = {key: c.source_folder for key, c in described.items()}
    reference = {
        c.source_folder: names.get(folders.get(c.reference, ""), c.reference)
        for c in described.values()
    }
    rows = []
    for condition in sorted({f.labels[0] for f in files}):
        mine = [f for f in files if f.labels[0] == condition]
        name = names.get(condition) or condition_text(inputs, condition)
        compared = reference.get(condition) or say("none")
        rows.append((name, compared, repeats[condition], technical_repeats(mine), len(mine)))
    return table_html(say("condition_columns"), rows, numeric=(2, 3, 4))


def _declared_counts(inputs: PageInputs) -> str:
    """Return the repeats that hold another number of images than the description declares."""
    if inputs.description is None or undescribed_repeats(inputs):
        return ""
    found = Counter(f.labels[:2] for f in inputs.manifest.files)
    conditions, rows = inputs.description.conditions, []
    for repeat in inputs.description.repeats.values():
        for key, member in sorted(repeat.members.items()):
            place = conditions[key].source_folder, member.source_repeat
            if found[place] != member.image_count:
                rows.append((*place, member.image_count, found[place]))
    if not rows:
        lost = (inputs.run_report or {}).get(DAMAGED_KEY, ())
        return "" if lost else note_html(say("as_declared"))
    title = f"<h3>{say('not_as_declared')}</h3>"
    return title + table_html(say("count_columns"), sorted(rows), numeric=(2, 3))


class _Words(NamedTuple):
    """What the legend of an example says of it: its title, how it was chosen, from how many."""

    title: str
    how: str
    source: str


def _example_words(inputs: PageInputs, path: str) -> _Words:
    """Return the words on the example in ``path``, an image of one condition."""
    files, kind, why = inputs.manifest.files, kind_of(inputs), why_shown(inputs, path)
    labels = next(f.labels for f in files if f.relative_path == path)
    condition, repeat, _ = inputs.place(labels)
    of = say("of_condition", condition=condition)[condition == ALL_IMAGES]
    sizes = Counter(inputs.place(f.labels)[:2] for f in files if f.labels[0] == labels[0])
    from_repeat = "" if repeat == NO_REPEATS else say("of_repeat", repeat=repeat)
    source = selected(sizes, kind) if why == REPRESENTATIVE else ""
    title = say("example_legend", kind=say("kinds")[kind == "stack"], of=of)[why]
    return _Words(title[0].upper() + title[1:], f"{say('example_how')[why]}{from_repeat}", source)


def _repeats_text(inputs: PageInputs) -> str:
    """Return when the repeats were confirmed, and what two of them cannot tell."""
    if undescribed_repeats(inputs):
        return ""
    described = inputs.description.repeats.values() if inputs.description else ()
    dates = sorted({r.confirmed_on for r in described if r.confirmed})
    lines = [say("confirmed", dates=named(dates))] if dates else []
    pairs = {f.labels[:2] for f in inputs.manifest.files}
    if 2 in Counter(condition for condition, _ in pairs).values():
        lines.append(say("two_repeats"))
    return note_html(" ".join(lines)) if lines else ""


def _control(inputs: PageInputs) -> str:
    """Return which conditions the others are compared with; empty for one condition."""
    described = {} if inputs.description is None else inputs.description.conditions
    if len(described) < 2:
        return ""
    marked = dict.fromkeys(c.reference for c in described.values() if c.reference)
    if marked:
        names = [inputs.condition(described[key].source_folder) for key in marked]
        return say("control", names=named(names), n=len(names))
    return next((card.title for card in control_card(inputs)), say("no_control"))


def _facts(inputs: PageInputs) -> tuple[str, ...]:
    """Return what was imaged, one fact in each text."""
    lost = len((inputs.run_report or {}).get(DAMAGED_KEY, ()))
    return (
        f"{plural(len(inputs.manifest.files), 'image')}: {design_text(inputs)}.",
        *series_facts(inputs),
        projection_headline(inputs).strip(),
        _channels_text(inputs),
        _control(inputs),
        say("damaged", n=lost) if lost else "",
    )


def _example(inputs: PageInputs) -> tuple[list[Shown], str]:
    """Return the pictures of the example image, and their legend."""
    if shots := channel_shots(inputs):
        whole = say("whole")[inputs.manifest.image_type == RGB]
        items = [
            Shown(inputs.pictures.get(s.key), s.channels[0] if len(s.channels) == 1 else whole)
            for s in shots
        ]
        return items, example_legend(inputs, shots[0].path, items)
    if not (stacks := inputs.stacks.pictures):
        return [], ""
    items = [  # Z-stacks only: the pictures the run made of the first
        Shown(inputs.pictures.get(p.key), p.title, p.channel, said=p.label.split(",")[0])
        for p in stacks
        if p.path == stacks[0].path
    ]
    return items, example_legend(inputs, stacks[0].path, items)


def example_legend(inputs: PageInputs, path: str, items: Sequence[Shown]) -> str:
    """Return the legend of the pictures of the example in ``path``."""
    words = _example_words(inputs, path)
    order = "" if channel_shots(inputs) else say("z_order", n=1)
    return pictures_legend(words.title, items, words.how, order=order, source=words.source)


def _fields(inputs: PageInputs) -> str:
    """Return the example of each condition, for the details; empty with one condition."""
    shots = field_shots(inputs)
    items = [
        Shown(inputs.pictures.get(s.key), condition_text(inputs, c), ", ".join(s.channels))
        for c, s in shots
    ]
    if len(items) < 2 or not gallery(items):
        return ""
    why = NOT_MEASURED in (why_shown(inputs, s.path) for _, s in shots)
    legend = pictures_legend(say("fields")[why], items, say("example_how")[why])
    return f"<h3>{say('fields')[why]}</h3>{pictures_figure(items, legend)}"


def imaged_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the experiment: an example image, and the images of each condition and repeat."""
    figure = pictures_figure(*_example(inputs))
    notes = repeats_question(inputs), together_text(inputs)
    details = "".join(note_html(text) for text in notes if text) + _conditions_table(inputs)
    details += technical_table(inputs, Counter(f.labels for f in inputs.manifest.files))
    details += _declared_counts(inputs) + _repeats_text(inputs) + _fields(inputs)
    return Part(_facts(inputs), _grid(inputs) + figure, details=details)


# Were all my images read, with the right size? -------------------------------------------------


def read_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the size of the images, and everything recorded about the files."""
    files, report = inputs.manifest.files, inputs.run_report or {}
    answer = size_text(inputs), pixels_line(files)
    details = table_html(("", "recorded"), data_facts(inputs))
    details += f"<h3>{say('pixel_sizes')}</h3>{calibration_table(files)}"
    details += f"<h3>{say('dimensions')}</h3>{dimensions_table(files)}"
    if not several_channels(inputs):  # the page has no section on the channels
        details += declared_channels_html(inputs)
    left = [(scrub(str(e), inputs.roots), say("by_you")) for e in report.get("excluded", ())]
    left += [
        (scrub(str(e["relative_path"]), inputs.roots), scrub(str(e["reason"]), inputs.roots))
        for e in report.get(DAMAGED_KEY, ())
    ]
    if left:
        details += f"<h3>{say('left_out_title')}</h3>{table_html(say('left_out_columns'), left)}"
    details += list_html(left_out_lines(report), say("chunks_title"), say("chunks_no_warning"))
    issues, notes = sort_issues(report.get("issues", []))
    settled = settled_codes(inputs)  # the user's own statement: nothing is asked
    notes = [*notes, *(i for i in issues if i.get("code") in settled)]
    said = [f"{i.get('message', '')} {i.get('action') or ''}".strip() for i in notes]
    if said:
        details += f"<h3>{say('run_notes')}</h3>{messages_html(said, inputs.roots)}"
    return Part(answer, details=details)


# Are the Z step and the time step the same? ------------------------------------------------------


def steps_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the Z step and the time step of each well or dish, and of every image."""
    report, units = inputs.run_report or {}, defaultdict(lambda: ([], set(), set(), set(), set()))
    z = {path: step for path, _, step, *_ in z_step_rows(report)}
    t = {path: step for path, _, step, _ in interval_rows(report)}
    for f in inputs.manifest.files:
        images, deep, long, slices, times = units[f.labels]
        images.append(f)
        deep.add(f.z_count)
        long.add(f.t_count)
        slices.add(z.get(f.relative_path, "-"))
        times.add(t.get(f.relative_path, "-"))
    rows = [
        (*inputs.place(u), len(images), *(", ".join(map(str, sorted(v))) for v in values))
        for u, (images, *values) in sorted(units.items())
    ]
    counts = [i for i in (4, 5) if len({row[i] for row in rows} | {rows[0][i]}) > 1]
    steps = [i for i in (6, 7) if any(row[i] != "-" for row in rows)]
    columns = [*counts, *steps]
    keep = [0, 1, 2, 3, *columns]
    head = (*say("unit_columns"), *say("step_columns"))
    shown = [[row[i] for i in keep] for row in rows]
    table = table_html([head[i] for i in keep], shown, numeric=(3,))
    known = {i: {step for row in rows for step in row[i].split(", ")} for i in steps}
    said = [say("step", what=head[i].capitalize(), values=", ".join(sorted(v)))
            for i, v in known.items() if len(v) <= 3]  # fmt: skip
    return Part(tuple(said), table if columns else "", details=step_tables_html(report))


__all__ = ["example_legend", "imaged_part", "read_part", "steps_part"]
