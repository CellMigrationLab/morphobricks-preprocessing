"""A run into the folder of an older, unread run says what is not taken over, without a traceback.

Reviewed on #943: an image the old run left out was analysed again with nothing but a line in the
report. The code is the readers' own, ``RUN_FOLDER_VERSION``, here as a warning.
"""

import html
import json
import subprocess
import sys

import pytest

from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.discovery_report import REPORT_FILENAME
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.run.newer_run import older_run_issues
from morphobricks_preprocessing.run.preflight import preflight
from morphobricks_preprocessing.testing import make_clean_run
from test_notebook_check_save import answer_all, exp, opened, saved_nb  # noqa: F401

CODE = "RUN_FOLDER_VERSION"
SAID = "holds a run of another version of the program"
NOT_TAKEN = "Its axes, excluded images, masks folder and settings are not used"


@pytest.fixture(params=["5", "6", "7"])
def old(tmp_path, request):
    """Return a run of an older version that left out one image and has masks."""
    clean = make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",))
    left_out = json.loads((clean.output / MANIFEST_FILENAME).read_text(encoding="utf-8"))
    image = left_out["files"][0]["relative_path"]
    arguments = ["--output", str(clean.output), "--exclude", image]
    assert main(["run", str(clean.experiment), *arguments]) == 0
    data = make_older(clean.output, request.param)
    assert data["masks"] and image in json.dumps(data["settings"])
    return clean


def make_older(output, version="5"):
    """Record an older version in the output folder's run manifest; return what it recorded."""
    path = output / MANIFEST_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "manifest_version": version}), encoding="utf-8")
    return data


def _said(capsys):
    printed = capsys.readouterr()
    text = printed.out + printed.err
    assert "Traceback" not in text
    return " ".join(text.split())


def test_run_warns_on_the_screen_and_in_the_report(old, capsys):
    version = json.loads((old.output / MANIFEST_FILENAME).read_text("utf-8"))["manifest_version"]
    assert main(["run", str(old.experiment), "--output", str(old.output)]) == 0
    said = _said(capsys)
    assert SAID in said and f"version {version}" in said and NOT_TAKEN in said
    report = json.loads((old.output / REPORT_FILENAME).read_text(encoding="utf-8"))
    [issue] = [i for i in report["issues"] if i["code"] == CODE]
    assert issue["severity"] == "warning" and NOT_TAKEN in issue["message"]
    assert "Give everything else again" in issue["action"]
    page = (old.output / "report.html").read_text(encoding="utf-8")
    assert "masks folder and settings are not used" in " ".join(page.split())
    capsys.readouterr()
    assert main(["run", str(old.experiment), "--output", str(old.output)]) == 0
    assert SAID not in _said(capsys)  # the folder now holds a current run


@pytest.mark.parametrize("command", ["check", "masks", "declare-masks"])
def test_the_other_commands_warn_too(old, capsys, command):
    given = {
        "check": [str(old.experiment)],
        "masks": [str(old.experiment), "--masks", str(old.masks)],
        "declare-masks": ["--masks", str(old.masks), "--ignore", "Other"],
    }[command]
    main([command, *given, "--output", str(old.output)])
    said = _said(capsys)
    assert SAID in said and NOT_TAKEN in said


def test_the_mask_step_prints_no_traceback(old):
    # In a process of its own: pytest's log handler keeps a logged traceback off the screen.
    given = [str(old.experiment), "--output", str(old.output), "--masks", str(old.masks)]
    module = "morphobricks_preprocessing"
    done = subprocess.run(
        [sys.executable, "-m", module, "masks", *given], capture_output=True, text=True, check=False
    )
    said = " ".join((done.stdout + done.stderr).split())
    assert SAID in said and NOT_TAKEN in said
    assert "Traceback" not in said and "could not be written again" not in said
    assert "can now be used" not in said and "Run preprocessing again before you use" in said


def test_the_notebook_says_it_in_the_open_beside_the_run_button(exp):  # noqa: F811
    from morphobricks_preprocessing import notebook_style as ui

    saved_nb(exp).run()
    out = exp[2]
    make_older(out)
    nb = opened(*exp)
    run_page = next(page for page in nb._stepper.pages if nb.run_button in _open(page, ui))
    assert nb.run_blocker in _open(run_page, ui)  # in no fold, unlike the messages of step 1
    assert NOT_TAKEN in html.unescape(nb.run_blocker.value)
    answer_all(nb)
    nb.run()
    assert json.loads((out / MANIFEST_FILENAME).read_text("utf-8"))["manifest_version"] != "5"
    assert NOT_TAKEN not in html.unescape(nb.run_blocker.value)


def _open(widget, ui):
    """Return the widgets shown inside ``widget``, but for those of a closed fold."""
    from ipywidgets import Accordion

    found = [widget]
    if not (isinstance(widget, Accordion) and widget.selected_index is None):
        for child in getattr(widget, "children", ()):
            if ui.is_visible(child):
                found += _open(child, ui)
    return found


def test_the_folder_check_of_the_notebook_holds_the_warning(old):
    [issue] = [i for i in preflight(old.experiment, old.output).issues if i.code == CODE]
    assert not issue.is_error


@pytest.mark.parametrize("text", [None, "{", "[]", "{}"])
def test_no_run_or_an_unreadable_one_is_no_older_run(tmp_path, text):
    if text is not None:
        (tmp_path / MANIFEST_FILENAME).write_text(text, encoding="utf-8")
    assert older_run_issues(tmp_path) == []
