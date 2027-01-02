"""How much of the run each question of the report page was looked at (the mark of a section).

One function for each section of :data:`.report_page_sections.SECTIONS`, from what the checks
recorded; ``total`` 0 says that the run holds nothing the question is about, so that the section is
not on the page. A check that gives a :class:`.image_checks_model.CheckResult` needs none of its
own: :func:`coverage_of`. Pure.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace

from morphobricks_normalization.issues import (
    SATURATION_NOT_ASSESSABLE,
)

from ._report_text import texts
from .illumination import ASSESSED
from .illumination import FIELD as LIGHT
from .illumination import MIN_IMAGES as SHADOW_IMAGES
from .illumination_text import WHY
from .image_checks import image_checks, not_checked_texts
from .image_checks_model import CheckResult
from .image_type import RGB
from .manifest_volume import VOLUME
from .report_page_design import (
    named,
    repeats_by_condition,
    several_channels,
    undescribed_repeats,
)
from .report_page_film_checks import LEAST_ODD, judged_films
from .report_page_films import films
from .report_page_front import series_of
from .report_page_illumination import is_in
from .report_page_imaging import unmeasured
from .report_page_model import CHECKED, NO_LONGER, NOT_CHECKED, REFUSED, Coverage, PageInputs
from .report_page_moves import followed
from .report_page_objects import NOT_YET, OTHER_MASKS, object_counts, stack_counts
from .report_page_order import in_order
from .report_page_outlines import not_compared, outlined
from .report_page_repeat_map import without_ratio
from .report_page_repeats import controls, other_conditions
from .report_page_repeats import coverage as repeats_compared
from .report_page_slices import counted
from .report_page_slices import every as every_slice
from .signal_checks import FIELD as SIGNAL
from .slices_and_time import series_of_report
from .stack_sum import summed

say = texts("coverage")


def coverage_of(result: CheckResult, inputs: PageInputs | None = None) -> Coverage:
    """Return the coverage of a check of single images; ``inputs``: made on the sums of stacks."""
    on = say("on_sum") if inputs is not None and summed(inputs.run_report) else ""
    return Coverage(result.checked, result.total, not_checked_texts(result), on=on)


def _made(**counts: object) -> tuple[str, ...]:
    """Return the names of the checks that looked at something: those not 0 and not empty."""
    return tuple(name for name, count in counts.items() if count)


def _all_of(*checks: Coverage) -> Coverage:
    """Return the coverage of several checks of one question: what every one of them looked at."""
    done = min(c.done for c in checks)
    why: list[str] = []
    for reason in sorted((r for c in checks for r in c.why), key=len, reverse=True):
        if not any(said.startswith(reason) for said in why):  # else the same, said with more words
            why.append(reason)
    partly = not done and any(c.done for c in checks)
    return replace(checks[0], done=done, why=tuple(why), partly=partly)


def _paths(inputs: PageInputs, stacks: bool = False) -> set[str]:
    """Return the plane images, or the Z-stacks."""
    return {f.relative_path for f in inputs.manifest.files if (f.image_kind == VOLUME) == stacks}


def _planes(
    inputs: PageInputs,
    done: Collection[str],
    why: Iterable[str] = (),
    colour: bool = True,
    projected: bool = True,
    sums: Collection[str] | None = None,
) -> Coverage:
    """Return how many images were looked at, of all; ``why`` where plane images were not.

    Z-stacks kept in 3-D are by their ``sums`` only (None: never), colour images only with
    ``colour``;
    ``projected``: the check holds for a maximum projection of them.
    """
    planes, total = _paths(inputs) | set(sums or ()), len(inputs.manifest.files)
    reasons = []
    if not colour and inputs.manifest.image_type == RGB:
        return Coverage(0, total, (say("colour_unchecked"),), off=True)
    if planes - set(done):
        reasons = list(why)
    if len(planes) < total:
        zarr = any(p.endswith(".zarr") for p in _paths(inputs, stacks=True))
        advice = say("on_projection", zarr=say("zarr") if zarr else "") if projected else ""
        never = say("stacks_unchecked") + (say("but_sums") if sums is not None else "") + advice
        reasons.append(say("no_sum") if sums else never)
    on = say("on_sum") if sums else ""
    return Coverage(len(planes & set(done)), total, tuple(reasons), on=on)


def read(inputs: PageInputs) -> Coverage:
    """Count the files of every image: their size, their units and what the folder check said."""
    total = len(inputs.manifest.files)
    if inputs.run_report is None:
        return Coverage(0, total, (inputs.run_report_note,))
    return Coverage(total, total, parts=_made(files=True, size=total > 1))


def channels(inputs: PageInputs) -> Coverage:
    """Count the images whose channels were compared with those of the images elsewhere.

    One channel, or a colour image, has none that could be exchanged.
    """
    if not several_channels(inputs):
        return Coverage(0, 0)
    identity = inputs.findings.identity
    if identity is None:
        return _planes(inputs, (), [inputs.findings.reason])
    compared, total = (
        {c.unit for c in identity.compared},
        len({f.labels for f in inputs.manifest.files}),
    )
    left = Counter((n.channel, n.reason) for n in identity.not_checked if n.unit in compared)
    unmade = [say("channel_left", channel=c, n=n, total=total, why=why)
              for (c, why), n in left.items()]  # fmt: skip
    full = [c for c in identity.compared if c.can_be_unlike]
    if len(full) < len(identity.compared):
        unmade.append(say("unlike_few"))
    why = dict.fromkeys(n.reason for n in identity.not_checked if n.unit not in compared)
    parts = _made(wells=full, images=identity.judged)
    return replace(_planes(inputs, identity.judged, why), parts=parts, unmade=tuple(unmade))


def steps(inputs: PageInputs) -> Coverage:
    """Count the Z step and the time step of the Z-stacks, the films and the projections."""
    deep = [f for f in inputs.manifest.files if f.z_count > 1 or f.t_count > 1]
    if inputs.run_report is None:
        return Coverage(0, len(deep), (inputs.run_report_note,))
    if deep and len(inputs.manifest.files) == 1:
        return Coverage(0, 1, (say("only_one"),))
    parts = _made(z=any(f.z_count > 1 for f in deep), t=any(f.t_count > 1 for f in deep))
    return Coverage(len(deep), len(deep), parts=parts)


def alike(inputs: PageInputs) -> Coverage:
    """Count the repeats of each condition, compared with each other."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return _planes(inputs, (), [inputs.findings.reason])
    compared, missing = repeats_compared(intensity)
    done = [s.source_relative_path for s in intensity.summaries if s.condition in compared]
    focus = image_checks(inputs).repeats_less_sharp
    sums = summed(inputs.run_report)
    found = _planes(inputs, done, [say("one_repeat")], sums=sums)
    if not found.done:
        return found
    left = () if focus.checked >= found.done else (say("focus_part", n=focus.checked),)
    left = left if focus.checked else (say("focus_none", why="; ".join(not_checked_texts(focus))),)
    if inputs.manifest.image_type == RGB:
        left = ()
    places: dict[tuple[str, str], dict[str, None]] = defaultdict(dict)
    for condition, channel, _, why in missing:
        places[channel, why][inputs.condition(condition)] = None
    for (channel, why), where in places.items():
        left += (say("no_ratio", channel=channel, where=named([*where]), why=why),)
    order = in_order(inputs)
    return replace(found, parts=_made(brightness=1, focus=focus.checked, order=order), unmade=left)


