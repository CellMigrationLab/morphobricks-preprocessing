"""One ``<mask ID>/inspection/`` for every image of ``tissue-mask``, written image by image.

Spec ADR 0015 I1 (``<output>/inspection/<image key>/``; owner decision of 15 December 2026) and
``inspection_append``: the folder is the one the shared writer gives for all its images at once;
images may come in any order and over several runs; a stopped or failed publication leaves the
other images' pictures as they were and is cleaned by the next call; pictures are added only to
a folder that is exactly what ``tissue-mask`` wrote, and nothing else is ever removed.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from morphobricks_preprocessing.links import LinkRefusedError

pytest.importorskip("skimage")

from he_tissue_tiles_tree import he_like  # noqa: E402
from he_tissue_tree import identities, rgb_run, tree  # noqa: E402
from morphobricks_preprocessing import RunInputs, inspection_append, mask_lineage  # noqa: E402
from morphobricks_preprocessing import he_tissue_inspection as pictures  # noqa: E402
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing.dataset_tissue import (  # noqa: E402
    RouteChoice,
    generate_tissue_masks,
)
from morphobricks_preprocessing.discovery import discover_experiment  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.inspection_output import (  # noqa: E402
    ImageKey,
    InspectionError,
    InspectionWriter,
    check_inspection,
)
from morphobricks_preprocessing.inspection_reduce import reduce_array  # noqa: E402
from morphobricks_preprocessing.masks.files import _folder_masks  # noqa: E402

A, B, C = (f"CTRL/rep1/{name}.tif" for name in "abc")
FOLDER = "HET/inspection"
KEYS = {image: ImageKey(("CTRL", "rep1", "single", image[-5])) for image in (A, B, C)}
ROUTES = ("whole_plane", "tiled")


@pytest.fixture(autouse=True)
def verified(monkeypatch):
    monkeypatch.setattr(helper, "code_identities", identities)


@pytest.fixture
def run(tmp_path):
    return rgb_run(
        tmp_path,
        {f"{name}.tif": he_like((90 + 5 * n, 80), seed=n) for n, name in enumerate("abc")},
    )


def make(run, image, route="whole_plane", **options):
    return he_tissue_mask(
        run, image, output_mask_id="HET", route=route, memory_limit=8 << 30,
        geometry=TileGeometry(64, 50), **options,
    )  # fmt: skip


def files(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file()}  # fmt: skip


def complete(run, *images):
    """Check (IC1) that the folder holds exactly these images' pictures, and no leftover."""
    keys = [KEYS[image] for image in images]
    settings = {"common.inspection": "thumbnails"}
    check_inspection(run.masks_root / FOLDER, pictures.declaration(), settings, keys, run)
    assert not [p.name for p in run.masks_root.rglob(".*")]


def refused_before_any_read(run, monkeypatch, match, image=B, **options):
    """Check that a call is refused with no pixel read and no file changed."""

    def read(*args, **kwargs):
        raise AssertionError("a pixel was read")

    before = tree(run.masks_root)
    for route in ROUTES:
        with monkeypatch.context() as patched:
            patched.setattr(RunInputs, "read_plane", read)
            patched.setattr(RunInputs, "window_reader", read)
            with pytest.raises(ValueError, match=match):
                make(run, image, route, **options)
        assert tree(run.masks_root) == before


# Image by image, in any order, over several runs ---------------------------------------------


def test_the_folder_does_not_depend_on_the_order_the_routes_or_the_runs(run):
    found = []
    for order in ((A, B, C), (C, A, B)):
        for number, image in enumerate(order):
            made = make(run, image, ROUTES[number % 2])
            assert made.inspection == f"{FOLDER}/{KEYS[image].path}"
            complete(run, *order[: number + 1])
        found.append(files(run.masks_root / FOLDER))
        shutil.rmtree(run.masks_root / "HET")
    assert found[0] == found[1] and len(found[0]) == 3 * 9 + 1


