"""``--log`` fails closed when its path changes between the check and the opening (#151).

The check (:func:`.log_target.run_log_refusal`) and the opening were two steps: a file that
appeared in between was appended to, and so was a source image when it was a link to one.
"""

import os

import pytest

from described_tree import main_described
from morphobricks_preprocessing import cli
from morphobricks_preprocessing.testing import make_clean_run
from morphobricks_preprocessing.write_target import CHANGED_MEANWHILE, open_checked


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), design=True)


def _after_check(monkeypatch, action):
    """Run ``action`` once, right after the command's first check of its log."""
    check, done = cli._log_refusal, []

    def checked(args):
        why = check(args)
        if not done:
            done.append(True)
            action()
        return why

    monkeypatch.setattr(cli, "_log_refusal", checked)


def _run_with(clean, log):
    return main_described(
        ["run", str(clean.experiment), "--output", str(clean.output), "--log", str(log)]
    )


def test_a_link_to_an_image_made_after_the_check_is_never_written_through(
    clean, tmp_path, monkeypatch, capsys
):
    image, log = clean.experiment / "ctrl/rep1/a.ome.tif", tmp_path / "run.log"
    before = image.read_bytes()
    _after_check(monkeypatch, lambda: log.symlink_to(image))
    assert _run_with(clean, log) == 1
    assert image.read_bytes() == before
    out = capsys.readouterr().out
    assert "was not opened" in out and "Nothing was written" in out


def test_a_file_made_after_the_check_is_never_written_to(clean, tmp_path, monkeypatch, capsys):
    log = tmp_path / "run.log"
    _after_check(monkeypatch, lambda: log.write_text("another program's"))
    assert _run_with(clean, log) == 1
    assert log.read_text() == "another program's"
    assert CHANGED_MEANWHILE in capsys.readouterr().out


def test_an_existing_log_replaced_after_the_check_is_refused(tmp_path):
    log, other = tmp_path / "run.log", tmp_path / "other.txt"
    log.write_text("mine\n")
    other.write_text("not mine\n")
    calls = []

    def refusal():
        if not calls:
            os.replace(other, log)
        calls.append(1)

    assert open_checked(log, refusal) == (None, CHANGED_MEANWHILE)
    assert log.read_text() == "not mine\n"


def test_a_log_refused_once_open_is_not_left_behind(tmp_path):
    """The folder above it became protected: the file made for the log is removed again."""
    log, answers = tmp_path / "run.log", [None, "it is inside the masks folder"]
    assert open_checked(log, lambda: answers.pop(0)) == (None, "it is inside the masks folder")
    assert not log.exists()


def test_a_log_is_created_then_appended_to_also_through_a_link(tmp_path):
    log, link = tmp_path / "run.log", tmp_path / "link.log"
    link.symlink_to(log)  # to a file still to be made, as before
    for path, text in ((link, "one é\n"), (log, "two\n")):
        stream, why = open_checked(path, lambda: None)
        assert why is None
        with stream:
            stream.write(text)
    assert log.read_text(encoding="utf-8") == "one é\ntwo\n"


def test_a_log_named_below_a_file_of_the_run_is_refused_not_a_traceback(clean, capsys):
    report = clean.output / "report.html"
    before = report.read_bytes()
    assert _run_with(clean, report / "run.log") == 1
    assert "log" in capsys.readouterr().out.lower() and report.read_bytes() == before
