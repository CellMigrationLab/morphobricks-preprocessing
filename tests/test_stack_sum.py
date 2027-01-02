"""The sum of the slices of Z-stacks through the checks of plane images, from file to page."""

from __future__ import annotations

import json
import re
from collections import Counter
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from morphobricks_preprocessing import report_page_whole
from morphobricks_preprocessing import volume_check as vc
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.inspection_display import box_grid
from morphobricks_preprocessing.planes import PlaneMemoryError, plane_layout
from morphobricks_preprocessing.report_page_model import Shot
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from test_report_page_slices import codes, stack
from test_report_page_volumes import page_of, section
from tiff_tree import write_data

PATHS = [f"{c}/{r}/{i}.ome.tif" for c in ("ctrl", "drug") for r in ("rep1", "rep2") for i in "abcd"]
SUM = "Of each Z-stack, the sum of its slices is used"


@pytest.fixture(scope="module")
def stacks():
    return {path: stack(seed=i) for i, path in enumerate(PATHS)}


def test_the_sum_is_that_of_the_middle_time_point(tmp_path):
    data = np.random.default_rng(1).integers(0, 65535, (3, 5, 2, 64, 70), dtype=np.uint16)
    path = write_data(tmp_path / "v.tif", data, axes="TZCYX")
    mapping = AxisMapping("TZCYX", "TZCYX")
    found = vc.check_volume(path, mapping, summed=True)
    np.testing.assert_array_equal(np.stack(found.sums), data[1].sum(axis=0))
    assert vc.check_volume(path, mapping).sums == ()


def test_whole_stacks_are_compared_and_none_is_named(tmp_path, stacks):
    out, page = page_of(tmp_path, stacks)
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert sorted(report["stack_sums"]) == PATHS
    assert not {"image_unlike_others", "repeat_intensity_shift", "same_field_twice"} & set(
        codes(out)
    )
    assert "the images are Z-stacks" not in section(page, "alike")
    assert "unless" not in section(page, "channels")
    for key in ("alike", "twice"):
        assert section(page, key).count(SUM) == 1, key
    assert "too few images in each biological repeat" in section(page, "unlike")
    assert "hide a blur in their sum" in section(page, "focus") and SUM not in section(
        page, "focus"
    )
    assert SUM not in section(page, "bright") and "Not checked" not in section(page, "bright")


def test_a_bright_repeat_and_a_field_twice_are_found_in_z_stacks(tmp_path, stacks):
    bright = {p: (d * 2 if p.startswith("drug/rep2") else d) for p, d in stacks.items()}
    noise = np.random.default_rng(5).integers(0, 9, stacks[PATHS[0]].shape, dtype=np.uint16)
    bright["ctrl/rep2/d.ome.tif"] = np.roll(stacks[PATHS[0]], (20, 25), (1, 2)) + noise
    masks = {path: np.ones_like(data) for path, data in bright.items()}
    out, page = page_of(tmp_path, bright, masks=masks)
    for _ in range(2):  # the page made again by the mask step says the same
        found = codes(out)
        assert found["repeat_intensity_shift"]["conditions"] == ["drug"]
        assert found["same_field_twice"]["images"] == [PATHS[0], "ctrl/rep2/d.ome.tif"]
        assert "same_pixels_twice" not in found
        assert section(page, "twice").count(SUM) == 1
        assert describe_masks(prepare_mask_step(tmp_path / "exp", out)).report
        page = (out / "report.html").read_text(encoding="utf-8")


def test_z_stacks_of_different_depth_are_not_compared(tmp_path, stacks):
    images = {PATHS[0]: stacks[PATHS[0]], PATHS[4]: stacks[PATHS[4]][:-1]}
    out, page = page_of(tmp_path, images)
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert "stack_sums" not in report
    for key in ("alike", "light", "unlike"):
        assert "Z-stacks kept in 3-D have no such check" in section(page, key), key


def figures(page, key):
    """Return ``(title, name and score, text when enlarged)`` of each picture of a section."""
    part = page[page.index(f'id="{key}"') :]
    part = part[: part.find('<section class="card"')]
    found = re.findall("<figcaption><strong>(.*?)</strong><br>(.*?)</figcaption>", part)
    return [(title, *map(unescape, of.split('<span class="more">'))) for title, of in found]


