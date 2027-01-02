"""The report page's size and captions: plots before pictures, and a picture says its limits."""

from __future__ import annotations

import json
import re
from dataclasses import replace

import numpy as np
import pytest
from imagecodecs import webp_decode

from morphobricks_preprocessing import report_page
from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.inspection_display import box_grid, read_shown
from morphobricks_preprocessing.notebook_report_link import MAX_EMBEDDED
from morphobricks_preprocessing.preview_render import png_bytes
from morphobricks_preprocessing.report_kit import MAX_ROWS, shorter_tables, table_html, unpacked
from morphobricks_preprocessing.report_page_gallery import Shown, picture_html
from morphobricks_preprocessing.report_page_model import (
    LEFT_OUT,
    DrawnMask,
    MaskPage,
    Picture,
    Shot,
)
from morphobricks_preprocessing.report_page_room import (
    STEPS,
    by_turn,
    fewer,
    in_notebook,
    media_type,
    smaller,
)
from morphobricks_preprocessing.report_page_sections import rows_of
from morphobricks_preprocessing.report_page_shots import plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, render_page, with_findings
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
def test_a_large_run_keeps_every_plot_and_the_first_picture_of_each_figure(
    inputs, images, monkeypatch
):
    large = large_run(inputs, images)
    shots, noise = plan(large), np.random.default_rng(1)
    made = {s.key: Picture(s, png=noise.bytes(60_000)) for s in shots}  # none can be smaller
    plain = render_page(replace(large, pictures={}), ())
    limit = len(plain.encode()) + 1_500_000
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", limit)
    page = render_page(replace(large, pictures=made), ())
    assert len(page.encode()) <= limit
    assert figure_data(page) is not None and figure_data(page) == figure_data(plain)
    assert page.count("<svg") == plain.count("<svg")
    kept = page.count('<img src="data:image/png;base64,')
    assert 0 < kept < len(shots) and LEFT_OUT not in page
    assert f"{len(shots) - kept} pictures of {len(shots)} were left out" in page
    assert "left out to keep the page small" in page


def test_a_page_without_room_for_pictures_is_shorter_and_keeps_every_plot(inputs, monkeypatch):
    large = replace(large_run(inputs, 2997), pictures={})
    whole = render_page(large, ())
    limit = len(whole.encode()) + report_page.PICTURE_ROOM - 1
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", limit)
    rows = render_page(large, ())  # fewer rows in its tables first: every point stays
    assert len(rows) < len(whole) and unpacked(rows, "figure-data") == unpacked(
        whole, "figure-data"
    )
    limit = len(rows.encode()) + report_page.PICTURE_ROOM - 1
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", limit)
    page = render_page(large, ())
    assert len(page) < len(rows) and "Figures left out" not in page
    islands = [unpacked(p, "figure-data") for p in (whole, page)]
    before, after = (json.loads(i)["figures"] for i in islands)
    assert [f["id"] for f in after] == [f["id"] for f in before]
    for spec in after:
        clusters, points = spec.get("clusters", []), spec.get("points", {"y": []})["y"]
        assert len(points) <= report_page.SHORT_POINTS
        assert points or not clusters or any(k["summary"] for k in clusters)
    cut = re.findall(r"<table[^>]*data-part=.*?</table>", page, re.S)
    rows = {t.count("<tr>") - 1 for t in cut}  # 2,000: the images a check names
    assert report_page.SHORT_ROWS in rows and rows <= {report_page.SHORT_ROWS, MAX_ROWS}
    with shorter_tables(2):  # the images a check names are all listed
        assert table_html(("image",), [("a",)] * 5, whole=True).count("<tr>") == 6
        assert table_html(("image",), [("a",)] * 5).count("<tr>") == 3
    monkeypatch.setattr(
        report_page, "MAX_PAGE_BYTES", len(whole.encode()) + report_page.PICTURE_ROOM
    )
    assert render_page(large, ()) == whole  # and the tables are whole again


def test_every_figure_has_its_first_picture_before_any_has_a_second():
    shots = [Shot(f"unlike-{i}", "a.tif", ("c",), "unlike-c", unit=f"unlike-{i}") for i in range(3)]
    shots.insert(1, Shot("unlike-typical", "b.tif", ("c",), "unlike-c", unit="unlike-0"))
    shots += [Shot(f"mask-{i}", "a.tif", ("c",)) for i in range(2)]
    keys = [s.key for s in by_turn(shots)]
    assert keys == ["unlike-0", "unlike-typical", "mask-0", "unlike-1", "mask-1", "unlike-2"]


