"""A conversion record that cannot be written rolls the conversion back (issue #442).

Before, the copies were moved into place and then the record write raised a raw ``OSError``:
the copies stayed without a record, and every later conversion refused them as
``copy_folder_not_empty``.
"""

import errno
import os
from pathlib import Path

import pytest

import morphobricks_preprocessing.conversion as conversion_module
import morphobricks_preprocessing.conversion_write as write_module
from morphobricks_preprocessing import CONVERSION_RECORD_FILENAME, convert_experiment
from morphobricks_preprocessing.conversion_record import ConversionRecord
from morphobricks_preprocessing.conversion_write import WORK_FOLDER
from test_convert_run import SWAPPED, swapped_experiment


def codes(issues):
    return [issue.code for issue in issues]


def tree(folder):
    """Every file below ``folder`` with its bytes."""
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def fail_record_write(monkeypatch, where):
    """Make writing the conversion record fail at ``where``."""
    if where == "write":
        error = OSError(errno.ENOSPC, "simulated ENOSPC")
        monkeypatch.setattr(conversion_module, "write_record", _raising(error))
    elif where == "serialise":
        monkeypatch.setattr(ConversionRecord, "to_dict", _raising(ValueError("not serialisable")))
    else:  # the rename onto the record, as on Windows when another program has it open
        real = os.replace

        def denied(source, destination, *args, **kwargs):
            if Path(destination).name == CONVERSION_RECORD_FILENAME:
                raise PermissionError("denied")
            return real(source, destination, *args, **kwargs)

        monkeypatch.setattr(os, "replace", denied)


def _raising(error):
    def fail(*args, **kwargs):
        raise error

    return fail


WHERE = ["write", "serialise", "rename"]


@pytest.mark.parametrize("where", WHERE)
def test_a_failed_record_write_removes_the_copies_and_the_retry_works(tmp_path, monkeypatch, where):
    exp, copies = swapped_experiment(tmp_path / "exp"), tmp_path / "copies"
    fail_record_write(monkeypatch, where)
    result = convert_experiment(exp, SWAPPED, copies)
    monkeypatch.undo()
    assert not result.written
    assert codes(result.issues) == ["conversion_record_not_written"]
    assert result.issues[0].paths == (CONVERSION_RECORD_FILENAME,)
    assert list(copies.iterdir()) == [], "no copy, no folder, no record, no lock"
    retry = convert_experiment(exp, SWAPPED, copies)
    assert retry.written, retry.issues
    assert (copies / CONVERSION_RECORD_FILENAME).is_file()


@pytest.mark.parametrize("where", WHERE)
def test_a_failed_record_write_keeps_an_earlier_conversion_byte_for_byte(
    tmp_path, monkeypatch, where
):
    exp, copies = tmp_path / "exp", tmp_path / "copies"
    swapped_experiment(exp, names=("ctrl/r1/a.tif", "drug/r1/a.tif"))
    assert convert_experiment(exp, SWAPPED, copies).written
    before = tree(copies)
    swapped_experiment(exp, names=("ctrl/r2/b.tif", "drug/r2/b.tif"))  # in new folders
    fail_record_write(monkeypatch, where)
    result = convert_experiment(exp, SWAPPED, copies)
    monkeypatch.undo()
    assert not result.written
    assert codes(result.issues) == ["conversion_record_not_written"]
    assert tree(copies) == before
    assert not (copies / "ctrl/r2").exists(), "the folders this conversion made are removed"
    retry = convert_experiment(exp, SWAPPED, copies)
    assert retry.written, retry.issues
    assert retry.converted == ("ctrl/r2/b.tif", "drug/r2/b.tif")
    assert set(retry.reused) == {"ctrl/r1/a.tif", "drug/r1/a.tif"}


def test_an_interruption_once_the_record_is_in_place_keeps_the_copies(tmp_path, monkeypatch):
    # Review of #442: the new record names the copies, so removing them would leave a record
    # describing copies that are gone, and the next conversion would refuse the folder.
    exp, copies = swapped_experiment(tmp_path / "exp"), tmp_path / "copies"
    real = conversion_module.write_record

    def interrupted(*args, **kwargs):
        real(*args, **kwargs)
        raise KeyboardInterrupt

    monkeypatch.setattr(conversion_module, "write_record", interrupted)
    with pytest.raises(KeyboardInterrupt):
        convert_experiment(exp, SWAPPED, copies)
    monkeypatch.undo()
    names = {p.relative_to(copies).as_posix() for p in copies.rglob("*") if p.is_file()}
    assert names == {CONVERSION_RECORD_FILENAME, "ctrl/r1/a.tif", "ctrl/r1/b.tif", "drug/r1/a.tif"}
    retry = convert_experiment(exp, SWAPPED, copies)
    assert retry.written, retry.issues
    assert retry.converted == () and len(retry.reused) == 3


@pytest.mark.parametrize("which", [1, 2])
def test_an_interruption_right_after_a_copy_is_moved_leaves_no_unrecorded_copy(
    tmp_path, monkeypatch, which
):
    # Review pa I3: the copy was renamed into place, then added to the roll-back list; an
    # interruption in between left it in the copy tree, named by no record.
    exp, copies = swapped_experiment(tmp_path / "exp"), tmp_path / "copies"
    real, moved = os.replace, []

    def interrupted(source, destination, *args, **kwargs):
        real(source, destination, *args, **kwargs)
        if WORK_FOLDER in Path(source).parts:
            moved.append(destination)
            if len(moved) == which:
                raise KeyboardInterrupt

    monkeypatch.setattr(write_module.os, "replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        convert_experiment(exp, SWAPPED, copies)
    monkeypatch.undo()
    assert len(moved) == which and not any(Path(p).exists() for p in moved)
    assert tree(copies) == {}, "no copy, no record, no work folder"
    retry = convert_experiment(exp, SWAPPED, copies)
    assert retry.written, retry.issues
    assert len(retry.converted) == 3


def test_a_file_that_is_not_the_moved_copy_is_never_rolled_back(tmp_path, monkeypatch):
    # The roll-back removes a final path only when it is the copy this conversion moved
    # there: interrupted before the move, the path holds whatever else is there.
    exp, copies = swapped_experiment(tmp_path / "exp"), tmp_path / "copies"
    real = os.replace

    def interrupted(source, destination, *args, **kwargs):
        if WORK_FOLDER in Path(source).parts:
            Path(destination).write_bytes(b"someone else's file")
            raise KeyboardInterrupt
        return real(source, destination, *args, **kwargs)

    monkeypatch.setattr(write_module.os, "replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        convert_experiment(exp, SWAPPED, copies)
    monkeypatch.undo()
    assert list(tree(copies).values()) == [b"someone else's file"]
