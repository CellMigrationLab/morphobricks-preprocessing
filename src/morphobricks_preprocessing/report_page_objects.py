"""The report page's count of outlines per image (design ``html-report.md`` section 3b).

An outline is one label of a mask file, never "an object in the image": what the segmentation
missed is in no count. A whole one is not cut by the image border (:mod:`.whole_objects`, counted
while the mask step reads the masks). With few of them, an image's middle value rests on few cells.
Two results, both a count and never a judgement about quality (owner decision D51):

- :func:`objects_card`: the images with fewer than :data:`FEW` whole outlines, for each mask
  whose middle image has :data:`FEW` or more. "Please check" when the run's own values say that
  many cells may have no outline in some conditions (:mod:`.report_page_outlines`);
- :func:`objects_lines`: for every declared mask, one line with the number per condition, or why
  its outlines are not counted (a binary mask, labels of a parent, depth slices).

Conditions can differ in their number of cells, so no number is given over all of them.

Only the masks of the run's images are counted, each image on its own: the image is the sampling
unit, and no number per object is compared. Pure: the mask step's counts, no file is read.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from .manifest_files import FileEntry
from .report_kit import esc, table_html
from .report_page_design import MIN_REPRODUCIBLE, named
from .report_page_mask_shots import CONDITIONS
from .report_page_model import About, Action, PageInputs
from .report_page_outlines import (
    missing_outlines,
    missing_steps,
    missing_table,
    missing_text,
    missing_title,
    outlined,
)
from .size_checks import role_size
from .validation import plural

FEW = 10
"""Fewer whole objects than this in an image are few, where the typical image has this many."""
OPEN_ROWS = 10
"""Images shown in an open table; more are folded."""
DEPTH = "the masks have depth slices"
BESIDE = 2
"""Masks whose outlines are counted beside a flagged image at most."""
_NOT_COUNTED = {
    "binary": "a binary mask has no separate objects",
    "parent_labels": "its labels say which object each part belongs to",
}
"""Why the objects of a mask are not counted, by its declared representation."""
NOT_YET = "Not counted yet: run the mask step."
OTHER_MASKS = (
    "Not counted yet: the mask step read masks that are not the ones the run recorded. Run "
    "preprocessing again, then the mask step."
)


@dataclass(frozen=True)
class Counts:
    """One mask's objects and whole objects, by image path.

    ``in_time``: some image has several time points; ``empty``: the images without a whole
    object in any of them; ``cut``: the outlines the image border cuts, over all images and time
    points.
    """

    name: str
    objects: dict[str, float]
    whole: dict[str, float]
    in_time: bool
    empty: frozenset[str]
    cut: int = 0

    @property
    def typical(self) -> float:
        """The middle value of whole objects over the images."""
        return median(self.whole.values())

    @property
    def few(self) -> list[str]:
        """The images with few whole objects; none when that is usual for this mask."""
        if self.typical < FEW:
            return []
        return [path for path, n in self.whole.items() if n < FEW]

    @property
    def cut_few(self) -> list[str]:
        """Of the images with few whole objects, those with enough of them, the cut included."""
        return [path for path in self.few if self.objects[path] >= FEW]

    @property
    def uncut(self) -> bool:
        """True when there are outlines and the image border cuts none, at any time point."""
        return any(self.objects.values()) and not self.cut

    @property
    def cut_share(self) -> float | None:
        """The share of objects the border cuts in the typical image that has an object."""
        shares = [1 - self.whole[p] / n for p, n in self.objects.items() if n]
        return median(shares) if shares else None


def object_counts(inputs: PageInputs) -> tuple[list[Counts], list[tuple[str, str]]]:
    """Return the counts of each declared mask, and ``(mask, why)`` of those not counted."""
    report = inputs.masks.relationships
    counted, not_counted = [], []
    if report is None:
        return counted, not_counted
    images = {f.relative_path for f in inputs.manifest.files}
    for name, source, representation in inputs.masks.declared:
        mine = [o for o in report.objects if o.mask_type == source and o.image in images]
        why = _NOT_COUNTED.get(representation, "")
        if not why and not mine:
            why = "no mask of it was read"
        if not why and any(o.planes is None for o in mine):
            why = DEPTH
        if why:
            not_counted.append((name, why))
            continue
        # A time-lapse: the middle value of its time points, objects are not followed in time.
        objects = {o.image: median(p.objects for p in o.planes) for o in mine}
        whole = {o.image: median(p.whole for p in o.planes) for o in mine}
        in_time = any(len(o.planes) > 1 for o in mine)
        empty = frozenset(o.image for o in mine if not any(p.whole for p in o.planes))
        cut = sum(p.cut for o in mine for p in o.planes)
        counted.append(Counts(name, objects, whole, in_time, empty, cut))
    return counted, not_counted


def stack_counts(inputs: PageInputs) -> list[Counts]:
    """Return the objects per image of the masks of Z-stacks: the labels of the whole stack.

    Which of them the border cuts is not known, so ``whole`` is empty.
    """
    report, deep = inputs.masks.relationships, []
    names = {name for name, why in object_counts(inputs)[1] if why == DEPTH}
    images = {f.relative_path for f in inputs.manifest.files}
    for name, source, _ in inputs.masks.declared:
        if report is None or name not in names:
            continue
        found = {
            o.image: median(o.volume)
            for o in report.objects
            if o.mask_type == source and o.image in images and o.volume
        }
        if found:
            deep.append(Counts(name, found, {}, False, frozenset()))
    return deep


def stack_ends(inputs: PageInputs) -> dict[str, dict[str, Counter]]:
    """Return, by mask of Z-stacks and condition, the objects on the first and the last slice.

    Each a count of ``objects``, ``first``, ``last`` and ``cut`` (on either), over all time points.
    """
    report, found = inputs.masks.relationships, {}
    names = {name for name, why in object_counts(inputs)[1] if why == DEPTH}
    condition = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    for name, source, _ in inputs.masks.declared:
        if report is None or name not in names:
            continue
        for o in report.objects:
            if o.mask_type != source or o.image not in condition:
                continue
            of = found.setdefault(name, {}).setdefault(condition[o.image], Counter())
            for objects, (first, last, cut) in zip(o.volume, o.ends, strict=True):
                of.update(objects=objects, first=first, last=last, cut=cut)
    return {name: dict(sorted(of.items())) for name, of in found.items()}


def _by_condition(inputs: PageInputs, counts: Counts) -> str:
    """Return the middle number of whole outlines per image, condition by condition."""
    found: dict[str, list[float]] = {}
    for f in inputs.manifest.files:
        if f.relative_path in counts.whole:
            found.setdefault(f.labels[0], []).append(counts.whole[f.relative_path])
    middles = {condition: median(values) for condition, values in sorted(found.items())}
    if len(set(middles.values())) == 1:
        return count_text(next(iter(middles.values())))
    shown = [f"{inputs.condition(condition)} {count_text(n)}" for condition, n in middles.items()]
    left = len(shown) - CONDITIONS
    more = f" and {left} more conditions" if left > 0 else ""
    return ", ".join(shown[:CONDITIONS]) + more


def objects_lines(inputs: PageInputs) -> list[str]:
    """Return one line per declared mask: its whole outlines per image, or why not."""
    counted, not_counted = object_counts(inputs)
    total = len(inputs.manifest.files)
    lines = []
    for c in counted:
        low, high = min(c.whole.values()), max(c.whole.values())
        text = f"{c.name}: whole outlines in the middle image: {_by_condition(inputs, c)}"
        if low < high:
            text += f" (single images: {count_text(low)} to {count_text(high)})"
        if median(c.objects.values()) == 1:  # perhaps a binary mask saved as one label
            text += " (if you expected more, check that each object has its own label)"
        if c.cut_share:
            text += f"; in the middle image the border cuts {percent_text(c.cut_share)} of them"
        elif c.cut:
            text += "; the image border cuts some outlines, but usually none in an image"
        if left := total - len(c.whole):
            text += f". {plural(left, 'image')} without a checked mask not counted"
        lines.append(text)
    ends = stack_ends(inputs)
    for c in stack_counts(inputs):
        total = sum(ends[c.name].values(), Counter())
        low, high = min(c.objects.values()), max(c.objects.values())
        text = f"{c.name}: objects in the middle Z-stack: {count_text(median(c.objects.values()))}"
        text += f" (single images: {count_text(low)} to {count_text(high)})" if low < high else ""
        text += (
            f"; the first or last slice cuts {total['cut']:,} of {total['objects']:,} "
            f"({percent_text(total['cut'] / total['objects'])})"
            if total["objects"]
            else ""
        )
        lines.append(text + "; how many the image border cuts is not counted")
    done = {c.name for c in stack_counts(inputs)}
    return lines + [
        f"{name}: outlines not counted, {why}" for name, why in not_counted if name not in done
    ]


def beside(inputs: PageInputs, counts: Sequence[Counts], path: str, others: Sequence[str]) -> str:
    """Return an image's number of outlines beside the middle of ``others``; empty without."""
    found = []
    for c in counts[:BESIDE]:
        if path in c.objects:
            text = f"{c.name}: {count_text(c.objects[path])}"
            if values := [c.objects[o] for o in others if o in c.objects]:
                text += f" (the others: {count_text(median(values))})"
            found.append(text)
    return "Outlines in this image: " + ", ".join(found) if found else ""


