"""``generate_tissue_masks`` lists the folders once for all its images (issue #468).

The masks, pictures and records are those of one ``RunInputs.he_tissue_mask`` call per image. A
file another program adds meanwhile is noticed after the last image (owner decision of 22
December 2026: once per batch); each image's own mask and pictures are still checked.
"""

from __future__ import annotations

import shutil

import pytest

pytest.importorskip("skimage")

from he_tissue_tiles_tree import he_like  # noqa: E402
from he_tissue_tree import earlier_rule, identities, rgb_run  # noqa: E402
from morphobricks_preprocessing import (  # noqa: E402
    RunInputs,
    he_tissue_inspection,
    he_tissue_reuse,
    inspection_append,
    mask_lineage,
)
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing.cli import main  # noqa: E402
from morphobricks_preprocessing.dataset_tissue import (  # noqa: E402
    RouteChoice,
    generate_tissue_masks,
)
from morphobricks_preprocessing.inspection_output import ImageKey  # noqa: E402

A, B, C, D = (f"CTRL/rep1/{name}.tif" for name in "abcd")
FOLDER = "HET/inspection"
PICTURES_OF_B = f"{FOLDER}/{ImageKey(('CTRL', 'rep1', 'single', 'b')).path}"


@pytest.fixture(autouse=True)
def verified(monkeypatch):
    monkeypatch.setattr(helper, "code_identities", identities)


@pytest.fixture
def run(tmp_path):
    images = {f"{name}.tif": he_like((90 + 5 * n, 80), seed=n) for n, name in enumerate("abcd")}
    return rgb_run(tmp_path, images)


def files(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file()}  # fmt: skip


@pytest.mark.parametrize("inspection", ("thumbnails", "none"))
def test_a_batch_writes_what_one_call_per_image_writes_and_lists_the_folders_once(
    run, monkeypatch, inspection
):
    for image in (A, B, C):
        run.he_tissue_mask(image, output_mask_id="HET", inspection=inspection)
    one_by_one = files(run.masks_root / "HET")
    shutil.rmtree(run.masks_root / "HET")
    listed = []

    def count(owner, name):
        original = getattr(owner, name)
        monkeypatch.setattr(owner, name, lambda *a: listed.append(name) or original(*a))

    count(RunInputs, "_type_files")
    choice = RouteChoice(inspection=inspection)
    generate_tissue_masks(run, mask_id="HET", images=[B], route=choice)
    count(inspection_append, "read_folder")  # from here on, a folder with pictures is there
    listed.clear()
    made = generate_tissue_masks(run, mask_id="HET", images=[A, B, C], route=choice)
    assert made.complete and [r.published for r in made.written] == [True, False, True]
    assert listed.count("_type_files") == 2  # before the first image and after the last
    assert listed.count("read_folder") == (1 if inspection == "thumbnails" else 3)
    found = files(run.masks_root / "HET")
    lines = "mask_lineage.jsonl"  # one line per mask, in the order written
    assert sorted(found.pop(lines).splitlines()) == sorted(one_by_one.pop(lines).splitlines())
    assert found == one_by_one


def test_a_batch_finds_a_mask_added_meanwhile_after_its_last_image(run):
    """Not before each image (owner decision of 22 December 2026), and never overwritten."""
    foreign = run.masks_root / "HET" / "CTRL" / "rep1" / "c.tif"

    def another_program(so_far):
        if len(so_far.written) == 1:
            foreign.write_bytes((foreign.parent / "a.tif").read_bytes())

    made = generate_tissue_masks(run, mask_id="HET", images=[A, B], before_each=another_program)
    assert len(made.written) == 2 and not made.complete and made.failed[0] == "HET/CTRL/rep1/c.tif"
    theirs = foreign.read_bytes()
    after = generate_tissue_masks(run, mask_id="HET", images=[A])
    assert not after.written and "that this helper did not write" in after.failed[1]
    assert foreign.read_bytes() == theirs


def test_a_batch_still_checks_each_image_s_own_mask_and_pictures(run):
    theirs = run.masks_root / PICTURES_OF_B / "theirs.png"

    def another_program(so_far):
        if len(so_far.written) == 1:
            theirs.parent.mkdir(parents=True)
            theirs.write_bytes(b"theirs")

    made = generate_tissue_masks(run, mask_id="HET", images=[A, B, C], before_each=another_program)
    assert [r.image for r in made.written] == [A] and made.failed[0] == B
    assert (
        theirs.read_bytes() == b"theirs" and not (run.masks_root / "HET/CTRL/rep1/b.tif").exists()
    )


def after(count, act):
    """Return a ``before_each`` that calls ``act`` once ``count`` masks are written."""
    return lambda so_far: act() if len(so_far.written) == count else None


def held(run):
    return inspection_append.read_folder(run.masks_root / FOLDER, "tissue-mask")


@pytest.mark.parametrize("written", [0, 1, 2])
def test_the_pictures_of_another_call_for_the_same_mask_id_are_kept(run, written):
    """The batch wrote ``inspection.json`` from its old copy: the other call's were dropped."""

    def another_call():
        other = RunInputs.open(run.output_folder)
        assert generate_tissue_masks(other, mask_id="HET", images=[D]).complete

    made = generate_tissue_masks(
        run, mask_id="HET", images=[A, B, C], before_each=after(written, another_call)
    )
    assert made.complete and len(held(run).images) == 4
    again = generate_tissue_masks(run, mask_id="HET", images=[A, B, C, D])
    assert again.complete and not any(r.published or r.inspection_note for r in again.written)