def test_the_folder_is_the_one_the_shared_writer_gives_for_every_image_at_once(run, tmp_path):
    rng = np.random.default_rng(3)
    planes = {image: rng.integers(0, 256, (3, 40, 50), np.uint8) for image in (A, B)}
    fovs = {fov.relative_path: fov for fov in run.fovs()}
    rule, stains = helper.current_rule("he_tissue_v2"), rng.random((2, 40, 50), np.float32)
    parts = helper.TissueComponents(*(rng.random((4, 40, 50)) < 0.3))

    def write(folder, images):
        writer = InspectionWriter(
            folder, pictures.declaration(), {"common.inspection": "thumbnails"}, inputs=run
        )
        for image in images:
            reduced = reduce_array(planes[image], axes="CYX")
            region = reduce_array(planes[image][0] > 9)[0]
            for channel, plane in zip(fovs[image].channel_ids, reduced, strict=True):
                facts = {"colour_scale": "measured", "limits": (0.0, 255.0), "channel": channel}
                writer.channel(KEYS[image], "input", plane, source={"image": image}, **facts)
                writer.overlay(KEYS[image], "tissue", plane, [region],
                               source={"mask": "HET"}, **facts)  # fmt: skip
            sums = pictures.plane_shown(planes[image], *stains, parts)
            for item, render in pictures.shown_pictures(sums, rule).items():
                writer.keyed(KEYS[image], item, render, source={"image": image})
        writer.finish([KEYS[image] for image in images])

    write(tmp_path / "at once", (A, B))
    for image in (B, A):
        write(tmp_path / "staged", (image,))
        inspection_append.put_image(
            tmp_path / "staged", tmp_path / "by image", "tissue-mask", KEYS[image]
        )
        assert not (tmp_path / "staged").exists()
    assert files(tmp_path / "by image") == files(tmp_path / "at once")


def test_a_run_of_some_images_then_a_run_of_all_adds_the_others_only(run):
    output = run.output_folder
    generate_tissue_masks(output, mask_id="HET", images=(B,))
    complete(run, B)
    before = files(run.masks_root / FOLDER)
    both = generate_tissue_masks(output, mask_id="HET")
    complete(run, A, B, C)
    after = files(run.masks_root / FOLDER)
    assert all(after[name] == data for name, data in before.items() if name != "inspection.json")
    assert [result.published for result in both.written] == [True, False, True]
    again = generate_tissue_masks(output, mask_id="HET", route=RouteChoice(inspection="thumbnails"))
    assert not any(result.published or result.inspection_note for result in again.written)
    assert files(run.masks_root / FOLDER) == after  # a third run writes nothing


@pytest.mark.parametrize("route", ROUTES)
def test_an_image_name_with_spaces_and_parentheses_has_its_pictures(tmp_path, route):
    run = rgb_run(tmp_path, {"Image (1).tif": he_like((90, 80), seed=0)})
    image = "CTRL/rep1/Image (1).tif"
    key = ImageKey(("CTRL", "rep1", "single", "Image (1)"))
    made = make(run, image, route)
    assert made.inspection == f"{FOLDER}/CTRL/rep1/single/Image (1)"
    settings = {"common.inspection": "thumbnails"}
    check_inspection(run.masks_root / FOLDER, pictures.declaration(), settings, [key], run)
    assert not make(run, image, route).published  # reused, with its pictures


def test_each_mask_id_has_its_own_folder(run):
    make(run, A)
    before = files(run.masks_root / "HET")
    he_tissue_mask(run, A, output_mask_id="HET_v2")
    assert (run.masks_root / "HET_v2/inspection/inspection.json").is_file()
    assert files(run.masks_root / "HET") == before


def test_images_written_with_none_have_no_pictures_and_say_so(run):
    make(run, A)
    made = make(run, B, inspection="none")
    assert made.published and made.inspection is None
    complete(run, A)
    assert make(run, A).inspection_note is None
    assert "has no inspection pictures in HET/inspection" in make(run, B).inspection_note
    assert 'was written with inspection = "thumbnails"' in make(run, A, inspection="full"
                                                               ).inspection_note  # fmt: skip


# A stopped or failed publication -------------------------------------------------------------


class Stopped(BaseException):
    """The process is gone: nothing after it runs (its cleaning neither, see ``stop``)."""