def objects_card(inputs: PageInputs) -> list[Action]:
    """Return the card on outlines that may be missing and on images with few whole ones."""
    counted = object_counts(inputs)[0]
    found = [c for c in counted if c.few]
    few = (_title(found), _found(inputs, found), _table(inputs, found)) if found else ("", "", "")
    few_steps = _steps(found)
    names = [c.name for c in counted]
    if missing := missing_outlines(inputs, names):
        steps = (*missing_steps(inputs, missing), *(few_steps[-2:] if found else ()))
        body = missing_table(inputs, outlined(inputs, names))
        if found:
            body += f"<h3>{esc(few[0])}</h3><p>{esc(few[1])}</p>{few[2]}"
        title, text = missing_title(inputs, missing), missing_text(inputs, missing)
        about = About(
            "outlines_missing",
            masks=tuple(m.mask for m in missing),
            conditions=tuple(c for m in missing for c in m.conditions),
        )
        return [Action("check", title, text, steps, body, ("masks",), about=about)]
    return [Action("know", few[0], few[1], few_steps, few[2], ("masks",))] if found else []


def _where(inputs: PageInputs, found: list[Counts]) -> str:
    """Name the conditions the card's images are in, when they are in half of them or fewer.

    Only when one of these conditions has two of the images or more: a few single images are
    always in few conditions.
    """
    few = {path for c in found for path in c.few}
    every = {f.labels[0] for f in inputs.manifest.files}
    those = sorted(
        {inputs.condition(f.labels[0]) for f in inputs.manifest.files if f.relative_path in few}
    )
    if 2 * len(those) > len(every) or len(those) == len(few):
        return ""
    if len(those) == 1:
        return f" All of them are in {those[0]}."
    return f" All of them are in {len(those)} of the {len(every)} conditions: {named(those)}."


