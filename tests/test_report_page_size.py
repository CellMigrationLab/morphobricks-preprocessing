"""The report page's one card about the size of the images (design html-report.md section 3b).

What these tests hold: the images differ in what they show (µm²), not only in pixels, and the
card says which; "Please check" from 1.25 times the smallest area; without every pixel size, one
card asks for it and gives no area it cannot know; an older manifest, or a volume, keeps the
general cards; no recorded warning is dropped.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, RunInputs
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.recorded_sizes import RecordedSize
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_data import pixels_line
from morphobricks_preprocessing.report_page_sections import data_section
from morphobricks_preprocessing.report_page_size import settled_codes, size_card, told_codes
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run

CODES = ("different_sizes", "different_pixel_sizes", "missing_pixel_size")
PER_PIXEL = (
    " The image measures on this page (such as focus and the correlation of neighbouring pixels) "
    "are computed on pixels, so they are not directly comparable between images with different "
    "pixel sizes."
)
NO_SIZE = "W_AXIS_UNCALIBRATED"
GIVE = "Give the pixel size: "


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("size"), axes="CYX", shape=(2, 64, 64))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def sized(inputs, *images):
    """The run's images: ``(height, width, pixel size in µm, (Y, X), None or "pixels")``."""
    files = []
    for k, (y, x, size) in enumerate(images):
        base = inputs.manifest.files[k % len(inputs.manifest.files)]
        both = size if isinstance(size, tuple) else (size, size)
        pixel_sizes = tuple(
            RecordedSize(role, None, None, None)
            if value is None
            else RecordedSize(role, None, None, "pixels")
            if value == "pixels"
            else RecordedSize(role, value, "micrometer", "header")
            for role, value in (("X", both[1]), ("Y", both[0]))
        )
        entry = replace(
            base, relative_path=f"{base.labels[0]}/rep1/{k}.tif", shape=(2, y, x),
            pixel_sizes=pixel_sizes,
        )  # fmt: skip
        files.append(entry)
    issues = [
        {"code": c, "severity": "warning", "message": f"Recorded {c}.", "action": "", "paths": []}
        for c in (*CODES, NO_SIZE)
    ]
    manifest = replace(inputs.manifest, files=tuple(files))
    return replace(inputs, manifest=manifest, run_report={"issues": issues})


def only(inputs):
    (found,) = size_card(inputs)
    return found


def text(card):
    return " ".join((card.title, card.found, *card.steps, card.body))


def test_images_of_one_size_have_no_card(inputs):
    same = sized(inputs, (64, 64, 0.5), (64, 64, 0.5004))  # within 0.1 %: one size
    assert size_card(same) == []
    assert told_codes(same) == set()


def test_the_users_limit_decides_from_which_area_the_card_says_please_check(inputs):
    page = sized(inputs, (64, 64, 0.5), (64, 72, 0.5))  # 1.125 times the area
    assert only(page).kind == "know" and "from 1.25 times the smallest" in only(page).body
    lower = only(replace(page, limits=ReportLimits(image_area_fold_limit=1.1)))
    assert lower.kind == "check" and "from 1.1 times the smallest area" in lower.body


def test_another_magnification_is_the_same_pixels_and_another_area(inputs):
    found = only(sized(inputs, (2048, 2048, 0.1), (2048, 2048, 0.2)))
    assert found.kind == "check"
    assert found.title == (
        "Same number of pixels, but not the same area: 205 × 205 to 410 × 410 µm"
    )
    assert found.found == (
        "Every image has 2048 × 2048 pixels (height × width), but the size of a pixel goes from "
        "0.1 µm to 0.2 µm. By these sizes, the largest image shows 4 times the area of "
        "the smallest (41,943 to 167,772 µm²). A larger area can hold more objects. The "
        "same object does not cover the same number of pixels in every image." + PER_PIXEL
    )
    assert any("per area, not per image" in s for s in found.steps)
    assert found.steps[0].startswith("Check the pixel sizes")


