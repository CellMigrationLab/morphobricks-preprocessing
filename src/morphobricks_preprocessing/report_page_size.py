"""The report page's one card about the size of the images (design ``html-report.md`` section 3b).

Two images can differ in their number of pixels, in the size of a pixel, or in both; what matters
for numbers per image is the area they show. :func:`size_card` says it in one card, in place of
the warnings ``different_sizes``, ``different_pixel_sizes``, ``missing_pixel_size`` and
``W_AXIS_UNCALIBRATED`` (:func:`told_codes`), which stay recorded:

- every pixel size known: the areas, in µm². "Please check" when the largest is
  ``image_area_fold_limit`` times the smallest or more, else a note (owner decision D53);
- some or no pixel size known: the same card asks for it, and says what is known in pixels.

Images the user stated as measured in pixels, and Z steps stated so, are not asked for: one plain
line says how many there are (:func:`.report_page_data.pixels_line`; owner decision, 25 December
2026). When no other image lacks a size there is no such card; ``different_sizes``,
``different_pixel_sizes`` and ``missing_pixel_size`` then keep their general ones.

A run with a volume keeps the general
cards of the first three. Pure: the manifest's entries, no image is read.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from ._report_text import texts
from .image_type import RGB
from .length_units import to_micrometers
from .manifest_files import FileEntry
from .manifest_volume import AXIS_UNCALIBRATED, VOLUME
from .physical_sizes import same_pixel_size
from .report_kit import esc, note_html, table_html
from .report_page_data import calibrated, stated_in_pixels, step_in_pixels, unsized
from .report_page_design import channel_orders, named, projection_text
from .report_page_model import About, Action, PageInputs
from .size_checks import role_size

say = texts("size")

SAME_AREA = 1.01
"""Areas up to this many times the smallest are called the same."""
OPEN_ROWS = 10
"""Sizes shown in an open table; more are folded."""


@dataclass(frozen=True)
class _Image:
    """One plane image: its height and width in pixels and its pixel size (Y, X) in µm.

    ``stated``: the user stated it as measured in pixels, so its size is not asked for.
    """

    path: str
    condition: str
    pixels: tuple[int, int]
    size: tuple[float, float] | None
    stated: bool = False

    @property
    def count(self) -> int:
        return math.prod(self.pixels)

    @property
    def field(self) -> tuple[float, float]:
        return tuple(n * s for n, s in zip(self.pixels, self.size, strict=True))

    @property
    def area(self) -> float:
        return math.prod(self.field)


@dataclass(frozen=True)
class _Sizes:
    """Every image, those with a pixel size, and what differs between them."""

    images: tuple[_Image, ...]
    known: tuple[_Image, ...]

    @property
    def unknown(self) -> str:
        """Say that a pixel size nobody stated is not known; empty when there is none."""
        if all(i.stated or i.size is not None for i in self.images):
            return ""
        return say("pixel_size_not_known", known=" for all" if self.known else "")

    @property
    def pixels_differ(self) -> bool:
        return len({i.pixels for i in self.images}) > 1

    @property
    def size_differs(self) -> bool:
        """True when two known pixel sizes differ, by the rule of ``different_pixel_sizes``."""
        if not self.known:
            return False
        ends = [(min(axis), max(axis)) for axis in zip(*(i.size for i in self.known), strict=True)]
        return not same_pixel_size([low for low, _ in ends], [high for _, high in ends])

    @property
    def ratio(self) -> float:
        """The largest known area over the smallest, rounded so 1.25 is 1.25; 1 with none."""
        areas = [i.area for i in self.known] or [1.0]
        return round(max(areas) / min(areas), 9)


def pixel_micrometres(entry: FileEntry) -> tuple[float, float] | None:
    """Return an image's pixel size along Y and X in µm, or None when one is not known."""
    # Only X and Y: the step along T is a time, which is no length.
    sizes = {s.role: to_micrometers(s.value, s.unit) for s in entry.pixel_sizes if s.role in "YX"}
    found = (sizes.get("Y"), sizes.get("X"))
    return None if None in found else found


