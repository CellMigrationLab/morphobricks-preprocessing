"""A session registers each new image as ``register_field`` does, reading less.

Its small runs are compared file by file with those of ``register_field``, whose own refusals and
values the other field tests check. Here: that the description is read again when it changes, what
each declared source of the masks does, and that an image is read once.
"""

from __future__ import annotations

import os
import shutil
from functools import partial

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import field_session, field_source
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.field_files import FieldRefused
from morphobricks_preprocessing.field_session import FieldSession
from morphobricks_preprocessing.run import resume
from test_added_folders import DAY, save
from test_added_folders import given as given
from test_dataset_field import NEW, _experiment, _files, _image, _register
from test_field_masks import _mask, _masked
from test_field_segment import CELLS, NUCLEI, _refused, _segmented
from test_field_segment import stub as stub

OTHER = "treated/repeat_1/image_04.tif"
THIS_RUN = ("written_at", "manifest_sha256", "max_ram", "memory_measured", "Run manifest SHA-256")


def _said(folder):
    """Return every file of a small run, without what each run has of its own."""
    found = {}
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        data = path.read_bytes()
        if path.suffix in (".json", ".txt"):
            lines = data.decode().splitlines()
            data = [line for line in lines if not any(word in line for word in THIS_RUN)]
        found[path.relative_to(folder).as_posix()] = data
    return found


def _same(session, out, tmp_path, image, masks=()):
    """Register an image both ways in the same place and compare all that is kept."""
    folder = tmp_path / "same" / image
    first = _said(_register(out, folder, image, masks=masks).record.parent)
    shutil.rmtree(folder)
    made = session.register(image, folder, settle_seconds=0)
    second = _said(made.record.parent)
    assert first.keys() == second.keys()
    assert [name for name in first if first[name] != second[name]] == []
    return made


def test_an_image_without_masks_is_registered_as_alone(tmp_path):
    root, out = _experiment(tmp_path)
    session = FieldSession(out)
    before = _files(out)
    for seed, image in enumerate((NEW, OTHER)):
        _image(root / image, 90 + seed)
        made = _same(session, out, tmp_path, image)
        assert made.segmented is None and session.mask_files(image) == {}
    assert _files(out) == before  # only read


def test_masks_of_the_folder_are_taken_from_it(tmp_path):
    root, out, masks = _masked(tmp_path)
    session = FieldSession(out, {"Cells": "folder", "Tissue": "folder"})
    assert session.masks_folder == masks
    _image(root / NEW, 99)
    _mask(masks / "Cells" / NEW, 3)
    assert session.mask_files(NEW) == {"Cells": (f"Cells/{NEW}",), "Tissue": ()}
    new = tmp_path / "new"
    _refused(lambda: session.register(NEW, new, settle_seconds=0), "field_mask_missing")
    assert not new.exists()
    _mask(masks / "Tissue" / NEW, 3)
    _same(session, out, tmp_path, NEW, ["Cells", "Tissue"])


@pytest.mark.parametrize("nuclei", ["cellpose", "folder"])
def test_masks_of_cellpose_are_made_in_the_session(tmp_path, stub, nuclei):
    """Both from Cellpose, or one of them saved in the folder by the user."""
    root, out, masks = _segmented(tmp_path, CELLS, NUCLEI)
    declared = {"Cells": "cellpose", "Nuclei": nuclei}
    session = FieldSession(out, declared, segmented_folder=tmp_path / "segmented")
    assert set(session.ways) == {name for name, of in declared.items() if of == "cellpose"}
    assert set(session.mask_files(NEW)) == set(declared) - set(session.ways)
    for number, image in enumerate((NEW, OTHER), 1):
        _image(root / image, 90 + number)
        if nuclei == "folder":
            _mask(masks / "Nuclei" / image, 3)
        made = session.register(image, tmp_path / "field" / image, settle_seconds=0)
        assert made.segmented > 0
        assert (tmp_path / "segmented" / f"{number:06d}" / "preprocessing").is_dir()
        labels = (tifffile.imread(root / image)[1] > 100).astype(np.int32)
        assert np.array_equal(tifffile.imread(masks / "Cells" / image), labels)
        _same(session, out, tmp_path, image, list(declared))  # its masks are there now
    assert len(list((tmp_path / "segmented").iterdir())) == 2