def test_the_same_area_with_other_pixels_is_a_note(inputs):
    found = only(sized(inputs, (1024, 1024, 0.2), (2048, 2048, 0.1)))
    assert found.kind == "know"
    assert found.title == "The images show about the same area, with different numbers of pixels"
    assert "are 1024 to 2048 pixels high and 1024 to 2048 pixels wide" in found.found
    assert "every image shows about the same area (41,943 µm²)" in found.found
    assert PER_PIXEL in found.found
    assert not any("per area" in s for s in found.steps)
    assert any("in µm, not in pixels" in s for s in found.steps)


def test_a_larger_image_with_the_same_pixel_is_another_area(inputs):
    found = only(sized(inputs, (200, 200, 0.5), (400, 400, 0.5)))
    assert found.kind == "check"
    assert found.title == "The images may not show the same area: 100 × 100 to 200 × 200 µm"
    assert "but the recorded size of a pixel is the same in all of them (0.5 µm)" in found.found
    assert "does not cover the same number of pixels" not in found.found
    assert PER_PIXEL not in found.found
    # The same field binned, its pixel size left as it was, looks the same: that is asked first.
    assert found.steps[0].startswith("If some images were binned or resized, check their pixel")
    assert found.steps[-1].startswith("If the pixel sizes are right, compare numbers and totals")


@pytest.mark.parametrize(
    ("width", "kind", "title"),
    [
        (125, "check", "The images may not show the same area"),
        (124, "know", "The images may show slightly different areas"),
        (101, "know", "The images show about the same area, but differ in height or width"),
    ],
)
def test_the_limit_is_on_the_area(inputs, width, kind, title):
    found = only(sized(inputs, (100, 100, 0.3), (100, width, 0.3)))
    assert (found.kind, found.title.split(":")[0]) == (kind, title)


def test_other_pixels_with_another_pixel_size_show_another_area(inputs):
    found = only(sized(inputs, (200, 200, 0.5), (200, 400, 1.0)))
    assert found.title == "The images do not show the same area: 100 × 100 to 200 × 400 µm"
    little = only(sized(inputs, (200, 200, 0.5), (100, 110, 1.0)))
    assert little.title == "The images show slightly different areas"


def test_a_slightly_larger_image_with_the_same_pixel_asks_for_binning_too(inputs):
    found = only(sized(inputs, (100, 100, 0.3), (100, 110, 0.3)))
    assert found.steps[0].startswith("If some images were binned or resized")
    assert found.steps[1].startswith("If the pixel sizes are right, usually nothing to do.")


@pytest.mark.parametrize(
    ("width", "said"), [(12496, "1.24 times"), (12451, "1.24 times"), (12500, "1.25 times")]
)
def test_the_limit_is_never_printed_for_a_value_under_it(inputs, width, said):
    found = only(sized(inputs, (100, 10000, 0.3), (100, width, 0.3)))
    assert (found.kind == "check") is (width == 12500)
    assert f"shows {said} the area" in found.found
    missing = only(sized(inputs, (100, 10000, None), (100, width, None)))
    assert f"the largest has {said} as many pixels" in missing.found


def test_turned_images_show_the_same_area(inputs):
    found = only(sized(inputs, (100, 200, 0.5), (200, 100, 0.5)))
    assert (found.kind, found.title) == (
        "know",
        "The images show about the same area, but differ in height or width",
    )
    assert "are 100 to 200 pixels high and 100 to 200 pixels wide" in found.found


def test_height_and_width_follow_the_roles(inputs):
    found = sized(inputs, (100, 200, (0.5, 0.25)), (100, 800, (0.5, 0.25)))
    files = tuple(
        replace(f, shape=f.shape[::-1], roles=f.roles[::-1], axes=f.axes[::-1])
        for f in found.manifest.files
    )
    turned = replace(found, manifest=replace(found.manifest, files=files))
    assert only(turned) == only(found)
    assert "50 × 50 to 50 × 200 µm" in only(found).title
    assert "(0.5 × 0.25 µm)" in only(found).found


