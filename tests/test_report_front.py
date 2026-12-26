"""The first card's facts: movies, imaging by condition, masks and what was not checked."""

from __future__ import annotations

from types import SimpleNamespace as Fake

from morphobricks_preprocessing.recorded_sizes import RecordedSize
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.report_page_actions import _unpaired, todo_card
from morphobricks_preprocessing.report_page_front import (
    in_named_series,
    named_series,
    quality_gap,
    series_facts,
)
from morphobricks_preprocessing.report_page_imaging import (
    background_card,
    imaging_table,
    setting_facts,
)
from morphobricks_preprocessing.report_page_masks import mask_facts
from morphobricks_preprocessing.whole_objects import ImageObjects, PlaneObjects


def _file(path, z=1, t=1, shape=(8, 9), step=None, kind="plane"):
    condition = path.split("/")[0]
    sizes = () if step is None else (RecordedSize("Z", step, "micrometer", "header"),)
    return Fake(
        relative_path=path,
        labels=(condition, "r1", "single"),
        z_count=z,
        t_count=t,
        plane_count=z * t,
        image_kind=kind,
        shape=shape,
        roles=("Y", "X"),
        pixel_sizes=sizes,
    )


NO_VALUES = Fake(summaries=())


def _inputs(files, intensity=NO_VALUES, relationships=None, declared=(), projection=None, **limits):
    return Fake(
        manifest=Fake(files=files, projection=projection),
        findings=Fake(intensity=intensity),
        limits=ReportLimits(**limits),
        qc_rows=(),
        run_report=None,
        description=None,
        repeat_names={},
        condition=lambda folder: folder,
        masks=Fake(relationships=relationships, declared=declared),
    )


def _levels(low, high, step=1, dtype="uint16"):
    """Six images per condition with these backgrounds and brightest pixels, in one channel."""
    return Fake(
        settings=Fake(min_images=5),
        summaries=tuple(
            Fake(source_relative_path=f"{c}/{i}.tif", condition=c, channels=("DNA",),
                 dtype=dtype, p_low=(low[c] + i * step,), median=(low[c] + i * step,),
                 p_high=(high[c] + i * step,),
                 usable=(True,))
            for c in low for i in range(6)
        ),
    )  # fmt: skip


def test_a_background_that_differs_between_conditions_is_imaged_differently():
    files = [_file(f"{c}/{i}.tif") for c in "ab" for i in range(6)]

    def said(low, high, step=1, dtype="uint16", **limits):
        levels = _levels(
            dict(zip("ab", low, strict=True)), dict(zip("ab", high, strict=True)), step, dtype
        )
        return " ".join(setting_facts(_inputs(files, intensity=levels, **limits)))

    found = said((100, 300), (1000, 40000))
    assert found.startswith("The background differs between conditions, because of the imaging or")
    assert "Imaged differently" not in found
    assert "Background of DNA (darkest pixels): a 102" in found
    assert "b 302" in found and "its brightest pixels: a 1,002, b 40,002" in found
    assert said((100, 140), (1000, 1000)) == ""  # under 1.5-fold
    assert said((100, 100), (1000, 4000)) == ""  # brightness alone can be the condition
    assert said((1, 5), (1000, 1000)) == ""  # a few grey levels
    assert said((1, 5), (100, 100), 0) == "" != said((1, 5), (100, 100), 0, near_zero_limit=5)
    assert said((-100, 300), (1000, 1000)) == ""  # no ratio with a value below 0
    assert "a 0, b 300" in said((0, 300), (1000, 1000), 0)
    assert "a 0, b 30;" in said((0, 30), (200, 200), 0, "uint8")
    assert said((0, 0.00001), (1, 1), 0, "float32") == ""  # negligible
    assert said((100, 200), (1e6, 1e6)) == ""  # negligible against what is bright
    assert said((100, 200), (5000, 5000))


def test_a_background_the_existing_limit_names_has_a_card_with_advice():
    files = [_file(f"{c}/{i}.tif") for c in "ab" for i in range(6)]

    def card(low, **limits):
        levels = _levels(dict(zip("ab", low, strict=True)), {"a": 9000, "b": 9000})
        return background_card(_inputs(files, intensity=levels, **limits))

    (found,) = card((100, 300))
    assert found.kind == "check"
    assert found.title == "The background of DNA differs between conditions"
    assert "DNA: 102 in a, 302 in b." in found.found
    assert "exposure" in found.steps[0] and "do not compare the brightness" in found.steps[1]
    assert "are taken as its background" in found.found and "outlines fit" in found.steps[1]
    assert "only where you can see a part of the image without sample" in found.steps[2]
    assert "at least 1.5 times brighter" in found.body and "fewer than 5 images" in found.body
    assert card((100, 140)) == []  # the same limit as the line on the first card
    assert card((300, 420)) == []
    (lower,) = card((300, 420), background_fold_limit=1.3)
    assert "at least 1.3 times brighter" in lower.body
    assert card((100, 300), background_fold_limit=3) == []


