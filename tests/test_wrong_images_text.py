"""An image with another number of channels, or a damaged one: the image and what to do are named.

From the first user's test of 0.12.0. The printed ``--exclude`` option is pasted, as a user does.
"""

from __future__ import annotations

import os
import shlex

import pytest

from morphobricks_preprocessing.cli import main
from test_python_api import _ome, experiment

ODD = "ctrl/repeat_1/image_01.tif"
STATED = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]
STATED += ["--confirmed-on", "2026-12-27", "--publish"]


@pytest.fixture
def described(tmp_path):
    """Two conditions of two images, described; the output folder is the default one."""
    root = experiment(tmp_path / "my images")
    assert main(["describe", str(root), *STATED]) == 0
    return root


def exclude_option(text):
    """Return the arguments of the ``--exclude`` line, as the shell would split it."""
    line = next(line for line in text.splitlines() if line.strip().startswith("--exclude"))
    return [word.strip('"') for word in shlex.split(line, posix=os.name != "nt")]


def test_an_image_with_another_number_of_channels_is_named_with_what_to_do(described, capsys):
    _ome(described / ODD, ("DAPI", "Actin", "Mito"), seed=1)
    capsys.readouterr()
    assert main(["run", str(described)]) == 1
    said = capsys.readouterr().out
    assert f"{ODD}): channel_count: expected 2 channels (DNA, ACTIN), found 3 channels" in said
    assert "export it again" in said
    assert exclude_option(said) == ["--exclude", ODD]
    assert main(["run", str(described), *exclude_option(said)]) == 0