def test_without_any_pixel_size_the_one_card_speaks_of_pixels(inputs):
    found = only(sized(inputs, (100, 100, None), (300, 300, None)))
    assert found.kind == "check"
    assert found.title == f"{GIVE}2 of 2 images have none, and the images differ in size"
    assert "100 to 300 pixels high and 100 to 300 pixels wide: the largest has 9 times as " in (
        found.found
    )
    assert "Whether all the images show the same area is not known." in found.found
    assert "µm" not in text(found)
    assert found.steps[-1] == (
        "Until then, numbers and totals per image may not be comparable: some images may show a "
        "larger area than others."
    )


def test_the_same_pixels_without_a_size_only_ask_for_it(inputs):
    found = only(sized(inputs, (64, 64, None), (64, 64, None)))
    assert found.title == f"{GIVE}2 of 2 images have none"
    assert found.found == (
        "Without it, nothing in these images can be measured in micrometres. "
        "The magnification could still differ between the images."
    )
    assert (len(found.steps), found.body) == (3, "")


def test_some_pixel_sizes_missing_is_one_card_naming_the_images(inputs):
    same = only(sized(inputs, (64, 64, 0.5), (64, 64, None)))
    assert same.title == f"{GIVE}1 of 2 images has none"
    assert "Whether all the images show the same area is not known." in same.found
    assert "not known</td>" in same.body
    assert "drug/rep1/1.tif" in same.body or "ctrl/rep1/1.tif" in same.body
    other = only(sized(inputs, (64, 64, 0.5), (64, 64, 1.0), (64, 64, None)))
    assert other.title == f"{GIVE}1 of 3 images has none, and the others do not show the same area"
    assert "The 2 images with a pixel size show from 1,024 to 4,096 µm²." in other.found
    assert "the size of a pixel goes from 0.5 µm to 1 µm" in other.found
    assert other.found.endswith("The area of the other images is not known.")
    assert other.steps[-1].endswith("some images show a larger area than others.")
    assert PER_PIXEL in other.found
    assert "binned" not in text(other)
    crop = only(sized(inputs, (64, 64, 0.5), (32, 32, 0.5), (64, 64, None)))
    assert sum("If some images were binned or resized" in s for s in crop.steps) == 1
    assert PER_PIXEL not in crop.found


def test_a_size_along_one_axis_only_is_no_pixel_size(inputs):
    found = only(sized(inputs, (64, 64, (0.5, None)), (64, 64, (None, 0.5)), (64, 64, 1.0)))
    assert found.title == f"{GIVE}2 of 3 images have none"
    assert found.body.count("<td>not known</td>") == 3  # one row: area, height × width, pixel


@pytest.mark.parametrize(
    ("images", "told"),
    [
        (((64, 64, 0.5), (64, 64, 1.0)), {"different_pixel_sizes"}),
        (((64, 64, 0.5), (64, 32, 0.5)), {"different_sizes"}),
        (((64, 64, 0.5), (32, 32, 1.0)), {"different_sizes", "different_pixel_sizes"}),
        (((64, 64, 0.5), (64, 64, None)), {"missing_pixel_size", NO_SIZE}),
        (((64, 64, None), (64, 32, None)), {"different_sizes", NO_SIZE}),
        (((64, 64, None), (64, 64, None)), {NO_SIZE}),
        (((64, 64, 0.5), (64, 32, 1.0), (64, 64, None)), {*CODES, NO_SIZE}),
    ],
)
def test_a_warning_has_its_general_card_unless_this_card_tells_it(inputs, images, told):
    found = sized(inputs, *images)
    assert told_codes(found) == told
    shown = " ".join(a.body for a in actions(found, ()))
    for code in (*CODES, NO_SIZE):
        assert (f"In the tables: {code}." in shown) is (code not in told)


