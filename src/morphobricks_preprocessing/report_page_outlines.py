"""What the report page says of outlines that may be missing or wrong (design section 3b).

Everything comes from what the run and the mask step already measured; nothing is segmented:

- :func:`missing_outlines`: conditions in which the bright part of a stain covers much more of the
  image than the outlines that follow that stain, although it does not in another condition;
- :func:`uncovered_line`: the masks whose stain covers much more in every condition: one line;
- :func:`alone_card`: outlines without a partner, such as cells without a nucleus, when they are a
  large share in a condition;
- :func:`empty_times_card`: the time points of a movie without any outline;
- :func:`doubtful_images`: the images of which one mask matches no channel: which masks are then in
  doubt is :func:`.report_page_mask_shots.in_doubt`.

An observation to look at, never a warning of the run. Pure: no file is read.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from math import prod
from statistics import median

from .image_type import RGB
from .manifest_volume import VOLUME
from .mask_follow import FOLLOWS, WITHIN
from .mask_text import counted_per_plane
from .report_kit import esc, table_html
from .report_limits import ReportLimits
from .report_page_design import condition_text, named, picture_html
from .report_page_mask_shots import COLOURS, drawn_mask, in_doubt, mask_channel, mask_files
from .report_page_model import About, Action, PageInputs, Shot
from .report_page_saturation import percent
from .validation import plural
from .whole_objects import ImagePartners

LARGE_PLANE = 8192 * 8192
"""Pixels of a plane from which on only its middle is read for the picture of a card."""
WORST = 10
"""Images named in the table of outlines without a partner at most."""


def doubtful_images(inputs: PageInputs) -> set[str]:
    """Return the images of which a mask matches no channel (:mod:`.mask_follow`)."""
    return {i.path for i in inputs.follows.astray()}


# Cells that may have no outline ---------------------------------------------------------------


@dataclass(frozen=True)
class Missing:
    """One mask whose outlines may be missing: how much more of the image its stain covers.

    ``ratios`` is, by condition, the bright area of ``channel`` over the outlined area in the
    middle image; ``conditions`` those where outlines may be missing; ``left_out`` those with too
    few images to compare; ``limit`` is ``outlined_area_fold_limit``; ``images`` how
    many images of each condition could be used, and ``every`` how many it has.
    """

    mask: str
    channel: str
    ratios: Mapping[str, float]
    conditions: tuple[str, ...]
    left_out: tuple[str, ...] = ()
    images: Mapping[str, int] = field(default_factory=dict)
    every: Mapping[str, int] = field(default_factory=dict)
    limit: float = ReportLimits.outlined_area_fold_limit

    def used(self, condition: str) -> str:
        """Return on how many of a condition's images this rests, such as ``5 of 54 images``."""
        used, every = self.images.get(condition, 0), self.every.get(condition, 0)
        return plural(every, "image") if used == every else f"{used} of {plural(every, 'image')}"

    def few(self, condition: str) -> bool:
        """Return True when not every image of ``condition`` could be used."""
        return self.images.get(condition, 0) < self.every.get(condition, 0)

    def judged(self, condition: str) -> bool:
        """Return True when the rule could name ``condition``: compared, with one to compare it to.

        Where the outlines cover the stain in no condition, nothing says what is usual.
        """
        return condition in self.ratios and self.covers

    @property
    def covers(self) -> bool:
        """True when the outlines cover their stain in one condition or more."""
        return min(self.ratios.values(), default=self.limit) < self.limit


def missing_outlines(inputs: PageInputs, masks: Iterable[str]) -> list[Missing]:
    """Return the ``masks`` whose outlines may be missing in some conditions, more than in others.

    The bright area is the image QC's ``foreground_fraction`` of the channel the mask follows
    best, the outlined area what :mod:`.mask_follow` measured. A condition is named when the first
    is ``outlined_area_fold_limit`` times the second or more, and as many times what it
    is in the lowest condition, where it is under that limit: there the outlines do cover the
    stain. Images without a clear stain (``clear_stain_limit``) are left out, and
    conditions with fewer images than the image check needs are not compared (:func:`not_compared`).
    """
    return [m for m in outlined(inputs, masks) if m.conditions]


