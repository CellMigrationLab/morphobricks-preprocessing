"""The pictures of the report page (design html-report.md sections 3b and 7).

What these tests hold: outlines lie on the pixels they belong to; a mask has one colour on the
whole page; every limit holds; and no picture is shown of an image or a mask that is not the one
the run recorded.
"""

from __future__ import annotations

import os
from dataclasses import replace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing import testing
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.content_memo import REUSE, ContentMemo
from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.image_checks_model import Flag
from morphobricks_preprocessing.inspection_display import box_grid, read_shown
from morphobricks_preprocessing.planes import PlaneMemoryError
from morphobricks_preprocessing.preview_render import outline
from morphobricks_preprocessing.report_page_gallery import Shown, picture_html
from morphobricks_preprocessing.report_page_mask_shots import mask_shots
from morphobricks_preprocessing.report_page_model import (
    CHECKED,
    NO_LONGER,
    REFUSED,
    DrawnMask,
    MaskFileState,
    MaskPage,
    Picture,
    Shot,
)
from morphobricks_preprocessing.report_page_pair import MORE, pair_figure, pair_shots
from morphobricks_preprocessing.report_page_sections import HOME
from morphobricks_preprocessing.report_page_shots import (
    FIELDS,
    field_shots,
    plan,
)
from morphobricks_preprocessing.report_page_source import mask_page, recorded_page_inputs
from morphobricks_preprocessing.run import mask_step
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.validation import error
from morphobricks_preprocessing.windows import WindowLayoutError
from report_page_fixtures import SPREAD, card, intensity, render_page, section_of, with_findings


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("actions")
    return make_clean_run(folder, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))


@pytest.fixture(scope="module")
def inputs(run):
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    return replace(found, description=None)  # repeats are then shown by their folder


def shots_of(run, inputs):
    """Return the planned shots and the masks with their fingerprints bound."""
    return plan(inputs), prepare_mask_step(run.experiment, run.output).masks


def test_each_condition_is_shown_with_its_mask_outlines(run, inputs):
    shots, masks = shots_of(run, inputs)
    fields = [s for s in shots if s.masks]
    conditions = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    assert {conditions[s.path] for s in fields} == set(conditions.values())
    shown = pictures.read_pictures(inputs, shots, run.experiment, masks)
    for shot in fields:
        found = shown[shot.key]
        assert found.png is not None, found.reason
        plain = pictures.read_pictures(inputs, [replace(shot, masks=())], run.experiment, masks)[
            shot.key
        ]
        assert found.png != plain.png
    page = render_page(replace(inputs, pictures=shown), ())
    assert "Do the masks belong to these images?" in page and "; yellow lines." in page


def test_the_run_writes_the_pictures_into_its_page(run):
    page = (run.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert page.count('<img src="data:image/png;base64,') >= 2
    assert "Not shown" not in page


def test_a_region_is_tinted_outside_and_objects_are_outlined():
    plane = np.full((8, 8), 100, np.uint16)
    plane[0, 0], plane[7, 7] = 0, 200
    labels = np.zeros((8, 8), np.uint16)
    labels[2:6, 2:6] = 1
    region = Shot("k", "a", ("c",), masks=(DrawnMask("Tissue", "m", True),))
    objects = replace(region, masks=(DrawnMask("Cells", "m", False),))
    seen = {}
    for shot in (region, objects):
        calls = []
        real, pictures.png_bytes = pictures.png_bytes, lambda p, keep=calls: keep.append(p) or b""
        try:
            box, grid = (0, 8, 0, 8), box_grid((0, 8, 0, 8), 8)
            channels = read_shown(lambda _: plane[None], box, grid, 8)
            pictures._picture(shot, pictures._Read(channels, [labels], "", ""), (0.0, 200.0))
        finally:
            pictures.png_bytes = real
        seen[shot.masks[0].mask_id] = calls[0]
    grey = seen["Tissue"][2:6, 2:6]
    assert (grey[..., 0] == grey[..., 2]).all()  # inside: untouched grey
    assert (seen["Tissue"][0:2, :, 2] > seen["Tissue"][0:2, :, 0]).all()  # outside: blue
    assert tuple(seen["Cells"][2, 2]) == pictures.OUTLINES[0]


def drawn_by(monkeypatch):
    """Keep the pixels of each picture made."""
    seen, real = [], pictures.png_bytes
    monkeypatch.setattr(pictures, "png_bytes", lambda p: seen.append(p) or real(p))
    return seen


@pytest.mark.parametrize("axes", ["YX", "TYX"])
def test_outlines_lie_exactly_on_the_plane_and_crop_shown(tmp_path, monkeypatch, axes):
    shape = (700, 900) if axes == "YX" else (5, 700, 900)
    labels = np.zeros(shape, np.uint16)
    for t, plane in enumerate(labels.reshape(-1, 700, 900)):  # another place in every plane
        plane[200 + 20 * t : 260 + 20 * t, 300 + 10 * t : 420 + 10 * t] = 1
        plane[430:437, 500:590] = 2

    def write(path, *_):
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, labels, photometric="minisblack", metadata={"axes": axes})

    monkeypatch.setattr(testing, "write_mask", write)
    wide = make_clean_run(tmp_path, axes=axes, shape=shape, mask_types=("Cells",))
    inputs = recorded_page_inputs(wide.output, wide.experiment, ((), (None, "")))
    shots, masks = shots_of(wide, inputs)
    shot = next(s for s in shots if s.masks)
    seen = drawn_by(monkeypatch)
    shown = pictures.read_pictures(inputs, [shot], wide.experiment, masks)[shot.key]
    assert shown.png is not None, shown.reason
    plane = labels.reshape(-1, 700, 900)[0]  # a time series is shown at its first time
    middle = plane[175:525, 275:625]  # half of the short side, around the middle
    yellow = (seen[0] == pictures.OUTLINES[0]).all(axis=2)
    assert yellow.any() and np.array_equal(yellow, outline(middle))


