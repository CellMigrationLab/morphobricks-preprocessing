"""What a biologist reader of five report pages found wrong (1 January 2027)."""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace as Fake

import numpy as np
import pytest

from morphobricks_preprocessing.axis_check import axis_check_issues
from morphobricks_preprocessing.report_kit_script import PLOTLY_SCRIPT
from morphobricks_preprocessing.report_page_sections import HOME
from report_page_rules import _plain, check_page, sections

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from report_examples import FOLDER, page, save, scene, stain  # noqa: E402

SIDE = 96


def stacks_by_time(folder):
    """Z-stacks saved as one file for each time point, one of them much brighter."""
    for r, size in enumerate((SIDE, SIDE + 8)):
        cells = scene(r, 4, size)[0]
        for t in range(7):
            level = 9000 if (r, t) == (0, 3) else 1500
            pixels = np.stack([stain(cells, level * (z == 1), 10 * r + t) for z in range(3)])
            save(folder / f"images/test/embryo{r + 1}/film_t{t}.ome.tif", pixels, "ZYX")
    return "Nuclei", {}, ["--keep-z-stacks"]


def one_bright_image(folder):
    """Three repeats in two conditions that differ only by one overexposed image."""
    for c, condition in enumerate(("DMSO", "drug")):
        for i in range(18):
            seed = 20 * c + i
            pixels = stain(scene(seed, 6, SIDE)[0], 1500, seed)
            if (c, i) == (0, 3):
                pixels = (pixels * 40.0).clip(0, 65535).astype(np.uint16)
            path = f"images/{condition}/day{i % 3 + 1}/field_{i:02}.ome.tif"
            save(folder / path, np.stack([pixels, pixels // 2 + 100]), "CYX")
    return "DNA,Actin", {}, []


def a_dim_day(folder):
    """Actin dim on one day, DNA much brighter in one image, and few or many saturated pixels."""
    for c, condition in enumerate(("DMSO", "drug")):
        for i in range(18):
            seed = 20 * c + i
            cells = scene(seed, 6, SIDE)[0]
            dna = stain(cells, 9000 if (c, i) == (0, 4) else 1500, seed)
            if (c, i) == (1, 1):  # one small cell, half of it saturated
                dna[:] = 200
                dna[20:28, 20:28], dna[20:28, 20:24] = 3000, 65535
            if (c, i) == (1, 2):  # more saturated pixels, a smaller share of the cells
                dna = stain(cells, 30000, seed)
                dna[np.nonzero(cells)[0][:60], np.nonzero(cells)[1][:60]] = 65535
            actin = stain(cells, 500 if i % 3 == 0 else 1500, seed + 50)
            path = f"images/{condition}/day{i % 3 + 1}/field_{i:02}.ome.tif"
            save(folder / path, np.stack([dna, actin]), "CYX")
    return "DNA,Actin", {}, []


def one_blurred_image(folder):
    """One image blurred in its second channel: named as a whole, not for its brightness."""
    for i in range(10):
        cells = scene(i, 6, SIDE)[0]
        dna = stain(cells, 1500, i, 2000, soft=40 if i == 4 else 0)
        save(
            folder / f"images/DMSO/day1/f{i}.ome.tif", np.stack([stain(cells, 900, i), dna]), "CYX"
        )
    return "Actin,DNA", {}, []


def one_film(folder):
    """One film of one cell, with its mask."""
    cells = np.zeros((SIDE, SIDE), np.uint16)
    cells[30:60, 30:60] = 1
    frames = np.stack([stain(cells, 1500, t) for t in range(10)])
    save(folder / "images/film.ome.tif", frames, "TYX", None)
    save(folder / "masks/Cells/film.ome.tif", np.stack([cells] * 10), "TYX")
    return "Actin", {"Cells": "instances"}, []


@pytest.fixture(scope="module")
def said():
    """The sections of a page, as markup."""
    made = {}

    def of(draw):
        if draw not in made:
            made[draw] = page(draw)
        check_page(made[draw])
        return sections(made[draw])

    return of


def test_films_of_stacks_say_why_they_are_not_checked_and_where_to_look(said):
    parts = said(stacks_by_time)
    films = _plain(parts["films"])
    assert "Z-stacks saved as one file for each time point are not followed" in films
    assert "Open these films yourself" in films and "in the graphs" not in films


def test_the_table_of_the_stacks_is_where_the_size_of_the_images_says(said):
    parts = said(stacks_by_time)
    assert "the table “Can every slice of the Z-stacks be read?”" in _plain(parts["read"])
    assert "<h3>Can every slice of the Z-stacks be read?</h3>" in parts["stacks"]


def test_the_page_speaks_of_sums_settings_and_films_only_where_it_has_them(said):
    shown = _plain(said(one_bright_image)["alike"])
    assert "sum of slices" not in shown and "settings in the table" not in shown
    assert "All images look like time points of 2 films" in _plain(said(stacks_by_time)["imaged"])


def test_a_difference_that_one_named_image_makes_is_not_flagged_on_the_repeat(said):
    part = said(one_bright_image)["alike"]
    assert "Nothing found" in part.partition("</h2>")[0] and "another check" in part
    assert " strong" not in part.partition("plot-key")[2].partition("</svg>")[0]
    table = _plain(part.partition("Every comparison")[2])
    assert (
        "no: under the limit without the images named elsewhere" in table and " yes " not in table
    )


def test_the_map_opens_on_the_channel_of_the_image_that_is_unlike(said):
    body = said(a_dim_day)["unlike"]
    tabs = body.partition('id="image-map-tab-0"')[2]
    first = re.search(r'aria-selected="true"[^>]*>([^<]*)', f'id="image-map-tab-0"{tabs}')[1]
    assert first == "DNA ⚠"


def test_the_map_opens_on_the_channel_an_image_named_as_a_whole_differs_most_in(said):
    body = said(one_blurred_image)["unlike"]
    assert "most in DNA" in _plain(body)
    assert re.search(r'id="image-map-tab-1"[^>]*aria-selected="true"[^>]*>DNA', body)


def test_the_saturation_table_starts_with_the_image_of_the_sentence(said):
    assert "The most saturated:" in _plain(said(a_dim_day)["bright"])  # check_page compares them


def test_one_object_of_a_film_is_said_to_count_at_each_time_point(said):
    shown = _plain(said(one_film)["objects"])
    assert "1 outline of Cells in the image" in shown
    masks = _plain(said(one_film)["masks"])
    assert "an object seen at 10 time points counts 10 times" in masks


def _values(entry):
    """Every text of one entry of the text bank."""
    if isinstance(entry, str):
        return [entry]
    inner = entry.values() if isinstance(entry, dict) else entry if isinstance(entry, list) else ()
    return [text for value in inner for text in _values(value)]


def test_no_text_of_the_page_has_the_code_of_a_warning():
    for path in {*FOLDER.parent.glob("*.toml")} - {FOLDER.parent / "mask_text.toml"}:
        words = " ".join(
            v for v in _values(tomllib.loads(path.read_text("utf-8"))) if v not in HOME
        )
        for code in (c for c in HOME if "_" in c):
            assert not re.search(rf"(?<![\w{{]){code}(?![\w}}])", words), (path.name, code)


def test_axes_without_a_name_are_written_as_a_question_mark():
    meta = Fake(axes="QYX", relative_path="a.tif")
    found = {"axes_not_named": [(meta, Fake(roles_string="ZYX"))]}
    (issue,) = axis_check_issues(found)
    assert "header ?YX, confirmed ZYX" in issue.message


def test_every_graph_of_values_starts_at_0():
    assert re.findall(r"rangemode: [^}]*", PLOTLY_SCRIPT) == ["rangemode: 'tozero' "]
