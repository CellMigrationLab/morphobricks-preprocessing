"""A run whose images or masks were rewritten is refused: at the open, and again at the end.

Owner, 24 December 2026: a brick compares every image and mask with the run when it opens it and
once more after its last read (:meth:`RunInputs.refuse_changed_content`). What was right before
stays accepted: masks declared after a first run, and a mask step run twice.
"""

import json
import os

import numpy as np
import pytest
import tifffile

from described_tree import main_described, run_described
from morphobricks_preprocessing import RunInputs, content_memo, source_content
from morphobricks_preprocessing.axes import prefill_mapping
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from older_manifests import as_version_7

YX = prefill_mapping("YX")
MASK = "Cells/ctrl/a.tif"


@pytest.fixture
def tree(tmp_path):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    for name in ("a", "b"):
        for path in (root / f"ctrl/{name}.tif", masks / f"Cells/ctrl/{name}.tif"):
            path.parent.mkdir(parents=True, exist_ok=True)
            tifffile.imwrite(path, np.eye(8, dtype=np.uint16), metadata={"axes": "YX"})
    return root, masks, tmp_path / "out"


def _run(tree, *, masks=True, verify=True):
    root, folder, out = tree
    result = run_described(
        root,
        YX,
        output_folder=out,
        masks_folder=folder if masks else None,
        mode=RunMode(verify_content=verify),
    )
    assert result.written
    return out


def _rewrite(path):
    """Change the last pixel, keeping the size and the modification time."""
    before, data = path.stat(), bytearray(path.read_bytes())
    data[-1] ^= 1
    path.write_bytes(data)
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert (path.stat().st_size, path.stat().st_mtime_ns) == (before.st_size, before.st_mtime_ns)


def _refused(call):
    with pytest.raises(RunFolderError) as raised:
        call()
    assert raised.value.code == "RUN_FOLDER_STALE"
    return raised.value


def test_a_mask_rewritten_with_its_size_and_time_kept_is_refused_at_the_open(tree):
    out = _run(tree)
    RunInputs.open(out).refuse_changed_content()
    _rewrite(tree[1] / MASK)
    error = _refused(lambda: RunInputs.open(out))
    assert error.reasons == {MASK: "content"}
    assert MASK in str(error) and "run preprocessing again (and the mask step" in str(error)
    assert str(error).endswith("Nothing was read or written.")
    RunInputs.open(out, verify_content=False)  # asked not to read anything whole
    _run(tree)  # preprocessing again records the mask as it is now
    RunInputs.open(out).refuse_changed_content()


@pytest.mark.parametrize("verified", [None, False])
def test_files_rewritten_after_the_open_are_named_together(tree, verified):
    inputs = RunInputs.open(_run(tree), verify_content=verified)
    _rewrite(tree[0] / "ctrl/b.tif")
    _rewrite(tree[1] / MASK)
    error = _refused(inputs.refuse_changed_content)
    assert error.reasons == {MASK: "content", "ctrl/b.tif": "content"}
    assert str(error).endswith("Do not use results computed from the file(s) named.")


def _touch(path):
    os.utime(path, ns=(1, path.stat().st_mtime_ns + 10**9))


def test_files_only_touched_are_accepted_at_the_end_and_refused_at_the_open(tree):
    out = _run(tree)
    inputs = RunInputs.open(out)
    _touch(tree[0] / "ctrl/a.tif")
    _touch(tree[1] / MASK)
    inputs.refuse_changed_content()
    assert _refused(lambda: RunInputs.open(out)).reasons == {"ctrl/a.tif": "touched"}
    (tree[1] / MASK).unlink()  # a file really gone is named alone
    assert _refused(inputs.refuse_changed_content).reasons == {MASK: "fingerprint"}


def test_a_touched_file_without_recorded_content_is_refused_at_the_end(tree):
    inputs = RunInputs.open(_run(tree, verify=False))
    _touch(tree[0] / "ctrl/a.tif")
    error = _refused(inputs.refuse_changed_content)
    assert error.reasons == {"ctrl/a.tif": "fingerprint"}
    assert str(error).endswith("Do not use results computed from the file(s) named.")


def test_an_image_and_a_mask_of_the_same_relative_path_do_not_hide_each_other(tree):
    inputs = RunInputs.open(_run(tree))
    mask, image = inputs.manifest.masks["files"][0], "ctrl/a.tif"
    (tree[1] / "ctrl").mkdir()
    (tree[1] / mask["path"]).rename(tree[1] / image)
    mask["path"] = image  # as when a mask type is named like a condition
    inputs.refuse_changed_content()
    _rewrite(tree[0] / image)  # the image only: the mask of that path is unchanged
    assert _refused(inputs.refuse_changed_content).reasons == {image: "content"}


def test_a_run_without_content_checks_compares_sizes_and_times_only(tree):
    inputs = RunInputs.open(_run(tree, verify=False))
    _rewrite(tree[0] / "ctrl/a.tif")
    _rewrite(tree[1] / MASK)
    inputs.refuse_changed_content()
    (tree[0] / "ctrl/a.tif").unlink()
    assert _refused(inputs.refuse_changed_content).reasons == {"ctrl/a.tif": "fingerprint"}