def _not_compared(inputs: PageInputs, places: Sequence[tuple[str, str]]) -> list[str]:
    """Return the conditions of ``places`` the map cannot compare, each with the reason."""
    if undescribed_repeats(inputs) or not repeats_by_condition(inputs):
        return [say("repeats_unknown")]
    compared, control, left = other_conditions(inputs), controls(inputs), []
    asked = [p for p in places if not control or p[0] in control]
    some = {condition for condition, _ in compared}
    alone = {
        c: say("some_repeats", name=inputs.condition(c)) if c in some else inputs.condition(c)
        for c, _ in (p for p in asked if p not in compared)
    }
    if not compared:
        left.append(say("none_compared")[bool(control)])
    elif alone:
        left.append(say("without", names=named([*alone.values()]))[bool(control)])
    marked = {*control, *control.values()}
    unmarked = [inputs.condition(c) for c in dict(places) if c not in marked]
    if control and unmarked:
        left.append(say("no_control", names=named(unmarked)))
    if dashes := without_ratio(inputs, compared):
        where = "; ".join(f"{measure} ({named(of)})" for measure, of in dashes.items())
        left.append(say("not_above_zero", where=where))
    return left


def conditions(inputs: PageInputs) -> Coverage:
    """Count the images whose recorded settings were compared between the conditions.

    What the map of the conditions cannot compare is ``unmade``.
    """
    places = {f.labels[:2] for f in inputs.manifest.files}
    total, several = len(inputs.manifest.files), len({c for c, _ in places}) > 1
    if not several:
        return Coverage(0, total, (say("one_condition"),))
    left = _not_compared(inputs, sorted(places))
    if some := unmeasured(inputs):
        left.append(some)
    elif inputs.findings.intensity is None:
        left.append(say("no_intensity", why=inputs.findings.reason))
    return Coverage(total, total, unmade=tuple(left))


