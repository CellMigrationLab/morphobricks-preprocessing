"""The report page's size and captions: plots before pictures, and a picture says its limits."""

from __future__ import annotations

import re
from dataclasses import replace

import numpy as np
import pytest

from morphobricks_preprocessing import report_page
from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.inspection_display import box_grid, read_shown
from morphobricks_preprocessing.notebook_report_link import MAX_EMBEDDED
from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_gallery import picture_html
from morphobricks_preprocessing.report_page_model import DrawnMask, MaskPage, Picture, Shot
from morphobricks_preprocessing.report_page_sections import images_section
from morphobricks_preprocessing.report_page_shots import plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_summary import flagged_images
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import ODD, intensity, render_page, with_findings
from test_preview_render import decode


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("room"), axes="CYX", shape=(2, 64, 64))
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    return replace(found, description=None)  # repeats are then shown by their folder


def large_run(inputs, images, conditions=9, repeats=3):
    """Return page inputs of ``images`` images: a dim repeat and images that stand out."""
    entry, channels = inputs.manifest.files[0], ("ch1", "ch2", "ch3", "ch4")
    rng, values, files, rows = np.random.default_rng(0), {}, [], []
    of_entry = [r for r in inputs.qc_rows if r.relative_path == entry.relative_path]
    per = images // (conditions * repeats)
    for c, r in ((c, r) for c in range(conditions) for r in range(repeats)):
        low = 0.4 if r == 1 else 1.0
        shown = [(100 * low + a, 900 * low + 8 * a) for a in rng.normal(0, 4, per)]
        values.setdefault(f"cond{c}", {})[f"day{r}"] = [(100, 9000), *shown[1:]]
        for i in range(per):
            path, labels = f"cond{c}/day{r}/{i:02d}.tif", (f"cond{c}", f"day{r}", "single")
            files.append(replace(entry, relative_path=path, labels=labels, channel_ids=channels))
            for row in of_entry:
                identity = tuple(path if v == entry.relative_path else v for v in row.identity)
                rows.append(replace(row, identity=identity))
    found = with_findings(inputs, intensity(values, channels))
    manifest = replace(inputs.manifest, files=tuple(files))
    return replace(found, manifest=manifest, qc_rows=tuple(rows), masks=MaskPage())


def figure_data(page):
    """Return the data of the page's plots, and how many plots its script draws."""
    data = re.search(r'<script[^>]*id="figure-data"[^>]*>.*?</script>', page, re.S)
    return None if data is None else data.group(0)


