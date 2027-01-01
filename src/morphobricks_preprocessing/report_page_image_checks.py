"""What the report page asks to check in single images: a cut-off at 0, and what each check names.

- :func:`zero_card`: images whose weak signal is cut off at 0 (:mod:`.zero_cut`);
- :func:`image_cards`: the finding of each check of :mod:`.image_checks`, with a table of all it
  names; :func:`scores` words what was found in each image, also for the pictures.

Only values the run recorded are read. Something to look at, never a verdict: the limits are
provisional (:mod:`.image_check_limits`), and no image is left out. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from statistics import median

from ._report_text import texts
from .image_channels import EXCHANGED
from .image_check_limits import ZERO_SHARE
from .image_checks import finding, how_found, image_checks, questions_text, standing
from .image_checks_model import CheckResult, Flag
from .image_focus import LESS_SHARP, ONE_CHANNEL, REPEAT
from .image_groups import BRIGHTNESS, UNLIKE, measured
from .image_outlines import CUT
from .image_twice import SAME_FIELD
from .image_type import RGB
from .manifest_volume import VOLUME
from .report_kit import note_html, table_html
from .report_page_design import in_conditions, named
from .report_page_model import About, Action, PageInputs
from .report_page_objects import beside, object_counts, percent_text
from .report_page_repeats import measure_name
from .report_page_slices import counted
from .report_page_svg import ratio_text
from .validation import plural
from .zero_cut import ZeroCut

say = texts("image_checks")

AREAS = "areas"
AREA = 1.25
"""Times the stained area of the typical image from which, in every channel, an image is crowded; as
many times less, it holds few cells."""


# Cut off at 0 -------------------------------------------------------------------------------


def zero_images(inputs: PageInputs) -> list[ZeroCut]:
    """Return the image channels whose weak signal is cut off at 0, the largest share first."""
    if inputs.manifest.image_type == RGB:
        return []
    found = [z for z in inputs.groups.zeros if not z.filled]
    return sorted(found, key=lambda z: (-z.share, z.path, z.channel))


def zero_card(inputs: PageInputs) -> list[Action]:
    """Return the finding of images whose weak signal is cut off at 0; none without any."""
    found = zero_images(inputs)
    if not found:
        return []
    images = plural(len({z.path for z in found}), "image")
    channels = named(sorted({z.channel for z in found}))
    return [
        Action(
            **say("zeros", images=images, channels=channels),
            body=table_html(
                say("zeros_columns"),
                [(z.path, z.channel, percent_text(z.share)) for z in found],
                numeric=range(2, 3),
            )
            + note_html(say("zeros_note", zero_share=percent_text(ZERO_SHARE))),
            about=About(
                "signal_cut_at_zero",
                images=tuple(z.path for z in found),
                channels=tuple(z.channel for z in found),
            ),
        )
    ]


def zero_text(inputs: PageInputs) -> str:
    """Return what the check of pixels at 0 looked at."""
    if inputs.manifest.image_type == RGB:
        return say("zeros_colour")
    if not inputs.groups.summaries and not inputs.groups.zeros:
        return say("zeros_in_slices") if counted(inputs) else say("zeros_no_histograms")
    cut = {z.path for z in inputs.groups.zeros if not z.filled}
    filled = {z.path for z in inputs.groups.zeros if z.filled} - cut
    text = say("zeros_look", n=len(cut)) if cut else f"{say('none_found')}."
    if filled:
        text += say("zeros_filled", names=named(sorted(filled)))
    decimal = not inputs.manifest.dtype.startswith(("uint", "int"))
    stacks = any(f.image_kind == VOLUME for f in inputs.manifest.files)
    stacks = stacks and not counted(inputs)  # else each slice is counted
    unread = [say("decimal")] * decimal + [say("z_stacks_in_3d")] * stacks
    return text + (say("zeros_decimal", those=" and in ".join(unread)) if unread else "")


# The checks of single images ------------------------------------------------------------------


def scores(inputs: PageInputs, result: CheckResult) -> list[str]:
    """Return what was found in each image or pair a check names, in words."""
    if result.code != UNLIKE:
        return [_score(result.code, flag) for flag in result.flags]
    ratios = {i.path: f"{i.channel} {measure_name(i.statistic)} {ratio_text(i)}; "
              for i in standing(inputs)}  # fmt: skip
    found = []
    for f in result.flags:
        ratio, asked = ratios.get(f.images[0]), say("unlike", questions=questions_text(f))
        said = f"{ratio}{asked}" if ratio else asked + say("most_in", channel=f.channel)
        found.append(said + say("likely")[density(inputs, f)])
    return found


def density(inputs: PageInputs, flag: Flag) -> str:
    """Return ``few`` or ``crowded`` where the number of cells is the likely reason; else ``none``.

    That is where brightness, amount of stain and texture stand out together, and every channel
    covers less of the image than usual, or every one more (:data:`AREA`): a fault of one channel
    does not. Never where a mask counts about as many outlines in it as in the rest of its repeat.
    """
    if not {BRIGHTNESS, "amount", "texture"} <= set(flag.questions):
        return "none"
    if AREAS not in inputs.kept:
        inputs.kept[AREAS] = measured(inputs, "foreground_fraction", ())
    areas = inputs.kept[AREAS].values()
    ratios = [of[flag.images[0]] / median(of.values()) for of in areas
              if flag.images[0] in of and median(of.values())]  # fmt: skip
    if not ratios or (min(ratios) < AREA and max(ratios) > 1 / AREA) or _as_many(inputs, flag):
        return "none"
    return "crowded" if min(ratios) >= AREA else "few"


def _as_many(inputs: PageInputs, flag: Flag) -> bool:
    """Return True when a mask counts about as many outlines in the image as in its repeat."""
    path = flag.images[0]
    labels = {f.relative_path: f.labels[:2] for f in inputs.manifest.files}
    for c in object_counts(inputs)[0]:
        others = [n for p, n in c.objects.items() if p != path and labels[p] == labels[path]]
        if path in c.objects and others and median(others):
            if 1 / AREA < c.objects[path] / median(others) < AREA:
                return True
    return False


def _score(code: str, flag: Flag) -> str:
    """Return the score of one flag in words."""
    if flag.pair:
        score = say("alike", score=flag.score) if code == SAME_FIELD and flag.spots is None else ""
        return how_found(flag) + score
    if code in (LESS_SHARP, ONE_CHANNEL, REPEAT):
        return say("sharp", share=percent_text(flag.score))
    if code == EXCHANGED:
        return say("exchanged", other=flag.measure, distance=flag.score)
    if code == CUT:
        typical = percent_text(flag.typical_score)
        return say("cut", share=percent_text(flag.score), typical=typical)
    return say("number", n=flag.score, typical=flag.typical_score)


def _about_text(inputs: PageInputs, code: str, flag: Flag) -> str:
    """Return the image, the repeat or the pair a flag is about."""
    if code == REPEAT:
        labels = next(f.labels for f in inputs.manifest.files if f.relative_path == flag.images[0])
        return ", ".join(inputs.place(labels)[:2])
    return " = ".join(flag.images)


def flag_table(inputs: PageInputs, result: CheckResult) -> str:
    """Return everything a check names as a table: where, in which channel, and its score."""
    rows = [
        (_about_text(inputs, result.code, flag), flag.channel or "-", score)
        for flag, score in zip(result.flags, scores(inputs, result), strict=True)
    ]
    return table_html(say("flag_columns"), rows, whole=True) if rows else ""


def noted_table(inputs: PageInputs, *results: CheckResult) -> str:
    """Return what stands out in a group too small to be sure, with a note; "" without any."""
    tables = (flag_table(inputs, replace(r, flags=r.noted)) for r in results if r.noted)
    shown = "".join(tables)
    return f"<h3>{say('noted')}</h3>{note_html(say('noted_note'))}{shown}" if shown else ""


def _unlike_table(inputs: PageInputs, result: CheckResult) -> str:
    """Return the images unlike the others, with their number of outlines beside the others'."""
    counts, repeats = object_counts(inputs)[0], defaultdict(list)
    for f in inputs.manifest.files:
        repeats[f.labels[:2]].append(f.relative_path)
    others = {path: paths for paths in repeats.values() for path in paths}
    rows = []
    for flag, score in zip(result.flags, scores(inputs, result), strict=True):
        path = flag.images[0]
        outlines = beside(inputs, counts, path, sorted({*others.get(path, ())} - {path}))
        rows.append((path, score, *([outlines] * bool(counts))))
    if not rows:
        return ""
    bound = any(i.bound and i.ratio for i in standing(inputs))
    return table_html(say("unlike_columns")[: len(rows[0])], rows, whole=True) + (
        note_html(say("bound")) if bound else ""
    )