def test_named_z_stacks_are_shown_beside_a_typical_one_and_read_once(tmp_path, monkeypatch):
    names = [f"ctrl/rep1/{i}.ome.tif" for i in "abcdefghijkl"]
    images = {path: stack(seed=i) for i, path in enumerate(names)}
    images[names[3]] = np.minimum(images[names[3]].astype(np.uint32) * 6, 65535).astype(np.uint16)
    images[names[7]] = np.roll(images[names[0]], (20, 25), (1, 2))
    reads = Counter()
    real = report_page_whole.read_plane

    def read_plane(path, mapping, **at):
        reads[Path(path).name, at["z"]] += 1
        return real(path, mapping, **at)

    monkeypatch.setattr(report_page_whole, "read_plane", read_plane)
    out, page = page_of(tmp_path, images)
    assert codes(out)["image_unlike_others"]["images"] == [names[3]]
    assert codes(out)["same_field_twice"]["images"] == [names[0], names[7]]
    (first, typical) = figures(page, "unlike")
    assert first[0] == "Look at this one first" and first[1].startswith("d.ome.tif")
    assert typical[0] == "A typical one of the same repeat"
    twice = figures(page, "twice")
    assert [name.split(" ")[0] for _, name, _ in twice] == ["a.ome.tif", "h.ome.tif"]
    for key in ("unlike", "twice"):
        assert "The images are maximum intensity projections." in section(page, key)
        assert all("maximum projection" in more for *_, more in figures(page, key))
    assert page[page.index('id="twice"') :].count("<polygon") == 2
    assert reads and set(reads.values()) == {1}


def test_the_picture_is_the_maximum_at_the_time_point_asked_for(tmp_path):
    data = np.random.default_rng(1).integers(0, 65535, (3, 5, 2, 64, 70), dtype=np.uint16)
    path = write_data(tmp_path / "v.tif", data, axes="TZCYX")
    mapping = AxisMapping("TZCYX", "TZCYX")
    entry = SimpleNamespace(mapping=mapping, channel_ids=("a", "b"), z_count=5)
    shots = [Shot(c, "v", (c,), t=2, maximum=True) for c in "ab"]
    layout = plane_layout(path, mapping)
    part = (0, 64, 0, 70), box_grid((0, 64, 0, 70), 70)
    maxima = report_page_whole.StackMaxima(shots, 10**9)
    for c, shot in enumerate(shots):
        (shown,) = maxima.shown(shot, entry, path, layout, part)
        np.testing.assert_array_equal(shown.reduced.values, data[2, :, c].max(axis=0))
    with pytest.raises(PlaneMemoryError, match="maximum projection needs about"):
        report_page_whole.StackMaxima(shots, 1000).shown(shots[0], entry, path, layout, part)


def test_slices_cut_off_are_shown_in_red_and_a_picture_that_fails_keeps_its_name(
    tmp_path, monkeypatch
):
    images = {f"ctrl/rep1/{i}.ome.tif": stack(seed=n) for n, i in enumerate("abcd")}
    images["ctrl/rep1/b.ome.tif"][3, 20:60, 20:60] = 65535
    _, page = page_of(tmp_path / "shown", images)
    (first, _) = figures(page, "bright")
    assert first[1].startswith("b.ome.tif") and "one slice at the highest value, in red" in first[1]
    assert "Pixels at the highest value (65,535) are shown in red." in unescape(
        section(page, "bright")
    )

    def refused(*_, **__):
        raise PlaneMemoryError("too large")

    monkeypatch.setattr(report_page_whole, "read_plane", refused)
    _, page = page_of(tmp_path / "refused", images)
    told = section(page, "bright").split("What to do")[0]
    assert "Not shown: not readable: too large" in told and "b.ome.tif" in told


def test_names_beyond_the_pictures_stay_in_the_section(tmp_path):
    names = [f"ctrl/rep1/{n:02}.ome.tif" for n in range(16)]
    images = {path: stack(seed=n) for n, path in enumerate(names)}
    for path in names[:13]:
        images[path][3, 20:60, 20:60] = 65535
    _, page = page_of(tmp_path, images)
    told = section(page, "bright").split("What to do")[0]
    assert "11 of 13 shown; the names of the others" in told
    assert all(path.rsplit("/", 1)[-1] in told for path in names[:13])
