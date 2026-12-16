"""The report page's count of whole objects per image (design ``html-report.md`` section 3b).

A whole object is one the image border does not cut (:mod:`.whole_objects`, counted while the
mask step reads the masks). With few of them, an image's typical value rests on few objects.
Two results, both a count and never a judgement about quality (owner decision D51):

- :func:`objects_card`: the images with fewer than :data:`FEW` whole objects, for each mask
  whose typical image has :data:`FEW` or more;
- :func:`objects_lines`: for every declared mask, one line with the usual number, or why its
  objects are not counted (a binary mask, labels of a parent, depth slices).

Only the masks of the run's images are counted, each image on its own: the image is the sampling
unit, and no number per object is compared. Pure: the mask step's counts, no file is read.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

from .manifest_files import FileEntry
from .report_kit import esc, table_html
from .report_page_design import named
from .report_page_model import Action, PageInputs
from .size_checks import role_size
from .validation import plural

FEW = 10
"""Fewer whole objects than this in an image are few, where the typical image has this many."""
OPEN_ROWS = 10
"""Images shown in an open table; more are folded."""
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
class _Counts:
    """One mask's objects and whole objects, by image path.

    ``in_time``: some image has several time points; ``empty``: the images without a whole
    object in any of them.
    """

    name: str
    objects: dict[str, float]
    whole: dict[str, float]
    in_time: bool
    empty: frozenset[str]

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
    def cut_share(self) -> float | None:
        """The share of objects the border cuts in the typical image that has an object."""
        shares = [1 - self.whole[p] / n for p, n in self.objects.items() if n]
        return median(shares) if shares else None


def _counted(inputs: PageInputs) -> tuple[list[_Counts], list[tuple[str, str]]]:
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
            why = "the masks have depth slices"
        if why:
            not_counted.append((name, why))
            continue
        # A time-lapse: the middle value of its time points, objects are not followed in time.
        objects = {o.image: median(p.objects for p in o.planes) for o in mine}
        whole = {o.image: median(p.whole for p in o.planes) for o in mine}
        in_time = any(len(o.planes) > 1 for o in mine)
        empty = frozenset(o.image for o in mine if not any(p.whole for p in o.planes))
        counted.append(_Counts(name, objects, whole, in_time, empty))
    return counted, not_counted


def objects_lines(inputs: PageInputs) -> list[str]:
    """Return one line per declared mask: its usual number of whole objects, or why not."""
    counted, not_counted = _counted(inputs)
    total = len(inputs.manifest.files)
    lines = []
    for c in counted:
        low, high = min(c.whole.values()), max(c.whole.values())
        text = f"{c.name}: a typical image has {_objects(c.typical)}"
        if low < high:
            text += f" ({_number(low)} to {_number(high)})"
        if median(c.objects.values()) == 1:  # perhaps a binary mask saved as one label
            text += " (if you expected more, check that each object has its own label)"
        if c.cut_share is not None:
            text += f"; the image border cuts {_percent(c.cut_share)} of its objects"
        if left := total - len(c.whole):
            text += f". {plural(left, 'image')} without a checked mask not counted"
        lines.append(text)
    return lines + [f"{name}: whole objects not checked, {why}" for name, why in not_counted]


def objects_card(inputs: PageInputs) -> list[Action]:
    """Return the card naming the images with few whole objects; nothing without one."""
    found = [c for c in _counted(inputs)[0] if c.few]
    if not found:
        return []
    return [
        Action("know", _title(found), _found(inputs, found), _STEPS, _table(inputs, found),
               ("masks",))
    ]  # fmt: skip


def _where(inputs: PageInputs, found: list[_Counts]) -> str:
    """Name the conditions the card's images are in, when they are in half of them or fewer.

    Only when one of these conditions has two of the images or more: a few single images are
    always in few conditions.
    """
    few = {path for c in found for path in c.few}
    every = {f.labels[0] for f in inputs.manifest.files}
    those = sorted({f.labels[0] for f in inputs.manifest.files if f.relative_path in few})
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


def _title(found: list[_Counts]) -> str:
    if len(found) == 1:
        (c,) = found
        return f"Few whole objects of {c.name} in {len(c.few)} of {plural(len(c.whole), 'image')}"
    each = ", ".join(f"{c.name} in {len(c.few)} of {plural(len(c.whole), 'image')}" for c in found)
    return f"Few whole objects in some images: {each}"


def _found(inputs: PageInputs, found: list[_Counts]) -> str:
    """Say what is usual, what few means, and what follows for an image's value."""
    usual = ", ".join(f"{_objects(c.typical)} of {c.name}" for c in found)
    text = (
        f"A typical image has {usual}; the images in the table have fewer than {FEW}. With so "
        "few, one unusual object can change an image's typical value, so that value is "
        "uncertain. This is a count: it does not say that the images or the masks are wrong."
    )
    if any(path in c.empty for c in found for path in c.few):
        text += " An image without any whole object has no such value at all."
    text += _where(inputs, found)
    if len({_pixels(f) for f in inputs.manifest.files} - {None}) > 1:
        text += " The images differ in size, and a smaller image can hold fewer objects."
    return text


_STEPS = (
    "Keep these images: few objects can be an effect of the condition.",
    "See in the table which conditions and repeats they are in, and open some of them with "
    "their mask: were objects missed or merged?",
    "Summarise each image by one value, then compare biological repeats: objects are "
    "individuals, and images of one repeat are not replicates.",
)


def _table(inputs: PageInputs, found: list[_Counts]) -> str:
    """Return the images with few whole objects and their counts, then how they are counted."""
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


def _row(inputs: PageInputs, entry: FileEntry, found: list[_Counts]) -> list[str]:
    condition, repeat = entry.labels[:2]
    row = [entry.relative_path, condition, inputs.repeat(condition, repeat)]
    for c in found:
        for counts in (c.whole, c.objects):
            n = counts.get(entry.relative_path)
            row.append("no mask" if n is None else _number(n))
    return row


def how_counted(inputs: PageInputs) -> str:
    """Return how the objects of the run's masks are counted; empty when none are."""
    counted = _counted(inputs)[0]
    return _how_counted(counted) if counted else ""


def _how_counted(counted: list[_Counts]) -> str:
    """Say what counts: the border, the pieces, the very small ones, the time points."""
    text = (
        "How objects are counted: an object that touches the image border is cut, not whole. An "
        "object in several pieces is one object. Every object counts, however small: specks left "
        "by the segmentation count too, so an image with few real objects can be missed."
    )
    if any(c.in_time for c in counted):
        text += " In a time-lapse, each time point is counted; the middle value is used."
    return text


def _number(value: float) -> str:
    """Return a count; between two counts, the lower one with "about"."""
    return f"{int(value):,}" if value == int(value) else f"about {int(value):,}"


def _objects(value: float) -> str:
    return f"{_number(value)} whole {'object' if int(value) == 1 else 'objects'}"


def _percent(share: float) -> str:
    """Return a share as a whole percentage, 0 and 100 % only when exact."""
    rounded = round(100 * share)
    if rounded == 0 and share > 0:
        return "less than 1 %"
    return "more than 99 %" if rounded == 100 and share < 1 else f"{rounded} %"


__all__ = ["FEW", "NOT_YET", "OTHER_MASKS", "how_counted", "objects_card", "objects_lines"]