def _measured(files: Sequence[FileEntry], stacks: bool = False) -> _Sizes | None:
    """Return the images' sizes; None when this card cannot tell them (see the module).

    Z-stacks have none here unless ``stacks``: the card compares areas of plane images.
    """
    images = []
    for f in files:
        if f.shape is None or f.roles is None or (f.image_kind == VOLUME and not stacks):
            return None
        try:
            image = _Image(
                f.relative_path,
                f.labels[0],
                role_size(f.shape, f.roles),
                pixel_micrometres(f),
                stated_in_pixels(f),
            )
        except ValueError:  # no Y or X role, or a length that is no number in µm
            return None
        if image.size is not None and not 0 < image.area < math.inf:
            return None
        images.append(image)
    return _Sizes(tuple(images), tuple(i for i in images if i.size is not None))


def settled_codes(inputs: PageInputs) -> set[str]:
    """Return the warning that only says what the user stated: sizes or Z steps in pixels.

    None while another image lacks a size, or a Z-stack its Z step: those are still asked for.
    ``missing_pixel_size`` stays: images in pixels beside others in µm cannot be compared in size.
    """
    files = inputs.manifest.files
    asked = unsized(files) or any(
        f.image_kind == VOLUME and z_micrometres(f) is None and not step_in_pixels(f) for f in files
    )
    stated = any(stated_in_pixels(f) or step_in_pixels(f) for f in files)
    if asked or not stated:
        return set()
    return {AXIS_UNCALIBRATED}


def told_codes(inputs: PageInputs) -> set[str]:
    """Return the recorded warnings :func:`size_card`, or the line on pixels, answers for."""
    files = inputs.manifest.files
    if calibrated(files) < len(files) and not unsized(files):
        return settled_codes(inputs)
    sizes = _measured(files)
    asked = {AXIS_UNCALIBRATED} if calibrated(files) < len(files) else settled_codes(inputs)
    if sizes is None:
        return asked
    told = {
        "different_sizes": sizes.pixels_differ,
        "different_pixel_sizes": sizes.size_differs,
        "missing_pixel_size": 0 < len(sizes.known) < len(sizes.images),
    }
    return asked | {code for code, said in told.items() if said}


def size_card(inputs: PageInputs) -> list[Action]:
    """Return the card on the size of the images; nothing when all are known and the same."""
    files = inputs.manifest.files
    sizes = _measured(files)
    if missing := unsized(files):
        return [_give_pixel_size(inputs, missing, sizes)]
    if calibrated(files) < len(files):  # the others are stated in pixels: no area to compare
        return []
    if sizes is None or not (sizes.pixels_differ or sizes.size_differs):
        return []
    limit = inputs.limits.image_area_fold_limit
    larger = sizes.ratio >= limit
    return [
        Action(
            "check" if larger else "know",
            _title(sizes, larger),
            _found(sizes, larger, limit),
            _steps(sizes, larger),
            _table(inputs, sizes) + note_html(say("please_check_from", limit=limit)),
            ("data",),
            about=About("different_pixel_sizes" if sizes.size_differs else "different_sizes"),
        )
    ]


def size_gap(inputs: PageInputs) -> str:
    """Return what stays unknown when the card on a missing size is not one to solve first.

    That is when no image has a pixel size and all have the same number of pixels. Empty
    otherwise, and for a single image.
    """
    for card in size_card(inputs):
        if not card.compare and say("magnification") in card.found:
            return f"{card.title}. {say('magnification')}"
    return ""


def size_note(inputs: PageInputs) -> str:
    """Return where "The data" says the size warnings are explained, when the card is a note."""
    for card in size_card(inputs):
        if card.kind == "know":
            return say("see_card", title=card.title)
    return ""


