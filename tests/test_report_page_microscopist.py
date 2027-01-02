"""What a microscopist found misleading on the report page (31 December 2026)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from morphobricks_preprocessing import report_page_coverage as coverage
from morphobricks_preprocessing import report_page_illumination
from morphobricks_preprocessing.channel_identity_model import (
    ChannelFinding,
    ChannelIdentityReport,
    Unit,
)
from morphobricks_preprocessing.illumination import CORNER_LIMIT
from morphobricks_preprocessing.image_check_limits import LIGHT_CORNER
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.mask_scan import MaskReport, MaskTypeSummary, PairRelation
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_card import answer_lines, first_part, section_html
from morphobricks_preprocessing.report_page_coverage import COVERED
from morphobricks_preprocessing.report_page_design import named_projections
from morphobricks_preprocessing.report_page_experiment import steps_part
from morphobricks_preprocessing.report_page_findings import beside_swaps
from morphobricks_preprocessing.report_page_illumination import _picture
from morphobricks_preprocessing.report_page_imaging import counts_title, differs_within_only
from morphobricks_preprocessing.report_page_mask_files import kind_cards
from morphobricks_preprocessing.report_page_model import About, Action, Coverage, MaskPage, Part
from morphobricks_preprocessing.report_page_one_image import (
    ONE_IMAGE,
    of_named_images,
    own_differences,
    own_shifts,
)
from morphobricks_preprocessing.report_page_sections import SECTIONS, Row, rows_of, words
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import row_of, with_findings
from test_report_page_biologist import of_images


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("microscopist"), axes="CYX", shape=(2, 32, 32))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


@pytest.mark.parametrize("key", COVERED)
def test_a_mark_without_a_finding_names_what_was_checked(key):
    section = next(s for s in SECTIONS if s.key == key)
    told = words(section)
    said = " ".join(answer_lines(Row(section, coverage=Coverage(4, 4), part=Part())))
    checks = list(told["checks"].values())
    assert said.startswith(f"Looked for and not found: {checks[0]}") and " (4 of 4 images)." in said
    assert all(check in said for check in checks) and said.endswith(told.get("gap", "images)."))
    for part, check in told["checks"].items():  # only what was looked for is named
        made = Coverage(4, 4, parts=(part,))
        said = " ".join(answer_lines(Row(section, coverage=made, part=Part())))
        assert check in said and not any(other in said for other in checks if other != check)
    none = " ".join(answer_lines(Row(section, coverage=Coverage(0, 4, ("why",)), part=Part())))
    assert none == "Not checked: why."


def test_a_second_finding_follows_in_a_small_letter_unless_it_starts_with_a_name(inputs):
    light = next(s for s in SECTIONS if s.key == "light")
    titles = [
        "Uneven light",
        "Repeats differ",
        "Control: dark",
        "DNA is dark",
        "Img_1.tif is dark",
    ]
    for second in titles[1:]:
        both = tuple((i, Action(t, "", (), About("x"))) for i, t in enumerate((titles[0], second)))
        row = Row(light, warned=both, coverage=Coverage(4, 4), names=frozenset({"Control"}))
        small = second.replace("Repeats", "repeats")
        assert f"Uneven light; {small}" in " ".join(answer_lines(row))
    assert set(inputs.manifest.files[0].channel_ids) < row_of(inputs, "light").names


def test_only_what_ran_is_said_of_colour_images_and_of_one_image(inputs):
    colour = replace(inputs, manifest=replace(inputs.manifest, image_type=RGB))
    assert coverage.bright(colour).parts == ("high",)
    assert "cut off at 0" not in " ".join(answer_lines(row_of(colour, "bright")))
    light = next(s for s in SECTIONS if s.key == "light")
    row = Row(light, warned=((1, Action("Uneven", "", (), About("x"))),), coverage=Coverage(1, 1))
    assert ["whole repeats" in first_part([row], False, n)[0] for n in (1, 2)] == [False, True]


def test_masks_in_a_circle_or_with_one_number_are_findings(inputs):
    def page(kinds, pairs=(), pieces=6.0):
        types = {n: MaskTypeSummary(n, kind, 4, 4, pieces) for n, kind in kinds.items()}
        report = MaskReport(images=4, types=types, pairs=pairs)
        declared = tuple((f"{n}_id", n, "instances") for n in kinds)
        return replace(inputs, masks=MaskPage(declared=declared, relationships=report))

    ab = PairRelation("a", "b", "inside", True, {})
    circle = page({"a": "instances", "b": "instances"}, (ab, replace(ab, child="b", parent="a")))
    (card,) = kind_cards(circle)
    assert (card.about.code, sorted(card.about.masks)) == ("mask_hierarchy_cycle", ["a_id", "b_id"])
    (card,) = kind_cards(page({"a": "one_value", "b": "instances"}))
    assert (card.about.code, card.about.masks) == ("one_number_for_all", ("a_id",))
    assert card in [a for _, a in row_of(page({"a": "one_value"}), "objects").warned]
    assert kind_cards(page({"a": "one_value"}, pieces=1.0)) == []  # one object in each image
    assert kind_cards(inputs) == []


def test_the_first_list_names_what_was_checked_and_not_the_question(inputs):
    films = next(s for s in SECTIONS if s.key == "films")
    body, _ = first_part([Row(films, coverage=Coverage(2, 2))], False, 2)
    assert "a film with a dark time point or a steady change of brightness" in body


def test_a_repeat_that_one_named_image_lifts_is_no_finding_of_its_own(inputs):
    plain = [(100 + i, 500 + i) for i in range(10)]
    lifted = [*plain[:9], (100, 9000)]
    page = of_images(inputs, {"A": {"r1": lifted, "r2": plain}})
    (known,) = of_named_images(page).values()
    assert known == ("A/r1/09.tif",)
    assert own_differences(page) == [] and own_shifts(page) == []
    (note,) = [a for a in actions(page) if a.about.code == ONE_IMAGE]
    assert note.about.images == known and not note.compare
    row = row_of(page, "alike")
    assert (
        not row.warned and "Without A/r1/09.tif, which is named by another check" in row.part.clear
    )
    assert (
        " ".join(answer_lines(row)).startswith("Without A/r1/09.tif")
        and "With the image itself" in row.part.clear
    )


def test_a_repeat_that_differs_in_all_its_images_stays_a_finding(inputs):
    plain = [(100 + i, 500 + i) for i in range(10)]
    page = of_images(inputs, {"A": {"r1": [*[(300, 1500 + i) for i in range(9)], (300, 9000)],
                                    "r2": plain}})  # fmt: skip
    assert of_named_images(page) == {} and own_differences(page)


def test_the_other_wells_of_an_exchanged_repeat_are_to_be_looked_at(inputs):
    values = {c: {"d1": [(1, 2)], "d2": [(1, 2)]} for c in "AB"}
    page = of_images(inputs, values)
    files = tuple(replace(f, channel_ids=("DNA", "AGP")) for f in page.manifest.files)
    page = replace(page, manifest=replace(page.manifest, files=files))
    unit = Unit("A", "d1", "single")
    swap = tuple(
        ChannelFinding("possible_channel_swap", unit, a, 0.0, b, 1.0)
        for a, b in (("DNA", "AGP"), ("AGP", "DNA"))
    )
    page = with_findings(page, page.findings.intensity, ChannelIdentityReport(findings=swap))
    assert beside_swaps(page) == {("B", "d1", "single")}
    (card,) = [a for a in actions(page) if a.about.code == "possible_channel_swap"]
    assert "look at them before you correct anything" in " ".join(card.steps[:3])
    assert "B / d1" in card.steps[1] and "d2" not in card.steps[1]


def test_a_missing_channel_leads_the_answer_of_its_section(inputs):
    first = inputs.manifest.files[0]
    files = tuple(
        replace(f, channel_ids=f.channel_ids[:1]) if f.labels == first.labels else f
        for f in inputs.manifest.files
    )
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    lost = first.channel_ids[1]
    body, _ = first_part(rows_of(page), True, len(files))
    assert f"{lost} is not in every repeat" in body.split('<p class="answer">')[0]
    conditions = {f.labels[0] for f in files}
    there = ", ".join(sorted(conditions - {first.labels[0]}))
    said = f"{lost} is present in {len(conditions) - 1} of {len(conditions)} conditions ({there})."
    assert answer_lines(row_of(page, "channels"))[0] == said
    assert lost not in " ".join(answer_lines(row_of(page, "imaged")))


@pytest.mark.parametrize(("shadow", "limit"), [(None, LIGHT_CORNER), (False, CORNER_LIMIT)])
def test_the_colour_of_a_corner_follows_the_limit_of_the_check(monkeypatch, shadow, limit):
    def low(value):
        monkeypatch.setattr(
            report_page_illumination, "corner_values", lambda _: {"top left": value}
        )
        entry = {"repeat_group": "r1", "channel": "DNA", "shadow": shadow}
        return " low" in _picture({**entry, "picture": {"png": "", "low": 0.3, "high": 1.2}})

    assert low(limit - 0.01) and not low(limit + 0.01)


@pytest.mark.parametrize(
    ("name", "said"),
    [("a-zProject.tif", True), ("MAX_a.tif", True), ("max_projection.tif", True),
     ("a.tif", False), ("maximus.tif", False), ("climax.tif", False)],
)  # fmt: skip
def test_a_projection_is_known_by_its_file_name(inputs, name, said):
    files = tuple(replace(f, relative_path=f"A/{name}") for f in inputs.manifest.files[:1])
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert bool(named_projections(page)) is said


def test_the_same_split_in_every_condition_is_no_difference_between_them(inputs):
    def page(times):
        first, places = inputs.manifest.files[0], ("A/r1", "A/r2", "B/r1", "B/r2")
        files = [
            replace(first, labels=(*p.split("/"), "single"), relative_path=f"{p}.tif", t_count=t)
            for p, t in zip(places, times, strict=True)
        ]
        return replace(inputs, manifest=replace(inputs.manifest, files=tuple(files)))

    split = page((3, 5, 3, 5))
    assert differs_within_only(split, "different_plane_counts")
    assert counts_title(split) == "Films of different length: 3 or 5 time points"
    assert "<th>time points</th>" in steps_part(split, None).figure.replace(' class="num"', "")
    assert not differs_within_only(page((3, 3, 5, 5)), "different_plane_counts")
    assert not differs_within_only(page((3, 3, 3, 3)), "different_plane_counts")
    assert not differs_within_only(split, "missing_channel")


def test_what_can_be_done_at_the_microscope_is_one_line(inputs):
    light = next(s for s in SECTIONS if s.key == "light")
    found = Action("Uneven light", "", ("Look.",), About("uneven_light"))
    drawn = section_html(Row(light, warned=((1, found),), coverage=Coverage(4, 4)), [found])
    assert drawn.count("At the microscope:") == 1


def test_one_image_is_said_to_be_read_and_nothing_to_be_compared(inputs):
    """No tick for a comparison that nothing was compared in."""
    film = replace(inputs.manifest.files[0], t_count=5)
    one = replace(inputs, manifest=replace(inputs.manifest, files=(film,)))
    assert coverage.read(one).parts == ("files",)
    assert (coverage.steps(one).done, coverage.steps(one).total) == (0, 1)
    said = " ".join(answer_lines(row_of(one, "read")))
    assert "an image file that cannot be read (1 of 1 image)" in said and "difference" not in said
    two = replace(film, relative_path="b.tif")
    two = replace(inputs, manifest=replace(inputs.manifest, files=(film, two)))
    assert coverage.read(two).parts == ("files", "size") and coverage.steps(two).done == 2
