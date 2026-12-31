"""The report's pictures and the legends of its pictures and plots, from drawn examples."""

import re
from dataclasses import replace
from types import SimpleNamespace

import pytest

from morphobricks_preprocessing import report_page_legends as legends
from morphobricks_preprocessing.image_checks_model import Flag
from morphobricks_preprocessing.report_kit_style import CSS
from morphobricks_preprocessing.report_page_gallery import (
    Shown,
    gallery,
    picture_html,
    pictures_legend,
)
from morphobricks_preprocessing.report_page_marks import csv_text
from morphobricks_preprocessing.report_page_model import NO_REPEATS, DrawnMask, Picture, Shot
from morphobricks_preprocessing.report_page_pair import pair_figure, pair_shots


@pytest.mark.parametrize(
    ("across", "said", "width"),
    [(100.0, "20 µm", "20.00%"), (4.1, "1 µm", "24.39%"), (12_000.0, "2 mm", "16.67%")],
)
def test_the_scale_bar_has_the_length_it_says(across, said, width):
    shot = Shot("k", "a.tif", ("c",))
    shown = picture_html(Shown(Picture(shot, png=b"x", across=across), "a"))
    assert f'style="width:{width}">{said}<' in shown
    without = picture_html(Shown(Picture(shot, png=b"x"), "a"))
    assert 'class="scale"' not in without and "no scale bar: pixel size not known" in without
    assert "no scale bar" not in shown


def test_a_picture_names_its_channels_and_its_grey_range():
    one = Picture(Shot("k", "a.tif", ("D<NA",)), png=b"x", low=12.0, high=3400.5)
    shown = picture_html(Shown(one, "a"))
    assert '<span class="channel">D&lt;NA</span>' in shown
    assert "grey range 12 to 3,400" in shown
    wide = picture_html(Shown(replace(one, low=6621.0, high=50730.0), "a"))
    assert "grey range 6,621 to 50,730" in wide  # the page's own number(), no exponent
    colour = picture_html(Shown(Picture(Shot("k", "a.tif", ("DNA", "ACTIN", "ER")), png=b"x"), "a"))
    assert "red: DNA · green: ACTIN · blue: ER" in colour and "grey range" not in colour
    slide = picture_html(Shown(Picture(Shot("k", "a.tif", ("R", "G", "B")), png=b"x"), "a"))
    assert '<span class="channel">colour image</span>' in slide
    assert "each colour stretched for display" in slide
    absent = picture_html(Shown(Picture(Shot("k", "a.tif", ("DNA",)), reason="gone"), "a"))
    assert 'class="channel"' not in absent and "no scale bar" not in absent


def test_a_long_channel_name_is_shown_whole_on_a_dark_band():
    name = "a" * 73
    shown = picture_html(Shown(Picture(Shot("k", "a.tif", (name,)), png=b"x"), "a"))
    assert f'<span class="channel">{name}</span>' in shown
    (rule,) = re.findall(r"\n\.channel \{([^}]*)\}", CSS)
    for part in ("overflow-wrap: anywhere", "max-width: 100%", "background: rgba(0, 0, 0,"):
        assert part in rule


def _shown(title, channel="DNA", low=1.0, across=100.0, masks=(), hot=False):
    shot = Shot(title, "a.tif", (channel,), masks=masks)
    return Shown(Picture(shot, png=b"x", low=low, high=900.0, across=across), title, "", hot)


def test_the_legend_of_pictures_names_only_what_is_drawn():
    pair = [_shown("ctrl", hot=True), _shown("drug")]
    said = pictures_legend("Two images", pair, "Look.", "all is well.")
    assert "Look. Pictures of one channel share one display range" in said
    assert "compared. Orange frame: an image that a check names." in said
    assert "In order: ctrl, drug. Channel: DNA. Display range 1 to 900" in said
    assert "the same for all images. Scale bar, 20 µm." in said and "outlines" not in said
    other = pictures_legend("Two images", [_shown("ctrl"), _shown("drug", low=5.0, across=None)])
    assert "Orange frame" not in other and "Each picture has its own display range" in other
    assert (
        "Each image has its own display range (1 to 900; 5 to 900). Scale bar, 20 µm; none where"
        in other
    )
    outlined = _shown("ctrl", across=None, masks=(DrawnMask("cells", "m.tif", False, 1),))
    one = pictures_legend("One image", [outlined])
    assert "Light blue lines, outlines of cells." in one and "In order" not in one
    assert "No scale bar: there is no size in micrometres." in one
    slide = Picture(Shot("k", "a.tif", ("R", "G", "B")), png=b"x")
    colour = pictures_legend("A slide", [Shown(slide, "ctrl")])
    assert "each colour was stretched" in colour and "Channel" not in colour


def test_without_a_picture_there_is_no_text_for_a_figure_legend():
    gone = Shown(Picture(Shot("k", "a.tif", ("DNA",)), reason="gone"), "a")
    assert pictures_legend("One image", [gone], "Look.") == ""
    assert gallery([Shown(None, "a")]) == ""