def size_text(inputs: PageInputs) -> str:
    """Return the images' height and width in pixels and in µm, in one or two sentences."""
    planes = [f for f in inputs.manifest.files if f.image_kind != VOLUME]
    if not planes:
        return _stacks_text(inputs.manifest.files)
    sizes = _measured(planes)
    if sizes is None or not sizes.images:
        return ""
    text = f"{_pixels(sizes.images)}."
    if len(sizes.known) < len(sizes.images):
        return text + sizes.unknown
    if sizes.size_differs or sizes.pixels_differ:
        return say("area_differs", text=text)
    one = sizes.known[0]
    return say(
        "one_pixel", text=text, size=_pixel(one.size), sizes=_each(sizes), field=_by(one.field)
    )


def _each(sizes: _Sizes) -> str:
    return say("it_shows") if len(sizes.images) == 1 else say("each_shows")


def _stacks_text(files: Sequence[FileEntry]) -> str:
    """Return the same of a run of Z-stacks only, with the distance between their slices."""
    sizes = _measured(files, stacks=True)
    if sizes is None or not sizes.images:
        return ""
    text, one = f"{_pixels(sizes.images)}.", sizes.known[0] if sizes.known else None
    if len(sizes.known) < len(sizes.images):
        text += sizes.unknown
    elif sizes.size_differs or sizes.pixels_differ:
        text += say("area_differs_stacks")
    else:
        text += say(
            "one_pixel_after", size=_pixel(one.size), sizes=_each(sizes), field=_by(one.field)
        )
    steps = [z_micrometres(f) for f in files]
    known = [step for step in steps if step is not None]
    if not known:
        # A Z step stated in pixels is said by ``pixels_line``, not asked about here.
        return text if all(map(step_in_pixels, files)) else say("z_step_not_known", text=text)
    low, high = min(known), max(known)
    span = f"{low:.4g}" if f"{low:.4g}" == f"{high:.4g}" else f"{low:.4g} to {high:.4g}"
    some = "" if len(known) == len(steps) else say("where_known", n=len(known), steps=len(steps))
    return say("z_step", text=text, span=span, some=some)


def z_micrometres(entry: FileEntry) -> float | None:
    """Return the distance between two slices in µm, None when it is not known."""
    return next((s.micrometers() for s in entry.pixel_sizes if s.role == "Z"), None)


def size_cells(entry: FileEntry) -> tuple[str, str]:
    """Return an image's height and width in pixels and the size of a pixel, for a table."""
    sizes = _measured([entry], stacks=True)
    if sizes is None:
        return say("not_known")
    (one,) = sizes.images
    return _by(one.pixels), say("size_not_known") if one.size is None else _pixel(one.size)


# Every pixel size known ----------------------------------------------------------------------


def _title(sizes: _Sizes, larger: bool) -> str:
    """Say what differs: the area, or only the pixels that show the same area."""
    if larger:
        low, high = _ends(sizes.known, "area")
        what = (
            say("title_same_pixels")
            if not sizes.pixels_differ
            else say("title_differs")
            if sizes.size_differs
            else say("title_may_differ")  # or a binned image's size is wrong
        )
        return say("extent", what=what, low=_by(low.field), high=_by(high.field))
    if sizes.ratio > SAME_AREA:
        show = "show" if sizes.size_differs else say("may_show")
        return say("title_slightly", show=show)
    if sizes.size_differs:
        how = say("numbers_pixels") if sizes.pixels_differ else say("pixel_sizes")
        return say("title_same_area", how=how)
    return say("title_same_area_shape")


def _found(sizes: _Sizes, larger: bool, limit: float) -> str:
    """Say the pixels, the size of a pixel, then the area they give."""
    low, high = _ends(sizes.known, "pixel")
    size = (
        _pixel_range(low, high)
        if sizes.size_differs
        else say("same_pixel_size", size=_pixel(low.size))
    )
    joined = "and" if sizes.pixels_differ == sizes.size_differs else "but"
    low, high = _ends(sizes.known, "area")
    if sizes.ratio > SAME_AREA:
        area = say(
            "largest_and_smallest",
            ratio=_times(sizes.ratio, limit),
            low=_number(low.area),
            high=_number(high.area),
        )
    else:
        area = say("about_the_same", area=_number(high.area))
    text = f"{_pixels(sizes.images)}, {joined} {size}. {area}"
    if larger:
        text += say("more_objects")
    if sizes.size_differs:
        text += say("same_object")
        text += say("per_pixel")
    return text