def stop(monkeypatch, at):
    """Stop ``put_image`` at its ``at``-th change to the folder, as a killed process would."""
    count = iter(range(1, 100))
    real = {name: getattr(os, name) for name in ("rename", "replace")}
    real_drop, dead = inspection_append.drop_pending, []

    def step(name):
        def call(source, target):
            if FOLDER in Path(source).as_posix() + Path(target).as_posix() and next(count) == at:
                dead.append(True)
                raise Stopped
            return real[name](source, target)

        return call

    def drop(*args):
        if dead:
            raise InspectionError("the process is gone")
        return real_drop(*args)

    monkeypatch.setattr(inspection_append.os, "rename", step("rename"))
    monkeypatch.setattr(inspection_append.os, "replace", step("replace"))
    monkeypatch.setattr(inspection_append, "drop_pending", drop)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("at", (1, 2))  # the record, then the pictures
def test_a_process_stopped_while_it_adds_pictures_harms_no_other_image(run, monkeypatch, route, at):
    make(run, A)
    first = files(run.masks_root / FOLDER)
    with monkeypatch.context() as patched:
        stop(patched, at)
        with pytest.raises(Stopped):
            make(run, B, route)
    named = json.loads((run.masks_root / FOLDER / "inspection.json").read_text("utf-8"))["files"]
    assert len(named) == (9 if at == 1 else 18)  # the entries of B are pending at 2
    held = inspection_append.read_folder(run.masks_root / FOLDER, "tissue-mask")
    assert set(held.images) == {KEYS[A].path} and len(held.pending) == at - 1
    # another image goes on from there; then B, whose mask was published, is reused as it is
    make(run, C, route)
    again = make(run, B, route)
    assert not again.published and "has no inspection pictures" in again.inspection_note
    complete(run, A, C)
    after = files(run.masks_root / FOLDER)
    assert all(after[name] == data for name, data in first.items() if name != "inspection.json")


@pytest.mark.parametrize("inspection", ("thumbnails", "none"))
def test_a_reused_mask_alone_cleans_what_a_stopped_process_left(run, monkeypatch, inspection):
    make(run, A)
    first = files(run.masks_root / FOLDER)
    with monkeypatch.context() as patched:
        stop(patched, 2)
        with pytest.raises(Stopped):
            make(run, B)
    make(run, B, inspection=inspection)
    complete(run, A)
    assert files(run.masks_root / FOLDER) == first


@pytest.mark.parametrize("at", (1, 2, 3))  # the old pictures aside, the record, the new ones
def test_a_process_stopped_while_it_replaces_pictures_is_repaired(run, monkeypatch, at):
    make(run, A)
    made = make(run, B)
    both = files(run.masks_root / FOLDER)
    (run.masks_root / made.path).unlink()
    with monkeypatch.context() as patched:
        stop(patched, at)
        with pytest.raises(Stopped):
            make(run, B)
    again = make(run, B)  # the plain second run: B was published before the stop
    assert not again.published
    if at == 1:  # the same rule on the same image: the pictures there are this mask's too
        assert again.inspection_note is None
    else:
        assert "has no inspection pictures" in again.inspection_note
    complete(run, *((A, B) if at == 1 else (A,)))
    (run.masks_root / made.path).unlink()  # asked for again
    assert make(run, B).published
    complete(run, A, B)
    assert files(run.masks_root / FOLDER) == both


def test_pictures_that_cannot_be_put_in_place_leave_the_folder_as_it_was(run, monkeypatch):
    make(run, A)
    first = tree(run.masks_root / FOLDER)
    real = os.rename

    def refused(source, target):
        if Path(target).as_posix().endswith(KEYS[B].path):
            raise OSError("rename refused")
        return real(source, target)

    with monkeypatch.context() as patched:
        patched.setattr(inspection_append.os, "rename", refused)
        with pytest.raises(OSError, match="was published, but its pictures could not be put in"):
            make(run, B)
    assert tree(run.masks_root / FOLDER) == first
    assert not make(run, B).published
    complete(run, A)


def test_a_mask_that_is_not_published_leaves_the_folder_as_it_was(run, monkeypatch):
    make(run, A)
    before = tree(run.masks_root)

    def broken(*args, **kwargs):
        raise OSError("disk full")

    for route in ROUTES:
        with monkeypatch.context() as patched:
            patched.setattr(mask_lineage, "_write_lines", broken)
            with pytest.raises(OSError, match="disk full"):
                make(run, B, route)
        assert tree(run.masks_root) == before


