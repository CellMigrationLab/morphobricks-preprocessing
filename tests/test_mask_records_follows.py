"""The report page compares a mask with its channels once, and has the bytes of a page read anew."""

import json
import os
import shutil

import numpy as np
import pytest

from morphobricks_preprocessing import content_memo, mask_scan
from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.run import mask_step
from morphobricks_preprocessing.run.mask_records import _FOLLOW_VERSION, RECORDS_FOLDER
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run.pipeline import run_experiment
from test_report_page_masks import PATHS, SQUARE, run  # noqa: F401 (the fixture: one described run)
from volume_tree import write_ome

if os.name == "nt":
    pytest.skip("no change time on Windows: nothing is kept", allow_module_level=True)


@pytest.fixture
def made(run, tmp_path):  # noqa: F811
    """The files of the described run, not yet run again here."""
    for name in ("exp", "masks", "out"):
        shutil.copytree(run[0] / name, tmp_path / name, copy_function=shutil.copy2)
    for path in kept(tmp_path):
        path.unlink()
    return tmp_path


@pytest.fixture
def compared(monkeypatch):
    """The images read to compare their masks with their channels."""
    found, reading = [], pictures._Reader.read

    def read(reader, shot, least=1, sparse=None):
        if sparse is not None:
            found.append(shot.path)
        return reading(reader, shot, least, sparse)

    monkeypatch.setattr(pictures._Reader, "read", read)
    return found


def preprocess(folder, verify=True):
    result = run_experiment(
        folder / "exp",
        AxisMapping("CYX", "CYX"),
        output_folder=folder / "out",
        masks_folder=folder / "masks",
        mode=RunMode("restart", workers=1, verify_content=verify),
    )
    assert result.written, result.issues


def page(folder, verify=True, anew=False):
    """Return the mask step's page, ``anew`` without any number kept."""
    if anew:
        for path in kept(folder):
            path.unlink()
    describe_masks(prepare_mask_step(folder / "exp", folder / "out", verify_content=verify))
    return (folder / "out" / "report.html").read_bytes()


def kept(folder):
    return sorted((folder / "out" / RECORDS_FOLDER).glob("*.follows.json"))