def test_a_mask_already_there_is_used_only_when_cellpose_made_it(tmp_path, stub):
    """After a stop, the masks made before it are used; a file of somebody else never silently."""
    root, out, masks = _segmented(tmp_path, CELLS)

    def opened():
        return FieldSession(out, {"Cells": "cellpose"}, segmented_folder=tmp_path / "segmented")

    for image in (NEW, OTHER):
        _image(root / image, 99)
    opened().register(NEW, tmp_path / "a", settle_seconds=0)
    calls = len(stub.calls)
    first = "ctrl/repeat_1/image_01.tif"
    for number, image in enumerate((NEW, first)):
        again = opened().register(image, tmp_path / f"b{number}", settle_seconds=0)
        assert again.segmented is None
    assert len(stub.calls) == calls

    _mask(masks / "Cells" / OTHER)
    _mask(masks / "Cells" / NEW)
    before = _files(masks)
    for image in (OTHER, NEW):
        call = partial(opened().register, image, tmp_path / "c", settle_seconds=0)
        assert "neither used nor replaced" in str(_refused(call, "mask_already_there"))
    assert _files(masks) == before and not (tmp_path / "c").exists()


def test_an_image_saved_again_while_cellpose_works_is_refused(tmp_path, stub):
    root, out, _ = _segmented(tmp_path, CELLS)
    session = FieldSession(out, {"Cells": "cellpose"}, segmented_folder=tmp_path / "segmented")
    _image(root / NEW, 99)

    def labels(stack):
        os.utime(root / NEW, (1, 1))
        return np.zeros(np.asarray(stack)[0].shape, np.int32)

    stub.labels = labels
    refused = _refused(
        lambda: session.register(NEW, tmp_path / "a", settle_seconds=0), "field_still_written"
    )
    assert NEW.split("/")[-1] in str(refused)


def _taken_again(root, masks, session, tmp_path):
    """Check that the old mask is refused and kept, and that the advice gives the new one."""
    mask, before = masks / "Cells" / NEW, _files(masks)
    call = partial(session.register, NEW, tmp_path / "again", settle_seconds=0)
    refused = _refused(call, "mask_already_there")
    assert "the image changed since the mask was made" in refused.message
    assert str(mask) in refused.message and "Move this mask file away" in refused.action
    assert _files(masks) == before and not (tmp_path / "again").exists()
    mask.rename(tmp_path / "old_mask.tif")
    assert call().segmented > 0
    labels = (tifffile.imread(root / NEW)[1] > 100).astype(np.int32)
    assert np.array_equal(tifffile.imread(mask), labels)
    assert not np.array_equal(tifffile.imread(tmp_path / "old_mask.tif"), labels)
    shutil.rmtree(tmp_path / "again")
    assert call().segmented is None  # its new mask is used


def _session(tmp_path):
    root, out, masks = _segmented(tmp_path, CELLS)
    folder = tmp_path / "segmented"
    return root, masks, FieldSession(out, {"Cells": "cellpose"}, segmented_folder=folder)


def test_a_field_taken_again_never_gets_the_mask_of_the_old_image(tmp_path, stub):
    root, masks, session = _session(tmp_path)
    _image(root / NEW, 1)
    session.register(NEW, tmp_path / "a", settle_seconds=0)
    _image(root / NEW, 2)
    _taken_again(root, masks, session, tmp_path)


def test_a_field_saved_again_while_cellpose_works_never_gets_that_mask(tmp_path, stub):
    root, masks, session = _session(tmp_path)
    _image(root / NEW, 1)
    normal = stub.labels

    def labels(stack):
        found = normal(stack)
        _image(root / NEW, 2)
        return found

    stub.labels = labels
    call = partial(session.register, NEW, tmp_path / "a", settle_seconds=0)
    _refused(call, "field_still_written")
    stub.labels = normal
    _taken_again(root, masks, session, tmp_path)


def test_a_first_image_that_changed_never_gets_its_old_mask(tmp_path, stub):
    """Its mask names the experiment's own run, which has no record of one field beside it."""
    root, _, session = _session(tmp_path)
    first = "ctrl/repeat_1/image_01.tif"
    _image(root / first, 50)
    call = partial(session.register, first, tmp_path / "a", settle_seconds=0)
    assert "changed since" in _refused(call, "mask_already_there").message