# Whose folder it is --------------------------------------------------------------------------


def _edit(folder, change):
    record = folder / "inspection.json"
    data = json.loads(record.read_text("utf-8"))
    if change == "a file added":
        (folder / "note.txt").write_text("mine", encoding="utf-8")
    elif change == "a folder added":
        (folder / "CTRL" / "notes").mkdir()
    elif change == "another image's picture removed":
        (folder / KEYS[A].path / "input.R.png").unlink()
    elif change == "no record":
        record.unlink()
    elif change == "a link":
        (folder / "CTRL" / "there").symlink_to(folder)
    elif change == "another brick's":
        record.write_text(json.dumps({**data, "brick": "fiberfeatures"}), encoding="utf-8")
    elif change == "a later version":
        record.write_text(json.dumps({**data, "inspection_version": 2}), encoding="utf-8")
    elif change == "not JSON":
        record.write_text("{", encoding="utf-8")
    elif change == "a path out of it":  # its empty folder would be removed as a pending one's
        (folder / KEYS[C].path).mkdir()
        (folder.parent / "empty").mkdir()
        name = f"{KEYS[C].path}/../../../../../empty/x.png"
        entry = {**data["files"][f"{KEYS[A].path}/input.R.png"], "image_key": KEYS[C].record()}
        data["files"][name] = entry
        record.write_text(json.dumps(data), encoding="utf-8")
    else:
        shutil.rmtree(folder)
        folder.write_text("a file", encoding="utf-8")


@pytest.mark.parametrize(
    "change",
    ("a file added", "a folder added", "another image's picture removed", "no record", "a link",
     "another brick's", "a later version", "not JSON", "a path out of it", "a file instead"),
)  # fmt: skip
def test_a_folder_that_is_not_exactly_tissue_masks_is_refused(run, monkeypatch, change):
    make(run, A)
    _edit(run.masks_root / FOLDER, change)
    if change == "a link":  # the masks-folder listing refuses the loop, for every image (jf-B2)
        refused_before_any_read(run, monkeypatch, "leads back to a folder that holds it")
        with pytest.raises(LinkRefusedError):
            make(run, A)
        return
    refused_before_any_read(run, monkeypatch, "is not exactly an inspection folder tissue-mask")
    assert not make(run, A).published  # a reused mask needs nothing of the folder
    assert make(run, B, inspection="none").published  # nor does a mask without pictures
    assert change != "a path out of it" or (run.masks_root / "HET" / "empty").is_dir()


def test_a_folder_changed_while_the_mask_was_computed_is_left_alone(run, monkeypatch):
    make(run, A)
    note, real = run.masks_root / FOLDER / "note.txt", helper.publish_mask

    def publish(*args):
        note.write_text("mine", encoding="utf-8")
        return real(*args)

    monkeypatch.setattr(helper, "publish_mask", publish)
    with pytest.raises(OSError, match=r"note\.txt"):
        make(run, B)
    assert note.read_text("utf-8") == "mine"
    assert not (run.masks_root / FOLDER / KEYS[B].path).exists()


def test_system_files_of_a_browsed_folder_are_ignored_and_kept(run, monkeypatch):
    make(run, A)
    folder = run.masks_root / FOLDER
    seen = [folder / ".DS_Store", folder / KEYS[A].path / "Thumbs.db"]
    for path in seen:
        path.write_bytes(b"x")
    assert make(run, B).published
    assert all(path.read_bytes() == b"x" for path in seen)
    (run.masks_root / "HET" / A.replace("HET/", "")).unlink()
    refused_before_any_read(run, monkeypatch, "does not hold exactly", image=A)  # would be removed


def test_one_folder_has_one_inspection_value(run, monkeypatch):
    make(run, A)
    refused_before_any_read(
        run, monkeypatch, 'written with inspection = "thumbnails", not "full"', inspection="full"
    )


def test_none_never_leaves_an_earlier_masks_pictures_with_a_new_mask(run, monkeypatch):
    made = make(run, A)
    make(run, B)
    (run.masks_root / made.path).unlink()
    refused_before_any_read(
        run, monkeypatch, "holds the pictures of an earlier mask", image=A, inspection="none"
    )
    shutil.rmtree(run.masks_root / made.inspection)  # as the message says
    assert make(run, A, inspection="none").published
    complete(run, B)


