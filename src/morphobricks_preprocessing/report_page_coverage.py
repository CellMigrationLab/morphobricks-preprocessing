"""How much of the run each question of the report page was looked at (the mark of a section).

One function for each section of :data:`.report_page_sections.SECTIONS`, from what the checks
recorded; ``total`` 0 says that the run holds nothing the question is about, so that the section is
not on the page. A check that gives a :class:`.image_checks_model.CheckResult` needs none of its
own: :func:`coverage_of`. Pure.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable

from morphobricks_normalization.issues import (
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    SATURATION_NOT_ASSESSABLE,
)

from ._report_text import texts
from .illumination import ASSESSED
from .illumination import FIELD as LIGHT
from .illumination_text import WHY
from .image_checks_model import CheckResult
from .image_type import RGB
from .manifest_volume import VOLUME
from .report_page_film_checks import LEAST_ODD, judged_films
from .report_page_films import films
from .report_page_illumination import is_in
from .report_page_model import CHECKED, NO_LONGER, NOT_CHECKED, REFUSED, Coverage, PageInputs
from .report_page_objects import NOT_YET, OTHER_MASKS, object_counts, stack_counts
from .report_page_outlines import not_compared, outlined
from .report_page_repeats import HIGH, MEDIAN
from .report_page_repeats import coverage as repeats_compared
from .signal_checks import FIELD as SIGNAL

say = texts("coverage")


def coverage_of(result: CheckResult, reasons: Iterable[str]) -> Coverage:
    """Return the coverage of a check of single images; ``reasons`` are its words, in its order."""
    return Coverage(result.checked, result.total, tuple(reasons))


def _paths(inputs: PageInputs, stacks: bool = False) -> set[str]:
    """Return the plane images, or the Z-stacks."""
    return {f.relative_path for f in inputs.manifest.files if (f.image_kind == VOLUME) == stacks}


def _planes(
    inputs: PageInputs, done: Collection[str], why: Iterable[str] = (), colour: bool = True
) -> Coverage:
    """Return how many images were looked at, of all; ``why`` where plane images were not.

    Z-stacks kept in 3-D never are, nor colour images without ``colour``.
    """
    planes, total = _paths(inputs), len(inputs.manifest.files)
    reasons = []
    if not colour and inputs.manifest.image_type == RGB:
        done, reasons = (), [say("colour")]
    elif planes - set(done):
        reasons = list(why)
    if len(planes) < total:
        zarr = any(p.endswith(".zarr") for p in _paths(inputs, stacks=True))
        reasons.append(say("stacks") + (say("zarr") if zarr else ""))
    return Coverage(len(planes & set(done)), total, tuple(reasons))


def read(inputs: PageInputs) -> Coverage:
    """Count the files of every image: their size, their units and what the folder check said."""
    total = len(inputs.manifest.files)
    if inputs.run_report is None:
        return Coverage(0, total, (inputs.run_report_note,))
    return Coverage(total, total)


def channels(inputs: PageInputs) -> Coverage:
    """Count the channels of each well or dish, compared with the same channel in the others."""
    identity = inputs.findings.identity
    if identity is None:
        return _planes(inputs, (), [inputs.findings.reason], colour=False)
    left = {n.unit for n in identity.not_checked}
    seen = {s.unit for s in identity.signatures} - left if identity.compared else set()
    done = [f.relative_path for f in inputs.manifest.files if f.labels in seen]
    why = list(dict.fromkeys(n.reason for n in identity.not_checked)) or [say("few_units")]
    return _planes(inputs, done, why, colour=False)


def steps(inputs: PageInputs) -> Coverage:
    """Count the Z step and the time step of the Z-stacks, the films and the projections."""
    deep = [f for f in inputs.manifest.files if f.z_count > 1 or f.t_count > 1]
    if inputs.run_report is None:
        return Coverage(0, len(deep), (inputs.run_report_note,))
    return Coverage(len(deep), len(deep))


def alike(inputs: PageInputs) -> Coverage:
    """Count the repeats of each condition, compared with each other."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return _planes(inputs, (), [inputs.findings.reason])
    compared = repeats_compared(intensity)[0]
    done = [s.source_relative_path for s in intensity.summaries if s.condition in compared]
    return _planes(inputs, done, [say("one_repeat")])


