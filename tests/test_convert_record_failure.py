"""A conversion record that cannot be written rolls the conversion back (issue #442).

Before, the copies were moved into place and then the record write raised a raw ``OSError``:
the copies stayed without a record, and every later conversion refused them as
``copy_folder_not_empty``.
"""

import errno

import pytest

import morphobricks_preprocessing._io as io_module
import morphobricks_preprocessing.conversion as conversion_module
from morphobricks_preprocessing import CONVERSION_RECORD_FILENAME, convert_experiment
from morphobricks_preprocessing.conversion_record import ConversionRecord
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
    else:  # in write_text_atomic, after the temporary file is written, before its rename
        monkeypatch.setattr(io_module, "give_output_mode", _raising(PermissionError("denied")))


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