def _steps(sizes: _Sizes, larger: bool) -> tuple[str, ...]:
    """Return what to do: about the pixel sizes when they differ, about the area when it does."""
    per_area = say("step_per_area")
    if sizes.size_differs:
        steps = [
            say("step_check"),
        ]
        if sizes.ratio > SAME_AREA:
            steps.append(per_area)
        steps.append(say("step_in_um"))
        return tuple(steps)
    if larger:
        return (
            say("binned"),
            say("step_see_table"),
            per_area,
        )
    if sizes.ratio > SAME_AREA:
        return (
            say("binned"),
            say("step_usually_nothing"),
        )
    return (say("step_nothing"),)


# A pixel size missing ------------------------------------------------------------------------


def _give_pixel_size(inputs: PageInputs, missing: int, sizes: _Sizes | None) -> Action:
    """Return the card asking for the pixel size, with what is known of the images' sizes."""
    title = say("missing_title", missing=missing, n=len(inputs.manifest.files))
    found = say("missing_found")
    steps = say("missing_steps")
    lacking = tuple(f.relative_path for f in inputs.manifest.files if unsized([f]))
    if sizes is None or not (sizes.pixels_differ or sizes.known):
        stacked = _measured(inputs.manifest.files, stacks=True)
        same = stacked is not None and not stacked.pixels_differ and not stacked.known
        if len(inputs.manifest.files) > 1:
            found += f" {say('magnification')}"
        about = About("missing_pixel_size", paths=lacking)  # no list of them on this card
        return Action(
            "check", title, found, steps, sections=("data",), compare=not same, about=about
        )
    if sizes.pixels_differ:
        title += say("missing_and_differ")
        low, high = _ends(sizes.images, "count")
        found += f" {_pixels(sizes.images)}"
        if (ratio := high.count / low.count) > SAME_AREA:
            times = _times(ratio, inputs.limits.image_area_fold_limit)
            found += say("missing_times", times=times)
        found += "."
    may = say("may_show_larger")
    unknown = say("not_known_same")
    if sizes.ratio > SAME_AREA:
        may = say("show_larger")
        unknown = say("others_not_known")
        if not sizes.pixels_differ:
            title += say("others_differ")
        low, high = _ends(sizes.known, "area")
        found += say(
            "known_from_to", n=len(sizes.known), low=_number(low.area), high=_number(high.area)
        )
    if sizes.size_differs:
        low, high = _ends(sizes.known, "pixel")
        found += say("known_range", pixel_sizes=_pixel_range(low, high))
    if sizes.ratio > SAME_AREA and not sizes.size_differs:
        steps += (say("binned"),)
    found += f" {unknown}"
    steps += (say("until_then", may=may),)
    about = About("missing_pixel_size", images=lacking)
    return Action("check", title, found, steps, _table(inputs, sizes), ("data",), about=about)


# Words and the table -------------------------------------------------------------------------


def _ends(images: Sequence[_Image], of: str) -> tuple[_Image, _Image]:
    """Return the images with the smallest and the largest area, pixel or pixel count."""
    keys = {
        "area": lambda i: (i.area, i.pixels),
        "pixel": lambda i: (math.prod(i.size), i.size),
        "count": lambda i: (i.count, i.pixels),
    }
    return min(images, key=keys[of]), max(images, key=keys[of])


def _pixels(images: Sequence[_Image]) -> str:
    heights, widths = zip(*(i.pixels for i in images), strict=True)
    if len({*heights}) == len({*widths}) == 1:
        who = say("one_image_has") if len(images) == 1 else say("every_image_has")
        return say("pixels", who=who, pixels=_by(images[0].pixels))
    (high, wide) = (
        f"{min(sides)} to {max(sides)}" if min(sides) < max(sides) else f"{sides[0]}"
        for sides in (heights, widths)
    )
    return say("pixels_range", high=high, wide=wide)


