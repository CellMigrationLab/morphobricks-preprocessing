"""``check`` takes the earlier run's masks folder and exclusions, as ``run`` does (v0.10.1).

Independent review of v0.10.1: a check of an output folder whose run used ``--masks`` checked
no masks, so it did not check what the next run reads.
"""

import pytest

from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(
        tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",), design=True
    )


def test_check_uses_the_recorded_masks_folder(clean, capsys):
    capsys.readouterr()
    assert main(["check", str(clean.experiment), "--output", str(clean.output)]) == 0
    printed = capsys.readouterr().out
    assert (
        "Checking with what the earlier run used, as the next run will: "
        f"the masks folder {clean.masks.as_posix()}" in printed  # as recorded, with "/"
    )
    assert "Masks: 1 mask type for 4 images" in printed


def test_check_uses_the_recorded_exclusions(clean, capsys):
    command = ["run", str(clean.experiment), "--output", str(clean.output)]
    assert main([*command, "--exclude", "ctrl/rep1/a.ome.tif"]) == 0
    capsys.readouterr()
    assert main(["check", str(clean.experiment), "--output", str(clean.output)]) == 0
    printed = capsys.readouterr().out
    assert "1 excluded image(s)" in printed and "Images to analyse: 3" in printed


def test_a_given_masks_folder_is_used_as_given(clean, capsys):
    capsys.readouterr()
    args = ["check", str(clean.experiment), "--output", str(clean.output)]
    assert main([*args, "--masks", str(clean.masks)]) == 0
    assert "Checking with what the earlier run used" not in capsys.readouterr().out