def light(inputs: PageInputs) -> Coverage:
    """Count the light, measured over the images of a repeat, in every channel."""
    found = (inputs.run_report or {}).get(LIGHT)
    if found is None:
        return _planes(inputs, (), [say("light")], colour=False, projected=False)
    left = [e for e in found["groups"] if e["status"] != ASSESSED]
    done = [
        f.relative_path for f in inputs.manifest.files if not any(is_in(inputs, f, e) for e in left)
    ]
    why = [text for reason, text in WHY.items() if any(e.get("reason") == reason for e in left)]
    sums = summed(inputs.run_report)
    seen = _planes(inputs, done, why, colour=False, projected=False, sums=sums)
    judged = [e for e in found["groups"] if e["status"] == ASSESSED]
    if seen.off or not judged:
        return seen
    shadows = [e.get("shadow") is not None for e in judged]
    parts = _made(corners=1, shadows=any(shadows))
    unmade = () if all(shadows) else (say("shadows", n=1 + any(shadows), least=SHADOW_IMAGES),)
    without = {e["channel"] for e in left}
    whole = sorted({e["channel"] for e in judged} - without)
    if not seen.done and whole:  # one stain could not be judged in any image, the others could
        why = [f"{named(sorted(without))}, {text}" for text in seen.why]
        seen = replace(seen, partly=True, where=named(whole), why=tuple(why))
    return replace(seen, parts=parts, unmade=unmade)


def focus(inputs: PageInputs) -> Coverage:
    """Count the sharpness of each image, compared with the others of its repeat."""
    found = coverage_of(image_checks(inputs).less_sharp)
    return replace(found, off=inputs.manifest.image_type == RGB)