@pytest.mark.parametrize("name", ("inspection", "Inspection", "INSPECTION"))
def test_an_image_in_a_folder_named_inspection_is_refused(run, name):
    found = SimpleNamespace(key=(name, "rep1", "single", "a"), channel_ids=("R",),
                            relative_path=f"{name}/rep1/a.tif")  # fmt: skip
    relative = f"HET/{name}/rep1/a.tif"
    with pytest.raises(ValueError, match="is in a folder named inspection"):
        pictures.check_ready(run, found, relative, "thumbnails", new=True)
    pictures.check_ready(run, found, relative, "none", new=True)  # no pictures there
    make(run, A)
    with pytest.raises(ValueError, match="would not be found"):
        pictures.check_ready(run, found, relative, "none", new=True)


def test_discovery_skips_the_folder_only_with_its_record(run):
    make(run, A)
    folder = run.masks_root / FOLDER
    (folder / "rep1").mkdir()
    (folder / "rep1" / "a.tif").write_bytes((run.masks_root / "HET" / A).read_bytes())

    def scanned():
        discovery = discover_experiment(run.experiment_root, run.output_folder)
        found, issues = _folder_masks(run.masks_root, discovery, set(KEYS))
        listed = [mask.path for mask in found if mask.path.startswith("HET/")]
        return listed, {issue.code: issue.paths for issue in issues}

    hidden = "HET/inspection/rep1/a.tif"
    deeper = "HET/CTRL/inspection/a.tif"  # below a condition: an ordinary folder
    (run.masks_root / deeper).parent.mkdir()
    (run.masks_root / deeper).write_bytes(b"")
    listed, issues = scanned()
    assert listed == [f"HET/{A}"]
    assert issues == {"mask_in_inspection_folder": (hidden,), "mask_without_image": (deeper,)}
    (folder / "inspection.json").unlink()  # an ordinary folder of that name: never hidden
    listed, issues = scanned()
    assert {hidden, deeper} <= set(issues["mask_without_image"]) and len(issues) == 1


# Whose pictures they are ---------------------------------------------------------------------


@pytest.mark.parametrize("route", ROUTES)
def test_each_pictures_source_is_that_of_the_masks_line(run, route):
    made = make(run, A, route, rule="he_tissue_v1")
    files_of = json.loads((run.masks_root / FOLDER / "inspection.json").read_text("utf-8"))["files"]
    line = made.record
    image = {
        "image": A,
        "plane": {"t": 0, "z": 0},
        "image_sha256": line["source"]["content_sha256"],
    }
    mask = {"mask": "HET", "path": f"HET/{A}", "rule": "he_tissue_v1",
            "mask_sha256": line["output"]["content_sha256"]}  # fmt: skip
    left_out = {"channel_index": 1, "regions": ["nuclei", "red_cells", "background"]}
    stain = {**image, "rule": "he_tissue_v1"}
    expected = {"input": image, "tissue": {**mask, **image}, "stain_hematoxylin": stain,
                "stain_eosin": stain, "excluded": {**mask, **image, **left_out}}  # fmt: skip
    assert [e["source"] for e in files_of.values()] == [
        expected[e["item"]] for e in files_of.values()
    ]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("failure", (Stopped, OSError("disk")))
def test_a_reused_mask_says_that_the_pictures_are_an_earlier_masks(
    run, monkeypatch, route, failure
):
    made = make(run, A, rule="he_tissue_v1")
    (run.masks_root / made.path).unlink()

    def put(*args):
        raise failure

    with monkeypatch.context() as patched:
        patched.setattr(pictures, "put_image", put)
        with pytest.raises((Stopped, OSError)):
            make(run, A, route, rule="he_tissue_v2")
    for inspection in ("thumbnails", "none"):
        again = make(run, A, route, rule="he_tissue_v2", inspection=inspection)
        assert not again.published
        assert "are of an earlier mask, not of this one" in again.inspection_note
        assert made.inspection in again.inspection_note
    shutil.rmtree(run.masks_root / made.inspection)  # as the note says
    again = make(run, A, route, rule="he_tissue_v2")
    assert "has no inspection pictures" in again.inspection_note


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("missing", ("source", "item"))
def test_a_mask_is_reused_when_the_record_does_not_say_what_a_picture_shows(
    run, monkeypatch, route, missing
):
    made = make(run, A)
    record = run.masks_root / FOLDER / "inspection.json"
    data = json.loads(record.read_text("utf-8"))
    for entry in data["files"].values():
        del entry[missing]
    record.write_text(json.dumps(data), encoding="utf-8")
    before = tree(run.masks_root)
    for inspection in ("thumbnails", "none"):
        again = make(run, A, route, inspection=inspection)
        assert not again.published and again.line == made.line  # the mask stays usable
        assert "cannot be checked" in again.inspection_note
        assert "does not say what" in again.inspection_note
    assert tree(run.masks_root) == before
    refused_before_any_read(run, monkeypatch, "does not say what")  # nothing is added to it


