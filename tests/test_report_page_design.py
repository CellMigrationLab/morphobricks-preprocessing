"""What the report page says first about the experiment (report audit of 15 December 2026).

What these tests hold: biological repeats are the declared repeat groups, never condition x
repeat; one repeat per condition is said to be descriptive only; a channel missing from some
repeats, a missing pixel size and a Z projection are said; notes are not warnings; and masks
whose format was checked are never green.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from morphobricks_preprocessing import links
from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.description import Repeat
from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.mask_scan import PairRelation
from morphobricks_preprocessing.report_page import _checked_card
from morphobricks_preprocessing.report_page_actions import todo_card
from morphobricks_preprocessing.report_page_design import (
    NOTE_CODES,
    comparison_text,
    condition_text,
    control_card,
    design_text,
    pixel_size_text,
    projection_text,
    repeat_count,
    short_comparison,
    sort_issues,
)
from morphobricks_preprocessing.report_page_model import About, Action
from morphobricks_preprocessing.report_page_more import (
    conditions_section,
    mask_content_lines,
    masks_section,
)
from morphobricks_preprocessing.report_page_objects import percent_text
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_sections import (
    data_section,
    images_section,
    repeats_section,
)
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, render_page, with_findings


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(
        tmp_path_factory.mktemp("design"), axes="CYX", shape=(2, 32, 32), mask_types=("Cells",)
    )
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    page = (run.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert "Can conditions be compared?" in page
    return found


def _design(inputs, repeats: dict[str, dict[str, str]], channels=None):
    """``inputs`` with ``repeats`` (repeat ID -> condition -> folder), one image per folder.

    ``channels`` gives the channel IDs of one repeat ID's images, when they differ.
    """
    entry = inputs.manifest.files[0]
    member = next(iter(next(iter(inputs.description.repeats.values())).members.values()))
    condition = next(iter(inputs.description.conditions.values()))
    names = sorted({c for members in repeats.values() for c in members})
    description = replace(
        inputs.description,
        conditions={c: replace(condition, source_folder=c) for c in names},
        repeats={
            group: Repeat(
                True,
                "2026-12-15",
                {c: replace(member, source_repeat=folder) for c, folder in members.items()},
            )
            for group, members in repeats.items()
        },
    )
    files = tuple(
        replace(
            entry,
            relative_path=f"{c}/{folder}/a.tif",
            labels=(c, folder, "single"),
            channel_ids=(channels or {}).get(group, entry.channel_ids),
        )
        for group, members in repeats.items()
        for c, folder in members.items()
    )
    manifest = replace(inputs.manifest, files=files)
    return replace(inputs, manifest=manifest, description=description)


ENOUGH = texts("design")("enough")
NINE = {f"r{n}": {f"c{i}": f"Day{n}" for i in range(1, 10)} for n in (1, 2, 3)}


def test_nine_conditions_of_three_repeats_are_three_biological_repeats(inputs):
    found = _design(inputs, NINE)
    assert repeat_count(found) == 3
    assert design_text(found) == "9 conditions, 3 biological repeats in each"
    section = data_section(found)
    assert "27 biological" not in section.headline + section.body
    assert "<span>biological repeats: <b>3</b></span>" in section.body


def test_repeats_are_counted_by_declared_group_not_by_folder_name(inputs):
    crossed = {"Day1": {"A": "r1", "B": "r2"}, "Day2": {"A": "r2", "B": "r1"}}
    assert repeat_count(_design(inputs, crossed)) == 2
    own_names = {"Day1": {"A": "a1", "B": "b1"}}
    assert repeat_count(_design(inputs, own_names)) == 1


def test_without_declared_repeats_none_are_counted(inputs):
    found = replace(inputs, description=None)
    assert repeat_count(found) is None
    assert "not described" in design_text(found)
    assert "no declared biological repeats, so this cannot show" in comparison_text(found)
    assert "<b>not described</b>" in data_section(found).body


@pytest.mark.parametrize(
    ("repeats", "start"),
    [
        ({"r1": {"A": "x"}}, "This run has one condition"),
        ({"r1": {"A": "x", "B": "x"}}, f"{ENOUGH} no. You can compare Cells or images"),
        ({"r1": {"A": "x", "B": "x"}, "r2": {"A": "y"}}, f"{ENOUGH} no."),
        (
            NINE,
            f"{ENOUGH} yes. The design has 9 ",
        ),
    ],
)
def test_what_the_design_allows_is_said(inputs, repeats, start):
    assert comparison_text(_design(inputs, repeats)).startswith(start)


def test_one_condition_can_still_be_explored(inputs):
    one = _design(inputs, {"r1": {"A": "x"}})
    assert "You can still compare its Cells or images with each other" in comparison_text(one)
    assert short_comparison(one) == "one condition, so no conditions to compare"


ONE = {"r1": {"A": "x", "B": "x"}}
TWO = {**ONE, "r2": {"A": "y", "B": "y"}}
THREE = {**TWO, "r3": {"A": "z", "B": "z"}}
NEEDED = "at least 3 biological repeats per condition are needed"


@pytest.mark.parametrize(
    ("repeats", "said", "short"),
    [
        (ONE, "Each condition has one biological repeat, so this cannot show that a difference "
         "is reproducible.", "each condition has one biological repeat"),
        ({**ONE, "r2": {"A": "y"}}, "B has one biological repeat, so this cannot show",
         "each condition has fewer than 3 biological repeats"),
        (TWO, NEEDED, "each condition has fewer than 3 biological repeats"),
        ({**TWO, "r3": {"A": "z"}}, NEEDED, "some conditions have fewer than 3 biological repeats"),
    ],
)  # fmt: skip
def test_reproducible_needs_three_repeats_in_every_condition(inputs, repeats, said, short):
    found = _design(inputs, repeats)
    text = comparison_text(found)
    assert text.startswith(f"{ENOUGH} no. You can compare Cells or images between")
    assert said in text and "can be checked across repeats" not in text
    assert short_comparison(found) == f"comparing conditions is an exploration, {short}"


def test_with_three_repeats_reproducibility_can_be_checked(inputs):
    found = _design(inputs, THREE)
    assert "can be checked across repeats" in comparison_text(found)
    assert "exploration" not in comparison_text(found) + short_comparison(found)


def test_a_channel_in_two_of_three_repeats_is_an_exploration(inputs):
    channels = {"r1": ("DNA", "E"), "r2": ("DNA", "E"), "r3": ("DNA",)}
    text = comparison_text(_design(inputs, THREE, channels))
    assert "Channel E was imaged in only 2 of the 3 biological repeats" in text
    assert "with fewer than 3 biological repeats, it cannot show that a difference is" in text


def test_undescribed_repeats_allow_an_exploration_only(inputs):
    found = _design(inputs, {"single": {"A": "single", "B": "single"}})
    more = tuple(replace(f, relative_path=f"{f.labels[0]}/b.tif") for f in found.manifest.files)
    files = (*found.manifest.files, *more)
    found = replace(found, manifest=replace(found.manifest, files=files))
    text = comparison_text(found)
    assert text.startswith(f"{ENOUGH} not known. You can compare Cells or images between")
    assert "Nobody described the biological repeats" in text and "cannot show that" in text
    assert short_comparison(found).endswith("exploration, the biological repeats are not described")


def test_repeats_nobody_described_are_never_counted_as_one(inputs):
    values = {c: {"single": [(100, 900), (100, 900)]} for c in "AB"}
    found = _design(inputs, {"single": {"A": "single", "B": "single"}})
    more = tuple(replace(f, relative_path=f"{f.labels[0]}/b.tif") for f in found.manifest.files)
    files = (*found.manifest.files, *more)
    found = replace(found, manifest=replace(found.manifest, files=files))
    found = with_findings(found, intensity(values))
    table = conditions_section(found, Figures([], 0, [])).body
    # Biological and technical repeats of two conditions, and the medians of two channels.
    assert table.count(">not described</td>") == 8
    repeats = repeats_section(found, Figures([], 10_000, [])).body
    assert "nobody described the repeats" in repeats
    assert "one biological repeat" not in repeats and "No action is needed" not in repeats


def test_technical_repeats_are_counted_only_where_folders_name_them(inputs):
    found = _design(inputs, NINE)
    line = "<span>technical repeats, all conditions: <b>{}</b></span>"
    assert line.format("not described") in data_section(found).body
    files = tuple(
        replace(f, labels=(*f.labels[:2], f"well{i % 2}"))
        for i, f in enumerate(found.manifest.files)
    )
    wells = replace(found, manifest=replace(found.manifest, files=files))
    assert line.format(27) in data_section(wells).body


def test_the_image_type_is_what_was_described_not_the_kind_of_light(inputs):
    shown = data_section(inputs).body  # transmitted light and SHG are separate channels too
    assert "separate channels" in shown and "fluorescence" not in shown
    files = tuple(replace(f, channel_ids=f.channel_ids[:1]) for f in inputs.manifest.files)
    single = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert "one channel per image" in data_section(single).body
    colour = replace(inputs, manifest=replace(inputs.manifest, image_type="rgb"))
    assert "colour (RGB)" in data_section(colour).body


def test_a_channel_imaged_in_fewer_repeats_is_named(inputs):
    found = _design(inputs, NINE, {"r2": ("DNA", "pMLC"), "r1": ("DNA",), "r3": ("DNA",)})
    text = comparison_text(found)
    assert (
        "Channel pMLC was imaged in only 1 of the 3 biological repeats of each condition." in text
    )
    assert text.endswith(
        "Comparing this channel is then an exploration: with one repeat, it cannot show that a "
        "difference is reproducible."
    )
    assert "Channel DNA" not in text
    uneven = {"r1": {"A": "x", "B": "x"}, "r2": {"A": "y", "B": "y"}, "r3": {"A": "z"}}
    text = comparison_text(_design(inputs, uneven, {"r3": ("DNA",), "r1": ("DNA", "E")}))
    assert "Channel E was not imaged in every biological repeat of A (1 of 3), B (1 of 2)." in text


def test_a_channel_absent_from_a_condition_cannot_be_compared_there(inputs):
    two = {"r1": {"A": "x"}, "r2": {"A": "y"}, "r3": {"B": "x"}, "r4": {"B": "y"}}
    found = _design(inputs, two, {"r1": ("DNA", "PHASE"), "r2": ("DNA", "PHASE"), "r3": ("DNA",)})
    found = replace(
        found,
        manifest=replace(
            found.manifest,
            files=tuple(
                replace(f, channel_ids=("DNA",)) if f.labels[0] == "B" else f
                for f in found.manifest.files
            ),
        ),
    )
    text = comparison_text(found)
    assert "Channel PHASE was not imaged in B, so it cannot be compared between that and" in text
    assert "every biological repeat" not in text.split("Channel", 1)[1]


def test_one_condition_still_says_which_channel_a_repeat_lacks(inputs):
    found = _design(inputs, {"r1": {"A": "x"}, "r2": {"A": "y"}}, {"r1": ("DNA", "E")})
    found = _with_channels(found, {"x": ("DNA", "E"), "y": ("DNA",)})
    assert "Channel E was imaged in only 1 of the 2 biological repeats" in comparison_text(found)


def _with_channels(inputs, by_folder):
    files = tuple(replace(f, channel_ids=by_folder[f.labels[1]]) for f in inputs.manifest.files)
    return replace(inputs, manifest=replace(inputs.manifest, files=files))


def test_an_uneven_design_gives_the_range_of_repeats(inputs):
    uneven = {"r1": {"A": "x", "B": "x"}, "r2": {"A": "y"}, "r3": {"A": "z"}}
    assert design_text(_design(inputs, uneven)) == (
        "2 conditions, between 1 and 3 biological repeats per condition"
    )


def test_names_from_folders_are_escaped_in_the_first_lines_and_the_conditions(inputs):
    name = "<b>A & co"
    found = _design(inputs, {"r1": {name: "x", "B": "x"}, "r2": {"B": "y"}})
    assert name in comparison_text(found)
    first = _checked_card(found, [], [])
    body = conditions_section(found, Figures([], 0, [])).body
    for html in (first, body):
        assert "Can conditions be compared?" in html
        assert "&lt;b&gt;A &amp; co" in html and "<b>A" not in html


def test_the_cards_to_solve_are_named_once_in_the_list_of_cards(inputs):
    found = _design(inputs, NINE)
    kinds = ("problem", "observe", "check", "know", "look")
    cards = [Action(kind, f"card {kind}", "", (), about=About(kind)) for kind in kinds]

    def checked(page, some):
        return _checked_card(page, [], some)

    card = checked(found, cards)
    assert "3 of the things to look at can look like a difference" in " ".join(card.split())
    assert '<a href="#todo">Before you analyse</a>' in card
    assert "#action" not in card and "card problem" not in card  # the list is not there twice
    listed = todo_card(cards, compares=True)
    assert all(f"<strong>{i}. card {kind}</strong>" in listed for i, kind in enumerate(kinds, 1))
    assert "Before you compare conditions, look at 1 to 3: each can look like" in listed
    assert "look at 1, 3: each" in todo_card([cards[0], replace(cards[1], compare=False), cards[2]],
                                             compares=True)  # fmt: skip
    assert "look at 1: it can" in todo_card(cards[2:], False, compares=True)
    assert "Before you compare" not in todo_card(cards) + todo_card(cards[3:], compares=True)
    assert "found nothing that can look like a difference" in checked(found, cards[3:])
    alike = [replace(card, compare=False) for card in cards]
    assert "found nothing that can look like a difference" in checked(found, alike)
    one = _design(inputs, {"r1": {"A": "x"}})
    assert "Before you compare" not in checked(one, cards)


def test_a_condition_is_shown_by_its_described_name_when_no_other_has_it(inputs):
    names = {"17": "drug", "18": "DMSO", "19": "same", "20": "same", "21": "17"}
    found = _design(inputs, {"r1": dict.fromkeys(names, "x")})
    described = found.description.conditions
    conditions = {
        key: replace(c, display_name=names[c.source_folder]) for key, c in described.items()
    }
    found = replace(found, description=replace(found.description, conditions=conditions))
    assert [found.condition(c) for c in names] == ["drug", "DMSO", "19", "20", "21"]
    assert found.condition("other") == "other"
    assert condition_text(found, "17") == "drug"


def test_a_missing_pixel_size_asks_to_be_checked(inputs):
    assert pixel_size_text(inputs) == ""
    entry = inputs.manifest.files[0]
    bare = replace(entry, pixel_sizes=tuple(s for s in entry.pixel_sizes if s.role != "X"))
    files = (bare, *inputs.manifest.files[1:])
    found = replace(inputs, manifest=replace(inputs.manifest, files=files))
    assert pixel_size_text(found).startswith("The pixel size is missing for 1 of ")
    quiet = {"issues": [], "excluded": []}
    section = data_section(replace(found, run_report=quiet))
    assert section.chips == ("check",)
    assert "Pixel size missing for 1 image." in section.headline
    assert data_section(replace(inputs, run_report=quiet)).chips == ("ok",)
    assert "check" in data_section(replace(found, run_report=None)).chips  # no run report


def test_notes_are_not_warnings_and_an_error_is_never_a_note(inputs):
    assert links.HARD_LINKED in NOTE_CODES
    note = {"severity": "warning", "code": links.HARD_LINKED, "message": "other names"}
    files = {"severity": "warning", "code": "non_tiff_file", "message": "8 files"}
    error = {**note, "severity": "error"}
    assert sort_issues([note, files, error]) == ([files, error], [note])
    section = data_section(replace(inputs, run_report={"issues": [note], "excluded": []}))
    assert section.chips == ("ok",)
    assert section.headline.endswith("no warning and 1 note recorded.")
    assert "other names" in section.body
    assert "None besides the notes below." in section.body
    none = data_section(replace(inputs, run_report={"issues": [], "excluded": []}))
    assert "The run recorded none." in none.body


def test_a_projection_is_said(inputs):
    assert projection_text(inputs) == ""
    record = {"method": "max", "images": [{"z_range": [0, 3]}, {"z_range": [0, 5]}]}
    found = replace(inputs, manifest=replace(inputs.manifest, projection=record))
    assert projection_text(found).startswith("maximum projections along Z, each made from 3 to 5")
    assert "The images are Z projections." in data_section(found).headline
    same = {"method": "max", "images": [{"z_range": [0, 5]}, {"z_range": [0, 5]}]}
    found = replace(inputs, manifest=replace(inputs.manifest, projection=same))
    assert "each made from 5 slices" in projection_text(found)  # never "5 to 5 planes"
    mixed = {"method": "max", "images": [{"z_range": [0, 1]}, {"z_range": [0, 5]}]}
    found = replace(inputs, manifest=replace(inputs.manifest, projection=mixed))
    assert "each made from 5 slices" in projection_text(found)
    assert projection_text(found).endswith("1 image had one slice")
    assert "1 of 2 images are Z projections." in data_section(found).headline


def _pair(child, parent, none, outside=0, relation="inside", direct=True, across=(0, 0)):
    evidence = {
        "children": 1000,
        "inside": 1000 - outside,
        "split_between_parents": across[0],
        "ambiguous_parent": across[1],
        "outside_parents": outside,
        "parents_with_0_children": none,
        "parents_with_1_child": 900,
        "parents_with_2_children": 60,
        "parents_with_3_or_more_children": 12,
    }
    return PairRelation(child, parent, relation, direct, evidence)


def test_cells_without_a_nucleus_are_said_in_words(inputs):
    class Report:
        objects = ()
        relationships = (
            _pair("Nuclei", "Cells", 660, 3),
            _pair("Nuclei", "Cells2", 5, 0, "same_objects"),
            _pair("Spots", "Cells", 7, 0, direct=False),
            _pair("Nuclei", "<i>", 6, 0, across=(5, 1)),
        )

    masks = replace(
        inputs.masks, relationships=Report(), declared=(("cells", "Cells", "instances"),)
    )
    assert mask_content_lines(masks) == [
        "cells with no Nuclei inside: 660 of 1,632 (40 %)",
        "<i> with no Nuclei inside: 6 of 978 (less than 1 %); Nuclei that cross the border of <i>, "
        "counted in none: 6",
        "Nuclei outside every cells: 3 of 1,000 (less than 1 %)",
    ]


def test_a_share_is_0_or_100_percent_only_when_exact():
    assert [percent_text(n / 1632) for n in (1, 1631, 1632)] == [
        "less than 1 %",
        "more than 99 %",
        "100 %",
    ]


def test_masks_not_checked_are_not_called_wrong(inputs):
    def headline(*states):
        files = tuple(replace(inputs.masks.files[0], state=s) for s in states)
        return masks_section(replace(inputs, masks=replace(inputs.masks, files=files))).headline

    assert headline("not yet checked", "not yet checked").startswith("none of 2 files checked yet")
    partly = headline("checked", "checked", "not yet checked", "not yet checked")
    assert partly.startswith(
        "2 of 4 mask files can be opened and match their declared type, 2 not checked yet"
    )
    assert "1 refused" in headline("checked", "refused")


def test_checked_masks_are_never_green(inputs):
    section = masks_section(inputs)
    assert "ok" not in section.chips
    every = replace(
        inputs.masks, files=tuple(replace(f, state="checked") for f in inputs.masks.files)
    )
    section = masks_section(replace(inputs, masks=every))
    assert section.chips == ("format",)
    assert "whether the outlines fit the images was not checked" in section.headline


def test_images_that_were_not_compared_are_said_so(inputs):
    section = images_section(inputs)
    assert section.headline.startswith("images not compared with each other (no group has ")
    assert section.chips == ("partial",)  # saturation was checked


def test_the_comparison_comes_before_every_section(inputs):
    page = render_page(inputs, ())
    assert page.index("Can conditions be compared?") < page.index('class="glance-row"')


@pytest.mark.parametrize(
    ("names", "asked"),
    [
        (("treated", "DMSO"), "DMSO"),
        (("cells_ctrl", "cells_cond2"), "cells_ctrl"),
        (("KO", "Wild-type"), "Wild-type"),
        (("WT_DMSO", "WT_drug"), "WT_DMSO"),  # a word in every name tells nothing
        (("mock", "vehicle"), "mock or vehicle"),
        (("train", "test"), None),
        (("siCtrl", "siKRAS"), "siCtrl"),
        (("shControl_2", "shTLN1"), "shControl_2"),
        (("KO", "siScramble"), "siScramble"),
        (("DMSO1", "drug1"), "DMSO1"),
        (("DMSO1", "DMSO2"), None),
        (("WT1", "siWT1"), None),  # a gene
        (("shmocked", "siding"), None),
        (("mockingbird", "Dmsogen"), None),
        (("uncontrolled", "vehicles2go"), None),
        (("controlled", "positive control"), None),  # whole words; not what others are held against
    ],
)
def test_the_page_asks_whether_a_condition_named_like_a_control_is_one(inputs, names, asked):
    ids = tuple(inputs.description.conditions)
    folders = [c.source_folder for c in inputs.description.conditions.values()]

    def described(reference=None):
        conditions = {
            key: replace(c, display_name=name, reference=None)
            for (key, c), name in zip(inputs.description.conditions.items(), names, strict=True)
        }
        conditions[ids[1]] = replace(conditions[ids[1]], reference=reference)
        return replace(inputs, description=replace(inputs.description, conditions=conditions))

    found = control_card(described())
    shown = [described().condition(folder) for folder in folders]
    assert shown == list(names)
    title = f"No control is marked. Is {asked} the control?"
    assert [card.title for card in found] == ([title] if asked else [])
    assert all(card.kind == "check" and not card.compare for card in found)
    assert all("The command line has no option for this." in card.steps[0] for card in found)
    assert control_card(described(ids[0])) == []
    assert control_card(replace(inputs, description=None)) == []
