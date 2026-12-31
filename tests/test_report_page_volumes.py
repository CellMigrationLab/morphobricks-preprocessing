"""The report page of a run with Z-stacks (Z-stack plan step Z4, design html-report.md 7a)."""

from __future__ import annotations

import re
from dataclasses import replace
from html import unescape
from types import SimpleNamespace

import numpy as np
import pytest

from consumer_tree import manifest_text, write_bundle
from described_tree import check_masks, run_described
from morphobricks_preprocessing import AxisMapping, RunInputs, report_page_volumes
from morphobricks_preprocessing import report_page_volume_pictures as pictures
from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.mask_text import mask_report_summary, mask_type_rows
from morphobricks_preprocessing.preview_render import png_bytes, png_pixels
from morphobricks_preprocessing.recorded_sizes import STATED, RecordedSize
from morphobricks_preprocessing.report_page_gallery import picture_html
from morphobricks_preprocessing.report_page_model import (
    RUN,
    Findings,
    MaskFileState,
    MaskPage,
    PageInputs,
)
from morphobricks_preprocessing.report_page_pictures import MAX_PNG, MAX_TOTAL_PNG
from morphobricks_preprocessing.report_page_sections import Section
from morphobricks_preprocessing.run import report_step
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.testing import make_clean_run
from volume_tree import CALIBRATED, write_ome

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
SQUARE = {**CALIBRATED, "PhysicalSizeY": CALIBRATED["PhysicalSizeX"]}
NO_Z = {k: v for k, v in SQUARE.items() if "Z" not in k}
PER_PLANE = texts("mask_text")("per_plane")
IMAGE = "data:image/png;base64,"


def stack(shape, seed=0):
    return np.random.default_rng(seed).integers(0, 900, shape).astype(np.uint16)


def page_of(tmp_path, images, axes="ZYX", *, masks=None, sizes=SQUARE, consumer=None):
    """Run a tree that keeps its Z-stacks; return its output folder and page."""
    root, out = tmp_path / "exp", tmp_path / "out"
    for path, data in images.items():
        write_ome(root / path, data, axes, **sizes)
    for path, data in (masks or {}).items():
        write_ome(tmp_path / "masks" / "Nuclei" / path, data, axes)
    result = run_described(
        root,
        AxisMapping(axes, axes),
        output_folder=out,
        masks_folder=tmp_path / "masks" if masks else None,
        missing_as_singleton=True,
        mode=RunMode("restart", workers=1, keep_z_stacks=True, consumer=consumer),
    )
    assert result.written, result.issues
    return out, (out / "report.html").read_text(encoding="utf-8")


def section(page, key):
    """Return the visible text of one folded section."""
    start = page.index(f'id="{key}"')
    end = page.find('<details class="card fold"', start)
    return text(page[start:end])