def outlined(inputs: PageInputs, masks: Iterable[str]) -> list[Missing]:
    """Return what was compared of each of the ``masks``, with or without a finding."""
    intensity = inputs.findings.intensity
    if intensity is None or inputs.manifest.image_type == RGB:
        return []
    limit, clear = inputs.limits.outlined_area_fold_limit, inputs.limits.clear_stain_limit
    bright = {(r.relative_path, r.identity[-1]): r.qc.foreground_fraction
              for r in inputs.qc_rows or () if (r.qc.otsu_separation or 0) > clear}  # fmt: skip
    conditions, found = _whole_planes(inputs), []
    every = Counter(f.labels[0] for f in inputs.manifest.files)
    for mask in masks:
        channel = next((c for c, _ in inputs.follows.channels(mask)), "")
        ratios: dict[str, list[float]] = {}
        for image in inputs.follows.of(mask):
            area, contrast = bright.get((image.path, channel)), image.channels.get(channel)
            if image.path not in conditions or area is None:
                continue
            if contrast is not None and contrast.value >= FOLLOWS and image.covered > 0:
                ratios.setdefault(conditions[image.path], []).append(area / image.covered)
        least = intensity.settings.min_images
        middle = {c: median(r) for c, r in sorted(ratios.items()) if len(r) >= least}
        low, most = min(middle.values(), default=limit), ()
        if low < limit:
            most = tuple(c for c, r in middle.items() if r >= limit * max(1.0, low))
        used = {c: len(r) for c, r in ratios.items()}
        lacking = tuple(sorted(set(every) - set(middle)))
        found.append(Missing(mask, channel, middle, most, lacking, used, every, limit))
    return found


def limit_text(limits: ReportLimits) -> str:
    """Return what :func:`missing_outlines` names and what it does not see."""
    limit = f"{limits.outlined_area_fold_limit:g}"
    return (
        f"Please check: at least {limit}, and at least {limit} times the lowest condition. No "
        "warning: under this limit, so a smaller part of the cells can still be without an outline."
    )


def _unused_text(limits: ReportLimits) -> str:
    """Return which images :func:`missing_outlines` leaves out."""
    return (
        "Not used: time-lapses, Z-stacks, very large images, images in which the stain does not "
        f"stand out clearly (otsu_separation of {limits.clear_stain_limit:g} or less in "
        "image_qc.csv), and outlines that do not follow it."
    )


def uncovered_line(inputs: PageInputs, masks: Iterable[str]) -> str:
    """Return the line on masks whose outlines cover their stain in no condition; else empty.

    The same limit as :func:`missing_outlines`. No condition is the usual one here, so it is a
    fact to look at, never a warning (owner decision, 26 December 2026).
    """
    found = [m for m in outlined(inputs, masks) if m.ratios and not m.covers]
    if not found:
        return ""
    where = "every condition"
    if len({f.labels[0] for f in inputs.manifest.files}) == 1:
        where = "this run"
    elif any(m.left_out for m in found):
        where += " that could be checked"
    return (
        f"In {where}, the bright area is much larger (at least "
        f"{inputs.limits.outlined_area_fold_limit:g} times) than the outlines of "
        f"{named([m.mask for m in found])}. This can be normal (a stain larger than the outline), "
        "or cells are missed everywhere: look at a few images."
    )


def not_compared(inputs: PageInputs, masks: Iterable[str]) -> str:
    """Return in which conditions missing outlines were not looked for, and why; else empty."""
    groups: dict[tuple[str, ...], list[Missing]] = {}
    if len({f.labels[0] for f in inputs.manifest.files}) > 1:
        for m in outlined(inputs, masks):
            if m.left_out:
                groups.setdefault(m.left_out, []).append(m)
    if not groups:
        return ""
    least = inputs.findings.intensity.settings.min_images
    where = "; ".join(
        f"{named([m.mask for m in those])} in "
        + named([f"{inputs.condition(c)} ({_usable(those, c)})" for c in conditions])
        for conditions, those in groups.items()
    )
    return (
        f"could not be checked for {where}. This needs at least {least} usable images in the "
        "condition: one plane each, a stain that stands out clearly (not so in a faint or a "
        "very full image), and outlines that follow it."
    )


