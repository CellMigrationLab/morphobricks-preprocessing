"""What a biologist found misleading on the report page (31 December 2026; made-up images only)."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from morphobricks_preprocessing.image_groups import NO_STANDARD, no_standard, unlike_others
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.report_page_card import first_part, unchecked_part
from morphobricks_preprocessing.report_page_design import one_repeat_card
from morphobricks_preprocessing.report_page_model import MaskPage
from morphobricks_preprocessing.report_page_sections import rows_of
from morphobricks_preprocessing.report_page_shots import typical_of
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, row_of, section_of, with_findings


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


def test_the_brightest_repeat_is_named_by_its_measure_only(inputs):
    values = {c: {"d1": [(100, 900)], "d2": [(100, 300)], "d3": [(100, 800)]} for c in "AB"}
    values["B"]["d3"] = [(100, 1500)]
    (_, card), = row_of(of_images(inputs, values), "alike").warned  # fmt: skip
    assert "(brightest pixels)" in card.title and "brightest repeat in every" not in card.title
    assert "is the brightest in each" not in card.found  # d1 in A, d3 in B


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
    assert body.startswith("<p><strong>First:</strong>") and said in body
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