def text(markup):
    markup = re.sub(r"<(script|style).*?</\1>", " ", markup, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", markup)))


@pytest.fixture(scope="module")
def two_stacks(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("stacks")
    masks = {p: np.zeros((n, 32, 32), np.uint16) for p, n in ((A, 5), (B, 7))}
    masks[A][3, 4:9, 4:9] = 1  # not on the middle plane (2)
    masks[B][3, 4:9, 4:9] = 1
    images = {A: stack((5, 32, 32)), B: stack((7, 32, 32), 1)}
    return page_of(tmp, images, masks=masks)


def test_the_page_says_the_planes_the_z_step_and_what_was_not_computed(two_stacks):
    _, page = two_stacks
    told = section(page, "stacks")
    assert f"{A} 32 × 32 0.1 µm 5 0.7 micrometer image file 1 1 5 2 shown" in told
    assert f"{B} 32 × 32 0.1 µm 7 0.7 micrometer image file 1 1 7 2 shown" in told
    assert report_page_volumes.NOT_COMPUTED in told
    assert "Every image has 32 × 32 pixels (height × width). One pixel is 0.1 µm" in text(page)
    assert "The slices are 0.7 µm apart." in text(page)
    assert "slices read, all channels: 12" in told and "all of them could be read" in told
    assert "No next tool was named" in told


def test_a_section_made_from_the_tables_never_says_no_warnings(two_stacks):
    _, page = two_stacks
    for key in ("repeats", "images", "qc", "identity"):
        assert "Not checked" in section(page, key)
        assert report_page_volumes.NOT_COMPUTED in section(page, key)
    assert "No warnings" not in section(page, "images")
    assert "not compared" not in section(page, "repeats")
    assert report_page_volumes.NOT_COMPUTED in section(page, "conditions")
    assert "has no rows" not in text(page)
    assert "plane_histograms.parquet" not in section(page, "provenance")


def test_both_pictures_are_shown_with_their_labels_and_nearest_masked_plane(two_stacks):
    _, page = two_stacks
    shown = text(page[page.index('id="stack-pictures"') : page.index('id="details"')])
    assert page.count(IMAGE) == 4 and shown.count("grey range ") == 4
    assert "Slice 4 of 5, channel ch1: the slice nearest the middle (slice 3)" in shown
    assert shown.count("not a result, not used by any step") == 2
    assert "Masks are drawn in colour on the slice, not on the maximum projection" in shown
    assert "Do the masks follow the Z-stacks?" in text(page)
    assert "What does each condition look like?" not in text(page)


def test_the_page_holds_no_folder_and_no_internal_code(two_stacks):
    out, page = two_stacks
    assert str(out.parent) not in page
    assert not re.search(r"\bW_[A-Z]|not_computed|\bVZ\d|\bA[1-5]\b", text(page))


def test_the_mask_step_keeps_the_pictures(two_stacks, tmp_path):
    out, page = two_stacks
    check_masks(out)
    after = (out / "report.html").read_text(encoding="utf-8")
    assert "written by the mask step" in after
    images = re.findall(rf"{IMAGE}[A-Za-z0-9+/=]+", page)
    assert re.findall(rf"{IMAGE}[A-Za-z0-9+/=]+", after) == images
    ranges = re.findall(r"grey range [^·]+", text(page))
    assert len(ranges) == 4 and re.findall(r"grey range [^·]+", text(after)) == ranges
    assert "2 of 2 mask files can be opened" in text(after)
    (out / "report.html").unlink()
    check_masks(out)
    after = (out / "report.html").read_text(encoding="utf-8")
    assert IMAGE not in after and text(after).count(pictures.GONE) >= 1
    (out / "report.html").write_text(page, encoding="utf-8")  # leave the shared run as it was


def test_a_z_step_that_is_not_known_is_asked_for_in_plain_words(tmp_path):
    _, page = page_of(tmp_path, {A: stack((3, 16, 16)), B: stack((3, 16, 16))}, sizes=NO_Z)
    told = text(page)
    assert "Before you analyse: 3 things to look at" in told  # and the channel's name, the control
    assert "Give the Z step: 2 of 2 Z-stacks have none" in told
    assert f"{A} 16 × 16 0.1 µm 3 not known - 1 1 3" in section(page, "stacks")
    assert "Z step missing for 2 Z-stacks" in told


def test_a_z_step_missing_for_some_stacks_has_one_card(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / A, stack((3, 16, 16)), "ZYX", **SQUARE)
    write_ome(root / B, stack((3, 16, 16)), "ZYX", **NO_Z)
    mode = RunMode("restart", workers=1, keep_z_stacks=True)
    assert run_described(root, AxisMapping("ZYX", "ZYX"), output_folder=out, mode=mode).written
    codes = {i["code"] for i in read_manifest(out / "run_manifest.json").checks}
    page = (out / "report.html").read_text(encoding="utf-8")
    told = text(page)
    assert "Give the Z step: 1 of 2 Z-stacks has none" in told, codes
    assert "Before you analyse: 3 things to look at" in told  # and the channel's name, the control


def test_the_repeat_map_says_the_stacks_it_leaves_out(tmp_path):
    images = {A: stack((3, 64, 64))}
    for repeat in (1, 2):
        images[f"ctrl/rep{repeat}/p.ome.tif"] = repeat * 10 + stack((1, 64, 64), repeat)
    _, page = page_of(tmp_path, images)
    start = page.index('id="repeat-map"')
    assert "1 Z-stack not included" in text(page[start : page.index("</section>", start)])


def test_every_channel_of_a_stack_is_counted(tmp_path):
    _, page = page_of(tmp_path, {A: stack((2, 3, 16, 16))}, "CZYX")
    assert "slices read, all channels: 6" in section(page, "stacks")
    assert f"{A} 16 × 16 0.1 µm 3 0.7 micrometer image file 1 2 6 4 shown" in section(
        page, "stacks"
    )


def test_planes_and_stacks_in_one_run_are_told_apart(tmp_path):
    images = {A: stack((3, 16, 16)), "ctrl/rep2/c.ome.tif": stack((1, 16, 16))}
    _, page = page_of(tmp_path, images)
    told = text(page)
    assert "This run holds both Z-stacks and plane images" in told
    assert "plane images: 1" in section(page, "stacks")
    for key in ("repeats", "images", "qc", "identity"):
        assert "Plane images only; 1 Z-stack not included." in section(page, key)
        assert "No warnings" not in section(page, key)
    left_out = "1 Z-stack not included"
    assert left_out in section(page, "conditions")
    assert "Which plane images are unlike the others?" in told
    start = page.index('id="image-map"')
    assert left_out in text(page[start : page.index("</section>", start)])
    fields = page[page.index('id="fields"') : page.index('id="details"')]
    assert fields.count(IMAGE) == 1 and "c.ome.tif" in fields  # the stack has its own pictures


def test_a_time_lapse_of_stacks_counts_every_plane(tmp_path):
    _, page = page_of(tmp_path, {A: stack((2, 3, 16, 16))}, "TZYX")
    assert f"{A} 16 × 16 0.1 µm 3 0.7 micrometer image file 2 1 6 2 shown" in section(
        page, "stacks"
    )
    assert "at its first time point" in text(page)


def test_the_next_tool_that_was_checked_is_named(tmp_path):
    bundle = write_bundle(tmp_path / "tool", manifest_text(volume_support='"volumes"'))
    asked = ConsumerRequest("toolx", False, (("toolx", bundle),))
    out, page = page_of(tmp_path, {A: stack((3, 16, 16))}, consumer=asked)
    record = read_manifest(out / "run_manifest.json").consumer_check
    told = section(page, "stacks")
    assert f"Checked for {record['display_name']} before any pixel was read" in told


# The pictures' own rules ---------------------------------------------------------------------


def entry(path, condition="ctrl"):
    return SimpleNamespace(
        relative_path=path,
        image_kind="volume",
        labels=(condition, "r", "s"),
        channel_ids=("DNA",),
        pixel_sizes=(),
        t_count=1,
    )


def volume(size=8, *, reason=None, chunks=None, choice=None):
    png = png_bytes(np.random.default_rng(size).integers(0, 255, (size, size)).astype(np.uint8))
    made = [
        SimpleNamespace(kind=kind, channel=0, label=f"{kind} label", png=png, limits=(3.0, 50730.0))
        for kind in ("plane", "maximum")
    ]
    return SimpleNamespace(
        evidence={"chunks": chunks, "choice": choice},
        pictures=() if reason else tuple(made),
        pictures_left_out=reason,
    )


def inputs_of(files, masks=None):
    manifest = SimpleNamespace(files=tuple(files), masks=masks)
    return PageInputs(manifest, "a" * 64, None, None, Findings(RUN), roots=("/data/exp",))


def test_a_picture_too_large_to_make_is_replaced_by_the_reason():
    files = [entry("a.tif"), entry("b.tif")]
    found = {"a.tif": volume(reason="Too large for /data/exp"), "b.tif": volume()}
    made = pictures.run_pictures(inputs_of(files), found, (10_000, 10_000))
    assert made.stacks.left_out == {"a.tif": "Too large for <exp>"}
    assert [p.path for p in made.stacks.pictures] == ["b.tif", "b.tif"]


def test_one_stack_of_each_condition_gets_its_pictures_first():
    files = [entry("a.tif"), entry("b.tif"), entry("c.tif", "drug")]
    found = {f.relative_path: volume(16) for f in files}
    room = 4 * len(found["a.tif"].pictures[0].png)
    made = pictures.run_pictures(inputs_of(files), found, (10_000, room))
    assert {p.path for p in made.stacks.pictures} == {"a.tif", "c.tif"}
    assert made.stacks.left_out == {"b.tif": pictures.LEFT_OUT}


def test_a_picture_over_its_size_is_shown_smaller_and_says_so():
    noise = np.random.default_rng(0).integers(0, 255, (300, 200, 3)).astype(np.uint8)
    png = png_bytes(noise)
    assert pictures.fitted(png, len(png)) == (png, "")
    small, note = pictures.fitted(png, 20_000)
    height, width, _ = png_pixels(small).shape
    assert len(small) <= 20_000 and f"{width} × {height} pixels" in note


def noisy(channels, side=512):
    """Return a Z-stack whose pictures cannot be compressed: a plane and a maximum per channel."""
    png = png_bytes(np.random.default_rng(side).integers(0, 255, (side, side)).astype(np.uint8))
    made = [
        SimpleNamespace(kind=kind, channel=c, label=f"{kind} {c}", png=png, limits=None)
        for c in range(channels)
        for kind in ("plane", "maximum")
    ]
    return SimpleNamespace(evidence={}, pictures=tuple(made), pictures_left_out=None)


@pytest.mark.parametrize(
    ("conditions", "stacks", "channels", "least"), [(4, 3, 3, 12), (4, 3, 4, 12), (2, 40, 1, 60)]
)
def test_more_stacks_get_smaller_pictures(conditions, stacks, channels, least):
    files = []
    for i in range(conditions * stacks):
        made = entry(f"{i:03}.tif", f"c{i % conditions}")
        made.channel_ids = tuple("ABCD"[:channels])
        files.append(made)
    volume, names = noisy(channels), [f.relative_path for f in files]
    limits = (MAX_PNG, MAX_TOTAL_PNG)
    found = pictures.run_pictures(inputs_of(files), dict.fromkeys(names, volume), limits)
    shown = {p.path for p in found.stacks.pictures}
    assert len(shown) >= min(least, len(files))
    assert {f.labels[0] for f in files if f.relative_path in shown} == {
        f"c{i}" for i in range(conditions)
    }
    assert sum(len(p.png) for p in found.pictures.values()) <= MAX_TOTAL_PNG


def test_a_picture_is_never_made_smaller_than_it_can_show_something():
    """With many Z-stacks some go without; the others keep :data:`.LEAST_PNG` bytes each."""
    files = [entry(f"{i:03}.tif") for i in range(100)]
    found, room = dict.fromkeys([f.relative_path for f in files], noisy(1)), 1_000_000
    assert room // 200 < pictures.LEAST_FIRST_PNG  # an equal share would show nothing
    made = pictures.run_pictures(inputs_of(files), found, (MAX_PNG, room))
    sizes = [len(p.png) for p in made.pictures.values()]
    assert made.stacks.left_out and sum(sizes) <= room
    assert pictures.LEAST_FIRST_PNG < min(sizes) and max(sizes) <= pictures.LEAST_PNG


def test_every_condition_has_a_stack_when_there_are_many():
    files = [entry(f"{i:03}.tif", f"c{i // 2}") for i in range(200)]
    found = {f.relative_path: noisy(1, 256) for f in files}
    made = pictures.run_pictures(inputs_of(files), found, (MAX_PNG, MAX_TOTAL_PNG))
    assert {p.path for p in made.stacks.pictures} >= {f"{i:03}.tif" for i in range(0, 200, 2)}


def test_stored_parts_of_an_ome_zarr_image_are_told():
    chunks = {"expected": 8, "present": 6, "fill_value": 0}
    made = pictures.run_pictures(
        inputs_of([entry("a.zarr")]), {"a.zarr": volume(chunks=chunks)}, (10_000, 10_000)
    )
    assert made.stacks.parts == {"a.zarr": "6 of 8; the 2 others read as 0"}


def test_a_picture_with_a_refused_mask_is_not_kept_and_a_foreign_page_is_not_used():
    recorded = {"files": [{"image": "a.tif", "type": "Nuclei", "path": "Nuclei/a.tif"}]}
    choice = {"reason": "middle", "mask_ids": ["Nuclei"]}
    asked = inputs_of([entry("a.tif")], recorded)
    made = pictures.run_pictures(asked, {"a.tif": volume(choice=choice)}, (10_000, 10_000))
    data = report_page_volumes.json_island(pictures.picture_data(made.stacks, made.pictures))
    page = f'<meta name="{pictures.MANIFEST_META}" content="{"a" * 64}">'
    page += f'<script type="application/json" id="{pictures.ISLAND}">{data}</script>'
    page += "".join(picture_html(p, "x") for p in made.pictures.values())
    kept = pictures.kept_pictures(asked, page)
    assert kept.stacks == made.stacks
    assert page.count("grey range 3 to 50,730") == 2
    assert [(p.low, p.high) for p in kept.pictures.values()] == [(3.0, 50730.0)] * 2
    older = re.sub(r', ?"limits": ?\[[^]]*\]', "", page)  # a page of v0.11.3 lists no range
    assert older != page
    shown = pictures.kept_pictures(asked, older)
    assert [(p.png is None, p.low) for p in shown.pictures.values()] == [(False, None)] * 2
    assert [p.png for p in kept.pictures.values()] == [p.png for p in made.pictures.values()]
    state = MaskFileState("nuclei", "Nuclei/a.tif", "a.tif", "refused")
    refused = pictures.kept_pictures(replace(asked, masks=MaskPage(files=(state,))), page)
    plane, maximum = refused.pictures.values()
    assert plane.png is None and plane.reason == pictures.MASK_CHANGED and maximum.png
    state = replace(state, state="valid", changed=True)  # another file since the run
    changed = pictures.kept_pictures(replace(asked, masks=MaskPage(files=(state,))), page)
    plane, maximum = changed.pictures.values()
    assert plane.png is None and plane.reason == pictures.MASK_CHANGED and maximum.png
    other = pictures.kept_pictures(replace(asked, manifest_sha256="b" * 64), page)
    assert other.stacks.note == pictures.GONE and not other.pictures


def test_a_section_without_a_warning_is_not_green_when_stacks_are_left_out():
    plane = entry("p.tif")
    plane.image_kind = "plane"
    green = Section("qc", "Image QC", ("ok",), "No warnings", "", "", "")
    (told,) = report_page_volumes.without_statistics(inputs_of([entry("a.tif"), plane]), [green])
    assert told.chips == ("partial",)


def test_a_z_step_you_stated_is_told_from_the_files_own():
    stack = entry("a.tif")
    stack.pixel_sizes = (RecordedSize("Z", 0.5, "micrometer", STATED),)
    assert report_page_volumes._z_step(stack) == ("0.5 micrometer", "stated by you")


def test_pixels_of_a_written_png_are_read_back_and_another_png_is_refused():
    for shape in ((5, 7), (5, 7, 3)):
        pixels = np.random.default_rng(1).integers(0, 255, shape).astype(np.uint8)
        assert (png_pixels(png_bytes(pixels)) == pixels).all()
    with pytest.raises(ValueError, match="not a PNG of this package"):
        png_pixels(b"\x89PNG\r\n\x1a\nother")


def test_a_run_of_planes_has_nothing_about_stacks(tmp_path, monkeypatch):
    root, out = tmp_path / "exp", tmp_path / "out"
    for i in range(2):
        write_ome(root / f"ctrl/rep1/{i}.ome.tif", stack((16, 16), i), "YX", **SQUARE)
    kept = []
    real = report_step.render_report
    monkeypatch.setattr(report_step, "render_report", lambda *a: kept.append(a) or real(*a))
    assert run_described(root, AxisMapping("YX", "YX"), output_folder=out).written
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "stack-picture-data" not in page and 'id="stacks"' not in page
    assert "Z-stack" not in text(page)
    ((inputs, _),) = kept
    assert inputs.stacks == type(inputs.stacks)()


def test_every_number_of_objects_in_a_z_stack_says_it_is_counted_by_plane(tmp_path):
    """One nucleus through 3 planes is 3 in the mask step's numbers: said wherever they are."""
    labels, regions = np.zeros((5, 32, 32), np.uint16), np.zeros((5, 32, 32), np.uint16)
    labels[1:4, 4:9, 4:9] = 1
    regions[:, 14:30, 14:30] = 1
    root = tmp_path / "exp"
    write_ome(root / A, stack((5, 32, 32)), "ZYX", **SQUARE)
    for name, mask in (("Nuclei", labels), ("Regions", regions)):
        write_ome(tmp_path / "masks" / name / A, mask, "ZYX")
    out = tmp_path / "out"
    result = run_described(
        root,
        AxisMapping("ZYX", "ZYX"),
        output_folder=out,
        masks_folder=tmp_path / "masks",
        mode=RunMode("restart", workers=1, keep_z_stacks=True),
    )
    assert result.written, result.issues
    report = describe_masks(prepare_mask_step(root, out)).report
    assert report.types["Nuclei"].objects == 3
    (line,) = [i for i in mask_report_summary(report).splitlines() if i.startswith("  Nuclei:")]
    assert (
        "1 different label in the whole Z-stacks; 3 positive labels" in line and PER_PLANE in line
    )
    kinds = mask_type_rows(report)
    assert kinds[0][3:5] == ["Objects", "Counted once per slice"]
    assert [r[3:5] for r in kinds[1:]] == [["1", "3"], ["1", "5"]]
    page = (out / "report.html").read_text(encoding="utf-8")
    shown = section(page, "masks")
    assert "Z-stacks (Nuclei, Regions): Objects is the number of different labels" in shown
    assert PER_PLANE in shown and "Nuclei: 1 objects" not in shown
    top = text(page[page.index('id="experiment"') : page.index('id="todo"')])
    assert "Nuclei per image" in top and "number of different labels in the whole Z-stack" in top


def test_masks_of_planes_do_not_mention_z_stacks(tmp_path):
    clean = make_clean_run(tmp_path, mask_types=("Cells",))
    assert PER_PLANE not in (clean.output / "report.html").read_text(encoding="utf-8")


STEP_LINE = "Z step in pixels, as you stated; depths cannot be compared in micrometres."
ASK_STEP = "Give the Z step"
PIXELS_LINE = "measured in pixels, as you stated; lengths cannot be compared in micrometres."


@pytest.mark.parametrize(
    ("statements", "said", "asked"),
    [
        ([(".", "XYZ")], f"2 of 2 images are {PIXELS_LINE}", False),
        ([(".", "Z")], f"2 of 2 Z-stacks have their {STEP_LINE}", False),
        ([(A, "Z")], f"1 of 2 Z-stacks has its {STEP_LINE}", True),
    ],
    ids=["all in pixels", "Z only in pixels", "one in pixels, one unknown"],
)
def test_a_z_step_stated_in_pixels_is_one_line(tmp_path, statements, said, asked):
    images = {A: stack((5, 32, 32)), B: stack((5, 32, 32), 1)}
    _, before = page_of(tmp_path, images, sizes=NO_Z)
    assert ASK_STEP in before
    page = stated(tmp_path, statements)
    assert page.count(said) == 2  # at the top and in The data
    assert (ASK_STEP in page) is asked
    told = section(page, "stacks")
    assert f"{A} 32 × 32" in told and "in pixels stated by you" in told
    assert ("A Z step that is not known" in told) is asked
    if not asked:
        assert "The Z step is not known" not in text(page)
        assert "pixel size is not known" not in text(page)


def stated(tmp_path, statements):
    """State axes in pixels with ``calibrate``, run again and return the new page."""
    root, out = str(tmp_path / "exp"), str(tmp_path / "out")
    for target, axes in statements:
        assert main(["calibrate", root, "--output", out, "--pixels", target, axes]) == 0
    assert main(["run", root, "--output", out]) == 0
    return (tmp_path / "out" / "report.html").read_text(encoding="utf-8")


def test_z_steps_in_pixels_beside_micrometres_keep_the_warning_card(tmp_path):
    images = {A: stack((5, 32, 32)), B: stack((5, 32, 32), 1)}
    out, _ = page_of(tmp_path, images)
    page = stated(tmp_path, [(A, "Z")])
    assert f"1 of 2 Z-stacks has its {STEP_LINE}" in page
    assert ASK_STEP not in page
    found = RunInputs.open(out, tmp_path / "exp").report_findings().findings
    codes = {f.code for f in found}
    assert "missing_pixel_size" in codes and "W_AXIS_UNCALIBRATED" not in codes