def _usable(those: Sequence[Missing], condition: str) -> str:
    """Return how many images of ``condition`` could be used, by mask where ``those`` differ."""
    used = {m.mask: m.used(condition) for m in those}
    if len(set(used.values())) == 1:
        return those[0].used(condition)
    return ", ".join(f"{mask}: {images}" for mask, images in used.items())


def _whole_planes(inputs: PageInputs) -> dict[str, str]:
    """Return the condition of each image whose two areas are of the same pixels.

    Not a movie or a stack (one plane of them is compared), nor a plane larger than the part read.
    """
    found = {}
    for f in inputs.manifest.files:
        single = f.image_kind != VOLUME and f.plane_count == 1
        if single and f.shape is not None and f.roles is not None:
            if all(n <= WITHIN for n, role in zip(f.shape, f.roles, strict=True) if role in "YX"):
                found[f.relative_path] = f.labels[0]
    return found


def missing_title(inputs: PageInputs, found: Sequence[Missing]) -> str:
    """Return the title of the card on ``found``."""
    groups: dict[tuple[str, ...], list[Missing]] = {}
    for m in found:  # each mask with its own conditions: another mask can be fine there
        groups.setdefault(m.conditions, []).append(m)
    first, *others = (
        (" and ".join(m.mask for m in those), _named_conditions(inputs, those))
        for those in groups.values()
    )
    title = f"Many {first[0]} may have no outline in {first[1]}"
    return title + "".join(f", and many {masks} in {where}" for masks, where in others)


def missing_text(inputs: PageInputs, found: Sequence[Missing]) -> str:
    """Return what ``found`` does to the numbers of the page."""
    where = _named_conditions(inputs, found)
    return (
        f"In {where}, the bright stain covers much more of the image than the outlines do; in "
        "another condition it does not. The number of outlines per image can then be too low in "
        f"{where}, and a difference between conditions can come from the segmentation. Cells "
        "without an outline are not measured either, and they can be the unusual ones. The table "
        "lists every condition, also those without a warning or not checked."
    )


def missing_table(inputs: PageInputs, found: Sequence[Missing]) -> str:
    """Return the measured ratios of ``found``, one row per condition of the run.

    ``found`` is every mask compared (:func:`outlined`), also those without a finding. A mask
    whose outlines cover the stain nowhere, such as nucleoli on a nuclear stain, is only named.
    """
    apart = named([m.mask for m in found if not m.covers])
    found = [m for m in found if m.covers]
    never = " Not in the table, as their outlines cover the stain in no condition: "
    never = f"{never}{apart}." if apart else ""
    conditions = sorted({c for m in found for c in (*m.ratios, *m.left_out)})
    rows = [
        (
            condition_text(inputs, c),
            *(
                f"{m.ratios[c]:.1f} ({m.used(c)})"
                if c in m.ratios
                else f"not compared ({m.used(c)})"
                for m in found
            ),
            "please check" if any(c in m.conditions for m in found) else _unnamed(found, c),
        )
        for c in conditions
    ]
    headers = ("condition", *(f"{m.mask}, on {m.channel}" for m in found), "result")
    return (
        "<h3>Bright area divided by outlined area, in the middle image</h3>"
        + table_html(headers, rows, numeric=range(1, len(headers) - 1))
        + '<p class="note">About 1: the outlines cover the stain. '
        f"{esc(limit_text(inputs.limits))} In brackets: how many images could be "
        "used. The bright area is the part of the image above its own threshold "
        f"(foreground_fraction in image_qc.csv). {esc(_unused_text(inputs.limits) + never)}</p>"
    )


def _unnamed(found: Sequence[Missing], condition: str) -> str:
    """Return the result of a condition that is not named: checked in every mask, some or none."""
    unknown = [m.mask for m in found if not m.judged(condition)]
    if len(unknown) == len(found):
        return "not checked"
    return f"no warning; {named(unknown)} not checked" if unknown else "no warning"