@pytest.mark.parametrize("damage", ["removed", "damaged", "of another image"])
def test_a_mask_whose_run_says_nothing_of_the_image_is_refused(tmp_path, stub, damage):
    root, _, session = _session(tmp_path)
    _image(root / NEW, 1)
    session.register(NEW, tmp_path / "a", settle_seconds=0)
    small = tmp_path / "segmented" / "000001"
    if damage == "removed":
        shutil.rmtree(small)
    else:
        text = "{" if damage == "damaged" else '{"image": "other.tif", "size": 1, "mtime_ns": 1}'
        (small / field_session.FIELD_FILENAME).write_text(text, "utf-8")
    call = partial(session.register, NEW, tmp_path / "b", settle_seconds=0)
    assert "no longer says which image" in _refused(call, "mask_already_there").message


def test_the_description_is_read_again_when_it_changed(tmp_path, monkeypatch):
    """Read once for many images; a statement made during the session counts for the next one."""
    root, out = _experiment(tmp_path)
    reads, real = [], field_session.read_source
    monkeypatch.setattr(field_session, "read_source", lambda run: reads.append(1) or real(run))
    session = FieldSession(out)
    for number in (3, 4):
        image = f"treated/repeat_1/image_0{number}.tif"
        _image(root / image, number)
        session.register(image, tmp_path / str(number), settle_seconds=0)
    assert len(reads) == 1
    sizes = (wf.calibration_entry("treated", axis, 0.75, "um") for axis in "XY")
    wf.write_calibration(wf.Calibration(tuple(sizes)), out, experiment_root=root)
    image = "treated/repeat_1/image_05.tif"
    _image(root / image, 5)
    _same(session, out, tmp_path, image)
    assert len(reads) == 2


def test_a_well_added_during_the_session_is_registered(given, tmp_path):
    """Refused until it is described and the experiment is run again, by the same session."""
    root, out, command = given
    run = ["run", str(root), "--output", str(out)]
    assert main([*command, DAY]) == 0 and main(run) == 0
    session = FieldSession(out)
    save(root, "control/day1/A02", 1)
    image, new = "control/day1/A02/f1.ome.tif", tmp_path / "new"
    _refused(lambda: session.register(image, new, settle_seconds=0), "field_not_described")
    assert main([*command, DAY]) == 0 and main(run) == 0
    save(root, "control/day1/A02", 2)
    _same(session, out, tmp_path, "control/day1/A02/f2.ome.tif")


def test_an_experiment_that_cannot_be_read_refuses_until_it_can(tmp_path):
    root, out = _experiment(tmp_path)
    session = FieldSession(out)
    _image(root / NEW, 99)
    file = out / mp.MANIFEST_FILENAME
    file.rename(out / "aside")
    call = partial(session.register, NEW, tmp_path / "a", settle_seconds=0)
    _refused(call, "experiment_not_preprocessed")
    (out / "aside").rename(file)
    assert call().record.is_file()


def test_a_statement_written_while_it_is_read_is_read_again(tmp_path, monkeypatch):
    root, out = _experiment(tmp_path)
    states = iter([("old",), ("new",)])
    monkeypatch.setattr(field_session, "source_state", lambda run: next(states, ("new",)))
    session = FieldSession(out)
    assert session._read is None
    _image(root / NEW, 99)
    session.register(NEW, tmp_path / "a", settle_seconds=0)
    assert session._read[0] == ("new",)


def test_the_pixels_are_read_once(tmp_path, stub, monkeypatch):
    """Also when Cellpose makes the mask between two small runs; again for a new file."""
    root, out, _ = _segmented(tmp_path, CELLS)
    session = FieldSession(out, {"Cells": "cellpose"}, segmented_folder=tmp_path / "segmented")
    read, real = [], resume._read_file
    monkeypatch.setattr(resume, "_read_file", lambda *a, **k: read.append(1) or real(*a, **k))
    for number, image in enumerate((NEW, OTHER), 1):
        _image(root / image, number)
        session.register(image, tmp_path / str(number), settle_seconds=0)
        assert len(read) == number


def test_a_declaration_that_cannot_work_is_refused_at_the_start(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS)
    with pytest.raises(ValueError, match="cellpose, folder"):
        FieldSession(out, {"Cells": "by hand"})
    with pytest.raises(ValueError, match="segmented_folder"):
        FieldSession(out, {"Cells": "cellpose"})
    _refused(lambda: FieldSession(out, {"Nuclei": "folder"}), "mask_not_described")
    shutil.rmtree(masks)
    with pytest.raises(FieldRefused):
        FieldSession(out, {"Cells": "folder"})
    assert field_source.source_state(out) == FieldSession(out).state()