def _number(value: float) -> str:
    """Return a length or an area: whole from 100, else 3 digits."""
    return f"{value:,.0f}" if value >= 100 else f"{value:.3g}"


def _times(ratio: float, limit: float) -> str:
    """Return a ratio: 3 digits below 2, then 2, whole from 100; never rounded up to the limit."""
    if ratio < limit:
        ratio = min(ratio, limit - 0.01)
    digits = 3 if ratio < max(2, limit) else 2
    return f"{ratio:,.0f}" if ratio >= 100 else f"{ratio:.{digits}g}"


def _by(pair: tuple[float, float]) -> str:
    return " × ".join(str(n) if isinstance(n, int) else _number(n) for n in pair)


def _pixel(size: tuple[float, float]) -> str:
    """Return a pixel size in µm: one number for a square pixel, else height × width."""
    y, x = size
    return f"{x:.4g} µm" if same_pixel_size([y], [x], roles=("X",)) else f"{y:.4g} × {x:.4g} µm"


def _pixel_range(low: _Image, high: _Image) -> str:
    return say("pixel_size_range", low=_pixel(low.size), high=_pixel(high.size))


def _table(inputs: PageInputs, sizes: _Sizes) -> str:
    """Return one row per size, the smallest first: what it shows, how many images and which."""
    rows: dict[tuple[str, ...], list[_Image]] = defaultdict(list)
    for i in sorted(sizes.images, key=lambda i: (i.size is None, i.area if i.size else i.count)):
        shown = (say("size_not_known"),) * 3
        if i.size is not None:
            shown = (_number(i.area), _by(i.field), _pixel(i.size))
        rows[(*shown, _by(i.pixels))].append(i)
    first = 0 if sizes.known else 3  # no column of "not known" only
    headers = say("columns")
    table = table_html(
        (*headers[first:], "images", "conditions", say("which_images")),
        [
            (
                *key[first:],
                len(those),
                named(sorted({inputs.condition(i.condition) for i in those})),
                named([i.path for i in those]),
            )
            for key, those in rows.items()
        ],
        numeric=(4 - first,),
        where="run_manifest.json",
    )
    if len(rows) <= OPEN_ROWS:
        return table
    return f"<details><summary>{esc(say('all_sizes', n=len(rows)))}</summary>{table}</details>"


def _image_type(inputs: PageInputs) -> str:
    """Return what the images' channels are; never the kind of light, which is not recorded."""
    if inputs.manifest.image_type == RGB:
        return say("colour_rgb")
    several = any(len(f.channel_ids) > 1 for f in inputs.manifest.files)
    return say("separate_channels") if several else say("one_channel_per_image")


def data_facts(inputs: PageInputs) -> list[tuple[str, str]]:
    """Return the rows of what the run recorded about its images as a whole."""
    m = inputs.manifest
    files = m.files
    return [
        (say("pixel_type"), m.dtype or "mixed"),
        (say("image_type"), _image_type(inputs)),
        (
            say("z_projection"),
            projection_text(inputs) or say("projection_not_known"),
        ),
        (say("stored_axes"), ", ".join(sorted({f.axes for f in files}))),
        (
            say("channels"),
            "; or ".join(", ".join(order) for order in channel_orders(inputs)),
        ),
        (say("size_images"), size_text(inputs) or say("size_not_recorded")),
        say("pixel_size_recorded", files=calibrated(files), n=len(files)),
        (say("calibration_file"), "used" if m.calibration_sha256 else "none"),
        (say("experiment_folder"), _name(m.experiment_root)),
    ]


def _name(path: str) -> str:
    """Return the last part of a recorded folder (never the whole path)."""
    return path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] if path else say("not_recorded")


__all__ = [
    "data_facts",
    "SAME_AREA",
    "pixel_micrometres",
    "settled_codes",
    "size_card",
    "size_gap",
    "size_cells",
    "size_note",
    "size_text",
    "told_codes",
    "z_micrometres",
]
