"""The way out for a plane over the memory limit works as it is written.

A plane compressed in one piece is refused at a small limit; the refusal names a ``convert``
command, and that command, typed as printed, gives a copy that runs at the same small limit.
"""

import shlex

import numpy as np
import pytest
import zarr
from morphobricks_normalization.parquet_io import read_plane_histograms

import morphobricks_preprocessing.over_limit_advice as advice
from described_tree import run_described
from morphobricks_preprocessing import (
    AxisMapping,
    check_planes,
    convert_experiment,
    plane_layout,
)
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.cli_run_options import parse_size
from morphobricks_preprocessing.notebook_run import RUN_DEFAULTS
from morphobricks_preprocessing.notebook_zarr_copy import OPTION_LABEL, WRITE_LABEL
from tiff_tree import write_data

MIB = 2**20
GIB = 2**30
YX = AxisMapping("YX", ("Y", "X"))
SIDE = 1536  # more than one chunk of a copy along each side
LIMIT = 48 * MIB
CODE = "plane_over_memory_limit"


@pytest.fixture
def experiment(tmp_path):
    """One 16-bit image compressed in one strip, in a folder whose name needs quoting."""
    root = tmp_path / "my images"
    data = np.random.default_rng(0).integers(0, 4000, (SIDE, SIDE), dtype=np.uint16)
    write_data(root / "ctrl/rep1/a.tif", data, axes="YX", compression="zlib", rowsperstrip=SIDE)
    return root


def refusal(result):
    """Return the one error of a run or conversion refused for its large planes."""
    (found,) = [issue for issue in result.issues if issue.is_error]
    assert found.code == CODE and not result.written
    return found


def command_in(action):
    (line,) = [line for line in action.splitlines() if "morphobricks-preprocessing convert" in line]
    return shlex.split(line)


def histograms(result):
    records = read_plane_histograms(result.csv_path)
    found = [histogram for record in records for histogram in record.histograms]
    return [(h.pixel_min, h.pixel_max, h.counts.tolist()) for h in found]


def test_the_command_a_refused_run_names_gives_a_copy_that_runs_at_the_same_limit(
    experiment, tmp_path, capsys
):
    found = refusal(
        run_described(experiment, YX, output_folder=tmp_path / "out", memory_limit=LIMIT)
    )
    words = command_in(found.action)
    copies = tmp_path / "my images_zarr"
    assert words[:3] == ["morphobricks-preprocessing", "convert", str(experiment)]
    assert words[words.index("--to") + 1] == str(copies)
    assert words[words.index("--output") + 1] == str(tmp_path / "out")
    need = plane_layout(experiment / "ctrl/rep1/a.tif", YX).memory_estimate
    assert need <= parse_size(words[words.index("--memory-limit") + 1]) < need + MIB

    assert main(words[1:]) == 0, capsys.readouterr()
    (store,) = copies.glob("ctrl/rep1/*.zarr")
    assert zarr.open_group(store, mode="r")["0"].chunks[-2:] == (1024, 1024)
    copied = run_described(copies, YX, output_folder=tmp_path / "of_copy", memory_limit=LIMIT)
    whole = run_described(experiment, YX, output_folder=tmp_path / "whole", memory_limit=GIB)
    assert copied.written and whole.written
    assert histograms(copied) == histograms(whole)


def test_a_refused_conversion_names_a_limit_that_works_and_does_not_advise_converting(
    experiment, tmp_path
):
    found = refusal(
        convert_experiment(experiment, YX, tmp_path / "copy", store="ome-zarr", memory_limit=LIMIT)
    )
    assert "convert" not in found.action.lower()
    limit = parse_size(found.action.partition("--memory-limit ")[2].split()[0])
    again = convert_experiment(
        experiment, YX, tmp_path / "copy", store="ome-zarr", memory_limit=limit
    )
    assert again.written


def advised(experiment, command, need, free, monkeypatch):
    """Return the advice for an image said to need ``need`` bytes, with ``free`` bytes free."""

    class Layout:
        min_memory_estimate = need

    monkeypatch.setattr(advice, "plane_layout", lambda *_, **__: Layout)
    monkeypatch.setattr(advice, "process_memory", lambda _figure: free)
    mappings = {"ctrl/rep1/a.tif": YX}
    issues = check_planes(experiment, mappings, memory_limit=LIMIT)
    (found,) = advice.with_advice(issues, experiment, mappings, command)
    return found.action


@pytest.mark.parametrize("free", [None, 8 * GIB])
def test_the_limit_is_rounded_up_to_whole_gib(experiment, free, monkeypatch):
    command = advice.ConvertCommand(experiment, "YX")
    text = advised(experiment, command, int(1.3 * GIB), free, monkeypatch)
    assert "--memory-limit 2GiB" in text and "Memory limit (GiB) to 2;" in text
    assert ("needs 1.3 GiB of free memory" in text) == (free is None)
    assert "too little" not in text


def test_a_computer_with_too_little_free_memory_is_told_so(experiment, monkeypatch):
    command = advice.ConvertCommand(experiment, "YX")
    text = advised(experiment, command, int(5.2 * GIB), 3 * GIB, monkeypatch)
    assert text.startswith("This computer has 3.0 GiB of memory free now, too little for the 5.2")
    assert "at least 6 GiB free" in text and "tiled TIFF" in text


def test_the_command_keeps_the_options_of_the_run(tmp_path):
    command = advice.ConvertCommand(tmp_path / "e", "-YX", None, ("c/a b.tif",), True)
    words = shlex.split(command.text("2GiB"))
    assert "--axes=-YX" in words and "--output" not in words
    assert words[-3:] == ["--exclude", "c/a b.tif", "--missing-as-singleton"]


def test_images_that_are_ome_zarr_already_are_not_told_to_convert(tmp_path):
    # convert copies an OME-Zarr image as it is, chunks included.
    from zarr_tree import write_ngff

    data = np.random.default_rng(0).integers(0, 4000, (512, 512), dtype=np.uint16)
    write_ngff(tmp_path / "exp/ctrl/rep1/a.zarr", data, axes="yx", chunks=(512, 512))
    result = run_described(tmp_path / "exp", YX, memory_limit=MIB)
    action = refusal(result).action
    assert "convert" not in action and "smaller chunks" in action
    assert "convert" not in advice.notebook_advice(GIB, True)


def test_the_notebook_advice_names_the_notebook_s_own_boxes_and_buttons():
    text = advice.notebook_advice(int(1.3 * GIB), False)
    assert OPTION_LABEL.partition(" (")[0] in text
    assert WRITE_LABEL.strip().partition(" and ")[0] in text
    assert "--memory-limit" not in text and RUN_DEFAULTS["memory_limit"] == GIB