def bright(inputs: PageInputs) -> Coverage:
    """Count the pixels at the highest value and at 0."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return _planes(inputs, (), [inputs.findings.reason])
    left = {p for i in intensity.notes if i.code == SATURATION_NOT_ASSESSABLE for p in i.items}
    whole = inputs.manifest.dtype.startswith(("uint", "int"))
    slices = counted(inputs)  # of Z-stacks, each slice on its own
    done = {s.source_relative_path for s in intensity.summaries} - left | slices if whole else ()
    why = [say("no_highest") if whole else say("decimal")]
    found = replace(_planes(inputs, done, why, sums=slices or None), on="")
    return replace(found, parts=("high",)) if inputs.manifest.image_type == RGB else found


def unlike(inputs: PageInputs) -> Coverage:
    """Count each image, compared with the others of its repeat."""
    return coverage_of(image_checks(inputs).unlike, inputs)


def twice(inputs: PageInputs) -> Coverage:
    """Count each image, compared with every other: as a file, by its pixels and by its field."""
    checks, total = image_checks(inputs), len(inputs.manifest.files)
    if total < 2:
        return Coverage(0, total, (say("only_one"),))
    made = checks.same_file, checks.same_pixels, checks.same_field
    if summed(inputs.run_report):  # the pixels of two Z-stacks are not compared
        made = checks.same_file, checks.same_field
    by_sum = inputs if checks.same_field.checked else None
    found = _all_of(*(coverage_of(check, by_sum) for check in made))
    counts = checks.same_file.checked, checks.same_pixels.checked, checks.same_field.checked
    return replace(
        found, parts=_made(**dict(zip(("file", "pixels", "field"), counts, strict=True)))
    )


def of_films(inputs: PageInputs) -> Coverage:
    """Count the brightness of each film over time."""
    files = inputs.manifest.files
    every, done = len(films(files)), len(judged_films(inputs))
    deep = sum(f.image_kind == VOLUME and f.t_count > 1 for f in files)
    apart = len(series_of(sorted(_paths(inputs, stacks=True))))  # a film of them in several files
    why = [say("short_films", least_odd=LEAST_ODD)] if done < every else []
    why += [say("stack_films")] if deep else []
    why += [say("stack_series")] if apart else []
    known = series_of_report(inputs.run_report) is not None and any(f.t_count > 1 for f in files)
    seen, left = followed(inputs)
    unmade = (left,) if known and left else ()
    parts = _made(time=done, moves=seen, twice=known)
    return Coverage(
        done,
        every + deep + apart,
        tuple(why),
        "film",
        not done and known,
        parts=parts,
        unmade=unmade,
    )


def stacks(inputs: PageInputs) -> Coverage:
    """Count the slices of each Z-stack, compared with the next one."""
    every = len(_paths(inputs, stacks=True))
    if inputs.stacks.copies is None:
        return Coverage(0, every, (say("slices"),), "Z-stack")
    slices = every_slice(inputs)
    if not slices:
        return Coverage(every, every, (), "Z-stack", parts=("copies",), unmade=(say("slices"),))
    return Coverage(every, every, (), "Z-stack")


def masks(inputs: PageInputs) -> Coverage:
    """Count the mask files: opened by the mask step, of the type declared."""
    files = inputs.masks.files
    done = sum(f.state in (CHECKED, REFUSED) for f in files)
    left = {f.state for f in files} & {NOT_CHECKED, NO_LONGER}
    why = (say("mask_step"),) if left else ()
    parts = _made(files=done, follow=inputs.follows.compared)
    return Coverage(done, len(files), why, "mask file", parts=parts)


def objects(inputs: PageInputs) -> Coverage:
    """Count the objects of each image that has a mask of objects."""
    if not any(kind != "binary" for *_, kind in inputs.masks.declared):
        return Coverage(0, 0)
    names = {mask for mask, _, kind in inputs.masks.declared if kind != "binary"}
    masked = {f.image for f in inputs.masks.files if f.mask_id in names}
    counts = [*object_counts(inputs)[0], *stack_counts(inputs)]
    if inputs.masks.relationships is None or not counts:
        ran = inputs.masks.written_by_mask_step
        return Coverage(0, len(masked), (OTHER_MASKS if ran else NOT_YET,))
    done, names = masked.intersection(*(c.objects for c in counts)), [c.name for c in counts]
    why = [say("no_count")] if done < masked else []
    seen, unmade = [m for m in outlined(inputs, names) if m.covers and m.ratios], []
    if left := not_compared(inputs, names, whole=False):
        unmade.append(left)
    number = image_checks(inputs).outline_number
    if number.checked < len(done):
        why_not = "; ".join(not_checked_texts(number))
        some = say("numbers", n=number.checked, total=len(masked), why=why_not)
        unmade.append(some if number.checked else say("no_numbers", why=why_not))
    parts = _made(empty=len(done), missing=len(seen), number=number.checked)
    return Coverage(len(done), len(masked), tuple(why), parts=parts, unmade=tuple(unmade))


def together(inputs: PageInputs) -> Coverage:
    """Count the images with two masks or more: only these can say how masks fit together."""
    masks = Counter(f.image for f in {(f.image, f.mask_id): f for f in inputs.masks.files}.values())
    total = sum(n > 1 for n in masks.values())
    if len(inputs.masks.declared) < 2 or not total:
        return Coverage(0, 0)
    report = inputs.masks.relationships
    if report is None:
        ran = inputs.masks.written_by_mask_step
        return Coverage(0, total, (OTHER_MASKS if ran else NOT_YET,))
    return Coverage(total, total, parts=_made(partner=len(report.relationships), circle=True))


def tissue(inputs: PageInputs) -> Coverage:
    """Count the share of tissue of each colour image, or the cores of a tissue array."""
    if inputs.manifest.image_type != RGB:
        return Coverage(0, 0)
    found = ((inputs.run_report or {}).get(SIGNAL) or {}).get("tissue") or {"images": ()}
    done, total = len(found["images"]), len(inputs.manifest.files)
    parts, why = _made(share=done > 1, glass=done), [say("tissue")] if done < total else []
    why += [say("only_one")] if total < 2 else []
    return Coverage(done, total, tuple(why), partly=done > 0 and total < 2, parts=parts)


COVERED = {
    "read": read,
    "channels": channels,
    "steps": steps,
    "alike": alike,
    "conditions": conditions,
    "light": light,
    "focus": focus,
    "bright": bright,
    "unlike": unlike,
    "twice": twice,
    "films": of_films,
    "stacks": stacks,
    "masks": masks,
    "objects": objects,
    "together": together,
    "tissue": tissue,
}
"""How much of the run was looked at, by the ``key`` of the section."""

__all__ = ["COVERED"]