def shown_masks(found, named=frozenset()):
    """Return ``(mask, condition, colour)`` of the masks' pictures, in the order chosen."""
    return [(m.mask_id, m.condition, m.shot.masks[0].colour) for m in mask_shots(found, set(named))]


def test_a_mask_keeps_its_colour_in_every_condition(inputs):
    first, second = sorted({f.labels[0] for f in inputs.manifest.files})
    images = {f.labels[0]: f.relative_path for f in inputs.manifest.files}
    page = MaskPage(
        declared=(("Cells", "Cells", "instances"), ("Nuclei", "Nuclei", "instances")),
        files=(
            MaskFileState("Cells", "c.tif", images[first], CHECKED),
            MaskFileState("Nuclei", "n1.tif", images[first], CHECKED),
            MaskFileState("Nuclei", "n2.tif", images[second], CHECKED),
        ),
    )
    found = replace(inputs, masks=page)
    assert set(shown_masks(found)) == {
        ("Cells", first, 0),
        ("Nuclei", first, 1),
        ("Nuclei", second, 1),
    }
    shown = {m.shot.key: Picture(m.shot, png=b"x") for m in mask_shots(found, set())}
    body = section_of(replace(found, pictures=shown), "masks")
    assert "yellow lines" in body.split('<h4 class="panel-name">Nuclei</h4>')[0]
    assert "light blue lines" in body.split('<h4 class="panel-name">Nuclei</h4>')[1]
    only = replace(page, files=page.files[:1])
    found = replace(inputs, masks=only, pictures=shown)
    assert shown_masks(found) == [("Cells", first, 0)]
    assert f"No picture of {second}: none of the masks" in section_of(found, "masks")


def test_the_example_avoids_named_images_and_images_without_a_mask(inputs):
    condition = min(f.labels[0] for f in inputs.manifest.files)
    paths = sorted(f.relative_path for f in inputs.manifest.files if f.labels[0] == condition)

    def first(found, named=()):
        shots = mask_shots(found, set(named))
        return next(m.shot.path for m in shots if m.condition == condition)

    assert first(inputs) == paths[0]
    assert first(inputs, {paths[0]}) == paths[1]
    files = tuple(f for f in inputs.masks.files if f.image != paths[0])
    fewer = replace(inputs, masks=replace(inputs.masks, files=files))
    assert first(fewer, {paths[1]}) == paths[1]
    assert dict(field_shots(inputs, {paths[0]}))[condition].path == paths[1]


