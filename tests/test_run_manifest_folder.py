"""A folder named ``run_manifest.json`` in the output folder is a refusal, never a raw crash.

``run``, ``masks`` and ``convert`` (with or without ``--log``) raised ``IsADirectoryError``.
Readers now take the folder as an unreadable manifest (as a corrupt one: ``masks`` and
``convert`` go on without the earlier run, ``RunInputs.open`` raises ``ManifestFormatError``);
``run``, which would have to replace it, refuses with ``run_manifest_not_a_file`` before
anything is written.
"""

import os

import pytest

from described_tree import main_described
from morphobricks_preprocessing import run_experiment
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.manifest import (
    MANIFEST_FILENAME,
    ManifestFormatError,
    read_manifest,
)
from morphobricks_preprocessing.run import pipeline
from morphobricks_preprocessing.run.execution import read_execution
from morphobricks_preprocessing.run.reuse import recorded_generation
from morphobricks_preprocessing.run_inputs import RunInputs
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(
        tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",), design=True
    )


def _replace_manifest(clean, kind):
    path = clean.output / MANIFEST_FILENAME
    path.unlink()
    if kind == "folder":
        path.mkdir()
        (path / "kept.txt").write_text("user data")
    else:
        path.write_text("{not json")
    return path


def _snapshot(output):
    return {
        p.relative_to(output).as_posix(): p.read_bytes()
        for p in sorted(output.rglob("*"))
        if p.is_file()
    }


def _run(clean, tmp_path, *more):
    return ["run", str(clean.experiment), "--output", str(clean.output), *more]


def _masks(clean, tmp_path, *more):
    args = ["masks", str(clean.experiment), "--output", str(clean.output)]
    return [*args, "--masks", str(clean.masks), *more]


def _convert(clean, tmp_path, *more):
    copies = tmp_path / "copies"
    args = ["convert", str(clean.experiment), "--to", str(copies), "--axes", "YX"]
    return [*args, "--output", str(clean.output), *more]


@pytest.mark.parametrize("log", [False, True], ids=["no-log", "log"])
def test_run_refuses_a_folder_at_the_manifest_and_writes_nothing(clean, tmp_path, capsys, log):
    folder = _replace_manifest(clean, "folder")
    before = _snapshot(clean.output)
    more = ["--log", str(tmp_path / "run.log")] if log else []
    assert main_described(_run(clean, tmp_path, *more)) == 1
    out = capsys.readouterr().out
    assert "holds a folder named run_manifest.json" in out
    assert "Nothing was read or written" in out
    assert folder.is_dir() and (folder / "kept.txt").read_text() == "user data"
    assert _snapshot(clean.output) == before  # no lock, report or publication left


@pytest.mark.parametrize("command", [_masks, _convert])
@pytest.mark.parametrize("log", [False, True], ids=["no-log", "log"])
def test_masks_and_convert_read_a_folder_as_an_unreadable_manifest(
    clean, tmp_path, capsys, command, log
):
    # In the output folder: the only log place when the manifest cannot be read (pb L3).
    more = ["--log", str(clean.output / "out.log")] if log else []
    _replace_manifest(clean, "corrupt")
    corrupt = main_described(command(clean, tmp_path / "a", *more))
    _replace_manifest(clean, "folder")
    assert main_described(command(clean, tmp_path / "b", *more)) == corrupt == 0


def test_the_python_run_refuses_it_too(clean):
    _replace_manifest(clean, "folder")
    result = run_experiment(clean.experiment, output_folder=clean.output)
    assert not result.written
    assert [i.code for i in result.issues] == ["run_manifest_not_a_file"]


def test_readers_raise_the_unreadable_manifest_error(clean):
    path = _replace_manifest(clean, "folder")
    with pytest.raises(ManifestFormatError, match="it is a folder"):
        read_manifest(path)
    with pytest.raises(ManifestFormatError, match="it is a folder"):
        RunInputs.open(clean.output)
    assert recorded_generation(clean.output) not in ("", None)  # never equal to a SHA-256


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="this system has no named pipes")
def test_a_named_pipe_at_the_manifest_is_refused_never_waited_on(clean, tmp_path, capsys):
    """Reading a pipe nobody writes to blocks for ever (#674)."""
    path = clean.output / MANIFEST_FILENAME
    path.unlink()
    os.mkfifo(path)
    before = sorted(p.name for p in clean.output.iterdir())
    assert main_described(_run(clean, tmp_path)) == 1
    out = capsys.readouterr().out
    assert "not a regular file, named run_manifest.json" in out
    assert "Nothing was read or written" in out
    assert sorted(p.name for p in clean.output.iterdir()) == before
    with pytest.raises(ManifestFormatError, match="not a regular file"):
        read_manifest(path)
    assert recorded_generation(clean.output) not in ("", None)


def test_a_folder_made_at_the_manifest_during_a_run_stops_the_publication(clean, monkeypatch):
    """It appeared after the check, so the commit met it: ``IsADirectoryError`` before (#674)."""
    path = clean.output / MANIFEST_FILENAME
    path.unlink()
    write = pipeline.write_run_page

    def folder_appears(*args, **kwargs):
        write(*args, **kwargs)
        path.mkdir()
        (path / "kept.txt").write_text("user data")

    monkeypatch.setattr(pipeline, "write_run_page", folder_appears)
    table = (clean.output / "plane_histograms.parquet").read_bytes()
    result = run_experiment(clean.experiment, AxisMapping("YX", "YX"), output_folder=clean.output)
    assert not result.written
    issue = next(i for i in result.issues if i.is_error)
    assert issue.code == "run_manifest_not_a_file" and "Nothing was published" in issue.message
    assert (path / "kept.txt").read_text() == "user data"
    assert (clean.output / "plane_histograms.parquet").read_bytes() == table
    assert not (clean.output / ".publish").exists()


def test_the_execution_record_of_a_folder_manifest_is_none(clean):
    _replace_manifest(clean, "folder")
    assert read_execution(clean.output) is None
