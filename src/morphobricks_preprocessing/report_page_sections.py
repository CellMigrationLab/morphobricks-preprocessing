"""The 19 questions of the report page: the one table of its sections, in their order.

:data:`SECTIONS` says for each question what draws it, how much of the run it was looked at
(:mod:`.report_page_coverage`), and which findings belong to it: those of ``serious`` and ``warns``
give the warning mark, those of ``notes`` are only said in its details. The order of the page, its
side menu, the first list and what was not checked all come from this table (:func:`rows_of`), and
:func:`mark` alone gives the mark. The words are in ``report_text/sections.toml``, by ``key``. Pure.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from morphobricks_normalization.issues import REPEAT_INTENSITY_SHIFT

from ._report_text import texts
from .channel_identity_model import POSSIBLE_CHANNEL_SWAP
from .image_checks_model import mark_of
from .image_groups import UNLIKE
from .intensity import GLASS_CODES
from .report_page_actions import UNBALANCED, actions
from .report_page_alike import alike_part, conditions_part
from .report_page_causes import causes_first
from .report_page_channels import channels_part
from .report_page_coverage import COVERED
from .report_page_design import ONE_REPEAT
from .report_page_experiment import imaged_part, read_part, steps_part
from .report_page_film_checks import BRIGHTNESS_VARIES, films_part
from .report_page_illumination import light_part
from .report_page_images import bright_part, focus_part, twice_part, unlike_part
from .report_page_imaging import setting_codes
from .report_page_masks import masks_part
from .report_page_model import Action, Coverage, PageInputs, Part
from .report_page_one_image import ONE_IMAGE
from .report_page_outlined import objects_part, tissue_part
from .report_page_plots import Figures
from .report_page_together import together_part
from .report_page_volumes import stacks_part
from .validation import plural

say = texts("sections")

TOP, EXPERIMENT, IMAGES, MASKS, END = "top", "experiment", "images", "masks", "end"
"""The groups of the page, in order."""


@dataclass(frozen=True)
class Section:
    """One question.

    ``build`` draws it. ``short``: with nothing found, its figure is in the details. ``by_eye``: the
    checks cannot say that all is right, so that finding nothing gives no tick; a note of ``doubts``
    does the same. ``to_know``: what it shows is not judged, and its mark says so. ``rests_on``
    gives the codes of the warnings of other sections that give it the warning mark too; they are
    listed and explained there only. Without an entry in
    :data:`.report_page_coverage.COVERED` it has a mark only with a warning.
    """

    key: str
    group: str
    build: Callable[[PageInputs, Figures], Part] | None = None
    serious: tuple[str, ...] = ()
    warns: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    short: bool = False
    by_eye: bool = False
    doubts: tuple[str, ...] = ()
    to_know: bool = False
    rests_on: Callable[[PageInputs], set[str]] | None = None

    @property
    def codes(self) -> tuple[str, ...]:
        """Every finding shown here."""
        return (*self.serious, *self.warns, *self.notes)


SECTIONS = (
    Section(
        "imaged",
        TOP,
        imaged_part,
        warns=(
            *("repeat_missing_conditions", "W_REPEAT_MISSING_CONDITIONS", "W_REFERENCE_UNPAIRED"),
            *(UNBALANCED, "one_file_per_time_point", "one_file_per_slice"),
            *("excluded_path_not_found", "folder_order_unsure", "folder_order_unsure_repeat_first"),
        ),
        notes=(
            *("no_control_marked", "repeats_in_one_condition"),
            *("excluded_images", "excluded_folder", ONE_REPEAT),
        ),
    ),
    Section("first", TOP),
    Section(
        "read",
        EXPERIMENT,
        read_part,
        serious=("damaged_images_left_out", "no_finite_pixels", "missing_zarr_chunks_with_data"),
        warns=(
            *("non_tiff_file", "missing_zarr_chunks", "non_finite_pixels", "link_outside_folder"),
            *("conversion_source_changed", "RUN_FOLDER_VERSION", "chunks_too_large_for_windows"),
            *("different_sizes", "different_pixel_sizes", "missing_pixel_size"),
            *("partial_pixel_size", "non_square_pixels", "W_AXIS_UNCALIBRATED"),
            *("invalid_physical_calibration", "unsupported_pixel_size_unit"),
            *("calibration_axis_absent", "calibration_differs_from_header"),
        ),
        notes=(
            *("files_beside_images", "empty_folder", "hard_linked_file", "axes_not_named"),
            *("small_size_difference", "near_square_pixels", "svs_baseline_only"),
            *("planes_read_in_blocks", "planes_measured_in_blocks", "default_cap_read_serially"),
        ),
        short=True,
    ),
    Section(
        "channels",
        EXPERIMENT,
        channels_part,
        serious=(POSSIBLE_CHANNEL_SWAP, "image_channels_exchanged"),
        warns=(
            *("channel_unlike_others", "channel_name_not_in_header", "partial_channel_coverage"),
            *("channel_order_differs_from_header", "channels_without_name", "W_UNUSED_CHANNEL"),
        ),
        notes=("channel_missing_from_repeats",),
    ),
    Section(
        "steps",
        EXPERIMENT,
        steps_part,
        warns=(
            *("different_z_steps", "missing_z_step", "different_plane_counts"),
            *("different_frame_intervals", "missing_frame_interval"),
            "W_MIXED_PLANES_AND_VOLUMES",
        ),
        notes=("masks_on_projected_images", "projection_masks_3d"),
        short=True,
    ),
    Section(
        "alike",
        EXPERIMENT,
        alike_part,
        warns=(
            *("repeat_intensity_shift", "repeat_less_sharp"),
            "brightness_follows_order",
        ),
        notes=(ONE_IMAGE,),
    ),
    Section(
        "conditions",
        EXPERIMENT,
        conditions_part,
        notes=("background_differs",),
        to_know=True,
        rests_on=setting_codes,
    ),
    Section("light", EXPERIMENT, light_part, warns=("uneven_light",)),
    Section("focus", IMAGES, focus_part, warns=("image_less_sharp",)),
    Section(
        "bright",
        IMAGES,
        bright_part,
        warns=(
            *("saturated_signal", "saturated_image", "slice_cut_off", "cut_at_camera_limit"),
            "signal_cut_at_zero",
        ),
        short=True,
    ),
    Section(
        "unlike",
        IMAGES,
        unlike_part,
        warns=("image_unlike_others", "no_intensity_spread", "channel_without_finite_pixels"),
        short=True,
    ),
    Section(
        "twice",
        IMAGES,
        twice_part,
        serious=("same_image_twice", "same_pixels_twice", "same_field_twice"),
        short=True,
    ),
    Section(
        "films",
        IMAGES,
        films_part,
        serious=("time_point_twice",),
        warns=("dark_time_point", "steady_brightness_change", "film_moves"),
        notes=("time_point_unlike_others", BRIGHTNESS_VARIES),
        doubts=(BRIGHTNESS_VARIES,),
    ),
    Section(
        "stacks",
        IMAGES,
        stacks_part,
        serious=("same_slice_twice", "dark_slice"),
        warns=("stack_cut_at_end", "signal_changes_with_depth"),
        short=True,
    ),
    Section(
        "masks",
        MASKS,
        masks_part,
        by_eye=True,
        serious=("mask_refused", "outlines_may_not_match"),
        warns=(
            *("mask_to_check_again", "mask_changed", "mask_missing"),
            *("mask_without_image", "mask_without_image_stores", "mask_outside_type_folder"),
            *("mask_in_inspection_folder", "mask_folder_in_experiment"),
            *("bank_outlines_not_copied", "bank_outlines_replaced", "outlines_only_in_bank"),
            "mask_status_not_recorded",
        ),
        notes=(
            *("mask_of_excluded_image", "mask_over_read_limit", "files_beside_masks"),
            "outlines_cover_image",
        ),
    ),
    Section(
        "objects",
        MASKS,
        objects_part,
        serious=("outlines_missing",),
        warns=(
            *("mask_without_outline", "time_points_without_outline", "objects_cut_by_stack"),
            *("one_number_for_all", "outline_number_unlike_others"),
        ),
        notes=("few_whole_outlines", "cut_outlines_unlike_others"),
    ),
    Section(
        "together",
        MASKS,
        together_part,
        warns=("outlines_without_partner", "mask_hierarchy_cycle"),
    ),
    Section(
        "tissue",
        MASKS,
        tissue_part,
        warns=("tissue_mostly_lost", *GLASS_CODES, "numbered_cores"),
    ),
    Section("unchecked", END),
    Section("files", END),
)
"""The page, in its order."""
HOME = {code: section for section in SECTIONS for code in section.codes}
"""The section of each finding; one with another code is a warning of the section on the files."""
READ = next(s for s in SECTIONS if s.key == "read")


@dataclass(frozen=True)
class Row:
    """One section of a page: its warnings and notes, each with its number, and its coverage."""

    section: Section
    warned: tuple[tuple[int, Action], ...] = ()
    noted: tuple[tuple[int, Action], ...] = ()
    coverage: Coverage | None = None
    part: Part = field(default_factory=Part)
    elsewhere: tuple[tuple[int, Action], ...] = ()
    """The warnings of other sections it rests on (:attr:`Section.rests_on`)."""

    @property
    def mark(self) -> str:
        """The mark of the section."""
        found = mark(len(self.warned) + len(self.elsewhere), self.coverage)
        doubted = any(a.about.code in self.section.doubts for _, a in self.noted)
        if found == "ok" and self.section.to_know:
            return "know"
        return "look" if found == "ok" and (self.section.by_eye or doubted) else found

    @property
    def shown(self) -> bool:
        """Whether the page has the section: the run holds something it can be asked of."""
        cover = self.coverage
        return cover is None or cover.total > 0 and not cover.off or bool(self.warned or self.noted)


def mark(found: int, coverage: Coverage | None) -> str:
    """Return the mark of a question, a kind of :data:`.report_kit.CHIPS`; "" for none.

    By :func:`.image_checks_model.mark_of`; one of two checks made is a check in part.
    So is one with something that was not looked for (``unmade``).
    """
    if not found and (coverage is None or not coverage.total):
        return ""
    if coverage is not None and coverage.partly:
        return mark_of(found, 1, 2)
    done, total = (coverage.done, coverage.total) if coverage else (0, 0)
    return mark_of(found, done, total + bool(done and coverage and coverage.unmade))


def is_note(finding: Action) -> bool:
    """Return whether a finding is only said in the details of its section; an error never is."""
    code = finding.about.code
    return not finding.error and code in HOME.get(code, READ).notes


def in_order(found: list[Action]) -> list[Action]:
    """Return the findings: warnings before notes, the serious first, then as the page's sections.

    Channels exchanged in a few wells or dishes only come after the findings on whole repeats.
    Unequal numbers of images, then images unlike the others come last: most often nothing is wrong.

    One that may come from another stands after it (:func:`.report_page_causes.causes_first`).
    """

    def place(finding: Action) -> tuple[bool, bool, bool, bool, int, bool]:
        code, section = finding.about.code, HOME.get(finding.about.code, READ)
        few = code == POSSIBLE_CHANNEL_SWAP and not finding.about.pairs
        serious = finding.error or (code in section.serious and not few)
        late = code == UNLIKE, code == UNBALANCED
        after = HOME[REPEAT_INTENSITY_SHIFT] if few else section
        return is_note(finding), not serious, *late, SECTIONS.index(after), few

    return causes_first(sorted(found, key=place))


def rows_of(inputs: PageInputs) -> list[Row]:
    """Return every section with its findings and coverage, not drawn yet (:func:`drawn`)."""
    found = list(enumerate(in_order(actions(inputs)), 1))
    rows = []
    for section in SECTIONS:
        codes = section.rests_on(inputs) if section.rests_on else ()
        mine = [(i, a) for i, a in found if HOME.get(a.about.code, READ) is section]
        rows.append(
            Row(
                section,
                tuple((i, a) for i, a in mine if not is_note(a)),
                tuple((i, a) for i, a in mine if is_note(a)),
                COVERED[section.key](inputs) if section.key in COVERED else None,
                elsewhere=tuple(
                    (i, a) for i, a in found if a.about.code in codes and not is_note(a)
                ),
            )
        )
    return rows


def drawn(rows: list[Row], inputs: PageInputs, figures: Figures) -> list[Row]:
    """Return the sections the page shows, each with its part."""
    return [
        replace(r, part=r.section.build(inputs, figures)) if r.section.build else r
        for r in rows
        if r.shown
    ]


def words(section: Section) -> dict[str, str]:
    """Return the section's own words: its ``title``, its ``checks`` and what it ``assumes``."""
    return say(section.key)