def light(inputs: PageInputs) -> Coverage:
    """Count the light, measured over the images of a repeat, in every channel."""
    found = (inputs.run_report or {}).get(LIGHT)
    if found is None:
        return _planes(inputs, (), [say("light")], colour=False)
    left = [e for e in found["groups"] if e["status"] != ASSESSED]
    done = [
        f.relative_path for f in inputs.manifest.files if not any(is_in(inputs, f, e) for e in left)
    ]
    why = [text for reason, text in WHY.items() if any(e.get("reason") == reason for e in left)]
    return _planes(inputs, done, why, colour=False)


def focus(inputs: PageInputs) -> Coverage:
    """Count the focus: measured, and judged by no check yet."""
    return Coverage(0, len(inputs.manifest.files), (say("focus"),))


def bright(inputs: PageInputs) -> Coverage:
    """Count the pixels at the highest value and at 0."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return _planes(inputs, (), [inputs.findings.reason])
    left = {p for i in intensity.notes if i.code == SATURATION_NOT_ASSESSABLE for p in i.items}
    whole = inputs.manifest.dtype.startswith(("uint", "int"))
    done = {s.source_relative_path for s in intensity.summaries} - left if whole else ()
    return _planes(inputs, done, [say("no_highest") if whole else say("decimal")])


def unlike(inputs: PageInputs) -> Coverage:
    """Each image, compared with the others of its repeat in every channel."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return _planes(inputs, (), [inputs.findings.reason])
    least, sizes = intensity.settings.min_images, intensity.group_sizes
    unjudged = Counter(  # one note for each measure that cannot be judged
        (path, i.channel)
        for i in intensity.notes
        if i.code == IMAGE_OUTLIER_NOT_ASSESSABLE
        for path in i.items
    )
    left = {path for (path, _), measures in unjudged.items() if measures >= len((MEDIAN, HIGH))}
    done = {
        s.source_relative_path
        for s in intensity.summaries
        if all(sizes.get((s.condition, s.biological_repeat, c), 0) >= least for c in s.channels)
    }
    few = [say("few_images", least=least)] if len(done) < len(intensity.summaries) else []
    return _planes(inputs, done - left, few or [say("no_value")])


def twice(inputs: PageInputs) -> Coverage:
    """Count the content of each file, compared with every other."""
    files = inputs.manifest.files
    done = sum(f.content_sha256 is not None for f in files)
    return Coverage(done, len(files), (say("no_content"),) if done < len(files) else ())


def of_films(inputs: PageInputs) -> Coverage:
    """Count the brightness of each film over time."""
    every, done = len(films(inputs.manifest.files)), len(judged_films(inputs))
    return Coverage(
        done, every, (say("short_films", least_odd=LEAST_ODD),) if done < every else (), "film"
    )


def stacks(inputs: PageInputs) -> Coverage:
    """Count the slices of each Z-stack, compared with the next one."""
    every = len(_paths(inputs, stacks=True))
    if inputs.stacks.copies is None:
        return Coverage(0, every, (say("slices"),), "Z-stack")
    return Coverage(every, every, (), "Z-stack")


def masks(inputs: PageInputs) -> Coverage:
    """Count the mask files: opened by the mask step, of the type declared."""
    files = inputs.masks.files
    done = sum(f.state in (CHECKED, REFUSED) for f in files)
    left = {f.state for f in files} & {NOT_CHECKED, NO_LONGER}
    return Coverage(done, len(files), (say("mask_step"),) if left else (), "mask file")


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
    if missing := not_compared(inputs, names):  # missing outlines, not looked for everywhere
        why.append(missing)
        left = {c for m in outlined(inputs, names) for c in m.left_out}
        done -= {f.relative_path for f in inputs.manifest.files if f.labels[0] in left}
    return Coverage(len(done), len(masked), tuple(why))


def tissue(inputs: PageInputs) -> Coverage:
    """Count the share of tissue of each colour image, or the cores of a tissue array."""
    if inputs.manifest.image_type != RGB:
        return Coverage(0, 0)
    found = ((inputs.run_report or {}).get(SIGNAL) or {}).get("tissue") or {"images": ()}
    done, total = len(found["images"]), len(inputs.manifest.files)
    return Coverage(done, total, (say("tissue"),) if done < total else ())


COVERED = {
    "read": read,
    "channels": channels,
    "steps": steps,
    "alike": alike,
    "light": light,
    "focus": focus,
    "bright": bright,
    "unlike": unlike,
    "twice": twice,
    "films": of_films,
    "stacks": stacks,
    "masks": masks,
    "objects": objects,
    "tissue": tissue,
}
"""How much of the run was looked at, by the ``key`` of the section."""

__all__ = ["COVERED", "coverage_of"]