def test_n_counts_the_repeats_and_what_each_holds():
    even = {("A", "r1"): 2, ("A", "r2"): 2, ("B", "r1"): 2, ("B", "r2"): 2}
    said = legends.sample(even)
    assert said == " n = 2 biological repeats per condition, with 2 images in each."
    uneven = {("A", "r1"): 2, ("A", "r2"): 5, ("B", "r1"): 1}
    said = legends.sample(uneven, "plane")
    assert said == " n = 1 to 2 biological repeats per condition, with 1 to 5 planes in each."
    alone = legends.sample({("A", NO_REPEATS): 1})
    assert alone == " n = 1 image per condition; the biological repeats were not described."
    assert legends.sample({("A", "r1"): 0}) == ""


def test_pictures_of_several_channels_are_each_named():
    pair = [_shown("ctrl"), _shown("ctrl", "Actin"), _shown("3. ER", "ER")]
    assert "In order: ctrl (DNA), ctrl (Actin), 3. ER." in pictures_legend("Images", pair)
    same = pictures_legend("Images", [_shown("ctrl"), _shown("ctrl")])
    assert "2 images." in same and "In order" not in same


def test_the_bars_say_what_they_cannot_show():
    said = legends.bars((1, 3, 9), "", 1, True, True)
    assert "the others of their condition.**" in said and "grey, the others" in said
    assert "Full height, 1 image without a ratio" in said and "at least the one shown" in said
    assert "The biological repeats were not described." in said
    plain = legends.bars((3, 3, 9), "", 0, False, False)
    assert "Full height" not in plain and "at least" not in plain and "grey" not in plain


def test_the_repeats_are_named_from_left_to_right_when_alike():
    alike = {("A", "r1"): 1, ("A", "r2"): 1, ("B", "r1"): 1, ("B", "r2"): 1}
    assert legends.order_of(alike) == " From left to right in each condition: r1, r2."
    assert legends.order_of({("A", "r1"): 1, ("A", "r2"): 1, ("B", "r3"): 1}) == ""


def test_a_missing_value_is_an_empty_cell():
    rows = [("a, b", "x"), (None, 1.5), (float("inf"), 2)]
    assert csv_text(rows) == '"a, b",x\n,1.5\n,2'


def test_planes_of_a_film_are_not_images_of_their_own():
    assert "time points or slices of 1 image." in legends.planes(1, 43)
    assert legends.planes(43, 43) == ""


def test_every_legend_of_a_plot_says_that_no_test_was_made():
    repeats = {"A": 3, "B": 2}
    drawn = [
        legends.points("T", {("A", "r1"): 2}, ["flagged"]),
        legends.strip("DNA", "median", "r1", 1, {("A", "r1"): 3, ("A", "r2"): 1}),
        legends.bars((2, 5, 40), "", 0, False, False),
        legends.folds("median", "1.5", 2.6, True, repeats),
        legends.squares("T", "median", 2.4, ["framed"], {("A", "r1"): 2}),
        legends.curves("DNA", 128, True, repeats),
        legends.medians("DNA", "median", {"A": 0}),
        legends.film("DNA", "f.tif", 9, ("a", "b")),
    ]
    assert all(said.startswith("**") and said.endswith(legends.NO_TEST) for said in drawn)
    assert "Red circles" in drawn[0] and "Red circles" not in legends.points("T", {("A", "r"): 1})
    assert "three images or more" in drawn[1] and "n = 2 to 3 biological repeats" in drawn[3]
    assert "biological repeats were not described" in drawn[6]


def test_the_images_a_check_names_share_the_range_of_the_typical_one_of_their_channel():
    one, two = "DNA", "ACTIN"
    flags = [Flag((f"{i}.tif",), c, typical="a.tif") for i, c in enumerate((one, two, one, two))]
    planned = pair_shots(None, "k", flags)
    assert [s.key for s in planned] == ["k-0", "k-typical", "k-1", "k-typical-ACTIN", "k-2", "k-3"]
    assert [s.key for s in planned if s.lead] == ["k-typical", "k-typical-ACTIN"]
    assert {(s.group, s.channels) for s in planned} == {("k-DNA", (one,)), ("k-ACTIN", (two,))}
    made = {s.key: Picture(s, png=b"x", low=1.0, high=9.0) for s in planned}
    said = [(flag, f"{flag.channel}: score") for flag in flags]
    figure, legend = pair_figure(
        SimpleNamespace(pictures=made, manifest=SimpleNamespace(files=())), "k", said
    )
    assert figure.count("<strong>A typical one") == 2 and "A typical one in ACTIN" in figure
    assert "Pictures of one channel share one display range" in legend and "1 to 9," in legend
    made["k-1"] = replace(made["k-1"], low=2.0)  # a page of an earlier run: not one range
    _, other = pair_figure(
        SimpleNamespace(pictures=made, manifest=SimpleNamespace(files=())), "k", said
    )
    assert "share one display range" not in other and "has its own display range" in other
    for key in ("k-1", "k-typical-ACTIN", "k-3"):  # one range for each channel
        made[key] = replace(made[key], low=5.0)
    _, both = pair_figure(
        SimpleNamespace(pictures=made, manifest=SimpleNamespace(files=())), "k", said
    )
    assert "One display range for each channel (DNA, 1 to 9; ACTIN, 5 to 9)." in both
    assert "Pictures of one channel share one display range" in both