def rewrite(path):
    """Change one byte of a file's pixels, and set its time back: only its content tells."""
    stat, data = path.stat(), bytearray(path.read_bytes())
    data[len(data) // 2] ^= 1
    path.write_bytes(data)
    os.utime(path, ns=(stat.st_mtime_ns, stat.st_mtime_ns))


def test_the_mask_step_and_a_run_again_compare_nothing_twice(made, compared):
    preprocess(made)
    assert set(compared) == set(PATHS) and len(kept(made)) == len(PATHS)
    compared.clear()
    first = page(made)
    preprocess(made)
    assert page(made)[-2000:] == first[-2000:] and not compared
    again = page(made)
    assert page(made, anew=True) == again and set(compared) == set(PATHS)


@pytest.mark.parametrize("folder", ["exp", "masks/Nuclei"])
def test_a_file_changed_with_its_time_set_back_has_the_page_of_a_fresh_read(made, folder):
    preprocess(made)
    page(made)
    rewrite(made / folder / PATHS[1])
    if folder != "exp":
        preprocess(made)  # the mask step refuses a mask the run did not record as it is
    assert page(made) == page(made, anew=True)


def test_nothing_is_kept_or_used_when_content_is_not_checked(made, compared):
    preprocess(made)
    page(made)
    preprocess(made, verify=False)  # the numbers of the run before stay in the folder
    compared.clear()
    assert page(made, verify=False) == page(made, verify=False, anew=True)
    assert len(compared) == 2 * len(PATHS) and not kept(made)


@pytest.mark.parametrize("anew", [True, False])
@pytest.mark.parametrize("then", ["hashed", "page"])
def test_a_mask_changed_after_its_hash_is_read_and_not_kept(
    made, monkeypatch, compared, then, anew
):
    # changed once its image's masks are hashed, whose counts are kept; or before the page
    preprocess(made)
    page(made)
    path = made / "masks" / "Nuclei" / PATHS[1]
    fingerprints, refresh = mask_scan.scan_fingerprints, mask_step.refresh_page

    def hashed(masks, *args):
        masks = list(masks)
        found = fingerprints(masks, *args)
        if masks[0].image == PATHS[1]:
            rewrite(path)
        return found

    def refreshed(*args):
        rewrite(path)
        return refresh(*args)

    with monkeypatch.context() as patch:
        if then == "hashed":
            patch.setattr(mask_scan, "scan_fingerprints", hashed)
        else:
            patch.setattr(mask_step, "refresh_page", refreshed)
        compared.clear()
        page(made, anew=anew)
    assert set(compared) == set(PATHS if anew else PATHS[1:2])
    assert len(kept(made)) == len(PATHS) - anew
    rewrite(path)  # as it was
    assert page(made) == page(made, anew=True)


@pytest.mark.parametrize("folder", ["exp", "masks/Nuclei"])
def test_a_file_changed_while_a_run_compares_it_and_put_back_is_not_kept(made, monkeypatch, folder):
    # the run's checks before and after see the same content; only the change time tells
    path, reading = made / folder / PATHS[1], pictures._Reader.read

    def read(reader, shot, *args, **options):
        if shot.path != PATHS[1]:
            return reading(reader, shot, *args, **options)
        rewrite(path)
        try:
            return reading(reader, shot, *args, **options)
        finally:
            rewrite(path)

    with monkeypatch.context() as patch:
        patch.setattr(pictures._Reader, "read", read)
        preprocess(made)
    assert len(kept(made)) == len(PATHS) - 1
    assert page(made) == page(made, anew=True)


@pytest.mark.parametrize("missing", ["as on Windows", "as of a folder"])
def test_nothing_is_kept_or_used_without_a_change_time(made, monkeypatch, compared, missing):
    preprocess(made)
    whole = page(made)
    if missing == "as on Windows":
        monkeypatch.setattr(content_memo, "REUSE", False)
    else:
        monkeypatch.setattr(content_memo, "file_identity", lambda path: None)
    compared.clear()
    assert page(made) == whole and set(compared) == set(PATHS)  # the numbers kept are not used
    assert page(made, anew=True) == whole and not kept(made)


def test_an_edited_record_is_read_again(made, compared):
    preprocess(made)
    whole = page(made)
    record = json.loads(kept(made)[0].read_text(encoding="utf-8"))
    record["follows"][0][1] = 0.5
    kept(made)[0].write_text(json.dumps(record), encoding="utf-8")
    compared.clear()
    assert page(made) == whole and len(compared) == 1


FOLLOWED = {
    1: [
        *(1 / 8,),  # the share of the plane inside the mask
        *(6 / 7, 2236.5, 7975.5 / 7),  # first channel: separation, mean inside, mean outside
        *(-6 / 7, 316.5, 9895.5 / 7),  # second channel
    ],
}
"""By version of the kept numbers, those of :func:`made_up`, computed by hand: of 256 x 256 blocks
of 2 x 2 pixels, 64 x 128 are inside. The 192 x 256 blocks left of the mask are all dimmer in the
first channel, the 64 x 128 below it have the same values: 2 x (6 + 1/2) / 7 - 1 = 6/7."""


def made_up():
    """Return ``(image, labels)``: one channel brighter to the right, one to the left, one mask."""
    across = np.repeat(np.arange(256), 2) * 10
    image = np.stack([np.tile(across, (512, 1)), np.tile(across[::-1], (512, 1))])
    image += np.tile([[0, 1], [2, 3]], (256, 256))  # a block's mean is 1.5 above its first pixel
    labels = np.zeros((512, 512), np.uint16)
    labels[:255, 383:511] = 1  # one pixel off the blocks: a block has its first pixel's label
    return image.astype(np.uint16), labels


def test_a_change_of_the_kept_numbers_raises_their_version(made):
    image, labels = made_up()
    write_ome(made / "exp" / PATHS[0], image, "CYX", **SQUARE)
    write_ome(made / "masks" / "Nuclei" / PATHS[0], labels, "YX")
    preprocess(made)
    records = [json.loads(path.read_text(encoding="utf-8")) for path in kept(made)]
    (found,) = [r["follows"] for r in records if PATHS[0] in json.dumps(r["key"])]
    ((_, covered, channels),) = found
    numbers = [covered, *(value for _, *values in channels for value in values)]
    assert numbers == pytest.approx(FOLLOWED.get(_FOLLOW_VERSION), rel=1e-9), (
        "The numbers the report page keeps have changed. Raise _FOLLOW_VERSION in "
        "run/mask_records.py, or pages will use numbers kept by the earlier calculation, and add "
        "the new numbers to FOLLOWED under the new version."
    )
