"""The report's pictures and the legends of its pictures and plots, from drawn examples."""

import re
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from morphobricks_preprocessing import report_page_legends as legends
from morphobricks_preprocessing.image_checks_model import Flag
from morphobricks_preprocessing.image_type import RGB
from morphobricks_preprocessing.report_kit_style import CSS
from morphobricks_preprocessing.report_page_gallery import (
    Shown,
    gallery,
    picture_html,
    pictures_legend,
)
from morphobricks_preprocessing.report_page_marks import csv_text
from morphobricks_preprocessing.report_page_mask_shots import object_window
from morphobricks_preprocessing.report_page_model import NO_REPEATS, DrawnMask, Picture, Shot
from morphobricks_preprocessing.report_page_pair import pair_figure, pair_shots
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run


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
    assert "intensity display range 12 to 3,400" in shown
    wide = picture_html(Shown(replace(one, low=6621.0, high=50730.0), "a"))
    assert "intensity display range 6,621 to 50,730" in wide  # the page's own number(), no exponent
    colour = picture_html(Shown(Picture(Shot("k", "a.tif", ("DNA", "ACTIN", "ER")), png=b"x"), "a"))
    assert (
        "cyan: DNA · magenta: ACTIN · yellow: ER" in colour
        and "range set for each channel" in colour
    )
    slide = picture_html(Shown(Picture(Shot("k", "a.tif", ("R", "G", "B")), png=b"x"), "a"))
    assert '<span class="channel">colour image</span>' in slide
    assert "intensity display range set for each channel" in slide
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
    assert "compared by eye. Orange frame: an image that a check names." in said
    assert "The DNA channel is displayed. Images are displayed in this order: ctrl, drug." in said
    assert (
        "The intensity display range is 1 to 900 for all images. Scale bar: 20 µm." in said
        and "outlines" not in said
    )
    other = pictures_legend("Two images", [_shown("ctrl"), _shown("drug", low=5.0, across=None)])
    assert "Orange frame" not in other and "Each picture has its own display range" in other
    assert (
        "was adjusted for each image (1 to 900; 5 to 900). Scale bar: 20 µm. Images without"
        in other
    )
    outlined = _shown("ctrl", across=None, masks=(DrawnMask("cells", "m.tif", False, 1),))
    one = pictures_legend("One image", [outlined])
    assert "The light blue lines highlight the outlines of cells." in one and "order" not in one
    assert "No scale bar: there is no size in micrometres." in one
    slide = Picture(Shot("k", "a.tif", ("R", "G", "B")), png=b"x")
    colour = pictures_legend("A slide", [Shown(slide, "ctrl")])
    assert "adjusted for each channel" in colour and "displayed" not in colour


def test_without_a_picture_there_is_no_text_for_a_figure_legend():
    gone = Shown(Picture(Shot("k", "a.tif", ("DNA",)), reason="gone"), "a")
    assert pictures_legend("One image", [gone], "Look.") == ""
    assert gallery([Shown(None, "a")]) == ""


def test_n_counts_the_repeats_and_what_each_holds():
    even = {("A", "r1"): 2, ("A", "r2"): 2, ("B", "r1"): 2, ("B", "r2"): 2}
    said = legends.sample(even)
    assert said == " (n = 2 images per repeat, two biological repeats)"
    uneven = {("A", "r1"): 2, ("A", "r2"): 5, ("B", "r1"): 1}
    said = legends.sample(uneven, "plane")
    assert said == " (n = 1-5 planes per repeat, 1-2 biological repeats)"
    alone = legends.sample({("A", NO_REPEATS): 1})
    assert alone == " (n = 1 image per condition; the biological repeats were not described)"
    assert legends.sample({("A", "r1"): 0}) == ""


def test_pictures_of_several_channels_are_each_named():
    pair = [_shown("ctrl"), _shown("ctrl", "Actin"), _shown("3. ER", "ER")]
    assert (
        "The DNA, Actin and ER channels are displayed. Images are displayed in this order: "
        in pictures_legend("Images", pair)
    )
    same = pictures_legend("Images", [_shown("ctrl"), _shown("ctrl")])
    assert "in this order" not in same


def test_the_repeats_are_named_from_left_to_right_when_alike():
    alike = {("A", "r1"): 1, ("A", "r2"): 1, ("B", "r1"): 1, ("B", "r2"): 1}
    assert legends.order_of(alike) == " (left to right: r1, r2)"
    assert legends.order_of({("A", "r1"): 1, ("A", "r2"): 1, ("B", "r3"): 1}) == ""


def test_a_missing_value_is_an_empty_cell():
    rows = [("a, b", "x"), (None, 1.5), (float("inf"), 2)]
    assert csv_text(rows) == '"a, b",x\n,1.5\n,2'


def test_the_legend_of_a_plot_is_in_the_style_of_a_paper():
    repeats = {"A": 3, "B": 2}
    one = {("A", "r1"): 2, ("A", "r2"): 2}
    drawn = [
        legends.points("T", one, ["flagged"], ("field", "median")),
        legends.strip("DNA", "median", "r1", 1, {("A", "r1"): 3, ("A", "r2"): 1}),
        legends.folds("median", "1.5", 2.6, True, repeats),
        legends.curves("DNA", 128, True, repeats),
        legends.medians("DNA", "median", {"A": 0}),
        legends.film("DNA", "f.tif", 9, ("a", "b")),
    ]
    assert all(said.startswith("**") and "statistical test" not in said for said in drawn)
    assert all("{" not in said and ".." not in said for said in drawn)
    assert "Each dot represents one field of view (median)." in drawn[0]
    assert "(n = 2 fields of view per repeat, two biological repeats)." in drawn[0]
    assert "next to each other (left to right: r1, r2)." in drawn[0]
    assert "Red circles indicate fields of view" in drawn[0] and "Red" not in legends.points(
        "T", one
    )
    assert "three images or more" in drawn[1] and "n = 2 to 3 biological repeats" in drawn[2]
    assert "biological repeats were not described" in drawn[4]
    panel = legends.plot_legend("Each dot is one image.", drawn[0])
    how, figure = panel.split("For a figure legend")
    assert "No statistical test was performed." in how and "No statistical" not in figure