def missing_steps(inputs: PageInputs, found: Sequence[Missing]) -> tuple[str, ...]:
    """Return what to do about ``found``."""
    return (
        f"Open a few images of {_named_conditions(inputs, found)} with their masks, and a few of "
        "the other conditions: are there cells without an outline?",
        "Look too at the conditions without a warning whose value is higher than the others': "
        "fewer missed cells stay under the limit.",
        "If cells were missed, correct the segmentation before you count or measure.",
        "If only cells at the image border have none, they may have been left out on purpose: keep "
        "the masks, and remember that the number per image is without them.",
        "If every cell has its outline, something else is bright (debris, haze, another "
        "structure): keep the masks.",
    )


def _named_conditions(inputs: PageInputs, found: Sequence[Missing]) -> str:
    return named([inputs.condition(c) for c in _conditions(found)])


def _conditions(found: Sequence[Missing]) -> list[str]:
    return sorted({c for m in found for c in m.conditions})


# Outlines without a partner -------------------------------------------------------------------


def _share(counts: Sequence[ImagePartners]) -> tuple[int, int, float]:
    """Return the outlines without a partner, all of them, and the share."""
    alone, every = sum(c.alone for c in counts), sum(c.parents for c in counts)
    return alone, every, alone / every if every else 0.0


@dataclass(frozen=True)
class _Pair:
    """A pair of masks with many outlines without a partner: the mask IDs and the counts."""

    outer: str
    inner: str
    counts: Sequence[ImagePartners]
    shares: Mapping[str, tuple[int, int, float]]

    @property
    def worst(self) -> list[ImagePartners]:
        """The images with an outline without a partner, the largest share first."""
        found = sorted(self.counts, key=lambda p: (-p.alone / p.parents, -p.alone, p.image))
        return [p for p in found if p.alone]


def _alone_pairs(inputs: PageInputs) -> list[_Pair]:
    """Return the pairs of masks with many outlines without a partner.

    Only for a pair whose outlines usually hold one of the other, as a cell holds one nucleus:
    a nucleus can hold no or several nucleoli. Not for masks with depth slices, whose objects are
    counted in each slice.
    """
    report = inputs.masks.relationships
    if report is None:
        return []
    ids = {source: mask_id for mask_id, source, _ in inputs.masks.declared}
    conditions = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    deep, found = counted_per_plane(report), []
    for pair in report.relationships:
        if pair.relation != "inside" or not pair.direct or {pair.child, pair.parent} & set(deep):
            continue
        one = pair.evidence["parents_with_1_child"]
        more = sum(pair.evidence[f"parents_with_{n}"] for n in _SEVERAL)
        mine = [p for p in report.partners
                if (p.child, p.parent) == (pair.child, pair.parent) and p.image in conditions
                and p.parents]  # fmt: skip
        by_condition: dict[str, list[ImagePartners]] = {}
        for p in mine:
            by_condition.setdefault(conditions[p.image], []).append(p)
        shares = {c: _share(counts) for c, counts in sorted(by_condition.items())}
        if one >= more and any(
            share >= inputs.limits.unmatched_outlines_limit for *_, share in shares.values()
        ):
            names = ids.get(pair.parent, pair.parent), ids.get(pair.child, pair.child)
            found.append(_Pair(*names, mine, shares))
    return found


def alone_shots(inputs: PageInputs) -> list[Shot]:
    """Return the worst image of each pair of :func:`alone_card`, with the outlines of both."""
    files, entries = mask_files(inputs), {e.relative_path: e for e in inputs.manifest.files}
    found = []
    for index, pair in enumerate(_alone_pairs(inputs)):
        path, both = pair.worst[0].image, (pair.outer, pair.inner)
        masks = tuple(drawn_mask(inputs, m, path) for m in both if (m, path) in files)
        entry = entries[path]
        if len(masks) == 2 and entry.image_kind != VOLUME:
            channels, _ = mask_channel(inputs, pair.inner, entry)
            large = (
                prod(sorted(entry.shape or (0,))[-2:]) > LARGE_PLANE
            )  # its middle, not all of it
            found.append(Shot(f"alone-{index}", path, channels, masks=masks, centre=large))
    return found


