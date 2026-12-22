"""The notebook's report link (#573, review B5): a warnings summary, a link and a download.

The run's findings are on its report page; under the run's result the notebook keeps a short
summary of the warnings (no plots), the page's path, and a download of the page that needs no
script, so the page can be reached where the notebook's front end runs no JavaScript.
"""

import pytest

from test_notebook_ui import bright_tree, confirmed

pytest.importorskip("ipywidgets")


def test_the_run_shows_a_summary_a_link_and_a_download(tmp_path):
    out = tmp_path / "out"
    nb = confirmed(bright_tree(tmp_path / "exp"), output_folder=str(out))
    assert nb.run().written
    link = nb.report_link.widget.outputs[0]["data"]["text/html"]
    assert "What the run&#x27;s checks found" in link or "What the run's checks found" in link
    assert "Intensity checks:" in link and "ctrl/rep1/img_5.tif" in link  # the warnings' table
    assert "No warning means none among the checks that could be made" in link
    assert 'download="report.html"' in link and 'href="data:text/html;base64,' in link
    assert str(out / "report.html") in link


def test_the_summary_says_how_many_images_were_not_compared(tmp_path):
    out = tmp_path / "out"
    nb = confirmed(bright_tree(tmp_path / "exp"), output_folder=str(out))
    nb.run_checks.min_images.value = 50
    assert nb.run().written
    link = nb.report_link.widget.outputs[0]["data"]["text/html"]
    assert "images not compared with others: fewer than 50 images" in link  # issue #852
