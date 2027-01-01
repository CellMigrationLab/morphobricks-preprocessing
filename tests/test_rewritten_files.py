"""A run whose images or masks were rewritten is refused when it is opened, and by the mask step.

Owner, 24 December 2026: every image and mask is compared with the run. What was right before
stays accepted: masks declared after a first run, and a mask step run twice.
"""

import os

import numpy as np
import pytest
import tifffile

from described_tree import main_described, run_described
from morphobricks_preprocessing import RunInputs, content_memo, source_content
from morphobricks_preprocessing.axes import prefill_mapping
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run_folder_errors import RunFolderError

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
    RunInputs.open(out)
    _rewrite(tree[1] / MASK)
    error = _refused(lambda: RunInputs.open(out))
    assert error.reasons == {MASK: "content"}
    assert MASK in str(error) and "run preprocessing again (and the mask step" in str(error)
    assert str(error).endswith("Nothing was read or written.")
    RunInputs.open(out, verify_content=False)  # asked not to read anything whole
    _run(tree)  # preprocessing again records the mask as it is now
    RunInputs.open(out)


def test_masks_declared_after_a_first_run_and_a_mask_step_run_twice_are_accepted(tree):
    out = _run(tree, masks=False)
    RunInputs.open(out)
    _run(tree)  # the masks are declared now
    for _ in range(2):
        assert main_described(["masks", tree[0], "--output", out]) == 0
        RunInputs.open(out)
    _run(tree)  # and preprocessing once more, on the same files
    RunInputs.open(out)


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
        RunInputs.open(out)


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
    # The scan's two of the mask and the page's one of the image. Without reuse (Windows,
    # :mod:`.content_memo`) the image is read before and after each picture of it: 4 pictures on
    # the page, and one comparison with its mask.
    assert len(masks) <= (3 if content_memo.REUSE else 2 + 2 * (4 + 1))