def alone_card(inputs: PageInputs) -> list[Action]:
    """Return a card per pair of masks with many outlines without a partner; none without any."""
    conditions = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    return [_alone(inputs, p, i, conditions) for i, p in enumerate(_alone_pairs(inputs))]


_SEVERAL = ("2_children", "3_or_more_children")


def _alone(inputs: PageInputs, pair: _Pair, index: int, conditions: Mapping[str, str]) -> Action:
    """Return the card of pair ``index``; ``conditions`` is the condition of each image."""
    outer, inner = pair.outer, pair.inner
    names = {c: condition_text(inputs, c) for c in pair.shares}
    alone, every, share = _share(pair.counts)
    each = ", ".join(f"{names[c]} {percent(s)}" for c, (*_, s) in pair.shares.items())
    rows = [
        (p.image, names[conditions[p.image]], p.alone, p.parents,
         percent(p.alone / p.parents))
        for p in pair.worst[:WORST]
    ]  # fmt: skip
    headers = ("image", "condition", f"{outer} without {inner}", f"all {outer}", "share")
    table = table_html(headers, rows, numeric=(2, 3, 4))
    picture = inputs.pictures.get(f"alone-{index}")
    if picture is not None:
        lines = [f"{m.mask_id}: {COLOURS[m.colour]} lines" for m in picture.shot.masks]
        shown = picture_html(picture, "The first image of the table", ", ".join(lines), True)
        table = f'<div class="pictures large">{shown}</div>{table}'
    return Action(
        "check",
        f"{outer} with no {inner} inside: {alone:,} of {every:,} outlines ({percent(share)})",
        f"By condition: {each}. Such outlines can be small pieces left by the segmentation, or "
        f"objects whose {inner} outline was missed or crosses their border. They are "
        f"counted in the {outer} per image at the top, and measured like the others.",
        (
            "Open the first images of the table with both masks: small pieces, or real cells?",
            "If they are small pieces, remove them or segment again, then run preprocessing and "
            "the mask step again.",
            f"If they are real, correct the {inner} masks, or keep them if nothing is wrong (for "
            "example when the other outline lies outside the plane or outside the image).",
        ),
        f"<h3>The images with the largest share</h3>{table}"
        f'<p class="note">Shown from {100 * inputs.limits.unmatched_outlines_limit:g} % of the '
        "outlines of a condition.</p>",
        ("masks",),
        f"{percent(share)} of the {outer} outlines have no {inner} inside",
        about=About(
            "outlines_without_partner",
            images=tuple(p.image for p in pair.worst[:WORST]),
            masks=(outer, inner),
            conditions=tuple(
                c
                for c, (*_, s) in pair.shares.items()
                if s >= inputs.limits.unmatched_outlines_limit
            ),
        ),
    )


# Time points without an outline ---------------------------------------------------------------


def _spans(numbers: Sequence[int]) -> str:
    """Return increasing numbers as text, consecutive ones as a span: ``1 to 4, 9``."""
    spans: list[list[int]] = []
    for n in numbers:
        if spans and n == spans[-1][-1] + 1:
            spans[-1] = [spans[-1][0], n]
        else:
            spans.append([n])
    return ", ".join(" to ".join(map(str, s)) for s in spans)