def test_a_version_7_run_recorded_no_mask_content_and_opens_as_before(tree):
    out = _run(tree)
    data = as_version_7(json.loads((out / "run_manifest.json").read_text("utf-8")))
    (out / "run_manifest.json").write_text(json.dumps(data, indent=2), "utf-8")
    _rewrite(tree[1] / MASK)
    inputs = RunInputs.open(out)
    inputs.refuse_changed_content()
    _rewrite(tree[0] / "ctrl/a.tif")  # its images are compared
    assert _refused(inputs.refuse_changed_content).reasons == {"ctrl/a.tif": "content"}


def test_masks_declared_after_a_first_run_and_a_mask_step_run_twice_are_accepted(tree):
    out = _run(tree, masks=False)
    inputs = RunInputs.open(out)
    inputs.refuse_changed_content()
    _run(tree)  # the masks are declared now
    inputs = RunInputs.open(out)
    for _ in range(2):
        assert main_described(["masks", tree[0], "--output", out]) == 0
        inputs.refuse_changed_content()  # opened before the step
        RunInputs.open(out).refuse_changed_content()
    _run(tree)  # and preprocessing once more, on the same files
    RunInputs.open(out).refuse_changed_content()


def _edit(path):
    tifffile.imwrite(path, np.eye(8, dtype=np.uint16) * 3, metadata={"axes": "YX"})
    os.utime(path, ns=(1, path.stat().st_mtime_ns + 10**9))


CHANGES = {
    "edited": (lambda masks: _edit(masks / MASK), "RUN_FOLDER_STALE", MASK),
    "kept size and time": (lambda masks: _rewrite(masks / MASK), "RUN_FOLDER_STALE", MASK),
    "removed": (lambda masks: (masks / MASK).unlink(), "RUN_FOLDER_STALE", MASK),
}


@pytest.mark.parametrize("change", CHANGES)
def test_the_mask_step_alone_says_that_a_run_comes_first(tree, capsys, change):
    make, code, path = CHANGES[change]
    out = _run(tree)
    assert main(["masks", "--output", str(out)]) == 0
    assert "can now be used" in " ".join(capsys.readouterr().out.split())
    written = (out / "mask_relationships.json").read_bytes()
    make(tree[1])
    assert main(["masks", "--output", str(out)]) == 1
    printed = capsys.readouterr().out
    said = " ".join(printed.split())
    assert code in said and path in said and "can now be used" not in said
    assert "Mask check completed" not in said
    commands = [f"morphobricks-preprocessing {step} --output {out}" for step in ("run", "masks")]
    lines = [line.strip() for line in printed.splitlines()]
    assert [line for line in lines if line.startswith("morphobricks-")] == commands
    assert (out / "mask_relationships.json").read_bytes() == written
    assert _refused(lambda: RunInputs.open(out)).paths == (path,)  # as the opening does
    if change != "removed":
        _run(tree)
        assert main(["masks", "--output", str(out)]) == 0
        RunInputs.open(out).refuse_changed_content()


def test_the_mask_step_names_a_mask_added_since_the_run(tree, capsys):
    added = tree[1] / MASK
    data = added.read_bytes()
    added.unlink()
    out = _run(tree)
    added.write_bytes(data)
    assert main(["masks", "--output", str(out)]) == 1
    said = capsys.readouterr().out
    assert "RUN_FOLDER_UNRECORDED" in said and MASK in said
    _run(tree)
    assert main(["masks", "--output", str(out)]) == 0


def test_the_mask_step_leaving_an_image_out_does_not_miss_its_mask(tree):
    out = _run(tree)
    assert main(["masks", "--output", str(out), "--exclude", "ctrl/a.tif"]) == 0


def test_the_comparison_reads_no_mask_whole_again(tree, monkeypatch):
    out = _run(tree)
    hashed, real = [], source_content.source_content_sha256
    monkeypatch.setattr(
        source_content, "source_content_sha256", lambda p: hashed.append(p.name) or real(p)
    )
    step = prepare_mask_step(None, out)
    assert step.ready and hashed == []
    describe_masks(step)
    masks = [name for name in hashed if name == "a.tif"]
    # The scan's two of the mask and the page's one of the image; without reuse (Windows,
    # :mod:`.content_memo`) each check of the press reads them again.
    assert len(masks) <= (3 if content_memo.REUSE else 6)


def test_the_progress_tells_each_file(tree):
    inputs, told = RunInputs.open(_run(tree)), []
    inputs.refuse_changed_content(progress=lambda *step: told.append(step))
    assert [step[:3] for step in told if step[3]] == [
        ("contents", 0, 2),
        ("contents", 1, 2),
        ("masks", 0, 2),
        ("masks", 1, 2),
    ]
    assert read_manifest(tree[2] / "run_manifest.json").settings.verify_content