def _joined(names: list[str]) -> str:
    *most, end = names or [""]
    return f"{', '.join(most)}, and {end}" if most else end


def looked_for(row: Row, made: bool = True) -> str:
    """Return what the checks that were ``made`` look for, or those that were not; maybe empty."""
    checks, parts = words(row.section)["checks"], row.coverage.parts if row.coverage else None
    return _joined([t for part, t in checks.items() if (parts is None or part in parts) == made])


def assumed(row: Row) -> str:
    """Return what the checks that were made assume; empty when none was."""
    told, cover = words(row.section).get("assumes", ""), row.coverage
    if cover is None or row.warned:
        return told if isinstance(told, str) else " ".join(told.values())
    if not (cover.done or cover.partly):
        return ""
    if isinstance(told, str):
        return told
    return " ".join(t for part, t in told.items() if cover.parts is None or part in cover.parts)


def unit_of(row: Row) -> str:
    """Return what the checks look at, in the number of all of them."""
    return plural(row.coverage.total, row.coverage.unit).split(" ", 1)[-1]


def says_gap(row: Row) -> bool:
    """Return whether the section says on the page what its checks never see."""
    return row.shown and row.coverage is not None and bool(row.coverage.done or row.coverage.partly)


def not_assessed(row: Row, gap: bool = False) -> str:
    """Return the line on what was not assessed, and why; empty when all was.

    With ``gap``, also what the checks of the question never see.
    """
    left = left_over(row, gap)
    return say("not_assessed", what=left) if left else ""