def _pixels(entry: FileEntry) -> tuple[int, int] | None:
    """Return an image's height and width; None when the manifest has none (before version 7)."""
    if entry.shape is None or entry.roles is None:
        return None
    try:
        return role_size(entry.shape, entry.roles)
    except ValueError:  # no Y or X role
        return None


def _title(found: list[Counts]) -> str:
    each = ", ".join(f"{c.name} in {len(c.few)} of {plural(len(c.whole), 'image')}" for c in found)
    return f"Few whole outlines: {each}"


def _found(inputs: PageInputs, found: list[Counts]) -> str:
    """Say what is usual, what few means, and what follows for an image's value."""
    usual = "; ".join(f"{c.name}: {_by_condition(inputs, c)}" for c in found)
    text = (
        f"Whole outlines in the middle image: {usual}. The images in the table have fewer than "
        f"{FEW}. With so few, one unusual cell can change an image's value, so that value is "
        "uncertain. These are outlines in the mask files, not cells in the image: the "
        "segmentation may have missed some."
    )
    for c in found:
        if cut := c.cut_few:
            also = "" if c.cut_share is None else (
                f" (in the middle image it cuts {percent_text(c.cut_share)} of them)"
            )  # fmt: skip
            text += (
                f" {c.name}: {len(cut)} of these {plural(len(c.few), 'image')} "
                f"{'has' if len(cut) == 1 else 'have'} {FEW} outlines or more, but fewer than "
                f"{FEW} that the image border does not cut{also}. There the border is the likely "
                "cause, not missed cells."
            )
    if any(path in c.empty for c in found for path in c.few):
        text += " An image without any whole outline has no such value at all."
    text += _where(inputs, found)
    if len({_pixels(f) for f in inputs.manifest.files} - {None}) > 1:
        text += " The images differ in size, and a smaller image can hold fewer cells."
    return text