def test_a_replaced_mask_is_named_and_never_drawn(tmp_path, monkeypatch):
    # The step stops before the page for such a mask; the page alone is tested here.
    monkeypatch.setattr(mask_step, "recorded_mask_issues", lambda *args: ())
    monkeypatch.setattr(mask_step, "refuse_other_contents", lambda *args: None)
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))
    masks = sorted(clean.masks.rglob("*.tif"))
    other = np.zeros((64, 64), np.uint16)
    other[40:60, 3:20] = 7
    tifffile.imwrite(masks[0], other)
    describe_masks(prepare_mask_step(clean.experiment, clean.output))
    page = (clean.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert "1 mask file no longer as recorded" in page
    assert "run preprocessing again, then the mask step" in page
    name = masks[0].relative_to(clean.masks).as_posix()
    assert f"<li>{name}: the file changed, or is missing, since the run" in page
    body = page.split('<section class="card" id="masks">')[1].split("</section>")[0]
    drawn = body.partition('<div class="do">')[0]
    assert masks[0].name not in drawn and "data:image/png" in drawn  # another field is shown


def test_every_mask_refused_for_a_condition_is_said(inputs):
    files = tuple(
        replace(f, state=REFUSED, message="values 1 and 3") if f.image.startswith("ctrl") else f
        for f in inputs.masks.files
    )
    found = replace(inputs, masks=replace(inputs.masks, files=files))
    assert "ctrl" not in {condition for _, condition, _ in shown_masks(found)}
    shown = card(found, "2 mask files refused")
    assert "mask_refused" in HOME["mask_refused"].serious and "values 1 and 3" in shown.body
    changed = tuple(
        replace(f, state=NO_LONGER, message="m", changed=True) for f in inputs.masks.files
    )
    found = replace(inputs, masks=replace(inputs.masks, files=changed))
    assert card(found, "4 mask files no longer as recorded")
    assert mask_shots(found, set()) == []


def test_a_mask_taken_by_a_new_run_only_needs_the_mask_step(tmp_path):
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))
    replaced = sorted((clean.masks / "Cells" / "ctrl").rglob("*.tif"))
    for path in replaced:
        other = np.zeros((64, 64), np.uint16)
        other[20:40, 20:40] = 7
        tifffile.imwrite(path, other, photometric="minisblack", metadata={"axes": "YX"})
    places = ["--output", str(clean.output), "--masks", str(clean.masks)]
    assert main(["run", str(clean.experiment), *places, "--axes", "CYX"]) == 0
    page = (clean.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert "2 mask files to check again" in page and "no longer as recorded" not in page
    assert "Run the mask step again: the files are the ones this run recorded." in page
    assert "No picture of" not in page  # they are this run's masks, so they are shown
    describe_masks(prepare_mask_step(clean.experiment, clean.output))
    page = (clean.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert "to check again" not in page


def test_a_refused_mask_that_also_changed_is_refused_and_not_called_changed(tmp_path):
    """One state per file: the refusal's own words, never "the file changed" beside it."""
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))
    inputs = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")))
    mask = min(clean.masks.rglob("*.tif"))
    path = mask.relative_to(clean.masks).as_posix()
    os.utime(mask, ns=(1, 1))  # checked on record, and no longer the file the run recorded
    places = (inputs.manifest, inputs.description, clean.output)
    folder = {"masks_root": clean.masks}
    states = {f.path: f for f in mask_page(*places, **folder).files}
    assert (states[path].state, states[path].changed) == (NO_LONGER, True)
    refusal = error("mask_values", "values 1 and 3", [path])
    states = {f.path: f for f in mask_page(*places, refusals=[refusal], **folder).files}
    found = states.pop(path)
    assert (found.state, found.message, found.changed) == (REFUSED, "values 1 and 3", False)
    assert {(f.state, f.changed) for f in states.values()} == {(CHECKED, False)}