def test_time_points_are_known_by_name_only_from_three_files_of_one_recording():
    names = ["a/E1_t001.tif", "a/E1_t051.tif", "a/E1_t101.tif", "a/E2_t1.tif", "a/E2_t2.tif"]
    others = ["a/BR00121438_D07_f01.tif", "a/E1_first.tif", "b/E1_t001.tif"]
    inputs = _inputs([_file(p) for p in names + others])
    assert named_series(inputs) == [names[:3]]
    assert in_named_series(inputs) == set(names[:3])
    assert series_facts(inputs) == ["By their names, 3 images are time points of 1 recording."]


def test_slices_saved_one_per_file_are_said_to_be_counted_as_images():
    names = [f"{c}/f1_z{z:02d}.tif" for c in "ab" for z in range(4)]
    others = ["a/f2_z1.tif", "a/f2_z2.tif", "a/plate_z.tif"]
    (said,) = series_facts(_inputs([_file(p) for p in names + others]))
    assert said.startswith(
        "By their names, 8 images look like slices of 2 Z-stacks. Each counts as an"
    )
    assert named_series(_inputs([_file(p) for p in names])) == []  # not a film


def test_movies_and_stacks_are_said_and_are_never_an_all_clear():
    movie = _inputs([_file("a/m.tif", z=5, t=7)])
    assert series_facts(movie)[0] == "The image is a movie: 7 time points."
    assert "The image is a Z-stack: 5 slices." in series_facts(movie)
    assert "judged as a whole" in quality_gap(movie)
    stacks = _inputs([_file("a/s.tif", z=5, kind="volume")])
    assert quality_gap(stacks).startswith("Image quality not checked: these are Z-stacks")
    assert quality_gap(_inputs([_file("a/p.tif")])) == ""
    assert "not available" in quality_gap(_inputs([_file("a/p.tif")], intensity=None))
    projected = _inputs([_file("a/p.tif")], projection={"images": [{"z_range": [0, 5]}]})
    assert "a slice lost in a stack does not show" in quality_gap(projected)
    card = todo_card([], gap=quality_gap(stacks))
    assert "Not checked" in card and "No check flagged" not in card
    assert "No check flagged anything to look at" in todo_card([])


def test_a_setting_counts_only_when_two_conditions_share_no_value():
    same = [_file("a/1.tif", step=2.0), _file("b/1.tif", step=2.0)]
    assert setting_facts(_inputs(same)) == []
    mixed = [_file("a/1.tif", step=2.0), _file("a/2.tif", step=1.0), _file("b/1.tif", step=2.0)]
    assert setting_facts(_inputs(mixed)) == []
    (said,) = setting_facts(_inputs([_file("a/1.tif", step=2.0), _file("b/1.tif", step=1.75)]))
    assert "Z step: a 2 µm, b 1.75 µm" in said and "Image size" not in said


def test_the_imaging_table_gives_each_conditions_middle_brightness():
    def one(condition, value):
        return Fake(condition=condition, channels=("dna",), median=(value,), p_high=(2 * value,))

    values = [one("a", 100.0), one("a", 300.0), one("b", 10.0)]
    found = Fake(summaries=values, tissue=False)
    table = imaging_table(_inputs([_file("a/1.tif"), _file("b/1.tif")], found), {"a": "ctrl"})
    assert "ctrl" in table and "200" in table and "10" in table
    assert imaging_table(_inputs([_file("a/1.tif")], found), {}) == ""


def test_cut_and_empty_outlines_are_on_the_first_card():
    planes = (PlaneObjects(4, 3), PlaneObjects(0, 0), PlaneObjects(6, 2))
    report = Fake(objects=(ImageObjects("a/m.tif", "cells", planes),), relationships=(), types={})
    inputs = _inputs([_file("a/m.tif", t=3)], None, report, (("Cells", "cells", "instance"),))
    cut, empty = mask_facts(inputs)
    assert cut.startswith("Cells: the image border cuts 5 of 10 outlines (50 %)")
    assert empty == "Cells: no outline in 1 of 3 time points."


def test_an_unpaired_design_is_not_called_incomplete():
    files = [_labelled("a", "e1"), _labelled("b", "e2")]
    names = {("a", "e1"): "e1", ("b", "e2"): "e2"}
    inputs = Fake(manifest=Fake(files=files), description=object(), repeat_names=names)
    kind, title, _ = _unpaired(inputs)
    assert (kind, title) == ("know", "Each biological repeat is in one condition only")
    assert "same animal" in _unpaired(inputs)[2] and "same repeat has" not in _unpaired(inputs)[2]
    more = Fake(
        manifest=Fake(files=[*files, _labelled("b", "e1")]),
        description=object(),
        repeat_names={**names, ("b", "e1"): "e1"},
    )
    assert _unpaired(more)[0] == "check"


def _labelled(condition, repeat):
    return Fake(labels=(condition, repeat, "single"))