_STEPS = (
    "Open some of these images with their mask, in each condition: are there cells without an "
    "outline?",
    "If cells were missed, correct the segmentation before you count or measure.",
    "If there really are few cells, keep the image: it can be an effect of the condition.",
    "You can compare the cells themselves (exploratory). An image with few cells then adds "
    "little to the result. To say that a difference is reproducible, compare at least "
    f"{MIN_REPRODUCIBLE} biological repeats.",
)


_BORDER = (
    "Where the image border cuts most outlines, take larger or stitched images if you image "
    "again. Until then, measure what a cut cell still gives, such as its brightness, and leave "
    "cut cells out of sizes and shapes."
)


def _steps(found: list[Counts]) -> tuple[str, ...]:
    """Return what to do about images with few whole outlines, the border first where it cuts."""
    return (_BORDER, *_STEPS) if any(c.cut_few for c in found) else _STEPS


def _table(inputs: PageInputs, found: list[Counts]) -> str:
    """Return the images with few whole outlines and their counts, then how they are counted."""
    few = {path for c in found for path in c.few}
    files = [f for f in inputs.manifest.files if f.relative_path in few]
    files.sort(
        key=lambda f: (min(c.whole.get(f.relative_path, FEW) for c in found), f.relative_path)
    )
    headers = ["image", "condition", "biological repeat"]
    for c in found:
        headers += [f"{c.name}: whole", f"{c.name}: all"]
    table = table_html(
        headers,
        [_row(inputs, f, found) for f in files],
        numeric=range(3, len(headers)),
    )
    if len(files) > OPEN_ROWS:
        table = f"<details><summary>{esc(f'All {len(files)} images')}</summary>{table}</details>"
    return table + f'<p class="note">{esc(_how_counted(found))}</p>'


def _row(inputs: PageInputs, entry: FileEntry, found: list[Counts]) -> list[str]:
    condition, repeat = entry.labels[:2]
    row = [entry.relative_path, inputs.condition(condition), inputs.repeat(condition, repeat)]
    for c in found:
        for counts in (c.whole, c.objects):
            n = counts.get(entry.relative_path)
            row.append("no mask" if n is None else count_text(n))
    return row


def how_counted(inputs: PageInputs) -> str:
    """Return how the objects of the run's masks are counted; empty when none are."""
    counted = object_counts(inputs)[0]
    return _how_counted(counted) if counted else ""


def _how_counted(counted: list[Counts]) -> str:
    """Say what counts: the border, the pieces, the very small ones, the time points."""
    text = (
        "How outlines are counted: one per label of the mask file. An outline that touches the "
        "image border is cut, not whole. One in several pieces is one outline. Every one counts, "
        "however small: specks left by the segmentation count too, so an image with few real "
        "cells can be missed."
    )
    if any(c.in_time for c in counted):
        text += " In a time-lapse, each time point is counted; the middle value is used."
    return text


def count_text(value: float) -> str:
    """Return a count; between two counts, the lower one with "about"."""
    return f"{int(value):,}" if value == int(value) else f"about {int(value):,}"


def percent_text(share: float) -> str:
    """Return a share as a whole percentage, 0 and 100 % only when exact."""
    rounded = round(100 * share)
    if rounded == 0 and share > 0:
        return "less than 1 %"
    return "more than 99 %" if rounded == 100 and share < 1 else f"{rounded} %"


__all__ = [
    "Counts",
    "DEPTH",
    "FEW",
    "NOT_YET",
    "OTHER_MASKS",
    "beside",
    "count_text",
    "how_counted",
    "percent_text",
    "stack_counts",
    "stack_ends",
    "object_counts",
    "objects_card",
    "objects_lines",
]
