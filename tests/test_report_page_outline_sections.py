"""The two sections on outlines, the first list, and what the last sections say.

What these tests hold: the limit drawn is the one the check uses; an image a check names stands
beside one it is compared with; every mask has a tab; how masks fit together is said once; a
finding says where it is and in how many images; each output file says what it holds.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.mask_pairs import PAIR_COUNTS
from morphobricks_preprocessing.report_page_card import unchecked_part
from morphobricks_preprocessing.report_page_mask_shots import EACH as MOST
from morphobricks_preprocessing.report_page_mask_shots import TYPICAL, mark_of, mask_shots
from morphobricks_preprocessing.report_page_model import About, Action, DrawnMask, Shot
from morphobricks_preprocessing.report_page_more import files_part
from morphobricks_preprocessing.report_page_objects import object_counts
from morphobricks_preprocessing.report_page_outline_figures import panels
from morphobricks_preprocessing.report_page_outline_pairs import (
    MISSING,
    middle_image,
    outline_pairs,
    outline_shots,
)
from morphobricks_preprocessing.report_page_outlines import missing_outlines
from morphobricks_preprocessing.report_page_plots import Figures
from morphobricks_preprocessing.report_page_scope import images_of, scope_of
from morphobricks_preprocessing.report_page_sections import rows_of, says_gap
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run.generation import MOVED_IN_ORDER
from morphobricks_preprocessing.run.report_step import KEPT
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import row_of
from test_report_page_outlines import experiment, pairs


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    folder, masks = tmp_path_factory.mktemp("sections"), ("Cells", "Nuclei")
    run = make_clean_run(folder, axes="CYX", shape=(2, 64, 64), mask_types=masks)
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def drawn(page):
    """The figures of the section: what the page draws, and its markup by mask."""
    figures = Figures([], 1000, [])
    return dict(panels(page, figures, object_counts(page)[0])), {s["id"]: s for s in figures.specs}


# Does every object have an outline? ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("bright", "limit", "named"),
    [
        ({"ctrl": 1.1, "drug": 2.5}, 1.65, ("drug",)),
        ({"ctrl": 0.5, "drug": 1.5}, 1.5, ("drug",)),
        ({"ctrl": 1.1, "drug": 1.6}, 1.65, ()),
    ],
)
def test_the_line_is_the_limit_the_check_uses(inputs, bright, limit, named):
    page = experiment(inputs, bright)
    _, specs = drawn(page)
    spec = specs["decided-covered-0"]
    assert spec["limit"]["y"] == pytest.approx(limit)
    assert spec["middles"] == pytest.approx([bright[c["name"]] for c in spec["conditions"]])
    above = {c["name"] for c, v in zip(spec["conditions"], spec["middles"], strict=True)
             if v >= spec["limit"]["y"]}  # fmt: skip
    assert above == set(named)
    assert {c for m in missing_outlines(page, ["Cells"]) for c in m.conditions} == set(named)


def test_no_line_where_the_outlines_cover_the_stain_nowhere(inputs):
    bodies, specs = drawn(experiment(inputs, {"ctrl": 2.0, "drug": 2.6}))
    assert specs["decided-covered-0"]["limit"] is None
    assert "No limit is drawn" in bodies["Cells"]


def test_the_condition_named_is_beside_the_lowest_one(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5, "other": 1.3})
    pair = outline_pairs(page)["Nuclei"]
    assert (pair.why, pair.named[:5], pair.beside[:5]) == (MISSING, "drug/", "ctrl/")
    first, beside = [s for s in outline_shots(page) if s.masks[0].mask_id == "Nuclei"]
    assert first.channels == beside.channels and first.side == beside.side
    assert first.group and first.group == beside.group  # one display range
    assert outline_pairs(experiment(inputs, {"ctrl": 1.1, "drug": 1.2})) == {}


def test_the_middle_image_is_the_nearest_to_the_median():
    assert middle_image({"a": 1.0, "b": 2.0, "c": 9.0}) == "b"
    assert middle_image({"b": 1.0, "a": 3.0}) == "a"  # as near: the first by path


# Do the masks belong to these images? How do they fit together? -----------------------------------


@pytest.mark.parametrize(("conditions", "shown"), [(3, 3), (63, MOST)])
def test_every_mask_is_shown_in_the_same_conditions(inputs, conditions, shown):
    page = experiment(inputs, {f"c{i:02}": 1.1 for i in range(conditions)}, each=2)
    found = {
        mask: {
            s.condition for s in mask_shots(page, set()) if (s.mask_id, s.why) == (mask, TYPICAL)
        }
        for mask in ("Cells", "Nuclei")
    }
    assert found["Cells"] == found["Nuclei"] and len(found["Cells"]) == shown


def test_relationships_are_said_in_one_section(inputs):
    page = pairs(experiment(inputs, {"a": 1.1, "b": 1.2}), {"a": [0] * 6, "b": [1] * 6})
    report = page.masks.relationships
    evidence = {
        **dict.fromkeys(PAIR_COUNTS, 0),
        **report.pairs[0].evidence,
        "children": 9,
        "inside": 9,
        "parents_with_0_children": 2,
    }
    report = replace(report, pairs=(replace(report.pairs[0], evidence=evidence),))
    page = replace(page, masks=replace(page.masks, relationships=report))
    part = row_of(page, "together").part
    headings = ["Relationships", "Objects without a partner", "Hierarchy"]
    places = [part.figure.find(h) for h in headings]
    assert -1 not in places and places == sorted(places)
    for key in ("masks", "objects"):
        other = row_of(page, key).part
        assert "Hierarchy" not in other.figure + other.details


def test_one_mask_has_no_section_on_how_masks_fit(inputs):
    masks = replace(inputs.masks, declared=inputs.masks.declared[:1],
                    files=tuple(f for f in inputs.masks.files if f.mask_id == "Cells"))  # fmt: skip
    page = replace(inputs, masks=masks)
    row = next(r for r in rows_of(page) if r.section.key == "together")
    assert not row.shown
    assert "fit together" in unchecked_part(rows_of(page), ())[0]


# What should I look at first? ---------------------------------------------------------------------


def action(title, **about):
    return Action(title, "", (), About("code", **about))


def test_a_finding_says_where_it_is_and_in_how_many_images(inputs):
    page = experiment(inputs, {"ctrl": 1.1, "drug": 2.5})
    files = page.manifest.files
    one = files[0].relative_path
    assert scope_of(page, action("An image", images=(one,))) == "ctrl; 1 of 12 images"
    assert scope_of(page, action("drug is dim", conditions=("drug",))) == "6 of 12 images"
    every = action("Uneven light", conditions=("ctrl", "drug"), channels=("DNA",))
    assert scope_of(page, every) == "DNA; 12 of 12 images"
    within = About("code", conditions=("ctrl",), within=(one,))
    assert images_of(page, within) == {one}


def test_what_no_check_looks_for_is_said_in_one_place(inputs):
    rows = rows_of(inputs)
    (body, _) = unchecked_part(rows, ())
    assert "debris" in body
    for key, text in texts("card")("never_of").items():
        row = next(r for r in rows if r.section.key == key)
        assert (text in body) != says_gap(row), key


# Which files, versions and settings were used? ----------------------------------------------------


def test_every_output_file_says_what_it_holds(inputs):
    holds = texts("more")("holds")
    names = {name for name in (*MOVED_IN_ORDER, *KEPT, "run_manifest.json")}
    missing = {n for n in names if n.replace(".", "_") not in holds}
    assert not missing
    part = files_part(inputs, sorted(names))
    assert "made with morphobricks-preprocessing" in " ".join(part.answer)
    assert holds["image_qc_csv"] in part.details


def test_the_line_is_as_thick_as_the_picture_allows_and_thin_on_small_objects():
    def width(size, across):
        rows, columns = np.ogrid[:size, :size]
        disc = (rows - size // 2) ** 2 + (columns - size // 2) ** 2 <= (across / 2) ** 2
        return mark_of(shot, shot.masks[0], disc.astype(np.uint16)).width

    shot = Shot("x", "x", ("DNA",), masks=(DrawnMask("Nuclei", "m", False),))
    assert [width(size, size // 4) for size in (200, 600, 1080)] == [2, 3, 6]
    assert width(600, 7) == 2