def stands_out_table(inputs: PageInputs) -> str:
    """Return the images that stand out in too few questions to be a finding, and in which."""
    checks, questions = image_checks(inputs), defaultdict(dict)
    named = {flag.images[0] for flag in checks.unlike.flags}
    for flag in checks.stands_out.flags:
        if flag.images[0] not in named:
            where = questions[flag.images[0]]
            where.setdefault(questions_text(flag), {})[flag.channel or say("less_than")] = None
    rows = [
        (path, "; ".join(f"{q} ({', '.join(channels)})" for q, channels in found.items()))
        for path, found in sorted(questions.items(), key=lambda item: (-len(item[1]), item[0]))
    ]
    return table_html(say("stands_out_columns"), rows, whole=True) if rows else ""


def _blurred_title(inputs: PageInputs, result: CheckResult) -> str:
    """Return which repeats are less sharp, and in which channels."""
    labels = {f.relative_path: f.labels for f in inputs.manifest.files}
    places = {inputs.place(labels[flag.images[0]])[:2] for flag in result.flags}
    every = {inputs.condition(condition) for condition, *_ in labels.values()}
    repeats = sorted({repeat for _, repeat in places})
    if len(places) < len(repeats) * len(every):  # not in every condition
        repeats = [f"{repeat} ({condition})" for condition, repeat in sorted(places)]
    channels = list(dict.fromkeys(flag.channel for flag in result.flags))
    names = in_conditions(repeats)
    return say("blurred_repeat", names=names, n=len(repeats), channels=named(channels))


def image_cards(inputs: PageInputs) -> list[Action]:
    """Return the finding of each check of single images that names something."""
    checks, found = image_checks(inputs), []
    for result in (
        *(checks.channels, checks.less_sharp, checks.repeats_less_sharp, checks.unlike),
        *(checks.same_file, checks.same_pixels, checks.same_field),
        *(checks.outline_number, checks.outlines_cut),
    ):
        table = _unlike_table if result.code == UNLIKE else flag_table
        if card := finding(result, table(inputs, result)):
            blurred = result.code == REPEAT
            found.append(replace(card, title=_blurred_title(inputs, result)) if blurred else card)
    return found


__all__ = ["flag_table", "image_cards", "noted_table", "scores", "stands_out_table", "zero_card"]