def test_an_image_is_a_field_of_view_only_when_it_can_be_one(tmp_path):
    run = make_clean_run(tmp_path, axes="YX", shape=(16, 16))
    inputs = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))

    def kind(image_type=inputs.manifest.image_type, **changed):
        files = tuple(replace(f, **changed) for f in inputs.manifest.files)
        manifest = replace(inputs.manifest, files=files, image_type=image_type)
        return legends.kind_of(replace(inputs, manifest=manifest))

    assert kind() == "field" and kind(RGB) == "image"
    assert kind(t_count=5) == "film" and kind(z_count=5) == "stack"


def test_the_images_a_check_names_share_the_range_of_the_typical_one_of_their_channel():
    one, two = "DNA", "ACTIN"
    flags = [Flag((f"{i}.tif",), c, typical="a.tif") for i, c in enumerate((one, two, one, two))]
    planned = pair_shots(None, "unlike", flags)
    assert [s.key for s in planned] == [
        "unlike-0",
        "unlike-typical",
        "unlike-1",
        "unlike-typical-1",
        "unlike-2",
        "unlike-3",
    ]
    assert [s.key for s in planned if s.lead] == ["unlike-typical", "unlike-typical-1"]
    assert {(s.group, s.channels) for s in planned} == {
        ("unlike-DNA-0", (one,)),
        ("unlike-ACTIN-1", (two,)),
    }
    made = {s.key: Picture(s, png=b"x", low=1.0, high=9.0) for s in planned}
    said = [(flag, f"{flag.channel}: score") for flag in flags]
    figure = legend = pair_figure(
        SimpleNamespace(pictures=made, manifest=SimpleNamespace(files=()), run_report={}),
        "unlike",
        said,
    )
    assert figure.count("<strong>A typical one") == 2
    boxes = figure.split('<div class="unit')[2:]  # after the box of them all: one for each channel
    named = r"<strong>A typical one of the same repeat (.*?)</strong>"
    assert [re.findall(named, box) for box in boxes] == [
        ["(numbers 1, 3)"],
        ["(numbers 2, 4)"],
    ]
    assert figure.count('class="tools"') == 1  # one row of links for the whole figure
    assert "Pictures of one channel share one display range" in legend and "1 to 9 for" in legend
    made["unlike-1"] = replace(made["unlike-1"], low=2.0)  # a page of an earlier run: not one range
    other = pair_figure(
        SimpleNamespace(pictures=made, manifest=SimpleNamespace(files=()), run_report={}),
        "unlike",
        said,
    )
    assert "share one display range" not in other and "has its own display range" in other
    for key in ("unlike-1", "unlike-typical-1", "unlike-3"):  # one range for each channel
        made[key] = replace(made[key], low=5.0)
    both = pair_figure(
        SimpleNamespace(pictures=made, manifest=SimpleNamespace(files=()), run_report={}),
        "unlike",
        said,
    )
    assert "have the same intensity display range (DNA, 1 to 9; ACTIN, 5 to 9)." in both
    assert "Pictures of one channel share one display range" in both


def test_the_picture_of_outlines_moves_to_a_whole_object():
    labels = np.zeros((100, 100), int)
    labels[80:90, 5:15] = 1  # none in the middle: the nearest one, inside the image
    assert object_window(labels, (40, 40)) == (60, 0, False)
    labels[45:55, 45:55] = 2
    assert object_window(labels, (40, 40)) is None  # the middle holds a whole one
    labels[45:55, 45:55] = 0
    labels[:, 48:52] = 3  # only crosses the middle
    assert object_window(labels, (40, 40)) is not None
    assert object_window(np.zeros((9, 9), int), (4, 4)) is None


def test_each_named_image_stands_beside_a_typical_one_of_its_own_repeat():
    """One channel, two repeats: caption, file and repeat agree."""
    flags = [Flag((f"A/{r}/bad.tif",), "DNA", typical=f"A/{r}/good_{r}.tif") for r in ("r1", "r2")]
    shots = {s.key: s for s in pair_shots(None, "unlike", flags)}
    assert [s.path for k, s in shots.items() if "typical" in k] == [f.typical for f in flags]
    files = [
        SimpleNamespace(relative_path=p, labels=("A", p.split("/")[1], "single"))
        for f in flags
        for p in (f.images[0], f.typical)
    ]
    page = SimpleNamespace(
        pictures={k: Picture(s, png=b"x", low=1.0, high=9.0) for k, s in shots.items()},
        manifest=SimpleNamespace(files=files),
        run_report={},
        condition=str,
        repeat=lambda _, folder: folder,
        place=lambda labels: labels,
    )
    figure = pair_figure(page, "unlike", [(flag, "") for flag in flags])
    captions = [c for c in re.findall("<figcaption>(.*?)</figcaption>", figure) if "typical" in c]
    assert [("good_r1.tif" in c, "A, r1" in c) for c in captions] == [(True, True), (False, False)]
    assert "good_r2.tif" in captions[1] and "A, r2" in captions[1]