def test_another_call_while_an_image_is_computed_is_kept_too(run, monkeypatch):
    """The folder is looked at again just before the pictures are added, not only before a read."""
    original, called = he_tissue_inspection.stage, []

    def stage(*args):
        staged = original(*args)
        if args[1].relative_path == B and not called:
            called.append(True)
            assert generate_tissue_masks(
                RunInputs.open(run.output_folder), mask_id="HET", images=[D]
            ).complete
        return staged

    monkeypatch.setattr(helper, "stage", stage)
    assert generate_tissue_masks(run, mask_id="HET", images=[A, B, C]).complete
    assert called and len(held(run).images) == 4


@pytest.mark.parametrize("written", [1, 2])
def test_an_inspection_folder_removed_meanwhile_is_made_again(run, written):
    folder = run.masks_root / FOLDER
    made = generate_tissue_masks(
        run,
        mask_id="HET",
        images=[A, B, C],
        before_each=after(written, lambda: shutil.rmtree(folder)),
    )
    assert made.complete and len(held(run).images) == 3 - written
    assert generate_tissue_masks(run, mask_id="HET", images=[D]).complete


def test_an_inspection_record_removed_meanwhile_stops_the_batch_and_says_what_to_do(run):
    record = run.masks_root / FOLDER / "inspection.json"
    made = generate_tissue_masks(
        run, mask_id="HET", images=[A, B, C], before_each=after(1, record.unlink)
    )
    assert [r.image for r in made.written] == [A] and made.failed[0] == B
    assert "Move it away" in made.failed[1] and not record.exists()


LINEAGE = "HET/mask_lineage.jsonl"


def test_a_line_lost_during_the_batch_is_a_failure_that_says_what_to_do(run):
    """Two calls at once: the other one wrote the lineage file from its older copy."""
    lineage, lost = run.masks_root / LINEAGE, "HET/CTRL/rep1/a.tif"

    def another_call():
        lines = lineage.read_text().splitlines(keepends=True)
        lineage.write_text("".join(line for line in lines if lost not in line))

    images = [A, B, C]
    made = generate_tissue_masks(
        run, mask_id="HET", images=images, before_each=after(2, another_call)
    )
    assert len(made.written) == 3 and not made.complete and made.failed[0] == lost
    assert f"no line in {LINEAGE}" in made.failed[1] and "Move these files" in made.failed[1]
    (run.masks_root / lost).rename(run.output_folder / "moved.tif")  # what the message says
    again = generate_tissue_masks(run, mask_id="HET", images=images)
    assert again.complete and [r.published for r in again.written] == [True, False, False]


def test_a_line_another_call_adds_while_a_mask_is_written_is_kept(run, monkeypatch):
    """The lineage was read before the mask was written, and that older copy was put back."""
    original, called = mask_lineage._write_temporary, []

    def write(target, fill):
        if target.name == "c.tif" and not called:
            called.append(True)
            other = RunInputs.open(run.output_folder)
            assert generate_tissue_masks(other, mask_id="HET", images=[D]).complete
        return original(target, fill)

    monkeypatch.setattr(mask_lineage, "_write_temporary", write)
    made = generate_tissue_masks(run, mask_id="HET", images=[A, B, C])
    assert called and made.complete and len(made.written) == 3
    assert len(mask_lineage.published_lines(run.masks_root, run.masks_root / "HET")) == 4


def test_a_lineage_file_that_cannot_be_read_after_the_last_image_is_a_failure(run, monkeypatch):
    original = he_tissue_reuse.without_line

    def cut(*args):
        (run.masks_root / LINEAGE).write_text("{")
        return original(*args)

    monkeypatch.setattr(he_tissue_reuse, "without_line", cut)
    made = generate_tissue_masks(run, mask_id="HET", images=[A])
    assert made.failed[0] == LINEAGE and "is not a mask lineage record" in made.failed[1]


def test_the_command_exits_1_when_a_line_was_lost(run, monkeypatch, capsys):
    original = he_tissue_reuse.without_line

    def lose(*args):
        (run.masks_root / LINEAGE).write_text("")
        return original(*args)

    monkeypatch.setattr(he_tissue_reuse, "without_line", lose)
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HET", "--image", A]
    assert main(args) == 1
    printed = capsys.readouterr().out
    assert "cannot be used: HET/CTRL/rep1/a.tif" in printed and "declare-masks" not in printed


def test_masks_another_call_wrote_meanwhile_with_another_rule_refuse_this_one(run, monkeypatch):
    """Both looked for another rule's masks before either had written one."""
    original, called = helper.stage, []

    def stage(*args):  # A is computed, not written yet
        if not called:
            called.append(True)
            other = RunInputs.open(run.output_folder)
            assert generate_tissue_masks(
                other, mask_id="HET", rule="he_tissue_v3", images=[D]
            ).complete
        return original(*args)

    monkeypatch.setattr(helper, "stage", stage)
    real, older = helper.current_rule, earlier_rule()
    monkeypatch.setattr(helper, "current_rule", lambda rule: real(rule) if called else older)
    made = generate_tissue_masks(run, mask_id="HET", images=[A])
    assert called and not made.written and made.failed[0] == A
    assert "never mixes them" in made.failed[1]
    lines = mask_lineage.read_lineage(run.masks_root / "HET")
    assert [line.output_path for line in lines] == ["HET/CTRL/rep1/d.tif"]
    assert not (run.masks_root / "HET/CTRL/rep1/a.tif").exists()