def test_an_older_manifest_or_a_volume_keeps_the_general_cards(inputs):
    found = sized(inputs, (64, 64, 0.5), (64, 64, 1.0), (32, 64, None))
    first, *rest = found.manifest.files
    for changed in (replace(first, shape=None), replace(first, image_kind="volume")):
        today = replace(found, manifest=replace(found.manifest, files=(changed, *rest)))
        assert told_codes(today) == {NO_SIZE}
        assert [a.title for a in size_card(today)] == [f"{GIVE}1 of 3 images has none"]
        assert size_card(today)[0].body == ""
        shown = " ".join(a.body for a in actions(today, ()))
        assert all(f"In the tables: {code}." in shown for code in CODES)
        assert f"In the tables: {NO_SIZE}" not in shown


def test_a_size_that_gives_no_area_keeps_the_general_cards(inputs):
    found = sized(inputs, (64, 64, 1e200), (64, 64, 0.5))  # its area is no finite number
    assert (size_card(found), told_codes(found)) == ([], set())


PIXELS_LINE = "measured in pixels, as you stated; lengths cannot be compared in micrometres."


def test_images_stated_in_pixels_are_one_line_and_no_card(inputs):
    found = sized(inputs, (64, 64, "pixels"), (64, 64, "pixels"))
    line = f"2 of 2 images are {PIXELS_LINE}"
    assert size_card(found) == []
    assert told_codes(found) == {NO_SIZE}
    assert pixels_line(found.manifest.files) == line
    section = data_section(found)
    assert line in section.body
    assert "missing" not in section.headline and "The pixel size is missing" not in section.body
    assert not any(NO_SIZE in a.body or a.title.startswith(GIVE) for a in actions(found, ()))


def test_the_statement_leaves_the_warnings_that_say_something_else(inputs):
    """Other sizes stay a warning of their own; the one the user settled is a note."""
    found = sized(inputs, (64, 64, "pixels"), (32, 32, "pixels"), (64, 64, 0.5))
    assert size_card(found) == []
    shown = " ".join(a.body for a in actions(found, ()))
    assert "In the tables: different_sizes." in shown
    assert "In the tables: missing_pixel_size." in shown and NO_SIZE not in shown
    headline = data_section(found).headline
    assert "3 warnings and 1 note recorded" in headline


def test_an_image_without_any_statement_is_still_asked_for(inputs):
    found = sized(inputs, (64, 64, "pixels"), (64, 64, None), (64, 64, ("pixels", None)))
    assert only(found).title == f"{GIVE}2 of 3 images have none"  # one axis is no statement
    assert pixels_line(found.manifest.files) == f"1 of 3 images is {PIXELS_LINE}"
    assert told_codes(found) == {NO_SIZE}
    assert pixels_line(sized(inputs, (64, 64, None), (64, 64, 0.5)).manifest.files) == ""


def test_a_stack_without_a_z_step_keeps_its_warnings(inputs):
    found = sized(inputs, (64, 64, "pixels"), (64, 64, 0.5))
    first, *rest = found.manifest.files
    files = (replace(first, image_kind="volume"), *rest)
    stack = replace(found, manifest=replace(found.manifest, files=files))
    assert told_codes(stack) == settled_codes(stack) == set()  # the Z step's card speaks


def test_many_sizes_are_folded_smallest_first_and_names_are_escaped(inputs):
    found = sized(inputs, *((100, 100 + 10 * k, 0.5) for k in range(11, -1, -1)))
    first, *rest = found.manifest.files
    files = (replace(first, relative_path="ctrl/<b>.tif"), *rest)
    body = only(replace(found, manifest=replace(found.manifest, files=files))).body
    assert body.startswith("<details><summary>All 12 sizes</summary>")
    assert body.index("<td>2,500</td>") < body.index("<td>5,250</td>")
    assert "ctrl/&lt;b&gt;.tif" in body and "<b>" not in body
    few = only(sized(inputs, (100, 100, 0.5), (100, 200, 0.5))).body
    assert "<details>" not in few


def test_the_data_section_explains_a_note(inputs):
    explains = "What the warnings about the images&#x27; size mean: see the card"
    note = sized(inputs, (64, 64, 0.5), (32, 32, 1.0))
    body = data_section(note).body
    assert explains in body
    assert explains not in data_section(replace(note, run_report=None)).body
    assert explains not in data_section(sized(inputs, (64, 64, 0.5), (32, 32, 0.5))).body