@pytest.mark.parametrize("images", [810, 2997])
def test_a_large_run_keeps_every_plot_and_leaves_out_pictures_first(inputs, images):
    large = large_run(inputs, images)
    shots, noise = plan(large), np.random.default_rng(1)
    each = min(pictures.MAX_TOTAL_PNG // len(shots), 110_000)
    made = {s.key: Picture(s, png=noise.bytes(each)) for s in shots}
    plain = render_page(replace(large, pictures={}), ())
    page = render_page(replace(large, pictures=made), ())
    assert len(page.encode()) <= report_page.MAX_PAGE_BYTES
    assert "Figures left out" not in plain + page and "Details left out" not in page
    assert figure_data(page) is not None and figure_data(page) == figure_data(plain)
    assert page.count("<svg") == plain.count("<svg")
    kept = page.count('<img src="data:image/png;base64,')
    assert 0 < kept + page.count(report_page.NO_ROOM) == len(shots)


def test_pictures_go_from_the_last_planned_and_a_comparison_goes_whole(inputs):
    shots = [Shot(f"shift-0-{i}", "a.tif", ("c",), "shift-0") for i in range(2)]
    shots += [Shot(f"field-{i}", "a.tif", ("c",)) for i in range(2)]
    shots += [Shot(f"image-{i}-{w}", "a.tif", ("c",), f"image-{i}") for i in range(2) for w in "ab"]
    given = replace(inputs, pictures={s.key: Picture(s, png=b"x" * 300) for s in shots})  # 400 B

    def left(excess):
        found = report_page._fewer_pictures(given, excess).pictures
        assert all(p.reason == report_page.NO_ROOM for p in found.values() if p.png is None)
        assert list(found) == [s.key for s in shots]
        return [k for k, p in found.items() if p.png is not None]

    keys = [s.key for s in shots]
    assert left(1) == left(700) == keys[:6]  # the last image and its typical one, together
    assert left(900) == keys[:4]
    assert left(1700) == keys[:3] and left(2100) == keys[:2]  # then the conditions, one by one
    assert left(2500) == left(10**9) == []  # last, the repeats, together


def test_the_pictures_of_flagged_images_are_the_last_left_out(inputs):
    values = {c: {**ODD["A"], "day2": [(40, 200)] * 6} for c in "AB"}
    found = with_findings(inputs, intensity(values))
    paths = {s.source_relative_path: s for s in found.findings.intensity.summaries}
    entry = inputs.manifest.files[0]
    files = tuple(
        replace(entry, relative_path=p, labels=(s.condition, p.split("/")[1], "single"),
                channel_ids=("DNA",))
        for p, s in paths.items()
    )  # fmt: skip
    found = replace(found, manifest=replace(inputs.manifest, files=files), masks=MaskPage())
    keys = [shot.key.split("-")[0] for shot in plan(found)]
    assert keys[0] == "image" and set(keys) >= {"image", "shift", "field"}
    assert keys.index("shift") == keys.count("image")  # all of them, then the others


def test_a_card_without_pictures_does_not_send_the_reader_to_them(inputs):
    found = with_findings(inputs, intensity(ODD))
    shots = [s for s in plan(found) if s.key.startswith("image-")]
    for png, said in ((b"x", True), (None, False)):
        given = replace(found, pictures={s.key: Picture(s, png=png) for s in shots})
        (card,) = [a for a in actions(given, ()) if a.title.startswith("Look at")]
        assert ("Compare the pairs below" in card.steps[0]) is said


def test_without_room_for_the_plots_the_pictures_come_back(inputs, monkeypatch):
    large = large_run(inputs, 270)
    shots = plan(large)
    given = replace(large, pictures={s.key: Picture(s, png=b"x" * 3000) for s in shots})
    least = len(report_page._page(replace(large, pictures={}), (), "all").page.encode())
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", least - 1)
    page = render_page(given, ())
    assert "Figures left out" in page and report_page.NO_ROOM not in page
    assert page.count('<img src="data:image/png;base64,') == len(shots)


def picture_of(planes, limits=None, masks=(), labels=(), box=None):
    """Return the picture of ``(C, Y, X)`` planes, without a file."""
    box = box or (0, planes.shape[1], 0, planes.shape[2])
    channels = read_shown(
        lambda b: planes[:, b[0] : b[1], b[2] : b[3]],
        box,
        box_grid(box, Shot("k", "a", ()).side),
        64,
    )
    shot = Shot("k", "a.tif", ("c",) * len(planes), masks=masks)
    return pictures._picture(shot, pictures._Read(channels, list(labels), "", ""), limits)


def test_a_cell_just_above_the_background_is_not_black_and_a_dim_picture_says_so():
    cell = np.full((1, 64, 64), 100.0)
    cell[0, 10:30, 10:30] = 125  # 2.5 % of the range it shares with an image up to 1100
    made = picture_of(cell, (100.0, 1100.0))
    seen = decode(made.png)
    assert seen[0, 0] == 0 < seen[20, 20]
    assert "a weak signal can still look black here" in made.note
    assert "dim" not in picture_of(cell).note  # on its own range it is not
    ramp = np.linspace(100, 160, 64 * 64).reshape(1, 64, 64)  # 6 % of the range: every grey kept
    assert len(np.unique(decode(picture_of(ramp, (100.0, 1100.0)).png))) == 16


@pytest.mark.parametrize(("side", "said"), [(512 * 7, False), (512 * 8, True)])
def test_small_objects_that_can_be_missing_are_said_from_a_reduction_by_8(side, said):
    plane = np.zeros((1, side, 16), np.uint8)
    plane[0, ::2] = 9
    mask = DrawnMask("Cells", "m", False)
    labels = np.zeros((512, -(-16 // (side // 512))), np.uint16)
    assert ("small objects can be missing" in picture_of(plane, None, (mask,), [labels]).note) == (
        said
    )
    assert "missing" not in picture_of(plane).note  # nothing is outlined


def test_the_text_of_a_picture_names_its_masks_and_what_is_special():
    masks = (DrawnMask("Cells", "m", False), DrawnMask("Tissue", "t", True))
    shot = Shot("k", "c/a.tif", ("DNA",), masks=masks)
    note = "shown smaller, at 410 × 410 pixels, to keep the page small; 1 non-finite pixel"
    shown = picture_html(Picture(shot, png=b"x", note=note), "ctrl")
    assert f'alt="ctrl: a.tif, DNA, Cells outlined, Tissue tinted outside ({note})"' in shown


def test_pictures_are_left_out_until_the_notebook_can_show_the_page(inputs):
    large = large_run(inputs, 270)
    shots, noise = plan(large), np.random.default_rng(1)
    each = 3_700_000 // len(shots)
    page = render_page(
        replace(large, pictures={s.key: Picture(s, png=noise.bytes(each)) for s in shots}), ()
    )
    assert MAX_EMBEDDED == report_page.NOTEBOOK_BYTES >= len(page.encode())
    left = page.count(report_page.NO_ROOM)
    assert 0 < left < len(shots) and figure_data(page) is not None
    assert f"{left} pictures of {len(shots)} were left out" in page
    few = render_page(replace(large, pictures={s.key: Picture(s, png=b"x") for s in shots}), ())
    assert "pictures-left-out" not in few


def test_a_page_the_notebook_cannot_show_says_so(inputs, monkeypatch):
    large = replace(large_run(inputs, 270), pictures={})
    assert "page-large" not in render_page(large, ())
    monkeypatch.setattr(report_page, "NOTEBOOK_BYTES", 1_000_000)
    assert "larger than the notebook can show" in render_page(large, ())


def test_both_cards_count_the_time_points_of_a_recording_alike(inputs):
    entry, channels = inputs.manifest.files[0], ("ch1",)
    values = [(100, 900), (101, 910), (99, 905), (102, 899), (400, 3600)]
    found = with_findings(inputs, intensity({"cond": {"day": values}}, channels))
    summaries = found.findings.intensity.summaries
    names = {s.source_relative_path: f"cond/day/E1_t{i:03d}.tif" for i, s in enumerate(summaries)}
    report = replace(
        found.findings.intensity,
        summaries=tuple(
            replace(s, source_relative_path=names[s.source_relative_path]) for s in summaries
        ),
        issues=tuple(
            replace(i, items=tuple(names.get(p, p) for p in i.items))
            for i in found.findings.intensity.issues
        ),
    )
    files = tuple(
        replace(entry, relative_path=p, labels=("cond", "day", "single"), channel_ids=channels)
        for p in names.values()
    )
    page = with_findings(replace(inputs, manifest=replace(inputs.manifest, files=files)), report)
    assert report.warnings and not flagged_images(page)
    section = images_section(page)
    assert "no image flagged" in section.headline
    assert "1 time point unlike the rest of the repeat" in section.headline
    assert "check" not in section.chips  # a note, on both cards
