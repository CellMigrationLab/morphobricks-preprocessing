"""#673: a folder at the description's or the records file's path is named in words.

``morphobricks.toml`` or ``morphobricks.records.jsonl`` in the output folder as a folder gave the
structured refusal ``description_unreadable`` with a message ending "[Errno 21] Is a directory".
The code is kept; the message says the file is a folder, as ``run_manifest_not_a_file`` does.
"""

import pytest

from described_tree import main_described
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME, RECORDS_FILENAME
from morphobricks_preprocessing.run.description_run import load_description
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), design=True)


def _as_folder(path):
    if path.exists():
        path.unlink()
    path.mkdir()
    (path / "kept.txt").write_text("user data")
    return path


@pytest.mark.parametrize("name", [DESCRIPTION_FILENAME, RECORDS_FILENAME])
def test_a_folder_at_a_description_file_is_named_in_words(clean, name):
    folder = _as_folder(clean.output / name)
    found, issues = load_description(clean.output)
    assert found is None
    (issue,) = issues
    assert issue.code == "description_unreadable"
    assert f"{name} in the output folder is a folder, not a file" in issue.message
    assert "Errno" not in issue.message and issue.message.isascii()
    assert issue.paths == (folder.as_posix(),)
    assert "Move or rename that folder" in issue.action
    assert (folder / "kept.txt").read_text() == "user data"


def test_both_folders_are_named(clean):
    for name in (DESCRIPTION_FILENAME, RECORDS_FILENAME):
        _as_folder(clean.output / name)
    (issue,) = load_description(clean.output)[1]
    assert f"{DESCRIPTION_FILENAME} and {RECORDS_FILENAME} in the output folder are folders" in (
        issue.message
    )
    assert len(issue.paths) == 2 and "Move or rename those folders" in issue.action


@pytest.mark.parametrize("name", [DESCRIPTION_FILENAME, RECORDS_FILENAME])
def test_the_command_line_refuses_with_the_words(clean, capsys, name):
    folder = _as_folder(clean.output / name)
    argv = ["run", str(clean.experiment), "--output", str(clean.output)]
    assert main_described(argv) == 1
    out = capsys.readouterr().out
    assert "is a folder, not a file" in out and "Errno" not in out
    assert (folder / "kept.txt").read_text() == "user data"


def _refuse_open(monkeypatch, refused_path, after=None):
    """Make the description reader's ``os.open`` of ``refused_path`` fail with EACCES."""
    import os

    from morphobricks_preprocessing import description_file

    real_open = os.open

    def refused(path, *args, **kwargs):
        if os.fspath(path) == os.fspath(refused_path):
            if after is not None:
                after()
            raise PermissionError(13, "Permission denied", os.fspath(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(description_file.os, "open", refused)


def test_a_refused_stat_gives_the_refusal_not_a_crash(clean, monkeypatch):
    """Review of PR #675: ``is_dir()`` re-raised EACCES from the error handler."""
    from pathlib import Path

    real_lstat, real_stat = Path.lstat, Path.stat

    def refusing(real):
        def call(self, *args, **kwargs):
            if self.name in (DESCRIPTION_FILENAME, RECORDS_FILENAME):
                raise PermissionError(13, "Permission denied", str(self))
            return real(self, *args, **kwargs)

        return call

    def start_refusing():
        monkeypatch.setattr(Path, "lstat", refusing(real_lstat))
        monkeypatch.setattr(Path, "stat", refusing(real_stat))

    _refuse_open(monkeypatch, clean.output / DESCRIPTION_FILENAME, after=start_refusing)
    found, issues = load_description(clean.output)
    assert found is None
    (issue,) = issues
    assert issue.code == "description_unreadable"
    assert "cannot be read" in issue.message and "Permission denied" in issue.message


def test_another_error_is_not_hidden_by_a_records_folder(clean, monkeypatch):
    """A refused description file keeps its own error when the records file is a folder."""
    _as_folder(clean.output / RECORDS_FILENAME)
    _refuse_open(monkeypatch, clean.output / DESCRIPTION_FILENAME)
    (issue,) = load_description(clean.output)[1]
    assert issue.code == "description_unreadable"
    assert "Permission denied" in issue.message and "is a folder" not in issue.message