def run_of(folder, *images):
    """Run square images of ``(side, pixel size in µm or None)`` and return the result, the page."""
    for k, (n, size) in enumerate(images):
        path = folder / "images" / "ctrl" / f"rep{k}" / "a.ome.tif"
        path.parent.mkdir(parents=True)
        pixels = np.random.default_rng(k).integers(0, 4000, (n, n), dtype=np.uint16)
        sizes = {} if size is None else {"PhysicalSizeX": size, "PhysicalSizeY": size}
        tifffile.imwrite(path, pixels, ome=True, metadata={"axes": "YX", **sizes})
    result = run_described(folder / "images", AxisMapping("YX", "YX"), output_folder=folder / "out")
    assert result.written
    page = (folder / "out" / "report.html").read_text(encoding="utf-8")
    return {i.code for i in result.issues}, page


def test_a_run_with_mixed_images_has_one_card_for_its_two_warnings(tmp_path):
    """From the files to the page: the run records both warnings, the page tells them once."""
    codes, page = run_of(tmp_path, (64, 0.5), (64, 1.0), (32, 1.0))
    assert {"different_sizes", "different_pixel_sizes"} <= codes
    assert page.count("<h2>The images do not show the same area: 32 × 32 to 64 × 64 µm</h2>") == 1
    assert "of this kind (" not in page
    assert "different_pixel_sizes" in page  # still in the table of the run's warnings


def test_a_run_with_a_missing_pixel_size_has_one_card_for_its_four_warnings(tmp_path):
    codes, page = run_of(tmp_path, (64, 0.5), (64, 1.0), (32, None))
    assert {*CODES, NO_SIZE} <= codes
    assert page.count(f"<h2>{GIVE}1 of 3 images has none, and the images differ in size</h2>") == 1
    assert page.count('<section class="card action"') == 2  # and the channels' names


def test_a_run_stated_in_pixels_says_so_in_one_line(tmp_path):
    """From ``calibrate --pixels`` to the page: no card, the line at the top and in the data."""
    run_of(tmp_path, (64, None), (64, None))
    folder, output = str(tmp_path / "images"), str(tmp_path / "out")
    assert main(["calibrate", folder, "--output", output, "--pixels", ".", "XY"]) == 0
    assert main(["run", folder, "--output", output]) == 0
    page = (tmp_path / "out" / "report.html").read_text(encoding="utf-8")
    assert "Give the pixel size" not in page and "pixel size is not known" not in page
    assert page.count(f"2 of 2 images are {PIXELS_LINE}") == 2


BOTH = ("ctrl/rep0/a.ome.tif", "ctrl/rep1/a.ome.tif")
DIFFER = ", and the images differ in size"


@pytest.mark.parametrize(
    ("second", "stated", "expected"),
    [
        (None, ".", []),
        (None, None, [(f"{GIVE}2 of 2 images have none{DIFFER}", BOTH)]),
        (None, BOTH[0], [(f"{GIVE}1 of 2 images has none{DIFFER}", BOTH[1:])]),
        (0.5, BOTH[0], [("Missing pixel size", BOTH[:1])]),
    ],
    ids=["all in pixels", "all unknown", "pixels and unknown", "pixels and a size"],
)
def test_the_findings_ask_no_size_of_images_stated_in_pixels(tmp_path, second, stated, expected):
    """What a later program reads (``report_findings.json``) asks only what the page asks."""
    run_of(tmp_path, (64, None), (32, second))
    folder, output = tmp_path / "images", tmp_path / "out"
    if stated is not None:
        command = ["calibrate", str(folder), "--output", str(output), "--pixels", stated, "XY"]
        assert main(command) == 0
        assert main(["run", str(folder), "--output", str(output)]) == 0
    found = RunInputs.open(output, folder).report_findings().findings
    about_size = [f for f in found if f.code in ("missing_pixel_size", NO_SIZE)]
    assert [(f.title, f.images) for f in about_size] == expected