def test_pictures_go_from_the_last_and_the_first_of_each_figure_stays():
    shots = [Shot(f"shift-0-{i}", "a.tif", ("c",), "shift-0") for i in range(2)]
    shots += [Shot("field-0", "a.tif", ("c",)), Shot("field-1", "a.tif", ("c",))]
    shots += [Shot(f"shift-1-{i}", "a.tif", ("c",), "shift-1") for i in range(2)]
    given = {s.key: Picture(s, png=b"x" * 300) for s in shots}  # 400 bytes each in the page

    def left(excess, every=False):
        found = fewer(given, excess, every=every)
        assert all(p.reason == LEFT_OUT for p in found.values() if p.png is None)
        assert list(found) == list(given)
        return [k for k, p in found.items() if p.png is not None]

    keys = [s.key for s in shots]
    assert left(1) == left(700) == keys[:4]  # the pictures of one comparison go together
    assert left(900) == left(10**9) == keys[:3]
    assert left(1300, every=True) == keys[:2] and left(10**9, every=True) == []


def photo(side=400):
    """Return a PNG with structures, as an image has."""
    y, x = np.mgrid[:side, :side]
    noise = np.random.default_rng(0).normal(0, 6, (side, side))
    return png_bytes(np.clip(128 + 90 * np.sin(x / 9) * np.cos(y / 7) + noise, 0, 255).astype("u1"))


def test_a_picture_is_stored_smaller_and_still_shows_the_same():
    png, (first, second) = photo(), STEPS
    one, two = smaller(png, first), smaller(png, second)
    assert len(two) < len(one) < len(png) / 2 and media_type(one) == "image/webp"
    shown = webp_decode(one)[..., 0].astype(float)
    assert shown.shape == (400, 400) and np.abs(shown - decode(png)).mean() < 8
    assert max(webp_decode(two).shape) == 200  # by a whole reduction
    assert smaller(b"no picture", first) == b"no picture" and smaller(two, first) == two


def test_the_file_keeps_its_pictures_and_only_the_copy_in_the_notebook_is_smaller(inputs):
    large = large_run(inputs, 270)
    shots, png = plan(large), photo(200)
    page = render_page(replace(large, pictures={s.key: Picture(s, png=png) for s in shots}), ())
    assert page.count('<img src="data:image/png;base64,') == len(shots)
    size = len(page.encode())
    assert in_notebook(page, size) == page and in_notebook(page, 1000) is None
    copy = in_notebook(page, size - 1000)
    assert copy.count('<img src="data:image/webp;base64,') == len(shots)
    assert "The file report.html has them at full size" in copy and "smaller-pictures" not in page
    assert MAX_EMBEDDED == report_page.NOTEBOOK_BYTES < report_page.MAX_PAGE_BYTES


def test_pictures_are_stored_smaller_before_one_is_left_out(inputs, monkeypatch):
    large = large_run(inputs, 270)
    shots, png = plan(large), photo(200)
    given = replace(large, pictures={s.key: Picture(s, png=png) for s in shots})
    size = len(render_page(given, ()).encode())
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", size - len(png) // 2)
    page = render_page(given, ())
    assert 0 < page.count("data:image/webp") < len(shots) and "pictures-left-out" not in page
    assert page.count("<img src=") == len(shots)


def test_without_room_for_the_plots_the_pictures_come_back(inputs, monkeypatch):
    large = large_run(inputs, 270)
    shots = plan(large)
    given = replace(large, pictures={s.key: Picture(s, png=b"x" * 3000) for s in shots})
    least = len(report_page._page(replace(large, pictures={}), (), "short").page.encode())
    monkeypatch.setattr(report_page, "MAX_PAGE_BYTES", least - 1)
    page = render_page(given, ())
    assert "Figures left out" in page and "pictures-left-out" not in page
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
    seen = webp_decode(made.png)[..., 0]
    assert seen[0, 0] == 0 < seen[20, 20]
    assert "a weak signal can still look black here" in made.note
    assert "dim" not in picture_of(cell).note  # on its own range it is not
    ramp = np.linspace(100, 160, 64 * 64).reshape(1, 64, 64)  # 6 % of the range: every grey kept
    assert len(np.unique(webp_decode(picture_of(ramp, (100.0, 1100.0)).png))) == 16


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
    shown = picture_html(Shown(Picture(shot, png=b"x", note=note), "ctrl"))
    assert 'alt="ctrl: a.tif, DNA, Cells outlined, Tissue tinted outside"' in shown
    assert f'<span class="more"> · no scale bar: pixel size not known · {note}</span>' in shown


def test_a_time_point_unlike_the_others_is_a_note_on_the_films(inputs):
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
        unlike={names[p]: v for p, v in found.findings.intensity.unlike.items()},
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
    rows = {r.section.key: r for r in rows_of(page)}
    assert report.warnings and not rows["unlike"].warned  # a time point is no faulty image
    ((_, note),) = rows["films"].noted
    assert note.title == "1 time point is unlike the other time points"