def empty_times_card(inputs: PageInputs) -> list[Action]:
    """Return the card on time points without any outline; none without one.

    A mask without an outline at any time point of any image has a card of its own.
    """
    report = inputs.masks.relationships
    if report is None:
        return []
    movies = {f.relative_path for f in inputs.manifest.files if f.t_count > 1}
    titles, lines, masks, images = [], [], [], []
    for name, source, _ in inputs.masks.declared:
        numbers = {
            o.image: o.volume or tuple(p.objects for p in o.planes or ())
            for o in report.objects
            if o.mask_type == source and o.image in movies
        }
        empty = {path: [t for t, n in enumerate(found, 1) if not n]
                 for path, found in sorted(numbers.items())}  # fmt: skip
        none, every = sum(map(len, empty.values())), sum(map(len, numbers.values()))
        if 0 < none < every:
            titles.append(f"{name} in {none:,} of {plural(every, 'time point')}")
            lines += [f"{name}, {path}: time points {_spans(t)}" for path, t in empty.items() if t]
            masks.append(name)
            images += [path for path, t in empty.items() if t]
    if not titles:
        return []
    listed = "".join(f"<li>{esc(line)}</li>" for line in lines)
    body = f"<ul>{listed}</ul>"
    if len(lines) > WORST:
        body = f"<details><summary>All {len(lines)} movies</summary>{body}</details>"
    return [
        Action(
            "check",
            f"No outline at some time points: {'; '.join(titles)}",
            "Nothing can be counted or measured at these time points. The number of outlines per "
            "image at the top is the middle value over all time points, so it does not show them.",
            (
                "Open the movie with its mask at these time points: are there cells?",
                "If there are, segment again, then run preprocessing and the mask step again. "
                "Look at the outlines of the other time points too.",
                "If there are none, keep the masks.",
            ),
            body,
            ("masks",),
            "no outline at some time points",
            about=About("time_points_without_outline", tuple(images), masks=tuple(masks)),
        )
    ]


# The table of the first card ------------------------------------------------------------------


def row_marks(inputs: PageInputs, masks: Iterable[str]) -> dict[str, str]:
    """Return what the column "outlines" says of each condition; empty without a warning.

    With one condition to check, every other one says "no warning", or which masks were not
    checked for missing outlines there. Masks that can be checked in no condition are not repeated
    in every row (:func:`never_checked`), unless no mask can.
    """
    masks = list(masks)
    conditions = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    marks: dict[str, list[str]] = {}
    found = missing_outlines(inputs, masks)
    for condition in _conditions(found):
        mine = " and ".join(m.mask for m in found if condition in m.conditions)
        marks[condition] = [f"many {mine} may have no outline"]
    doubtful: dict[str, list[tuple[str, str]]] = {}
    for mask, path in in_doubt(inputs):
        if path in conditions:
            doubtful.setdefault(conditions[path], []).append((mask, path))
    for condition, pairs in doubtful.items():
        names, count = named(sorted({m for m, _ in pairs})), len({path for _, path in pairs})
        said = f"the outlines of {names} may be wrong in {plural(count, 'image')}"
        marks.setdefault(condition, []).append(said)
    if not marks:
        return {}
    compared = [m for m in outlined(inputs, masks) if m.covers]
    for condition in sorted(set(conditions.values())):
        unknown = [
            f"{m.mask} ({m.used(condition)} can be used)" if m.few(condition) else m.mask
            for m in compared
            if not m.judged(condition)
        ]
        partly = [m for m in compared if m.judged(condition) and m.few(condition)]
        if partly and condition not in marks:
            on = ", ".join(f"{m.mask} judged in {m.used(condition)}" for m in partly)
            marks[condition] = [f"no warning, but {on}"]
        if not compared or unknown:
            text = f"missing outlines not checked: {named(unknown or masks)}"
            marks.setdefault(condition, []).append(text)
    every = dict.fromkeys(conditions.values(), "no warning")
    return every | {condition: "; ".join(said) for condition, said in marks.items()}


def never_checked(inputs: PageInputs, masks: Iterable[str]) -> list[str]:
    """Return the masks whose missing outlines can be checked in no condition, though others can."""
    known = {m.mask for m in outlined(inputs, masks) if m.covers}
    return [mask for mask in masks if mask not in known] if known else []


__all__ = [
    "Missing",
    "alone_card",
    "alone_shots",
    "doubtful_images",
    "empty_times_card",
    "missing_outlines",
    "missing_steps",
    "missing_table",
    "missing_text",
    "missing_title",
    "never_checked",
    "not_compared",
    "outlined",
    "row_marks",
    "uncovered_line",
]
