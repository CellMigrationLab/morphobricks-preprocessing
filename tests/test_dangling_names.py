"""A file made exclusively is never made through a dangling link, on Windows either.

``O_CREAT | O_EXCL`` refuses a link on POSIX. Windows follows a dangling one and creates its
target, so a file landed outside the folder it was written to: every exclusive create in a
folder others can write to asks ``new_name`` first.
"""

import pytest

from morphobricks_preprocessing import entry_record
from morphobricks_preprocessing._io import new_name
from morphobricks_preprocessing.lock_file import LockHeldError, exclusive_lock
from morphobricks_preprocessing.run.staging import STAGING_FOLDER
from morphobricks_preprocessing.run.volume_staging import (
    VOLUMES_FOLDER,
    StagedPicture,
    StagedVolume,
    load_staged_volumes,
    stage_volume,
)
from morphobricks_preprocessing.segmentation_handoff import _publish
from morphobricks_preprocessing.segmentation_record import SegmentationError


@pytest.fixture
def link(tmp_path):
    """Return a function that makes a dangling link of a name; its target must stay absent."""
    target = tmp_path / "outside"
    (tmp_path / "folder").mkdir()

    def make(name):
        path = tmp_path / "folder" / name
        try:
            path.symlink_to(target)
        except OSError:  # Windows: only with administrator rights or in developer mode
            pytest.skip("symbolic links cannot be made here")
        return path

    yield make
    assert not target.exists()


def test_a_new_name_is_refused_when_anything_is_there(link, tmp_path):
    assert new_name(tmp_path / "free") == tmp_path / "free"
    for taken in (tmp_path / "folder", link("a")):
        with pytest.raises(FileExistsError):
            new_name(taken)


def test_a_lock_is_not_taken_through_a_dangling_link(link):
    path = link("run.lock")
    with pytest.raises(LockHeldError), exclusive_lock(path):
        pytest.fail("the lock was taken")
    assert path.is_symlink()


def test_an_entry_record_is_not_written_through_a_dangling_link(link, monkeypatch):
    path = link(entry_record.ENTRY_FILENAME)
    monkeypatch.setattr(entry_record, "_checked", lambda data, path: None)
    with pytest.raises(FileExistsError):
        entry_record.write_entry_record(path.parent, {})
    assert path.is_symlink()


def test_a_mask_does_not_claim_a_dangling_link(link, tmp_path):
    path, finished = link("mask.tif"), tmp_path / "finished.tif"
    finished.write_bytes(b"mask")
    with pytest.raises(SegmentationError, match="nothing was replaced"):
        _publish(finished, path, False, "The mask")
    assert path.is_symlink()


@pytest.mark.parametrize("before", [None, b"kept"], ids=["dangling", "existing"])
def test_a_staged_picture_replaces_a_link_and_not_its_target(tmp_path, before):
    """A leftover of an interrupted run is replaced, so a link there is too, not refused."""
    picture = StagedPicture("xy", 0, "DNA", b"picture", None)
    volume = StagedVolume("a.ome.tif", {}, {}, (picture,), None)
    stage_volume(tmp_path, volume)
    (path,) = (tmp_path / STAGING_FOLDER / VOLUMES_FOLDER).glob("*.png")
    outside = tmp_path / "outside"
    path.unlink()
    if before is not None:
        outside.write_bytes(before)
    try:
        path.symlink_to(outside)
    except OSError:
        pytest.skip("symbolic links cannot be made here")
    stage_volume(tmp_path, volume)
    assert not path.is_symlink() and path.read_bytes() == b"picture"
    assert (outside.read_bytes() if outside.exists() else None) == before
    assert load_staged_volumes(tmp_path) == ({"a.ome.tif": volume}, {})