def test_none_is_refused_beside_earlier_pictures_in_a_folder_that_is_not_exact(run, monkeypatch):
    made = make(run, A)
    (run.masks_root / FOLDER / "note.txt").write_text("mine", encoding="utf-8")
    assert "cannot be checked" in make(run, A).inspection_note  # reused, and nothing claimed
    (run.masks_root / made.path).unlink()
    refused_before_any_read(
        run, monkeypatch, "holds the pictures of an earlier mask", image=A, inspection="none"
    )


def test_system_files_in_a_folder_no_image_uses_do_not_keep_missing_pictures_named(run):
    make(run, A)
    make(run, B)
    folder = run.masks_root / FOLDER
    for image in (A, B):
        shutil.rmtree(folder / KEYS[image].path)  # the user's, as the guide says
    seen = folder / "CTRL" / "rep1" / ".DS_Store"
    seen.write_bytes(b"x")
    make(run, A)  # reused: cleans
    assert json.loads((folder / "inspection.json").read_text("utf-8"))["files"] == {}
    assert seen.is_file() and make(run, C).published
    held = inspection_append.read_folder(folder, "tissue-mask")
    assert set(held.images) == {KEYS[C].path} and not held.pending


def test_a_folder_that_cannot_be_removed_keeps_its_entries(run, monkeypatch):
    make(run, A)
    make(run, B)
    folder = run.masks_root / FOLDER
    for path in (folder / KEYS[B].path).iterdir():
        path.unlink()
    before = files(folder)

    def refused(path, *args, **kwargs):
        raise PermissionError("not yours")

    with monkeypatch.context() as patched:
        patched.setattr(inspection_append.Path, "rmdir", refused)
        held = inspection_append.drop_pending(folder, "tissue-mask")
    assert files(folder) == before and set(held.pending) == {KEYS[B].path}
    assert not inspection_append.drop_pending(folder, "tissue-mask").pending  # once it can be


def test_files_and_folders_named_as_a_temporary_record_are_kept_and_ignored(run):
    """IO2: only the temporary files this process made are removed (by write_text_atomic)."""
    make(run, A)
    mine = run.masks_root / FOLDER / ".inspection.json.mine.tmp"
    mine.mkdir()
    (mine / "x").write_text("1", encoding="utf-8")
    notes = run.masks_root / FOLDER / ".inspection.json.notes.tmp"
    notes.write_bytes(b"a user's notes\n")
    left = run.masks_root / FOLDER / ".inspection.json.abcd1234.tmp"
    left.write_text("{", encoding="utf-8")  # as a stopped write_text_atomic leaves it
    before = {path: path.read_bytes() for path in (notes, left)}
    assert make(run, B).published
    assert (mine / "x").is_file()
    assert {path: path.read_bytes() for path in (notes, left)} == before
    assert make(run, C).published  # still ignored on the next image


def test_the_room_is_checked_again_just_before_the_pictures_are_moved(run, monkeypatch):
    made = make(run, A)
    (run.masks_root / made.path).unlink()
    seen, real = run.masks_root / made.inspection / ".DS_Store", helper.publish_mask

    def publish(*args):
        seen.write_bytes(b"x")  # a user browses the old pictures meanwhile
        return real(*args)

    monkeypatch.setattr(helper, "publish_mask", publish)
    with pytest.raises(OSError, match="does not hold exactly the pictures of this image"):
        make(run, A)
    assert seen.read_bytes() == b"x"
