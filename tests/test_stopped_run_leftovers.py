"""Temporary files that a killed run left in the output folder are removed (issue #863)."""

from __future__ import annotations

import subprocess
import sys
import textwrap

import pytest

from morphobricks_preprocessing._io import write_text_atomic
from morphobricks_preprocessing.discovery_report import REPORT_FILENAME, REPORT_TEXT_FILENAME
from morphobricks_preprocessing.mask_scan import MASK_REPORT_FILENAME
from morphobricks_preprocessing.run.lock import (
    LOCKED_REPORTS,
    OutputLockedError,
    folder_lock,
    output_lock,
)

KILLED = textwrap.dedent(
    """
    import os, sys
    from morphobricks_preprocessing._io import write_text_atomic
    os.replace = lambda *paths: os._exit(9)  # killed just before the rename
    write_text_atomic(sys.argv[1], "half")
    """
)


def names(folder):
    return sorted(path.name for path in folder.iterdir())


def test_the_names_are_those_of_the_reports():
    assert LOCKED_REPORTS == (REPORT_FILENAME, REPORT_TEXT_FILENAME, MASK_REPORT_FILENAME)


@pytest.mark.parametrize("name", LOCKED_REPORTS)
def test_what_a_killed_writer_left_is_removed_under_the_lock(tmp_path, name):
    write_text_atomic(tmp_path / name, "whole")
    done = subprocess.run([sys.executable, "-c", KILLED, str(tmp_path / name)], check=False)
    assert done.returncode == 9 and len(names(tmp_path)) == 2, names(tmp_path)
    with output_lock(tmp_path):
        assert [n for n in names(tmp_path) if not n.endswith(".lock")] == [name]
    assert (tmp_path / name).read_text() == "whole"


def test_nothing_else_is_removed(tmp_path):
    """Another name, a folder and a link keep their place: only the exact name of a file is ours."""
    kept = [
        ".discovery_report.json.abcd1234.tmp",
        ".discovery_report.json.ABCD1234.tmp.json",
        ".discovery_report.json.abcd12345.tmp.json",
        ".my_report.json.abcd1234.tmp.json",
        "discovery_report.json.abcd1234.tmp.json",
        ".run_manifest.json.abcd1234.tmp.json",
        ".discovery_report.json.abcd1234.tmp.json.bak",
    ]
    for name in kept:
        (tmp_path / name).write_text("x")
    (tmp_path / ".discovery_report.json.folder12.tmp.json").mkdir()
    (tmp_path / ".discovery_report.json.link1234.tmp.json").symlink_to(tmp_path / kept[0])
    before = names(tmp_path)
    with output_lock(tmp_path):
        pass
    assert names(tmp_path) == before


def test_a_locked_folder_and_a_copy_tree_are_left_alone(tmp_path):
    left = tmp_path / ".discovery_report.json.abcd1234.tmp.json"
    left.write_text("x")
    with folder_lock(tmp_path):  # a conversion's folder, or another run at work
        with pytest.raises(OutputLockedError), output_lock(tmp_path):
            pass
        assert left.exists()