def test_a_deleted_mask_is_named_after_the_mask_step_too(tmp_path, monkeypatch):
    # The step stops before the page for such a mask; the page alone is tested here.
    monkeypatch.setattr(mask_step, "recorded_mask_issues", lambda *args: ())
    monkeypatch.setattr(mask_step, "refuse_other_contents", lambda *args: None)
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))
    gone = min((clean.masks / "Cells" / "ctrl").rglob("*.tif"))
    gone.unlink()
    describe_masks(prepare_mask_step(clean.experiment, clean.output))
    page = (clean.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert "1 mask file no longer as recorded" in page and "or is missing, since" in page
    body = page.split('<section class="card" id="masks">')[1].split("</section>")[0]
    assert "Not shown" not in body and "No picture of" not in body  # the other image is drawn


def test_a_condition_with_only_the_third_mask_is_shown_with_it(inputs):
    images = {f.labels[0]: f.relative_path for f in inputs.manifest.files}
    page = MaskPage(
        declared=tuple((m, m, "instances") for m in ("Cells", "Nuclei", "Vesicles")),
        files=(
            MaskFileState("Cells", "c.tif", images["ctrl"], CHECKED),
            MaskFileState("Nuclei", "n.tif", images["ctrl"], CHECKED),
            MaskFileState("Vesicles", "v.tif", images["drug"], CHECKED),
        ),
    )
    found = replace(inputs, masks=page)
    shown = {m.shot.key: Picture(m.shot, png=b"x") for m in mask_shots(found, set())}
    body = section_of(replace(found, pictures=shown), "masks")
    assert '<h4 class="panel-name">Vesicles</h4>' in body and "No picture of" not in body


def test_what_is_kept_of_a_shot_is_only_its_picture_s_pixels(run, inputs):
    shots, masks = shots_of(run, inputs)
    shot = next(s for s in shots if s.masks)
    found = pictures._Reader(inputs, run.experiment, masks, False).read(shot)
    kept = [*(c.reduced.values for c in found.channels), *found.labels]
    whole = [k if k.base is None else k.base for k in kept]  # what stays in memory for each
    assert len(kept) == 2 and all(w.size == k.size for w, k in zip(whole, kept, strict=True))


def test_the_pictures_of_a_group_share_their_grey_range(run, inputs):
    paths = sorted(f.relative_path for f in inputs.manifest.files)[:2]
    channel = inputs.manifest.files[0].channel_ids[:1]
    alone = [Shot(f"a{i}", p, channel) for i, p in enumerate(paths)]
    both = [replace(s, group="g") for s in alone]
    one = pictures.read_pictures(inputs, alone, run.experiment, None)
    two = pictures.read_pictures(inputs, both, run.experiment, None)
    ends = {(p.low, p.high) for p in two.values()}
    assert ends == {(min(p.low for p in one.values()), max(p.high for p in one.values()))}
    led = pictures.read_pictures(
        inputs, [both[0], replace(both[1], lead=True)], run.experiment, None
    )
    assert {(p.low, p.high) for p in led.values()} == {(one["a1"].low, one["a1"].high)}


def test_the_images_a_check_names_share_the_range_of_the_typical_one_of_their_channel(inputs):
    one, two = "DNA", "ACTIN"
    flags = [Flag((f"{i}.tif",), c, typical="a.tif") for i, c in enumerate((one, two, one, two))]
    planned = pair_shots(inputs, "k", flags)
    assert [s.key for s in planned] == ["k-0", "k-typical", "k-1", "k-typical-ACTIN", "k-2", "k-3"]
    assert [s.key for s in planned if s.lead] == ["k-typical", "k-typical-ACTIN"]
    assert {(s.group, s.channels) for s in planned} == {("k-DNA", (one,)), ("k-ACTIN", (two,))}
    made = {s.key: Picture(s, png=b"x", low=1.0, high=9.0) for s in planned}
    said = [(flag, f"{flag.channel}: score") for flag in flags]
    figure, legend = pair_figure(replace(inputs, pictures=made), "k", said)
    assert figure.count("<strong>A typical one") == 2 and "A typical one in ACTIN" in figure
    assert "share the display range of the typical one" in legend


def test_a_picture_over_its_size_takes_the_next_whole_reduction(run, inputs, monkeypatch):
    path, channel = inputs.manifest.files[0].relative_path, inputs.manifest.files[0].channel_ids[:1]
    shots, masks = shots_of(run, inputs)
    shot = next(s for s in shots if s.masks)
    shot = replace(shot, key="a", path=path, channels=channel, side=16)  # a reduction by 2 or 4
    seen = drawn_by(monkeypatch)
    whole = pictures.read_pictures(inputs, [shot], run.experiment, masks)["a"]
    side = seen[0].shape[0]
    monkeypatch.setattr(pictures, "MAX_PNG", len(whole.png) - 1)
    less = pictures.read_pictures(inputs, [shot], run.experiment, masks)["a"]
    factor = -(-64 // side) if not shot.centre else None
    height, width = seen[-1].shape[:2]
    assert side / 2 < height < side  # the next whole reduction, not half the side
    assert less.note.startswith(f"shown smaller, at {width} × {height} pixels")
    assert factor is None or height == -(-64 // (factor + 1))
    monkeypatch.setattr(pictures, "MAX_PNG", 10)
    none = pictures.read_pictures(inputs, [shot], run.experiment, masks)["a"]
    assert none.png is None and none.reason == "its picture is over the size limit"


def test_the_pictures_past_the_total_are_left_out_and_say_so(run, inputs, monkeypatch):
    entry = inputs.manifest.files[0]
    shot = Shot("a", entry.relative_path, entry.channel_ids[:1])
    whole = pictures.read_pictures(inputs, [shot], run.experiment, None)["a"]
    monkeypatch.setattr(pictures, "MAX_TOTAL_PNG", len(whole.png))
    many = [replace(shot, key=k) for k in "ab"]
    made = pictures.read_pictures(inputs, many, run.experiment, None)
    assert made["a"].png and made["b"].png is None and made["b"].reason == pictures.LEFT_OUT


def test_a_picture_is_read_again_only_with_room_and_is_told_and_hashed_once(
    run, inputs, monkeypatch
):
    entry = inputs.manifest.files[0]
    many = [Shot(k, entry.relative_path, entry.channel_ids[:1]) for k in "abcd"]
    whole = pictures.read_pictures(inputs, many[:1], run.experiment, None)["a"]
    monkeypatch.setattr(pictures, "MAX_PNG", len(whole.png) - 1)
    small = pictures.read_pictures(inputs, many[:1], run.experiment, None)["a"]
    monkeypatch.setattr(pictures, "MAX_TOTAL_PNG", 2 * len(small.png))
    memos, told = [], []
    monkeypatch.setattr(pictures, "ContentMemo", lambda: memos.append(ContentMemo()) or memos[-1])
    made = pictures.read_pictures(
        inputs, many, run.experiment, None, verify=True, progress=lambda *c: told.append(c)
    )
    assert [made[k].png for k in "abcd"] == [small.png, small.png, None, None]
    assert made["c"].reason == made["d"].reason == pictures.LEFT_OUT
    path = entry.relative_path  # four reads, then two again: none for what has no room
    assert told == [(i, 4, path) for i in (0, 1, 2, 3, 3, 3)] + [(4, 4, "")]
    assert len(memos) == 1 and memos[0].hashed + memos[0].reused == 12
    assert memos[0].hashed == (1 if REUSE else 12)


def test_each_picture_is_told_before_it_is_read(run, inputs):
    shots, masks = shots_of(run, inputs)
    told = []
    pictures.read_pictures(
        inputs, shots, run.experiment, masks, progress=lambda *call: told.append(call)
    )
    count = len(shots)
    assert told == [(i, count, s.path) for i, s in enumerate(shots)] + [(count, count, "")]
    pictures.read_pictures(inputs, [], run.experiment, masks, progress=lambda *c: told.append(c))
    assert len(told) == count + 1


def test_a_mask_other_than_the_manifest_s_is_not_drawn(run, inputs):
    """Even when the file is unchanged since its header was read."""
    shots, bound = shots_of(run, inputs)
    shot = next(s for s in shots if s.masks)
    files = [{**f, "size": f["size"] + 1} for f in inputs.manifest.masks["files"]]
    manifest = replace(inputs.manifest, masks={**inputs.manifest.masks, "files": files})
    other = replace(inputs, manifest=manifest)
    shown = pictures.read_pictures(other, [shot], run.experiment, bound)[shot.key]
    assert shown.png is None and "its mask is not the one the run recorded" in shown.reason


@pytest.mark.parametrize("which", ["image", "mask"])
def test_a_change_while_reading_gives_no_picture(run, inputs, monkeypatch, which):
    shots, masks = shots_of(run, inputs)
    shot = next(s for s in shots if s.masks)
    path = run.experiment / shot.path if which == "image" else run.masks / shot.masks[0].path
    name = "read_window" if which == "image" else "check_labels"
    real, before = getattr(pictures, name), path.stat()

    def then_changed(*args, **kwargs):
        found = real(*args, **kwargs)
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
        return found

    monkeypatch.setattr(pictures, name, then_changed)
    try:
        shown = pictures.read_pictures(inputs, [shot], run.experiment, masks)[shot.key]
    finally:
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert shown.png is None and "changed while it was read" in shown.reason


@pytest.mark.parametrize("which", ["image", "mask"])
def test_a_changed_image_or_mask_is_not_shown(run, inputs, which):
    shots, masks = shots_of(run, inputs)
    shot = next(s for s in shots if s.masks)
    path = run.experiment / shot.path if which == "image" else run.masks / shot.masks[0].path
    before = path.stat()
    try:
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
        shown = pictures.read_pictures(inputs, [shot], run.experiment, masks)[shot.key]
    finally:
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert shown.png is None and "changed since" in shown.reason
    page = render_page(replace(inputs, pictures={shot.key: shown}), ())
    assert f"Not shown: {shown.reason}." in page


def test_a_content_change_during_the_read_gives_no_picture(run, inputs, monkeypatch):
    shots, masks = shots_of(run, inputs)
    shot = shots[0]
    recorded = next(f for f in inputs.manifest.files if f.relative_path == shot.path)
    digests = iter([recorded.content_sha256, "0" * 64])
    monkeypatch.setattr(pictures, "current_content", lambda path, memo=None: next(digests))
    shown = pictures.read_pictures(inputs, [shot], run.experiment, masks, verify=True)[shot.key]
    assert shown.png is None and shown.reason == "its content changed while it was read"


def test_an_unreadable_image_is_said_without_its_absolute_path(run, inputs, monkeypatch):
    shots, masks = shots_of(run, inputs)

    def fail(path, *args, **kwargs):
        raise OSError(f"cannot read {path}")

    monkeypatch.setattr(pictures, "plane_layout", fail)
    roots = (str(run.experiment),)
    shown = pictures.read_pictures(inputs, shots[:1], run.experiment, masks, roots)[shots[0].key]
    assert shown.png is None and shown.reason.startswith("not readable: cannot read")
    assert str(run.experiment) not in shown.reason


def test_a_picture_that_cannot_be_drawn_is_said_without_an_absolute_path(run, inputs, monkeypatch):
    def fails(*_args, **_kwargs):
        raise ValueError(f"no room for {run.experiment}/x")

    monkeypatch.setattr(pictures, "png_bytes", fails)
    shots, masks = shots_of(run, inputs)
    shown = pictures.read_pictures(inputs, shots[:1], run.experiment, masks)
    (found,) = shown.values()
    assert found.png is None and found.reason.startswith("not drawn: no room for")
    assert str(run.experiment) not in found.reason


def test_pictures_stay_within_their_limits_and_use_the_recorded_memory_limit(
    run, inputs, monkeypatch
):
    shots, masks = shots_of(run, inputs)
    many = [replace(s, key=f"{s.key}-{i}") for i in range(60) for s in shots]
    seen = []
    real = pictures.read_window

    def spy(*args, **kwargs):
        seen.append(kwargs["memory_limit"])
        return real(*args, **kwargs)

    monkeypatch.setattr(pictures, "read_window", spy)
    shown = pictures.read_pictures(inputs, many, run.experiment, masks)
    made = [p for p in shown.values() if p.png is not None]
    assert sum(len(p.shot.channels) + len(p.shot.masks) for p in made) <= pictures.MAX_READS
    assert sum(len(p.png) for p in made) <= pictures.MAX_TOTAL_PNG
    assert all(p.reason == pictures.LEFT_OUT for p in shown.values() if p.png is None)
    assert list(shown) == [s.key for s in many]
    assert seen and set(seen) == {inputs.manifest.settings.memory_limit}


def test_the_plan_is_bounded(inputs):
    values = {f"c{i:02d}": {"day1": [*SPREAD, (100, 9000 + i)]} for i in range(30)}
    files = tuple(
        replace(inputs.manifest.files[0], relative_path=f"c{i:02d}/day1/00.tif",
                labels=(f"c{i:02d}", "day1", "single"))
        for i in range(30)
    )  # fmt: skip
    found = with_findings(inputs, intensity(values))
    found = replace(found, manifest=replace(inputs.manifest, files=files))
    found = replace(found, masks=MaskPage())
    shots = plan(found)
    assert sum(s.key.startswith("field") for s in shots) == FIELDS
    assert sum(s.key.startswith("unlike") for s in shots) == 1 + 1 + MORE  # worst, typical
    assert len({s.key for s in shots}) == len(shots)
    page = render_page(replace(found, pictures={s.key: Picture(s, reason="r") for s in shots}), ())
    assert page.count("images are unlike the others") >= 1


PLAIN = AxisMapping("YX", ("Y", "X"), ())


def channel_of(inputs, path, pixels, limit, mapping=PLAIN, channels=1):
    """Read ``path`` as the pictures do, under a memory limit; return the first channel."""
    reader = pictures._Reader(inputs, path.parent, None, False)
    reader.memory_limit = limit
    box = (0, pixels.shape[0], 0, pixels.shape[1])
    place = pictures._Place(list(range(channels)), None, None, box, box_grid(box, 512))
    return reader._channels(path, mapping, place, pixels.itemsize)


@pytest.mark.parametrize(
    "stored",
    [
        {},
        {"compression": "zlib", "rowsperstrip": 64},
        {"compression": "zlib", "tile": (256, 256)},
    ],
    ids=["plain", "strips", "tiles"],
)
def test_a_plane_read_in_bands_gives_every_pixel_once(tmp_path, inputs, monkeypatch, stored):
    pixels = np.random.default_rng(3).integers(0, 4000, (1300, 900)).astype(np.float32)
    pixels[700, 450] = np.nan
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, pixels, photometric="minisblack", **stored)
    expected = read_shown(lambda b: pixels[None, b[0] : b[1]], (0, 1300, 0, 900),
                          box_grid((0, 1300, 0, 900), 512), 1300)[0]  # fmt: skip
    readers, real = [], pictures.WindowReader
    monkeypatch.setattr(
        pictures, "WindowReader", lambda *a, **k: readers.append(real(*a, **k)) or readers[-1]
    )
    monkeypatch.setattr(pictures, "BAND_BYTES", 1_000_000)  # about 270 rows
    (found,) = channel_of(inputs, path, pixels, 16 * 2**20)
    assert np.array_equal(found.reduced.values, expected.reduced.values, equal_nan=True)
    assert found.nonfinite == 1 and found.extremes == expected.extremes
    assert len(readers) == bool(stored)  # plain rows are read from the file, never twice
    for reader in readers:
        pieces = 21 if "rowsperstrip" in stored else 6 * 4
        assert reader.stats().decodes == pieces


def test_pages_that_cannot_be_read_in_parts_are_read_whole_within_the_limit(
    tmp_path, inputs, monkeypatch
):
    pixels = np.random.default_rng(3).integers(0, 4000, (2, 600, 900)).astype(np.uint16)
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, pixels, photometric="minisblack", metadata={"axes": "CYX"}, ome=True)
    mapping = AxisMapping("CYX", ("C", "Y", "X"), ())
    asked = channel_of(inputs, path, pixels[0], 2**30, mapping, 2)

    def refuses(*_args, **_kwargs):
        raise WindowLayoutError("its pages cannot be read in parts")

    monkeypatch.setattr(pictures, "read_window", refuses)
    whole = channel_of(inputs, path, pixels[0], 2**30, mapping, 2)
    for one, other in zip(asked, whole, strict=True):
        assert np.array_equal(one.reduced.values, other.reduced.values)
    with pytest.raises(PlaneMemoryError):
        channel_of(inputs, path, pixels[0], 100_000, mapping, 2)


def test_bad_pixels_are_said_under_the_picture(run, inputs):
    plane = np.arange(64.0 * 64).reshape(64, 64)
    plane[5, 6] = np.inf
    box = (0, 64, 0, 64)
    channels = read_shown(lambda _: plane[None], box, box_grid(box, 64), 64)
    path = inputs.manifest.files[0].relative_path
    made = pictures._picture(Shot("a", path, ("c",)), pictures._Read(channels, [], ""), None)
    caption = picture_html(Shown(made, "ctrl"))
    assert "1 non-finite pixel (NaN or infinity): each magenta square" in caption


def test_compared_images_of_one_brightness_look_the_same_when_one_is_larger(inputs):
    """The same scene at twice the size, in a comparison: one range, the same greys."""
    small = np.kron(np.random.default_rng(1).integers(0, 999, (32, 32)), np.ones((16, 16)))
    large = np.kron(small, np.ones((2, 2)))
    found = [
        read_shown(
            lambda _, p=p: p[None],
            (0, len(p), 0, len(p)),
            box_grid((0, len(p), 0, len(p)), 512),
            len(p),
        )
        for p in (small, large)
    ]
    limits = pictures.shared_limits([c for f in found for c in f])
    shot = Shot("a", inputs.manifest.files[0].relative_path, ("c",), "g")
    made = [pictures._picture(shot, pictures._Read(f, [], "", ""), limits) for f in found]
    assert made[0].png == made[1].png
    assert (made[0].low, made[0].high) == (made[1].low, made[1].high) == limits
