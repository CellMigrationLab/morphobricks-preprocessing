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
from morphobricks_preprocessing.description import Repeat
from morphobricks_preprocessing.mask_scan import PairRelation
from morphobricks_preprocessing.report_page_design import (
    NOTE_CODES,
    condition_text,
    control_card,
    design_text,
    gaps_by_channel,
    projection_text,
    repeats_by_condition,
    sort_issues,
)
from morphobricks_preprocessing.report_page_mask_files import mask_content_lines
from morphobricks_preprocessing.report_page_objects import percent_text
from morphobricks_preprocessing.report_page_sections import is_note
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, row_of, section_of, with_findings


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(
        tmp_path_factory.mktemp("design"), axes="CYX", shape=(2, 32, 32), mask_types=("Cells",)
    )
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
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


NINE = {f"r{n}": {f"c{i}": f"Day{n}" for i in range(1, 10)} for n in (1, 2, 3)}


def test_nine_conditions_of_three_repeats_are_three_biological_repeats(inputs):
    found = _design(inputs, NINE)
    assert design_text(found) == "9 conditions, 3 biological repeats in each"
    section = section_of(found, "imaged")
    assert "27 biological" not in section and design_text(found) in section


def test_repeats_are_counted_by_declared_group_not_by_folder_name(inputs):
    crossed = {"Day1": {"A": "r1", "B": "r2"}, "Day2": {"A": "r2", "B": "r1"}}
    assert repeats_by_condition(_design(inputs, crossed)) == {
        "A": {"Day1", "Day2"},
        "B": {"Day1", "Day2"},
    }
    own_names = {"Day1": {"A": "a1", "B": "b1"}}
    assert repeats_by_condition(_design(inputs, own_names)) == {"A": {"Day1"}, "B": {"Day1"}}


def test_without_declared_repeats_none_are_counted(inputs):
    found = replace(inputs, description=None)
    assert repeats_by_condition(found) == {}
    assert "not described" in design_text(found)
    assert "not described" in section_of(found, "imaged")


def test_repeats_nobody_described_are_never_counted_as_one(inputs):
    values = {c: {"single": [(100, 900), (100, 900)]} for c in "AB"}
    found = _design(inputs, {"single": {"A": "single", "B": "single"}})
    more = tuple(replace(f, relative_path=f"{f.labels[0]}/b.tif") for f in found.manifest.files)
    files = (*found.manifest.files, *more)
    found = replace(found, manifest=replace(found.manifest, files=files))
    found = with_findings(found, intensity(values))
    table = section_of(found, "imaged")
    assert ">one biological repeat<" not in table and table.count(">not described</td>") >= 4
    assert "separate patients, animals or cultures?" in table
    repeats = section_of(found, "alike")
    assert "Not compared, with one biological repeat" not in repeats
    assert "No action is needed" not in repeats


def gaps(page):
    """What is said of the channels that some biological repeats lack."""
    return " ".join(text for _, text, _ in gaps_by_channel(page, repeats_by_condition(page)))


def test_a_channel_imaged_in_fewer_repeats_is_named(inputs):
    found = _design(inputs, NINE, {"r2": ("DNA", "pMLC"), "r1": ("DNA",), "r3": ("DNA",)})
    text = gaps(found)
    assert (
        "Channel pMLC was imaged in only 1 of the 3 biological repeats of each condition." in text
    )
    assert "Channel DNA" not in text
    uneven = {"r1": {"A": "x", "B": "x"}, "r2": {"A": "y", "B": "y"}, "r3": {"A": "z"}}
    text = gaps(_design(inputs, uneven, {"r3": ("DNA",), "r1": ("DNA", "E")}))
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
    text = gaps(found)
    assert "Channel PHASE was not imaged in B, so it cannot be compared between that and" in text
    assert "every biological repeat" not in text.split("Channel", 1)[1]


def test_one_condition_still_says_which_channel_a_repeat_lacks(inputs):
    found = _design(inputs, {"r1": {"A": "x"}, "r2": {"A": "y"}}, {"r1": ("DNA", "E")})
    found = _with_channels(found, {"x": ("DNA", "E"), "y": ("DNA",)})
    assert "Channel E was imaged in only 1 of the 2 biological repeats" in gaps(found)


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
    shown = section_of(found, "imaged")
    assert "&lt;b&gt;A &amp; co" in shown and "<b>A" not in shown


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
    quiet = {"issues": [], "excluded": []}
    entry = inputs.manifest.files[0]
    bare = replace(entry, pixel_sizes=tuple(s for s in entry.pixel_sizes if s.role != "X"))
    files = (bare, *inputs.manifest.files[1:])
    found = replace(inputs, manifest=replace(inputs.manifest, files=files), run_report=quiet)
    row = row_of(found, "read")
    assert row.mark == "check"
    assert row.warned[0][1].title.startswith("Give the pixel size: 1 of ")
    assert row_of(replace(inputs, run_report=quiet), "read").mark == "ok"
    assert row_of(replace(inputs, run_report=None), "read").mark == "none"  # no run report


def test_notes_are_not_warnings_and_an_error_is_never_a_note(inputs):
    assert links.HARD_LINKED in NOTE_CODES
    note = {"severity": "warning", "code": links.HARD_LINKED, "message": "other names"}
    files = {"severity": "warning", "code": "non_tiff_file", "message": "8 files"}
    error = {**note, "severity": "error"}
    assert sort_issues([note, files, error]) == ([files, error], [note])
    page = replace(inputs, run_report={"issues": [note], "excluded": []})
    row = row_of(page, "read")
    assert row.mark == "ok" and not row.warned
    assert "other names" in section_of(page, "read")


def test_a_projection_is_said(inputs):
    assert projection_text(inputs) == ""
    record = {"method": "max", "images": [{"z_range": [0, 3]}, {"z_range": [0, 5]}]}
    found = replace(inputs, manifest=replace(inputs.manifest, projection=record))
    assert projection_text(found).startswith("maximum projections along Z, each made from 3 to 5")
    assert "The images are Z projections." in section_of(found, "imaged")
    same = {"method": "max", "images": [{"z_range": [0, 5]}, {"z_range": [0, 5]}]}
    found = replace(inputs, manifest=replace(inputs.manifest, projection=same))
    assert "each made from 5 slices" in projection_text(found)  # never "5 to 5 planes"
    mixed = {"method": "max", "images": [{"z_range": [0, 1]}, {"z_range": [0, 5]}]}
    found = replace(inputs, manifest=replace(inputs.manifest, projection=mixed))
    assert "each made from 5 slices" in projection_text(found)
    assert projection_text(found).endswith("1 image had one slice")
    assert "1 of 2 images are Z projections." in section_of(found, "imaged")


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
    assert all(is_note(card) and not card.compare for card in found)
    assert all("The command line has no option for this." in card.steps[0] for card in found)
    assert control_card(described(ids[0])) == []
    assert control_card(replace(inputs, description=None)) == []
