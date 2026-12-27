"""Every command exits with status 1 when it reports an error, and 0 otherwise.

Found in the review of #130: ``check`` printed an error and exited 0, while ``run`` stopped on
it with 1. Warnings alone never change the status. Since v0.5.1 a missing published description
is such an error (``A_DESCRIPTION_REQUIRED``) for ``check``, ``run`` and ``masks``.
"""

import numpy as np
import pytest

import morphobricks_preprocessing as mp
from described_tree import main_described
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.run import LOCK_FILENAME, run_experiment
from morphobricks_preprocessing.run.mask_step import prepare_mask_step
from tiff_tree import write_data, write_file


@pytest.fixture
def experiment(tmp_path):
    root = tmp_path / "exp"
    rels = ["ctrl/day1/a.tif", "ctrl/day2/a.tif", "drug/day1/a.tif", "drug/day2/a.tif"]
    for seed, rel in enumerate(rels):
        data = np.random.default_rng(seed).integers(0, 200, (6, 8), dtype=np.uint8)
        write_data(root / rel, data, "YX")
    return root


@pytest.mark.parametrize("command", ["check", "run", "masks"])
def test_without_a_published_description_every_run_command_exits_with_1(
    experiment, tmp_path, capsys, command
):
    output = tmp_path / "out"
    extra = ["--axes", "YX"] if command == "run" else []
    assert main([command, str(experiment), "--output", str(output), *extra]) == 1
    out = capsys.readouterr().out
    assert "A_DESCRIPTION_REQUIRED" in out and "describe" in out
    # Both routes that publish are named (owner, 4 December 2026): notebook and command line.
    assert "in the notebook" in out and "morphobricks-preprocessing describe" in out
    assert "--publish" in out
    assert not output.exists()  # nothing read or written


@pytest.mark.parametrize("command", ["check", "run", "masks"])
@pytest.mark.parametrize("given", [True, False])
def test_an_experiment_folder_that_does_not_exist_is_said_first(tmp_path, capsys, command, given):
    """A misspelt folder has no description either; before, only that was said."""
    output = ["--output", str(tmp_path / "out")] if given else []
    assert main([command, str(tmp_path / "experimnt"), *output]) == 1
    out = capsys.readouterr().out
    assert f"The experiment folder {(tmp_path / 'experimnt').resolve()} does not exist" in out
    assert "A_DESCRIPTION_REQUIRED" not in out and list(tmp_path.iterdir()) == []


def test_python_says_first_that_the_experiment_folder_does_not_exist(tmp_path):
    gone = tmp_path / "experimnt"
    refusals = [mp.validate_dataset(gone).refusal, mp.plan_preprocessing(gone).refusal]
    refusals.append(prepare_mask_step(gone, None).refusal)
    refusals += run_experiment(gone, mapping=None).issues
    assert [issue.code for issue in refusals] == ["experiment_not_found"] * 4


def test_check_exits_with_0_on_warnings(experiment, tmp_path, capsys):
    write_file(experiment / "ctrl" / "notes.txt")  # a warning, not an error
    output = tmp_path / "out"
    assert main_described(["check", str(experiment), "--output", str(output)]) == 0
    assert "Warning" in capsys.readouterr().out


def test_check_and_run_exit_with_1_on_an_error(experiment, tmp_path, capsys):
    for image in experiment.rglob("*.tif"):  # not one good image is left
        write_file(image, b"garbage")
    output = tmp_path / "out"
    assert main_described(["check", str(experiment), "--output", str(output)]) == 1
    assert main_described(["run", str(experiment), "--output", str(output), "--axes", "YX"]) == 1


@pytest.mark.parametrize("command", ["check", "run", "masks"])
def test_without_a_description_no_log_lock_or_recorded_run_is_touched(
    experiment, tmp_path, capsys, command
):
    # Review of PP-C: the refusal came after the log was opened, a stale lock removed and the
    # recorded run read. A manifest that cannot be read shows the run was not read either.
    output = tmp_path / "out"
    output.mkdir()
    (output / "run_manifest.json").write_text("not json", encoding="utf-8")
    (output / LOCK_FILENAME).write_text("{}", encoding="utf-8")
    before = {path.name: path.read_bytes() for path in output.iterdir()}
    log = tmp_path / "notes.log"
    given = [str(experiment)] if command == "check" else []  # else the recorded experiment
    args = [command, *given, "--output", str(output)]
    args += [] if command == "check" else ["--log", str(log)]  # 'check' takes no --log
    assert main([*args, "--remove-stale-lock"]) == 1
    printed = capsys.readouterr().out
    assert "A_DESCRIPTION_REQUIRED" in printed and "could not be read" not in printed
    assert not log.exists()
    assert {path.name: path.read_bytes() for path in output.iterdir()} == before