def left_over(row: Row, gap: bool = False) -> str:
    """Return what :func:`not_assessed` says, without its first words."""
    cover, left = row.coverage, []
    if cover is None:
        return ""
    if cover.done < cover.total:
        why = "; ".join(w.rstrip(".") for w in cover.why) or say("no_reason")
        kind = "images" if cover.done else "where" if cover.where else "some"
        kind = kind if cover.done or cover.partly else "main" if row.warned else "all"
        what = looked_for(row, made=False) if kind == "some" else ""
        n = cover.total - cover.done
        whole = say("left", n=n, total=cover.total, unit=unit_of(row), what=what, why=why)
        left.append(whole["checks" if what else kind])
    if cover.done or cover.partly:
        left += [what.rstrip(".") for what in cover.unmade]
        left += [words(row.section)["gap"]] if gap and "gap" in words(row.section) else []
    return "; ".join(left)


def unchecked(rows: list[Row]) -> list[tuple[Section, str]]:
    """Return each question not looked at in every image, and what was not assessed."""
    return [(r.section, said) for r in rows if (said := not_assessed(r))]


__all__ = [
    "HOME",
    "SECTIONS",
    "Row",
    "Section",
    "assumed",
    "drawn",
    "in_order",
    "is_note",
    "left_over",
    "looked_for",
    "mark",
    "not_assessed",
    "rows_of",
    "says_gap",
    "unchecked",
    "unit_of",
    "words",
]
