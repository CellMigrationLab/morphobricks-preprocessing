"""The report page's card on images in a format that is not read."""

from __future__ import annotations

from dataclasses import replace

import pytest

from morphobricks_preprocessing.report_page_actions import actions
from morphobricks_preprocessing.report_page_sections import is_note
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.report_page_unread import unread_card
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_clean_run(tmp_path_factory.mktemp("unread"), axes="YX", shape=(32, 32))
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def left_out(inputs, *paths):
    issue = {"code": "non_tiff_file", "severity": "warning", "message": "Left out.", "action": "",
             "paths": list(paths)}  # fmt: skip
    return replace(inputs, run_report={"issues": [issue], "excluded": []})


def test_a_slide_scan_that_is_not_read_is_named_as_missing(inputs):
    page = left_out(inputs, "a/slide.NDPI", "README.md")
    (found,) = unread_card(page)
    assert not is_note(found)
    assert found.title == (
        "1 image or slide file could not be read and is missing from this run (.ndpi)"
    )
    assert "a/slide.NDPI" in found.body and "README" not in found.body
    assert "1 other file left out is no image." in found.found
    titles = [a.title for a in actions(page)]
    assert found.title in titles
    assert "Files that are not images were left out" not in titles  # said once, on one card


def test_files_that_are_no_images_stay_a_note(inputs):
    page = left_out(inputs, "README.md", "make.py")
    assert unread_card(page) == []
    (note,) = [a for a in actions(page) if a.title.startswith("Files that are not images")]
    assert is_note(note)
    assert unread_card(replace(inputs, run_report=None)) == []
