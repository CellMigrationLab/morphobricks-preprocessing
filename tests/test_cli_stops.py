"""A command that cannot go on says so in one sentence, without a traceback."""

import errno
import os

import numpy as np
import pytest

from described_tree import main_described
from morphobricks_preprocessing import printed_commands
from morphobricks_preprocessing.run import generation, resume
from tiff_tree import write_data


@pytest.fixture
def command(tmp_path):
    root = tmp_path / "exp"
    for seed, rel in enumerate(["ctrl/day1/a.tif", "drug/day1/a.tif"]):
        data = np.random.default_rng(seed).integers(0, 200, (6, 8), dtype=np.uint8)
        write_data(root / rel, data, "YX")
    return ["run", str(root), "--output", str(tmp_path / "out"), "--axes", "YX"]


def _stops(monkeypatch, module, name, error):
    def stop(*args, **kwargs):
        raise error

    monkeypatch.setattr(module, name, stop)


def test_a_result_file_held_by_another_program_is_one_message(command, monkeypatch, capsys):
    real = os.replace

    def held(source, target):  # as Windows refuses to replace a file Excel holds open
        if str(source).endswith(os.path.join(".publish", "image_qc.csv")):  # the move
            raise PermissionError(errno.EACCES, "Access is denied", str(target))
        real(source, target)

    monkeypatch.setattr(generation.os, "replace", held)
    assert main_described(command) == 1
    out, err = capsys.readouterr()
    assert "Close programs using the output files and run again" in out
    assert "Traceback" not in out + err


def test_ctrl_c_is_one_sentence(command, monkeypatch, capsys):
    _stops(monkeypatch, resume, "stage_file", KeyboardInterrupt())
    assert main_described(command) == 130
    out, err = capsys.readouterr()
    assert out.endswith("Stopped before finishing: run the same command again.\n")
    assert "Traceback" not in out + err


def _not_found(length):
    return FileNotFoundError(errno.ENOENT, "No such file or directory", "x" * length)


def test_a_path_too_long_for_windows_says_so(command, monkeypatch, capsys):
    monkeypatch.setattr(printed_commands, "_windows", lambda: True)  # Windows without long paths
    _stops(monkeypatch, resume, "stage_file", _not_found(280))
    assert main_described(command) == 1
    assert "longer path than Windows allows" in capsys.readouterr().out


@pytest.mark.parametrize(("windows", "error"), [(False, _not_found(280)), (True, _not_found(20))])
def test_another_missing_file_is_raised_as_it_is(command, monkeypatch, windows, error):
    monkeypatch.setattr(printed_commands, "_windows", lambda: windows)
    monkeypatch.setattr(os.path, "abspath", os.fspath)
    _stops(monkeypatch, resume, "stage_file", error)
    with pytest.raises(FileNotFoundError):
        main_described(command)
