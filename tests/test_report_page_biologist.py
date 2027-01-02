"""What a biologist found misleading on the report page (31 December 2026; made-up images only)."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from morphobricks_preprocessing.channel_identity_model import (
    ChannelFinding,
    ChannelIdentityReport,
    ChannelSignature,
    Unit,
)
from morphobricks_preprocessing.image_groups import NO_STANDARD, no_standard, unlike_others
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.report_page_actions import ONLY_CHANNEL_UNLIKE, actions
from morphobricks_preprocessing.report_page_card import answer_lines, first_part, unchecked_part
from morphobricks_preprocessing.report_page_design import by_reason, one_repeat_card
from morphobricks_preprocessing.report_page_experiment import channels_part, imaged_part
from morphobricks_preprocessing.report_page_findings import UNLIKE_OTHERS, beside_swaps, unjudged
from morphobricks_preprocessing.report_page_model import About, Action, MaskPage
from morphobricks_preprocessing.report_page_one_image import unexplained
from morphobricks_preprocessing.report_page_sections import in_order, rows_of
from morphobricks_preprocessing.report_page_shots import typical_of
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, row_of, section_of, with_findings

FOUR_LINES = 520
"""Characters of about four lines of the short answer."""


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(
        tmp_path_factory.mktemp("biologist"), axes="CYX", shape=(2, 32, 32), mask_types=("Nuclei",)
    )
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def of_images(inputs, values):
    """The page of images with these ``(median, high)`` values, by condition and repeat."""
    found = with_findings(inputs, intensity(values))
    entry = inputs.manifest.files[0]
    files = tuple(
        replace(entry, relative_path=s.source_relative_path, channel_ids=s.channels,
                labels=(s.condition, s.biological_repeat, "single"))
        for s in found.findings.intensity.summaries
    )  # fmt: skip
    manifest = replace(inputs.manifest, files=files)
    return replace(found, manifest=manifest, description=None, masks=MaskPage())


def test_more_than_half_of_a_group_is_no_exception():
    groups = [("a", "b", "c", "d"), ("e", "f", "g")]
    assert no_standard(groups, {"a", "b"}) == set()  # half of it
    assert no_standard(groups, {"a", "b", "c", "e"}) == {"a", "b", "c", "d"}


def test_a_repeat_of_two_kinds_of_images_names_none(inputs):
    two_kinds = [(100, 188 + i) for i in range(4)] + [(100, 1000 + i) for i in range(4)]
    check, _ = unlike_others(of_images(inputs, {"A": {"r1": two_kinds}}))
    assert check.flags == () and len(check.loose) == 8
    assert NO_STANDARD in dict(check.not_checked)
    one_odd = [*[(100, 1000 + i) for i in range(7)], (100, 9000)]
    check, _ = unlike_others(of_images(inputs, {"A": {"r1": one_odd}}))
    assert [f.images for f in check.flags] == [("A/r1/07.tif",)] and check.loose == ()


def test_an_image_a_check_names_is_never_the_typical_one(inputs):
    report = intensity({"A": {"r1": [(100, 500), (110, 510), (120, 520)]}})
    first, middle, last = report.summaries
    paths = {s.source_relative_path for s in (first, middle, last)}
    others = paths - {middle.source_relative_path}
    assert typical_of(report, first, "DNA", "median", {middle.source_relative_path}) in others
    assert typical_of(report, first, "DNA", "median", paths) is None


def test_wells_unlike_themselves_are_explained_only_by_a_difference_on_the_page(inputs):
    """One bright image makes the repeat differ: that is its own note, and explains no well."""
    plain = [(100 + i, 500 + i) for i in range(10)]
    page = of_images(inputs, {"A": {"r1": [*plain[:9], (100, 9000)], "r2": plain}})
    assert any(map(page.findings.intensity.is_named, page.findings.intensity.comparisons))
    unit = Unit("A", "r1", "single")
    odd = ChannelFinding(UNLIKE_OTHERS, unit, "DNA", 4.0, ("level",), (1, 2, 1))
    signature = ChannelSignature(unit, "DNA", "uint16", 1, 2, 1, None, 5)
    others = [replace(signature, unit=Unit("A", "r2", f"w{i}")) for i in range(3)]
    identity = ChannelIdentityReport(signatures=(signature, *others), findings=(odd,), compared=4)
    page = replace(page, findings=replace(page.findings, identity=identity))
    assert unexplained(page) == [odd]
    assert ONLY_CHANNEL_UNLIKE in {a.about.code for a in actions(page)}  # the run has one channel


def of_wells(inputs, swapped, unlike=(), wells=6):
    """Two repeats of ``wells`` wells each: those with exchanged channels, and those unlike."""
    entry = inputs.manifest.files[0]
    a, b = entry.channel_ids[:2]
    units = [Unit("A", r, f"w{i}") for r in ("r1", "r2") for i in range(wells)]
    files = tuple(replace(entry, relative_path="/".join(u) + ".tif", labels=u) for u in units)
    odd = ChannelFinding(UNLIKE_OTHERS, units[0], b, 4.0, ("level",), (1, 2, 1))
    swap = replace(odd, code="possible_channel_swap", channel=a, nearest=b, nearest_distance=0.1,
                   clear=True)  # fmt: skip
    found = [replace(swap, unit=Unit("A", *u)) for u in swapped]
    found += [replace(odd, unit=Unit("A", *u), distance=9.0) for u in unlike]
    signature = ChannelSignature(units[0], a, "uint16", 1, 2, 1, None, 5)
    identity = ChannelIdentityReport(
        signatures=tuple(replace(signature, unit=u, channel=c) for u in units for c in (a, b)),
        findings=tuple(found),
        compared=2 * len(units),
    )
    page = with_findings(inputs, None, identity)
    manifest = replace(inputs.manifest, files=files)
    return replace(page, manifest=manifest, description=None, masks=MaskPage()), a, b


def test_channels_exchanged_in_one_well_of_many_say_nothing_of_its_repeat(inputs):
    page, a, b = of_wells(inputs, [("r1", "w0")], [("r2", f"w{i}") for i in range(2)])
    found = {x.about.code: x for _, x in row_of(page, "channels").warned}
    exchanged, unlike = found["possible_channel_swap"], found[UNLIKE_OTHERS]
    assert exchanged.title == f"{a} looks like {b} in 1 of 12 wells or dishes"
    assert unlike.title == f"{b} looks unlike itself in 2 of 12 wells or dishes, all in r2"
    assert (exchanged.about.channels, unlike.about.channels) == ((a,), (b,))
    assert beside_swaps(page) == set() and exchanged.about.pairs == ()
    assert "probably imaged the same way" not in " ".join(exchanged.steps)
    assert "same repeat as" not in section_of(page, "channels")
    shift = Action("", "", (), About("repeat_intensity_shift", pairs=(("r1", a),)))
    assert in_order([exchanged, shift]) == [shift, exchanged]


def test_channels_exchanged_in_half_a_repeat_ask_for_its_other_wells(inputs):
    page, a, _ = of_wells(inputs, [("r1", "w2"), ("r1", "w3")], wells=4)
    exchanged = row_of(page, "channels").warned[0][1]
    assert beside_swaps(page) == {("A", "r1", "w0"), ("A", "r1", "w1")}
    assert "The other wells of this repeat" in exchanged.steps[1]
    shift = Action("", "", (), About("repeat_intensity_shift", pairs=(("r1", a),)))
    first, second = in_order([shift, exchanged])
    assert first == exchanged and second.causes
    shown = section_of(page, "channels").split("<details")[0]
    assert shown.index("<td>w2</td>") < shown.index("<td>w0</td>")  # those with a finding first


def test_the_short_answers_stay_short_with_sixty_conditions(inputs):
    names = [f"BRD-K{i:08d}-001-02-5" for i in range(60)]
    values = {
        c: {"r1": [(100 + 9 * i, 900)] * 2, "r2": [(100 + 9 * i, 5000 + i)] * 2}
        for i, c in enumerate(names)
    }
    rows = rows_of(of_images(inputs, values))
    assert any(r.warned for r in rows)
    for row in rows:
        said = " ".join(answer_lines(row))
        assert len(said) < FOUR_LINES and said.count("BRD-") <= 6, said


def test_two_repeats_and_the_confirmed_folders_are_said_in_the_details(inputs):
    one = [(100, 900)]
    told = [
        imaged_part(of_images(inputs, {"A": {f"r{i}": one for i in range(n)}}), None).details
        for n in (1, 2, 3)
    ]
    assert ["from 3 repeats on" in said for said in told] == [False, True, False]
    repeats = inputs.description.repeats
    assert "were confirmed as biological repeats on " in imaged_part(inputs, None).details
    never = {k: replace(r, confirmed=False, confirmed_on="") for k, r in repeats.items()}
    never = replace(inputs, description=replace(inputs.description, repeats=never))
    assert "confirmed as" not in imaged_part(never, None).details


def test_the_distance_of_every_channel_is_one_table_in_the_details(inputs):
    unit = ("A", "r1", "single")
    distances = ((unit, "DNA", 0.84), (unit, "Actin", 4.21), (("A", "r2", "single"), "DNA", 1.0))
    page = of_images(inputs, {"A": {"r1": [(1, 2)], "r2": [(1, 2)]}})
    identity = ChannelIdentityReport(compared=3, distances=distances)
    page = replace(page, findings=replace(page.findings, identity=identity))
    told = re.sub(r' class="num"', "", channels_part(page, None).details)
    assert "<th>Actin</th><th>DNA</th>" in told
    assert "<td>4.2</td><td>0.84</td>" in told and "<td>-</td><td>1</td>" in told


def test_a_repeat_apart_is_named_whatever_the_brightest_is(inputs):
    values = {c: {"d1": [(100, 900)], "d2": [(100, 300)], "d3": [(100, 800)]} for c in "AB"}
    values["B"]["d3"] = [(100, 1500)]
    (_, card), = row_of(of_images(inputs, values), "alike").warned  # fmt: skip
    assert card.title.startswith("d2 has a lower intensity than the other repeats in DNA")
    assert "d1" not in card.title and "d3" not in card.title  # the brightest: d1 in A, d3 in B


@pytest.mark.parametrize(
    ("values", "said"),
    [
        ({"A": {"r1": [(1, 2)]}, "B": {"r1": [(1, 2)]}}, "Only one image per condition"),
        ({"A": {"r1": [(1, 2)] * 2}, "B": {"r1": [(1, 2)] * 2}}, "Only one biological repeat per"),
        ({"A": {"r1": [(1, 2)]}, "B": {"r1": [(1, 2)], "r2": [(1, 2)]}}, "repeat in A:"),
    ],
)
def test_what_cannot_be_compared_leads_the_first_list(inputs, values, said):
    page = of_images(inputs, values)
    (card,) = one_repeat_card(page)
    assert said in card.title
    body, _ = first_part(rows_of(page), True, len(page.manifest.files))
    assert body.startswith('<ul class="answer"><li><strong>Keep in mind:</strong>') and said in body
    enough = of_images(inputs, {"A": {"r1": [(1, 2)], "r2": [(1, 2)]}})
    assert one_repeat_card(enough) == []


def test_colour_images_have_no_section_that_cannot_apply(inputs):
    manifest = replace(inputs.manifest, image_type=RGB)
    rows = rows_of(replace(inputs, manifest=manifest))
    shown = {r.section.key for r in rows if r.shown}
    assert not {"light", "focus"} & shown and "bright" in shown
    body, _ = unchecked_part(rows, ())
    assert "Is the light even across the image?" in body


def test_masks_without_a_finding_have_no_tick(inputs):
    drawn = section_of(inputs, "masks")
    assert "✅" not in drawn and drawn.count("no check says that they are right") <= 1
    assert re.search(r"Nothing found|Not checked|Please check", drawn)


def test_a_check_not_made_assumes_nothing(inputs):
    assert "This assumes" not in section_of(inputs, "light")


def test_a_channel_that_differs_in_most_wells_is_not_judged(inputs):
    """More than half of the wells: there is no usual look to compare with, and no warning."""
    units = [("A", "r1", f"w{i}") for i in range(4)]
    odd = ChannelFinding("channel_unlike_others", units[0], "DNA", 4.0, ("level",), (1, 2, 1))
    signatures = tuple(ChannelSignature(u, "DNA", "uint16", 1, 2, 1, None, 5) for u in units)

    def page(n):
        found = tuple(replace(odd, unit=u) for u in units[:n])
        identity = ChannelIdentityReport(signatures=signatures, findings=found, compared=4)
        return replace(inputs, findings=replace(inputs.findings, identity=identity))

    assert unjudged(page(2)) == {} and len(unexplained(page(2))) == 2
    assert unjudged(page(3)) == {"DNA": (3, 4)} and unexplained(page(3)) == []


def test_the_same_reason_is_written_once_with_its_conditions(inputs):
    messages = [f"Condition '{c}', channel DNA: cannot be compared." for c in "AB"]
    spread = "channel DNA: whether {} outliers in their median intensity cannot be assessed."
    messages += [
        "Condition 'A', biological repeat 'r1', " + spread.format("5 of its 5 images are"),
        "Condition 'B', biological repeat 'r2', "
        + spread.format("1 of its 5 images is an").replace("outliers", "outlier"),
        "Another note.",
    ]
    assert by_reason(inputs, messages) == [
        "DNA: cannot be compared. So in A, B.",
        "DNA: whether images are outliers in their median intensity cannot be assessed. "
        "So in A (r1), B (r2).",
        "Another note.",
    ]
